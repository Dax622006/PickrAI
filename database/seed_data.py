"""
database/seed_data.py
---------------------
Member 1: Data Engineering + Database + Recommendation Data Layer
Loads, validates, normalizes, and seeds source datasets into SQLite.

Features:
- Validates data/ CSVs prior to database modification (read-only validation)
- Uses transactions and foreign key enforcement
- Idempotent: safe to run multiple times without creating duplicates
- Preserves 0/1 binary capability flags without invented scales
- Normalized tool_features table populated from capabilities
- Records dataset version audit trail in dataset_versions
"""

import os
import sys
import pandas as pd
from typing import Optional, Dict, Any

# Ensure project root is available in path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import (
    get_db,
    get_db_path,
    init_db
)
from database.validators import (
    validate_datasets,
    CAPABILITY_COLUMNS,
    ValidationError
)


def seed_database(db_path: Optional[str] = None, data_dir: Optional[str] = None, verbose: bool = True) -> Dict[str, Any]:
    """
    Main ingestion pipeline:
    1. Initialize schema
    2. Read & validate CSV source datasets
    3. Import ai_tools
    4. Populate normalized tool_features
    5. Import task_categories
    6. Import tool_task_fit mappings
    7. Record dataset_versions
    8. Verify and return import summary
    """
    resolved_db = get_db_path(db_path)
    resolved_data = data_dir or os.path.join(PROJECT_ROOT, "data")

    tools_csv = os.path.join(resolved_data, "ai_tools.csv")
    tasks_csv = os.path.join(resolved_data, "task_categories.csv")
    fit_csv = os.path.join(resolved_data, "tool_task_fit.csv")

    if verbose:
        print("=" * 60)
        print("STARTING DATABASE SEED & INGESTION PIPELINE")
        print(f"Target Database: {resolved_db}")
        print(f"Source Directory: {resolved_data}")
        print("=" * 60)

    # 1. Initialize schema
    init_db(resolved_db)

    # 2. Read CSVs using pandas (read-only source of truth)
    df_tools = pd.read_csv(tools_csv)
    df_tasks = pd.read_csv(tasks_csv)
    df_fit = pd.read_csv(fit_csv)

    # 3. Validate datasets prior to insertion
    is_valid, errors, stats = validate_datasets(
        data_dir=resolved_data,
        tools_df=df_tools,
        tasks_df=df_tasks,
        fit_df=df_fit,
        verbose=verbose
    )

    if not is_valid:
        error_msg = f"Seed aborted due to {len(errors)} dataset validation error(s)."
        if verbose:
            print(f"[ERROR] {error_msg}")
        raise ValidationError(error_msg)

    # 4. Perform atomic transactional insertion
    with get_db(resolved_db) as conn:
        cursor = conn.cursor()

        # Ingest AI Tools
        tools_imported = 0
        features_imported = 0

        tool_upsert_sql = """
        INSERT INTO ai_tools (
            tool_id, tool_name, category, subcategory, description, website,
            pricing_type, difficulty, platform, input_types, output_types,
            best_for, rating, multimodal, web_search, file_analysis, automation,
            collaboration, api_available, free_plan, keywords, strengths,
            limitations, use_cases, search_text
        ) VALUES (
            :tool_id, :tool_name, :category, :subcategory, :description, :website,
            :pricing_type, :difficulty, :platform, :input_types, :output_types,
            :best_for, :rating, :multimodal, :web_search, :file_analysis, :automation,
            :collaboration, :api_available, :free_plan, :keywords, :strengths,
            :limitations, :use_cases, :search_text
        )
        ON CONFLICT(tool_id) DO UPDATE SET
            tool_name = excluded.tool_name,
            category = excluded.category,
            subcategory = excluded.subcategory,
            description = excluded.description,
            website = excluded.website,
            pricing_type = excluded.pricing_type,
            difficulty = excluded.difficulty,
            platform = excluded.platform,
            input_types = excluded.input_types,
            output_types = excluded.output_types,
            best_for = excluded.best_for,
            rating = excluded.rating,
            multimodal = excluded.multimodal,
            web_search = excluded.web_search,
            file_analysis = excluded.file_analysis,
            automation = excluded.automation,
            collaboration = excluded.collaboration,
            api_available = excluded.api_available,
            free_plan = excluded.free_plan,
            keywords = excluded.keywords,
            strengths = excluded.strengths,
            limitations = excluded.limitations,
            use_cases = excluded.use_cases,
            search_text = excluded.search_text,
            updated_at = CURRENT_TIMESTAMP;
        """

        feature_upsert_sql = """
        INSERT INTO tool_features (tool_id, feature_name, feature_score)
        VALUES (?, ?, ?)
        ON CONFLICT(tool_id, feature_name) DO UPDATE SET
            feature_score = excluded.feature_score;
        """

        for _, row in df_tools.iterrows():
            tool_dict = {
                "tool_id": int(row["tool_id"]),
                "tool_name": str(row["tool_name"]).strip(),
                "category": str(row["category"]).strip(),
                "subcategory": str(row["subcategory"]).strip() if pd.notna(row.get("subcategory")) else "",
                "description": str(row["description"]).strip() if pd.notna(row.get("description")) else "",
                "website": str(row["website"]).strip() if pd.notna(row.get("website")) else "",
                "pricing_type": str(row["pricing_type"]).strip(),
                "difficulty": str(row["difficulty"]).strip(),
                "platform": str(row["platform"]).strip() if pd.notna(row.get("platform")) else "",
                "input_types": str(row["input_types"]).strip() if pd.notna(row.get("input_types")) else "",
                "output_types": str(row["output_types"]).strip() if pd.notna(row.get("output_types")) else "",
                "best_for": str(row["best_for"]).strip() if pd.notna(row.get("best_for")) else "",
                "rating": float(row["rating"]) if pd.notna(row.get("rating")) else 0.0,
                "multimodal": int(row.get("multimodal", 0)),
                "web_search": int(row.get("web_search", 0)),
                "file_analysis": int(row.get("file_analysis", 0)),
                "automation": int(row.get("automation", 0)),
                "collaboration": int(row.get("collaboration", 0)),
                "api_available": int(row.get("api_available", 0)),
                "free_plan": int(row.get("free_plan", 0)),
                "keywords": str(row["keywords"]).strip() if pd.notna(row.get("keywords")) else "",
                "strengths": str(row["strengths"]).strip() if pd.notna(row.get("strengths")) else "",
                "limitations": str(row["limitations"]).strip() if pd.notna(row.get("limitations")) else "",
                "use_cases": str(row["use_cases"]).strip() if pd.notna(row.get("use_cases")) else "",
                "search_text": str(row["search_text"]).strip() if pd.notna(row.get("search_text")) else ""
            }

            cursor.execute(tool_upsert_sql, tool_dict)
            tools_imported += 1

            # Ingest normalized capability features (preserving 0/1 binary values)
            for cap in CAPABILITY_COLUMNS:
                cap_score = int(row.get(cap, 0))
                cursor.execute(feature_upsert_sql, (tool_dict["tool_id"], cap, cap_score))
                features_imported += 1

        # Ingest Task Categories
        tasks_imported = 0
        task_upsert_sql = """
        INSERT INTO task_categories (
            task_id, task_category, keywords, common_inputs, expected_outputs, description
        ) VALUES (
            :task_id, :task_category, :keywords, :common_inputs, :expected_outputs, :description
        )
        ON CONFLICT(task_id) DO UPDATE SET
            task_category = excluded.task_category,
            keywords = excluded.keywords,
            common_inputs = excluded.common_inputs,
            expected_outputs = excluded.expected_outputs,
            description = excluded.description;
        """

        for _, row in df_tasks.iterrows():
            task_dict = {
                "task_id": int(row["task_id"]),
                "task_category": str(row["task_category"]).strip(),
                "keywords": str(row["keywords"]).strip() if pd.notna(row.get("keywords")) else "",
                "common_inputs": str(row["common_inputs"]).strip() if pd.notna(row.get("common_inputs")) else "",
                "expected_outputs": str(row["expected_outputs"]).strip() if pd.notna(row.get("expected_outputs")) else "",
                "description": str(row["description"]).strip() if pd.notna(row.get("description")) else ""
            }
            cursor.execute(task_upsert_sql, task_dict)
            tasks_imported += 1

        # Ingest Tool Task Fit Priors
        fit_imported = 0
        fit_upsert_sql = """
        INSERT INTO tool_task_fit (tool_id, task_id, fit_score)
        VALUES (:tool_id, :task_id, :fit_score)
        ON CONFLICT(tool_id, task_id) DO UPDATE SET
            fit_score = excluded.fit_score;
        """

        for _, row in df_fit.iterrows():
            fit_dict = {
                "tool_id": int(row["tool_id"]),
                "task_id": int(row["task_id"]),
                "fit_score": float(row["fit_score"])
            }
            cursor.execute(fit_upsert_sql, fit_dict)
            fit_imported += 1

        # Ingest Dataset Version Records
        version_records = [
            ("ai_tools", "1.0.0", tools_imported, "Final project AI tools dataset with metadata & capabilities"),
            ("task_categories", "1.0.0", tasks_imported, "Work task categorization taxonomy"),
            ("tool_task_fit", "1.0.0", fit_imported, "Prior tool-to-task compatibility scoring matrix")
        ]

        version_insert_sql = """
        INSERT INTO dataset_versions (dataset_name, version, row_count, description)
        VALUES (?, ?, ?, ?)
        """

        # Record version only if not already recorded for this version name
        for ds_name, ver, count, desc in version_records:
            cursor.execute("SELECT version_id FROM dataset_versions WHERE dataset_name = ? AND version = ?", (ds_name, ver))
            if not cursor.fetchone():
                cursor.execute(version_insert_sql, (ds_name, ver, count, desc))

        # Seed initial demo user and preferences for viva/demo testing
        cursor.execute("SELECT user_id FROM users WHERE email = 'demo@example.com'")
        demo_user = cursor.fetchone()
        if not demo_user:
            cursor.execute("INSERT INTO users (name, email) VALUES ('Demo Student', 'demo@example.com')")
            demo_user_id = cursor.lastrowid
            cursor.execute("""
            INSERT INTO user_preferences (
                user_id, preferred_pricing, preferred_difficulty, preferred_platform,
                preferred_categories, preferred_input_types, preferred_output_types
            ) VALUES (?, 'Freemium', 'Easy', 'Web', 'Writing,Presentation,Coding', 'Text,File', 'Text,Presentation')
            """, (demo_user_id,))

    summary = {
        "status": "success",
        "ai_tools_imported": tools_imported,
        "tool_features_imported": features_imported,
        "task_categories_imported": tasks_imported,
        "tool_task_fit_imported": fit_imported,
        "database_path": resolved_db
    }

    if verbose:
        print("=" * 60)
        print("DATABASE SEED COMPLETED SUCCESSFULLY")
        print(f"AI tools imported: {summary['ai_tools_imported']}")
        print(f"Normalized features imported: {summary['tool_features_imported']}")
        print(f"Task categories imported: {summary['task_categories_imported']}")
        print(f"Tool-task fit mappings: {summary['tool_task_fit_imported']}")
        print("Dataset versions recorded: 3")
        print("Demo user & preferences initialized.")
        print("All transactions committed cleanly with foreign keys enforced.")
        print("=" * 60)

    return summary


if __name__ == "__main__":
    seed_database(verbose=True)
