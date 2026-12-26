# Database & Recommendation Data Layer Documentation
**Member 1: Data Engineering + Database + Recommendation Data Layer**  
**Project:** AI Recommendation System for Work-Based AI Tool Selection  
**Database Engine:** SQLite 3 (`PRAGMA foreign_keys = ON;`)  
**Storage Location:** `database/project.db` (Relative path, zero host-specific dependencies)

---

## 1. Executive Summary & Architecture

The **Database Layer** serves as the hardened, production-grade relational foundation for the AI Recommendation System. Rather than functioning as a rudimentary CRUD data store, this subsystem implements:
1. **Strict Relational Normalization & Constraints**: Foreign keys, check constraints, unique composite keys, and indexing on all query hot paths.
2. **Read-Only Data Ingestion & Integrity Validation**: Pre-ingestion validation pipeline that safeguards source CSV datasets without mutating them.
3. **Decoupled Knowledge Priors & ML Explainability**: A dedicated `tool_task_fit` knowledge prior table and an explainable `recommendation_items` breakdown capturing individual algorithmic signals (NLP similarity, capability matching, task-fit prior, user preferences, tool rating, and I/O compatibility).
4. **Analytical Intelligence**: Rich SQL aggregation modules providing telemetry on tool penetration, user engagement, and category trends.

```
+-----------------------------------------------------------------------------------+
|                                  SOURCE CSV DATA                                  |
|   data/ai_tools.csv      data/task_categories.csv      data/tool_task_fit.csv     |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼ (Read-Only Validation)
+-----------------------------------------------------------------------------------+
|                        PRE-INGESTION VALIDATION PIPELINE                          |
|   database/validators.py (14 Validation Rules, Zero CSV Mutation)                 |
+-----------------------------------------------------------------------------------+
                                         │
                                         ▼ (Transactional Upsert)
+-----------------------------------------------------------------------------------+
|                                SQLite DATABASE                                    |
|   database/project.db (PRAGMA foreign_keys = ON; WAL mode enabled)                |
|   11 Normalized Tables, 15 Performance Indexes                                    |
+-----------------------------------------------------------------------------------+
        ▲                                                ▲
        │ (SQL Query API: queries.py)                    │ (Analytics: analytics.py)
+───────────────────────────+                  +────────────────────────────────────+
|   MEMBER 3: FLASK APP     |                  |       ADMIN & DASHBOARD APIs       |
|   REST APIs / UI Routes   |                  |   KPIs, Popularity Index, Trends   |
+───────────────────────────+                  +────────────────────────────────────+
        ▲
        │ (Recommendations & Signal Scoring)
+───────────────────────────+
|   MEMBER 2: ML / NLP      |
|   Hybrid Recommender      |
+───────────────────────────+
```

---

## 2. Entity-Relationship (ER) Architecture

```
                    ┌────────────────────────┐
                    │         users          │
                    └───────────┬────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        │ 1:1                   │ 1:N                   │ 1:N
        ▼                       ▼                       ▼
┌───────────────┐   ┌───────────────────────┐   ┌───────────────┐
│user_preferences│  │recommendation_sessions│   │  saved_tools  │
└───────────────┘   └───────────┬───────────┘   └───────┬───────┘
                                │                       │
                                │ 1:N                   │
                                ▼                       │
                    ┌───────────────────────┐           │
                    │ recommendation_items  │           │
                    └───────────┬───────────┘           │
                                │                       │
                                │ N:1                   │ N:1
                                ▼                       ▼
                    ┌───────────────────────────────────┐
                    │             ai_tools              │
                    └───────┬───────────────────┬───────┘
                            │                   │
                  1:N (norm)│                   │ 1:N
                            ▼                   ▼
                    ┌───────────────┐   ┌───────────────┐
                    │ tool_features │   │ tool_task_fit │
                    └───────────────┘   └───────┬───────┘
                                                │
                                                │ N:1
                                                ▼
                                        ┌───────────────┐
                                        │task_categories│
                                        └───────────────┘

┌──────────────────┐
│ dataset_versions │ (Audit log of imported dataset versions)
└──────────────────┘

┌──────────────────┐
│     feedback     │ (user_id -> users, session_id -> sessions, tool_id -> ai_tools)
└──────────────────┘
```

---

## 3. Database Schema & Data Dictionary

The schema is defined in [database/schema.sql](file:///c:/AI-RECOMMENDATION-SYSTEM/database/schema.sql).

### Table 1: `users`
Tracks registered user accounts and profiles.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `user_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique user identifier |
| `name` | `TEXT` | `NOT NULL` | User full name |
| `email` | `TEXT` | `UNIQUE` | Unique email address |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Account creation timestamp |
| `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Last updated timestamp |

### Table 2: `user_preferences`
Normalized user requirements and constraint profiles.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `preference_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique preference record identifier |
| `user_id` | `INTEGER` | `NOT NULL UNIQUE, FK -> users.user_id` | Associated user |
| `preferred_pricing` | `TEXT` | Default: `Freemium` | E.g., `Free`, `Freemium`, `Paid` |
| `preferred_difficulty`| `TEXT` | Default: `Easy` | E.g., `Easy`, `Medium`, `Hard` |
| `preferred_platform` | `TEXT` | Nullable | E.g., `Web`, `Windows`, `macOS` |
| `preferred_categories`| `TEXT` | Nullable | Comma-delimited target categories |
| `preferred_input_types`| `TEXT` | Nullable | Comma-delimited supported inputs |
| `preferred_output_types`| `TEXT` | Nullable | Comma-delimited target outputs |
| `created_at` / `updated_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Timestamps |

### Table 3: `ai_tools`
Primary catalog of AI tools ingested directly from `data/ai_tools.csv`.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `tool_id` | `INTEGER` | `PRIMARY KEY` | Source tool ID (1 to 30) |
| `tool_name` | `TEXT` | `NOT NULL UNIQUE` | Unique official name of tool |
| `category` | `TEXT` | `NOT NULL` | Primary high-level category |
| `subcategory` | `TEXT` | Nullable | Specialized tool classification |
| `description` | `TEXT` | Nullable | Comprehensive summary |
| `website` | `TEXT` | Nullable | Canonical tool URL |
| `pricing_type` | `TEXT` | `NOT NULL CHECK(pricing_type IN ('Free', 'Freemium', 'Paid', 'Free Trial'))` | Pricing tier |
| `difficulty` | `TEXT` | `NOT NULL CHECK(difficulty IN ('Easy', 'Medium', 'Hard'))` | User technical difficulty |
| `platform` | `TEXT` | Nullable | Supported operating systems/runtimes |
| `input_types` | `TEXT` | Nullable | Formats accepted (e.g., `Text,Image,File`) |
| `output_types` | `TEXT` | Nullable | Formats produced (e.g., `Code,Analysis`) |
| `best_for` | `TEXT` | Nullable | Primary application domain |
| `rating` | `REAL` | `CHECK(rating >= 0.0 AND rating <= 5.0)` | Quantitative benchmark rating |
| `multimodal` | `INTEGER` | `CHECK(multimodal IN (0, 1))` | Binary flag |
| `web_search` | `INTEGER` | `CHECK(web_search IN (0, 1))` | Binary flag |
| `file_analysis` | `INTEGER` | `CHECK(file_analysis IN (0, 1))` | Binary flag |
| `automation` | `INTEGER` | `CHECK(automation IN (0, 1))` | Binary flag |
| `collaboration` | `INTEGER` | `CHECK(collaboration IN (0, 1))` | Binary flag |
| `api_available` | `INTEGER` | `CHECK(api_available IN (0, 1))` | Binary flag |
| `free_plan` | `INTEGER` | `CHECK(free_plan IN (0, 1))` | Binary flag: Free tier availability |
| `keywords` | `TEXT` | Nullable | Semantic tags |
| `strengths` | `TEXT` | Nullable | Key advantages |
| `limitations` | `TEXT` | Nullable | Known constraints |
| `use_cases` | `TEXT` | Nullable | Verified workflow contexts |
| `search_text` | `TEXT` | Nullable | Consolidated full-text index token field |

### Table 4: `tool_features`
Normalized capability table.
> [!IMPORTANT]
> Capability flags from the source dataset are strictly preserved as binary flags (`0` or `1`). No synthetic or artificial 0–5 scores are fabricated.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `feature_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique feature ID |
| `tool_id` | `INTEGER` | `NOT NULL, FK -> ai_tools.tool_id` | Target tool reference |
| `feature_name` | `TEXT` | `NOT NULL` | Capability name (e.g., `coding`, `writing`, `design`, `data_analysis`) |
| `feature_score` | `INTEGER` | `NOT NULL DEFAULT 0 CHECK(feature_score IN (0, 1))` | Binary verification flag (0 = unlisted, 1 = verified) |
| *Composite Unique* | | `UNIQUE(tool_id, feature_name)` | Prevents duplicate capability entries |

### Table 5: `task_categories`
Work task taxonomy loaded from `data/task_categories.csv`.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `task_id` | `INTEGER` | `PRIMARY KEY` | Category ID (1 to 15) |
| `task_category` | `TEXT` | `NOT NULL UNIQUE` | Official work category |
| `keywords` | `TEXT` | Nullable | Representative intent keywords |
| `common_inputs` | `TEXT` | Nullable | Standard user inputs |
| `expected_outputs`| `TEXT` | Nullable | Expected deliverables |
| `description` | `TEXT` | Nullable | Semantic role explanation |

### Table 6: `tool_task_fit`
Knowledge prior mapping tool suitability to work categories.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `fit_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique fit ID |
| `tool_id` | `INTEGER` | `NOT NULL, FK -> ai_tools.tool_id` | Tool reference |
| `task_id` | `INTEGER` | `NOT NULL, FK -> task_categories.task_id` | Task category reference |
| `fit_score` | `REAL` | `NOT NULL CHECK(fit_score >= 0.0 AND fit_score <= 5.0)` | Prior suitability weight (1.0 to 5.0) |
| *Composite Unique* | | `UNIQUE(tool_id, task_id)` | Single prior per tool-task pair |

### Table 7: `recommendation_sessions`
Audit log of all natural language recommendation queries.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `session_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique session ID |
| `user_id` | `INTEGER` | `FK -> users.user_id ON DELETE SET NULL` | Requesting user |
| `task_description`| `TEXT` | `NOT NULL` | Natural language prompt |
| `detected_category`| `TEXT` | Nullable | ML-detected primary task category |
| `detected_keywords`| `TEXT` | Nullable | Extracted keyword tokens |
| `detected_input_type`| `TEXT`| Nullable | Inferred input requirements |
| `detected_output_type`|`TEXT`| Nullable | Inferred output requirements |
| `free_only` | `INTEGER` | `CHECK(free_only IN (0, 1))` | Budget filter flag |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Query timestamp |

### Table 8: `recommendation_items`
Explainable recommendation item breakdown storing discrete algorithm scores.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `recommendation_id`| `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique item identifier |
| `session_id` | `INTEGER` | `NOT NULL, FK -> recommendation_sessions.session_id` | Parent session |
| `tool_id` | `INTEGER` | `NOT NULL, FK -> ai_tools.tool_id` | Recommended tool |
| `rank` | `INTEGER` | Nullable | Ordinal rank (1, 2, 3...) |
| `match_score` | `REAL` | Nullable | Overall normalized match percentage (0–100) |
| `nlp_score` | `REAL` | Nullable | Semantic TF-IDF cosine similarity component |
| `capability_score`| `REAL` | Nullable | Feature alignment component |
| `task_fit_score` | `REAL` | Nullable | Prior matrix alignment component |
| `preference_score`| `REAL` | Nullable | User constraint alignment component |
| `rating_score` | `REAL` | Nullable | Benchmark quality score component |
| `input_output_score`|`REAL` | Nullable | I/O compatibility component |
| `final_score` | `REAL` | Nullable | Weighted composite score |
| `explanation` | `TEXT` | Nullable | Data-driven rationale narrative |
| *Composite Unique* | | `UNIQUE(session_id, tool_id)` | Unique recommendation per session |

### Table 9: `feedback`
Captures user satisfaction and evaluation of recommendation relevance.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `feedback_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique feedback identifier |
| `user_id` | `INTEGER` | `FK -> users.user_id ON DELETE SET NULL` | Reviewer |
| `session_id` | `INTEGER` | `FK -> recommendation_sessions.session_id` | Associated session |
| `tool_id` | `INTEGER` | `NOT NULL, FK -> ai_tools.tool_id` | Evaluated tool |
| `rating` | `INTEGER` | `CHECK(rating IS NULL OR (rating >= 1 AND rating <= 5))` | 1 to 5 star rating |
| `helpful` | `INTEGER` | `CHECK(helpful IS NULL OR helpful IN (0, 1))` | Binary helpfulness flag |
| `comment` | `TEXT` | Nullable | Qualitative remarks |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Submission timestamp |

### Table 10: `saved_tools`
Bookmarks / saved tools by users.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `saved_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique bookmark ID |
| `user_id` | `INTEGER` | `NOT NULL, FK -> users.user_id` | User |
| `tool_id` | `INTEGER` | `NOT NULL, FK -> ai_tools.tool_id` | Bookmarked tool |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` | Bookmark timestamp |
| *Composite Unique* | | `UNIQUE(user_id, tool_id)` | Prevents duplicate saves |

### Table 11: `dataset_versions`
Audit record tracking imported dataset versions and row counts.
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `version_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique version entry ID |
| `dataset_name`| `TEXT` | `NOT NULL` | E.g. `ai_tools`, `task_categories` |
| `version` | `TEXT` | `NOT NULL` | Version string (e.g., `1.0.0`) |
| `row_count` | `INTEGER` | Nullable | Ingested row count |
| `description` | `TEXT` | Nullable | Version notes |

---

## 4. Pre-Ingestion Data Validation (`database/validators.py`)

Source CSV datasets are treated as **strictly read-only sources of truth**. Before any database write occurs, the validator enforces 14 rules:
1. **Required Columns**: Ensures all mandatory attributes exist.
2. **Missing/Empty Critical Values**: Checks `tool_name`, `category`, `pricing_type`, `difficulty`, etc.
3. **Duplicate Tool IDs**: Verifies distinct primary keys.
4. **Duplicate Task IDs**: Ensures unique taxonomy items.
5. **Duplicate Tool-Task Tuples**: Enforces uniqueness in prior mapping matrix.
6. **Capability Values**: Strictly validates that all 10 capabilities and 7 boolean flags are binary `0` or `1`.
7. **Rating Ranges**: Enforces $0.0 \le \text{rating} \le 5.0$.
8. **Pricing Domain**: Validates membership in `{'Free', 'Freemium', 'Paid', 'Free Trial'}`.
9. **Difficulty Domain**: Validates membership in `{'Easy', 'Medium', 'Hard'}`.
10. **Referential Integrity**: Verifies every `tool_id` and `task_id` in mappings exists in parent tables.
11. **Fit Score Bounds**: Validates $0.0 \le \text{fit\_score} \le 5.0$.
12. **URL Formatting**: Checks `http://` or `https://` protocol prefix.
13. **Data Type Parsing**: Ensures numeric fields parse cleanly as integers or floats.
14. **Empty Critical Fields**: Rejects whitespace-only entries.

### Validation CLI Output Example:
```
============================================================
Dataset validation successful.
AI tools: 30
Task categories: 15
Tool-task mappings: 450
No duplicate IDs.
No missing required fields.
No invalid capability values.
No broken relationships.
============================================================
```

---

## 5. Seed Pipeline & Repeatability (`database/seed_data.py`)

The seeding pipeline is fully idempotent. Running the seed script multiple times produces identical row counts:
```bash
python database/seed_data.py
```
Key architectural safeguards:
- **Transactional Wrapping**: All writes occur within an explicit SQLite transaction (`get_db()` context manager).
- **`ON CONFLICT` Upserts**: Uses parameterized `ON CONFLICT(...) DO UPDATE SET` clauses to avoid duplicate key errors.
- **Foreign Key Enforcement**: `PRAGMA foreign_keys = ON;` is enforced before execution.
- **Verified Ingestion Counts**:
  - `ai_tools`: 30 rows
  - `tool_features`: 300 rows (30 tools $\times$ 10 normalized capabilities)
  - `task_categories`: 15 rows
  - `tool_task_fit`: 450 rows (30 tools $\times$ 15 tasks)
  - `dataset_versions`: 3 version audit records

---

## 6. Query Layer Reference (`database/queries.py`)

All queries use parameterized placeholders (`?`) to prevent SQL injection.

### Tool Retrieval & Search
- `get_all_tools(limit=None, offset=0)`: Retrieve all tools with pagination.
- `get_tool_by_id(tool_id)`: Retrieve a single tool by ID.
- `get_tool_by_name(tool_name)`: Case-insensitive lookup by name.
- `search_tools(keyword)`: Multi-column search over name, category, description, best_for, keywords, strengths, inputs, outputs, and search_text.
- `search_tools_by_text(keyword)`: Fast search against `search_text`.
- `get_top_rated_tools(limit=10)`: Ranked by rating descending.

### Filtering & Categorization
- `get_tools_by_category(category)`: Filter by category.
- `get_tools_by_subcategory(subcategory)`: Filter by subcategory.
- `get_free_tools()`: Filter by `pricing_type = 'Free' OR free_plan = 1`.
- `get_tools_by_difficulty(difficulty)`: Filter by user difficulty.
- `get_tools_by_platform(platform)`: Filter by OS/runtime support.
- `get_tools_by_capability(feature_name)`: Query tools where `tool_features.feature_score = 1`.
- `get_tools_for_task(task_id)`: Tools ranked by `tool_task_fit.fit_score`.

### Sessions & Explainable Recommendations
- `save_recommendation(task_description, recommendations, user_id=None, detected_metadata=None, free_only=0)`: Persists session and full multi-factor score breakdown for each recommended item.
- `get_recommendation_history(user_id=None, limit=20)`: Retrieves past sessions with item counts.
- `get_recommendation_session_details(session_id)`: Fetches session metadata and all recommended items with scoring components and explanation strings.

### User Preferences, Feedback & Bookmarks
- `get_user_preferences(user_id)` / `save_user_preferences(user_id, ...)`: Fetch/upsert user preferences.
- `save_feedback(tool_id, rating, helpful, comment, user_id, session_id)`: Store user evaluation.
- `get_feedback_for_tool(tool_id)`: Retrieve feedback for tool.
- `save_tool(user_id, tool_id)`: Bookmark tool (idempotent, prevents duplicate saves).
- `remove_saved_tool(user_id, tool_id)`: Unbookmark tool.
- `get_saved_tools(user_id)`: Retrieve all bookmarked tools.

---

## 7. Analytics & Dashboard Metrics (`database/analytics.py`)

Provides KPI metrics suitable for an admin dashboard or viva demonstration:
- `get_total_tools()`: Total tool count in catalog.
- `get_tools_by_category_breakdown()`: Tool count, average rating, and free options per category.
- `get_pricing_distribution()`: Pricing tier breakdown and free plan percentage.
- `get_average_tool_rating()`: Average rating across all tools (e.g. 4.47).
- `get_capability_distribution()`: Count of tools offering each capability (e.g. coding, research).
- `get_most_recommended_tools(limit=5)`: Highest recommendation frequency and average score.
- `get_most_saved_tools(limit=5)`: Most bookmarked tools.
- `get_most_helpful_recommendations(limit=5)`: Highest positive helpful feedback ratios.
- `get_most_common_task_categories(limit=5)`: Most requested work categories.
- `get_feedback_distribution()`: Star ratings breakdown (1–5) and helpfulness sentiment.
- `get_tool_popularity_metrics(limit=10)`: Composite score $(3 \times \text{recs} + 5 \times \text{saves} + 4 \times \text{helpful})$.
- `get_dashboard_summary()`: Consolidated payload of all core KPIs.

---

## 8. Integration Guide

### For Member 2 (ML / Recommendation Layer)
- Member 2's recommender outputs ranked recommendations with individual scoring factors (`match_score`, `nlp_score`, `capability_score`, `task_fit_score`, `preference_score`, `rating_score`, `input_output_score`).
- The database stores each individual component in `recommendation_items` alongside the natural language explanation narrative, making the system transparent and viva-defensible.
- Source CSV files in `data/` remain identical and untouched, ensuring full compatibility with Member 2's model training pipeline (`ml/train_model.py`).

### For Member 3 (Flask Backend Integration)
In Flask routes (`routes/`), Member 3 can import database queries directly:
```python
from database.queries import (
    get_all_tools,
    get_tool_by_id,
    search_tools,
    get_tools_by_category,
    get_free_tools,
    save_recommendation,
    save_feedback,
    save_tool,
    get_saved_tools
)
from database.analytics import get_dashboard_summary

@app.route("/api/tools")
def list_tools():
    return jsonify(get_all_tools())

@app.route("/api/dashboard")
def dashboard_metrics():
    return jsonify(get_dashboard_summary())
```

---

## 9. Testing & Verification

The test suite in [tests/test_database.py](file:///c:/AI-RECOMMENDATION-SYSTEM/tests/test_database.py) validates all 18 requirements in isolated test environments:

```bash
# Run all database layer unit tests
python -m unittest tests/test_database.py

# Run all project tests across database and ML layers
python -m unittest discover tests
```

### Test Suite Results:
- `test_01_database_creation` — Database connection and WAL mode verification: **PASSED**
- `test_02_schema_creation` — 11 tables and 15 performance indexes: **PASSED**
- `test_03_csv_validation` — Clean CSV validation and anomaly detection: **PASSED**
- `test_04_ai_tool_import` — 30 AI tools imported: **PASSED**
- `test_05_feature_import` — 300 normalized capabilities (0/1 binary): **PASSED**
- `test_06_task_category_import` — 15 task categories: **PASSED**
- `test_07_tool_task_fit_import` — 450 prior mappings: **PASSED**
- `test_08_duplicate_prevention` — Unique constraints enforced: **PASSED**
- `test_09_foreign_key_enforcement` — Foreign key constraint checks: **PASSED**
- `test_10_search` — Multi-column search and text search: **PASSED**
- `test_11_category_filtering` — Category filter: **PASSED**
- `test_12_free_tool_filtering` — Free plan filter: **PASSED**
- `test_13_difficulty_filtering` — User difficulty filter: **PASSED**
- `test_14_recommendation_history` — Multi-factor scoring persistence: **PASSED**
- `test_15_feedback` — User feedback and rating constraints (1-5): **PASSED**
- `test_16_saved_tools` — User bookmarking and duplicate prevention: **PASSED**
- `test_17_analytics` — Aggregate metrics and KPIs: **PASSED**
- `test_18_seed_repeatability_idempotence` — Duplicate prevention on repeated runs: **PASSED**
