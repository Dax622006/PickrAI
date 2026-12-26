"""
database/validators.py
----------------------
Member 1: Data Engineering + Database + Recommendation Data Layer
Performs pre-import data validation on CSV datasets before ingestion into SQLite.

CRITICAL PRINCIPLES:
1. READ-ONLY: Never modifies, rewrites, or normalizes the source CSV files.
2. Identifies specific file, row index, column, and problem upon validation failure.
3. Halts import if critical anomalies or broken integrity are detected.
4. Reports dynamic counts and clean verification summary on success.
"""

import os
import re
from typing import Dict, Any, List, Optional, Tuple, Set
import pandas as pd

# Expected capability columns (must have values 0 or 1 only)
CAPABILITY_COLUMNS = [
    "text_generation",
    "image_generation",
    "video_generation",
    "audio_generation",
    "coding",
    "data_analysis",
    "presentation",
    "research",
    "writing",
    "design"
]

# Additional boolean flag columns in ai_tools.csv
BOOLEAN_FLAG_COLUMNS = [
    "multimodal",
    "web_search",
    "file_analysis",
    "automation",
    "collaboration",
    "api_available",
    "free_plan"
]

# Valid domain values
VALID_PRICING_TYPES = {"Free", "Freemium", "Paid", "Free Trial"}
VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}

# Required schema columns
REQUIRED_TOOLS_COLUMNS = [
    "tool_id", "tool_name", "category", "description", "website",
    "pricing_type", "difficulty", "rating"
] + CAPABILITY_COLUMNS + BOOLEAN_FLAG_COLUMNS

REQUIRED_TASKS_COLUMNS = [
    "task_id", "task_category", "keywords", "common_inputs",
    "expected_outputs", "description"
]

REQUIRED_FIT_COLUMNS = [
    "tool_id", "task_id", "fit_score"
]


class ValidationError(Exception):
    """Raised when critical dataset validation fails."""
    pass


def format_error(file_path: str, row: int, col: str, problem: str) -> str:
    """Formats standardized validation error output."""
    return (
        f"DATASET VALIDATION FAILED\n"
        f"File: {file_path}\n"
        f"Row: {row}\n"
        f"Column: {col}\n"
        f"Problem: {problem}"
    )


def validate_ai_tools_df(df: pd.DataFrame, file_path: str = "data/ai_tools.csv") -> List[str]:
    """
    Validates data/ai_tools.csv rules:
    - Required columns
    - Missing/empty critical fields
    - Duplicate tool IDs
    - Invalid capability flags (0 or 1 only)
    - Valid rating range (0.0 to 5.0)
    - Valid pricing types and difficulties
    - URL structure
    """
    errors: List[str] = []

    # 1. Required columns
    missing_cols = [c for c in REQUIRED_TOOLS_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(format_error(file_path, 0, "columns", f"Missing required columns: {missing_cols}"))
        return errors  # Cannot safely inspect rows without required columns

    # 2. Duplicate tool IDs
    duplicated_ids = df[df["tool_id"].duplicated(keep=False)]
    if not duplicated_ids.empty:
        for idx, row in duplicated_ids.iterrows():
            errors.append(format_error(file_path, int(idx) + 2, "tool_id", f"Duplicate tool_id: {row['tool_id']}"))

    # 3. Row-by-row field validations
    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # 1-indexed header + 1

        # tool_id type and value
        try:
            tid = int(row["tool_id"])
            if tid <= 0:
                errors.append(format_error(file_path, row_num, "tool_id", f"tool_id must be positive integer, got {tid}"))
        except (ValueError, TypeError):
            errors.append(format_error(file_path, row_num, "tool_id", f"tool_id is not a valid integer: {row['tool_id']}"))

        # Empty critical fields
        for critical_col in ["tool_name", "category", "pricing_type", "difficulty"]:
            val = row[critical_col]
            if pd.isna(val) or str(val).strip() == "":
                errors.append(format_error(file_path, row_num, critical_col, "Required field is empty or missing"))

        # Pricing validation
        pricing = str(row["pricing_type"]).strip()
        if pricing not in VALID_PRICING_TYPES:
            errors.append(format_error(file_path, row_num, "pricing_type", f"Invalid pricing '{pricing}'. Expected one of {VALID_PRICING_TYPES}"))

        # Difficulty validation
        diff = str(row["difficulty"]).strip()
        if diff not in VALID_DIFFICULTIES:
            errors.append(format_error(file_path, row_num, "difficulty", f"Invalid difficulty '{diff}'. Expected one of {VALID_DIFFICULTIES}"))

        # Rating validation (0.0 to 5.0)
        try:
            rating = float(row["rating"])
            if not (0.0 <= rating <= 5.0):
                errors.append(format_error(file_path, row_num, "rating", f"Rating {rating} must be between 0.0 and 5.0"))
        except (ValueError, TypeError):
            errors.append(format_error(file_path, row_num, "rating", f"Rating '{row['rating']}' is not a valid float"))

        # Capability columns validation (MUST be 0 or 1, no fake scores)
        for cap in CAPABILITY_COLUMNS:
            cap_val = row[cap]
            if cap_val not in (0, 1, "0", "1"):
                errors.append(format_error(file_path, row_num, cap, f"Capability value must be 0 or 1, found '{cap_val}'"))

        # Boolean flag columns validation
        for flag in BOOLEAN_FLAG_COLUMNS:
            flag_val = row[flag]
            if flag_val not in (0, 1, "0", "1"):
                errors.append(format_error(file_path, row_num, flag, f"Flag value must be 0 or 1, found '{flag_val}'"))

        # Website URL validation
        website = str(row.get("website", "")).strip()
        if website and not (website.startswith("http://") or website.startswith("https://")):
            errors.append(format_error(file_path, row_num, "website", f"URL must start with http:// or https://: '{website}'"))

    return errors


def validate_task_categories_df(df: pd.DataFrame, file_path: str = "data/task_categories.csv") -> List[str]:
    """
    Validates data/task_categories.csv rules:
    - Required columns
    - Duplicate task IDs
    - Missing or empty task categories
    """
    errors: List[str] = []

    missing_cols = [c for c in REQUIRED_TASKS_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(format_error(file_path, 0, "columns", f"Missing required columns: {missing_cols}"))
        return errors

    # Duplicate task IDs
    duplicated_ids = df[df["task_id"].duplicated(keep=False)]
    if not duplicated_ids.empty:
        for idx, row in duplicated_ids.iterrows():
            errors.append(format_error(file_path, int(idx) + 2, "task_id", f"Duplicate task_id: {row['task_id']}"))

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        try:
            tid = int(row["task_id"])
            if tid <= 0:
                errors.append(format_error(file_path, row_num, "task_id", f"task_id must be positive integer, got {tid}"))
        except (ValueError, TypeError):
            errors.append(format_error(file_path, row_num, "task_id", f"task_id is not a valid integer: {row['task_id']}"))

        cat = row["task_category"]
        if pd.isna(cat) or str(cat).strip() == "":
            errors.append(format_error(file_path, row_num, "task_category", "task_category cannot be empty"))

    return errors


def validate_tool_task_fit_df(
    df: pd.DataFrame,
    valid_tool_ids: Set[int],
    valid_task_ids: Set[int],
    file_path: str = "data/tool_task_fit.csv"
) -> List[str]:
    """
    Validates data/tool_task_fit.csv rules:
    - Required columns
    - Duplicate (tool_id, task_id) combinations
    - Foreign key referential integrity against tool_id and task_id
    - Fit score numeric range (0.0 to 5.0)
    """
    errors: List[str] = []

    missing_cols = [c for c in REQUIRED_FIT_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(format_error(file_path, 0, "columns", f"Missing required columns: {missing_cols}"))
        return errors

    # Duplicate (tool_id, task_id) combinations
    dupes = df[df.duplicated(subset=["tool_id", "task_id"], keep=False)]
    if not dupes.empty:
        for idx, row in dupes.iterrows():
            errors.append(
                format_error(
                    file_path, int(idx) + 2, "(tool_id, task_id)",
                    f"Duplicate tool-task mapping for tool_id={row['tool_id']}, task_id={row['task_id']}"
                )
            )

    for idx, row in df.iterrows():
        row_num = int(idx) + 2

        # Referential integrity check - tool_id
        try:
            tid = int(row["tool_id"])
            if tid not in valid_tool_ids:
                errors.append(format_error(file_path, row_num, "tool_id", f"Broken reference: tool_id {tid} not found in ai_tools.csv"))
        except (ValueError, TypeError):
            errors.append(format_error(file_path, row_num, "tool_id", f"tool_id '{row['tool_id']}' is not an integer"))

        # Referential integrity check - task_id
        try:
            task_id = int(row["task_id"])
            if task_id not in valid_task_ids:
                errors.append(format_error(file_path, row_num, "task_id", f"Broken reference: task_id {task_id} not found in task_categories.csv"))
        except (ValueError, TypeError):
            errors.append(format_error(file_path, row_num, "task_id", f"task_id '{row['task_id']}' is not an integer"))

        # Fit score range
        try:
            score = float(row["fit_score"])
            if not (0.0 <= score <= 5.0):
                errors.append(format_error(file_path, row_num, "fit_score", f"fit_score {score} must be between 0.0 and 5.0"))
        except (ValueError, TypeError):
            errors.append(format_error(file_path, row_num, "fit_score", f"fit_score '{row['fit_score']}' is not a valid number"))

    return errors


def validate_datasets(
    data_dir: Optional[str] = None,
    tools_df: Optional[pd.DataFrame] = None,
    tasks_df: Optional[pd.DataFrame] = None,
    fit_df: Optional[pd.DataFrame] = None,
    verbose: bool = True
) -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Main validator entry point. Validates all source CSV files without modifying them.
    Returns:
        (is_valid: bool, errors: List[str], stats: Dict[str, Any])
    """
    base_dir = data_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    tools_path = os.path.join(base_dir, "ai_tools.csv")
    tasks_path = os.path.join(base_dir, "task_categories.csv")
    fit_path = os.path.join(base_dir, "tool_task_fit.csv")

    # Load dataframes if not provided
    if tools_df is None:
        if not os.path.exists(tools_path):
            return False, [f"Source dataset missing: {tools_path}"], {}
        tools_df = pd.read_csv(tools_path)

    if tasks_df is None:
        if not os.path.exists(tasks_path):
            return False, [f"Source dataset missing: {tasks_path}"], {}
        tasks_df = pd.read_csv(tasks_path)

    if fit_df is None:
        if not os.path.exists(fit_path):
            return False, [f"Source dataset missing: {fit_path}"], {}
        fit_df = pd.read_csv(fit_path)

    all_errors: List[str] = []

    # Run AI tools validation
    tool_errors = validate_ai_tools_df(tools_df, tools_path)
    all_errors.extend(tool_errors)

    # Run Task categories validation
    task_errors = validate_task_categories_df(tasks_df, tasks_path)
    all_errors.extend(task_errors)

    # Collect valid IDs for referential integrity checks
    valid_tool_ids = set(tools_df["tool_id"].dropna().astype(int).tolist()) if "tool_id" in tools_df else set()
    valid_task_ids = set(tasks_df["task_id"].dropna().astype(int).tolist()) if "task_id" in tasks_df else set()

    # Run Tool Task Fit validation
    fit_errors = validate_tool_task_fit_df(fit_df, valid_tool_ids, valid_task_ids, fit_path)
    all_errors.extend(fit_errors)

    stats = {
        "ai_tools_count": len(tools_df),
        "task_categories_count": len(tasks_df),
        "tool_task_fit_count": len(fit_df)
    }

    is_valid = (len(all_errors) == 0)

    if verbose:
        if is_valid:
            print("=" * 60)
            print("Dataset validation successful.")
            print(f"AI tools: {stats['ai_tools_count']}")
            print(f"Task categories: {stats['task_categories_count']}")
            print(f"Tool-task mappings: {stats['tool_task_fit_count']}")
            print("No duplicate IDs.")
            print("No missing required fields.")
            print("No invalid capability values.")
            print("No broken relationships.")
            print("=" * 60)
        else:
            print("=" * 60)
            print(f"Dataset validation completed with {len(all_errors)} error(s):")
            for err in all_errors[:10]:
                print(err)
            if len(all_errors) > 10:
                print(f"... and {len(all_errors) - 10} more errors.")
            print("=" * 60)

    return is_valid, all_errors, stats


if __name__ == "__main__":
    is_valid, errors, stats = validate_datasets(verbose=True)
    if not is_valid:
        raise ValidationError("Datasets failed validation. Import stopped.")
