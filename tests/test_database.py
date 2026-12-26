"""
tests/test_database.py
----------------------
Member 1: Data Engineering + Database + Recommendation Data Layer
Comprehensive automated test suite covering all 18 database requirements:
1. Database creation
2. Schema creation
3. CSV validation
4. AI tool import
5. Feature import (capabilities)
6. Task category import
7. Tool-task fit import
8. Duplicate prevention
9. Foreign key enforcement
10. Search (multi-field & text)
11. Category filtering
12. Free-tool filtering
13. Difficulty filtering
14. Recommendation history & explainability
15. Feedback collection
16. Saved tools / bookmarks
17. Analytics & Dashboard metrics
18. Seed idempotence / repeatability
"""

import os
import sys
import sqlite3
import tempfile
import unittest
import pandas as pd

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import (
    get_connection,
    get_db,
    init_db,
    execute_query,
    execute_one,
    execute_insert,
    DEFAULT_DB_PATH
)
from database.validators import (
    validate_datasets,
    validate_ai_tools_df,
    validate_task_categories_df,
    validate_tool_task_fit_df
)
from database.seed_data import seed_database
from database.queries import (
    get_all_tools,
    get_tool_by_id,
    get_tool_by_name,
    search_tools,
    search_tools_by_text,
    get_tools_by_category,
    get_tools_by_subcategory,
    get_tools_by_capability,
    get_free_tools,
    get_tools_by_difficulty,
    get_tools_by_platform,
    get_tools_for_task,
    get_top_rated_tools,
    get_tool_features,
    get_task_categories,
    get_task_category_by_id,
    get_user_preferences,
    save_user_preferences,
    save_recommendation,
    get_recommendation_history,
    get_recommendation_session_details,
    save_feedback,
    get_feedback_for_tool,
    save_tool,
    remove_saved_tool,
    get_saved_tools
)
from database.analytics import (
    get_total_tools,
    get_tools_by_category_breakdown,
    get_pricing_distribution,
    get_average_tool_rating,
    get_capability_distribution,
    get_most_recommended_tools,
    get_most_saved_tools,
    get_most_helpful_recommendations,
    get_most_common_task_categories,
    get_feedback_distribution,
    get_tool_popularity_metrics,
    get_dashboard_summary
)


class TestDatabaseLayer(unittest.TestCase):
    """
    Test suite for the database and recommendation data layer.
    Uses an isolated temporary database to prevent state pollution.
    """

    @classmethod
    def setUpClass(cls):
        # Create an isolated temporary test database
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.test_db_path = os.path.join(cls.temp_dir.name, "test_project.db")
        cls.data_dir = os.path.join(PROJECT_ROOT, "data")
        
        # Seed test database initially
        cls.seed_result = seed_database(
            db_path=cls.test_db_path,
            data_dir=cls.data_dir,
            verbose=False
        )

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    # ----------------------------------------------------------------
    # 1. Database Creation
    # ----------------------------------------------------------------
    def test_01_database_creation(self):
        """Verifies database file creation and connection establishment."""
        self.assertTrue(os.path.exists(self.test_db_path))
        conn = get_connection(self.test_db_path)
        self.assertIsInstance(conn, sqlite3.Connection)
        conn.close()

    # ----------------------------------------------------------------
    # 2. Schema Creation
    # ----------------------------------------------------------------
    def test_02_schema_creation(self):
        """Verifies all 11 required tables and custom indexes are created."""
        expected_tables = {
            "users",
            "user_preferences",
            "ai_tools",
            "tool_features",
            "task_categories",
            "tool_task_fit",
            "recommendation_sessions",
            "recommendation_items",
            "feedback",
            "saved_tools",
            "dataset_versions"
        }
        with get_db(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = {row[0] for row in cursor.fetchall()}
            for exp in expected_tables:
                self.assertIn(exp, tables, f"Expected table '{exp}' not found in schema")

            cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
            indexes = {row[0] for row in cursor.fetchall()}
            self.assertIn("idx_ai_tools_name", indexes)
            self.assertIn("idx_ai_tools_category", indexes)
            self.assertIn("idx_tool_features_name", indexes)
            self.assertIn("idx_tool_task_fit_tool_id", indexes)

    # ----------------------------------------------------------------
    # 3. CSV Validation
    # ----------------------------------------------------------------
    def test_03_csv_validation(self):
        """Verifies CSV validation passes on clean data and flags anomalies."""
        is_valid, errors, stats = validate_datasets(data_dir=self.data_dir, verbose=False)
        self.assertTrue(is_valid, f"Source datasets failed validation: {errors}")
        self.assertEqual(len(errors), 0)
        self.assertEqual(stats["ai_tools_count"], 30)
        self.assertEqual(stats["task_categories_count"], 15)
        self.assertEqual(stats["tool_task_fit_count"], 450)

        # Test failure detection on invalid rating
        bad_tools_df = pd.read_csv(os.path.join(self.data_dir, "ai_tools.csv")).copy()
        bad_tools_df.loc[0, "rating"] = 9.9  # Out of range
        bad_errors = validate_ai_tools_df(bad_tools_df)
        self.assertTrue(any("Rating 9.9 must be between 0.0 and 5.0" in e for e in bad_errors))

        # Test failure detection on invalid capability score
        bad_cap_df = pd.read_csv(os.path.join(self.data_dir, "ai_tools.csv")).copy()
        bad_cap_df.loc[0, "coding"] = 4  # Fake score instead of 0 or 1
        bad_cap_errors = validate_ai_tools_df(bad_cap_df)
        self.assertTrue(any("Capability value must be 0 or 1" in e for e in bad_cap_errors))

    # ----------------------------------------------------------------
    # 4. AI Tool Import
    # ----------------------------------------------------------------
    def test_04_ai_tool_import(self):
        """Verifies 30 AI tools were imported with preserved fields."""
        tools = get_all_tools(db_path=self.test_db_path)
        self.assertEqual(len(tools), 30)

        tool_1 = get_tool_by_id(1, db_path=self.test_db_path)
        self.assertIsNotNone(tool_1)
        self.assertEqual(tool_1["tool_name"], "ChatGPT")
        self.assertEqual(tool_1["category"], "General AI")
        self.assertEqual(tool_1["pricing_type"], "Freemium")
        self.assertEqual(tool_1["difficulty"], "Easy")
        self.assertAlmostEqual(tool_1["rating"], 4.7)

    # ----------------------------------------------------------------
    # 5. Feature Import (Normalized Capabilities)
    # ----------------------------------------------------------------
    def test_05_feature_import(self):
        """Verifies 300 normalized tool capability records preserving 0/1 flags."""
        features = execute_query(
            "SELECT COUNT(*) AS count FROM tool_features",
            db_path=self.test_db_path
        )
        # 30 tools * 10 capability columns = 300 rows
        self.assertEqual(features[0]["count"], 300)

        # ChatGPT (tool_id=1) has coding=1 and video_generation=0
        chatgpt_features = {
            f["feature_name"]: f["feature_score"]
            for f in get_tool_features(1, db_path=self.test_db_path)
        }
        self.assertEqual(chatgpt_features.get("coding"), 1)
        self.assertEqual(chatgpt_features.get("video_generation"), 0)
        self.assertEqual(chatgpt_features.get("writing"), 1)

    # ----------------------------------------------------------------
    # 6. Task Category Import
    # ----------------------------------------------------------------
    def test_06_task_category_import(self):
        """Verifies 15 task categories imported from CSV."""
        categories = get_task_categories(db_path=self.test_db_path)
        self.assertEqual(len(categories), 15)
        cat_2 = get_task_category_by_id(2, db_path=self.test_db_path)
        self.assertEqual(cat_2["task_category"], "Coding")
        self.assertIn("python", cat_2["keywords"].lower())

    # ----------------------------------------------------------------
    # 7. Tool-Task Fit Import
    # ----------------------------------------------------------------
    def test_07_tool_task_fit_import(self):
        """Verifies 450 tool-to-task fit prior mappings imported."""
        fit_rows = execute_query(
            "SELECT COUNT(*) AS count FROM tool_task_fit",
            db_path=self.test_db_path
        )
        self.assertEqual(fit_rows[0]["count"], 450)

        # Copilot (10) for Coding (2) has strong fit (5.0)
        task_2_tools = get_tools_for_task(2, db_path=self.test_db_path)
        copilot_match = next((t for t in task_2_tools if t["tool_name"] == "GitHub Copilot"), None)
        self.assertIsNotNone(copilot_match)
        self.assertEqual(copilot_match["fit_score"], 5.0)

    # ----------------------------------------------------------------
    # 8. Duplicate Prevention
    # ----------------------------------------------------------------
    def test_08_duplicate_prevention(self):
        """Verifies unique constraints prevent duplicate tool names or fit mappings."""
        with self.assertRaises(sqlite3.IntegrityError):
            execute_insert(
                "INSERT INTO ai_tools (tool_id, tool_name, category, pricing_type, difficulty, rating) VALUES (999, 'ChatGPT', 'AI', 'Free', 'Easy', 4.5)",
                db_path=self.test_db_path
            )

        with self.assertRaises(sqlite3.IntegrityError):
            execute_insert(
                "INSERT INTO tool_task_fit (tool_id, task_id, fit_score) VALUES (1, 1, 1.0)",
                db_path=self.test_db_path
            )

    # ----------------------------------------------------------------
    # 9. Foreign Key Enforcement
    # ----------------------------------------------------------------
    def test_09_foreign_key_enforcement(self):
        """Verifies PRAGMA foreign_keys is strictly enforced on invalid references."""
        # Non-existent tool_id (9999) in tool_features must raise IntegrityError
        with self.assertRaises(sqlite3.IntegrityError):
            execute_insert(
                "INSERT INTO tool_features (tool_id, feature_name, feature_score) VALUES (9999, 'coding', 1)",
                db_path=self.test_db_path
            )

        # Non-existent user_id (9999) in saved_tools must raise IntegrityError
        with self.assertRaises(sqlite3.IntegrityError):
            execute_insert(
                "INSERT INTO saved_tools (user_id, tool_id) VALUES (9999, 1)",
                db_path=self.test_db_path
            )

    # ----------------------------------------------------------------
    # 10. Search
    # ----------------------------------------------------------------
    def test_10_search(self):
        """Verifies multi-attribute search and consolidated text search."""
        results = search_tools("coding", db_path=self.test_db_path)
        self.assertGreater(len(results), 0)
        tool_names = [t["tool_name"] for t in results]
        self.assertTrue(any("copilot" in name.lower() or "cursor" in name.lower() or "chatgpt" in name.lower() for name in tool_names))

        text_results = search_tools_by_text("presentation", db_path=self.test_db_path)
        self.assertGreater(len(text_results), 0)

    # ----------------------------------------------------------------
    # 11. Category Filtering
    # ----------------------------------------------------------------
    def test_11_category_filtering(self):
        """Verifies tools can be filtered by category."""
        coding_tools = get_tools_by_category("Coding", db_path=self.test_db_path)
        self.assertGreaterEqual(len(coding_tools), 4)
        for t in coding_tools:
            self.assertEqual(t["category"], "Coding")

    # ----------------------------------------------------------------
    # 12. Free-Tool Filtering
    # ----------------------------------------------------------------
    def test_12_free_tool_filtering(self):
        """Verifies filtering tools offering free tiers or free plans."""
        free_tools = get_free_tools(db_path=self.test_db_path)
        self.assertGreater(len(free_tools), 0)
        for t in free_tools:
            self.assertTrue(t["pricing_type"] == "Free" or t["free_plan"] == 1)

    # ----------------------------------------------------------------
    # 13. Difficulty Filtering
    # ----------------------------------------------------------------
    def test_13_difficulty_filtering(self):
        """Verifies filtering tools by user difficulty requirement."""
        easy_tools = get_tools_by_difficulty("Easy", db_path=self.test_db_path)
        self.assertGreater(len(easy_tools), 0)
        for t in easy_tools:
            self.assertEqual(t["difficulty"], "Easy")

    # ----------------------------------------------------------------
    # 14. Recommendation History & Multi-Factor Scoring
    # ----------------------------------------------------------------
    def test_14_recommendation_history(self):
        """Verifies saving and querying explainable recommendation sessions."""
        rec_items = [
            {
                "tool_id": 10,
                "tool_name": "GitHub Copilot",
                "rank": 1,
                "match_score": 93.4,
                "nlp_score": 0.85,
                "capability_score": 1.0,
                "task_fit_score": 1.0,
                "preference_score": 0.8,
                "rating_score": 0.94,
                "input_output_score": 0.9,
                "final_score": 93.4,
                "explanation": "High NLP similarity for coding; verified coding capability."
            },
            {
                "tool_id": 11,
                "tool_name": "Cursor",
                "rank": 2,
                "match_score": 88.2,
                "nlp_score": 0.78,
                "capability_score": 1.0,
                "task_fit_score": 1.0,
                "preference_score": 0.9,
                "rating_score": 0.92,
                "input_output_score": 0.85,
                "final_score": 88.2,
                "explanation": "Dedicated AI code editor with IDE workflow."
            }
        ]

        session_id = save_recommendation(
            task_description="Build a full stack website in Python and React",
            recommendations=rec_items,
            user_id=1,
            detected_metadata={"detected_category": "Coding", "detected_keywords": ["python", "website"]},
            db_path=self.test_db_path
        )
        self.assertGreater(session_id, 0)

        history = get_recommendation_history(user_id=1, db_path=self.test_db_path)
        self.assertGreater(len(history), 0)

        details = get_recommendation_session_details(session_id, db_path=self.test_db_path)
        self.assertIsNotNone(details)
        self.assertEqual(len(details["items"]), 2)
        self.assertEqual(details["items"][0]["tool_name"], "GitHub Copilot")
        self.assertAlmostEqual(details["items"][0]["nlp_score"], 0.85)
        self.assertAlmostEqual(details["items"][0]["capability_score"], 1.0)
        self.assertIn("verified coding capability", details["items"][0]["explanation"])

    # ----------------------------------------------------------------
    # 15. Feedback
    # ----------------------------------------------------------------
    def test_15_feedback(self):
        """Verifies collecting recommendation feedback and CHECK constraint bounds."""
        fb_id = save_feedback(
            tool_id=10,
            rating=5,
            helpful=1,
            comment="Excellent code suggestions!",
            user_id=1,
            db_path=self.test_db_path
        )
        self.assertGreater(fb_id, 0)

        fb_list = get_feedback_for_tool(10, db_path=self.test_db_path)
        self.assertEqual(len(fb_list), 1)
        self.assertEqual(fb_list[0]["rating"], 5)
        self.assertEqual(fb_list[0]["helpful"], 1)

        # Rating out of bounds (0 or 6) must be rejected by CHECK constraint
        with self.assertRaises(sqlite3.IntegrityError):
            save_feedback(tool_id=10, rating=6, db_path=self.test_db_path)

    # ----------------------------------------------------------------
    # 16. Saved Tools (Bookmarks)
    # ----------------------------------------------------------------
    def test_16_saved_tools(self):
        """Verifies saving, querying, and removing bookmarked tools."""
        success = save_tool(user_id=1, tool_id=6, db_path=self.test_db_path)  # Canva
        self.assertTrue(success)

        # Duplicate save should be safely ignored
        save_dup = save_tool(user_id=1, tool_id=6, db_path=self.test_db_path)
        self.assertFalse(save_dup)

        saved = get_saved_tools(user_id=1, db_path=self.test_db_path)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["tool_name"], "Canva")

        removed = remove_saved_tool(user_id=1, tool_id=6, db_path=self.test_db_path)
        self.assertTrue(removed)
        self.assertEqual(len(get_saved_tools(user_id=1, db_path=self.test_db_path)), 0)

    # ----------------------------------------------------------------
    # 17. Analytics
    # ----------------------------------------------------------------
    def test_17_analytics(self):
        """Verifies analytical computations, category summaries, and KPIs."""
        total = get_total_tools(db_path=self.test_db_path)
        self.assertEqual(total, 30)

        avg_rating = get_average_tool_rating(db_path=self.test_db_path)
        self.assertGreater(avg_rating, 4.0)

        pricing = get_pricing_distribution(db_path=self.test_db_path)
        self.assertEqual(pricing["total_tools"], 30)
        self.assertIn("pricing_breakdown", pricing)

        cat_breakdown = get_tools_by_category_breakdown(db_path=self.test_db_path)
        self.assertGreater(len(cat_breakdown), 0)

        cap_dist = get_capability_distribution(db_path=self.test_db_path)
        self.assertEqual(len(cap_dist), 10)

        dashboard = get_dashboard_summary(db_path=self.test_db_path)
        self.assertIn("kpis", dashboard)
        self.assertEqual(dashboard["kpis"]["total_tools"], 30)

    # ----------------------------------------------------------------
    # 18. Seed Script Repeatability / Idempotence
    # ----------------------------------------------------------------
    def test_18_seed_repeatability_idempotence(self):
        """Verifies running seed repeatedly does NOT duplicate tools, features, or mappings."""
        # Run seed a second time on the same database
        repeat_seed = seed_database(
            db_path=self.test_db_path,
            data_dir=self.data_dir,
            verbose=False
        )
        self.assertEqual(repeat_seed["status"], "success")

        # Confirm strict row count equality
        tools_count = execute_one("SELECT COUNT(*) AS c FROM ai_tools", db_path=self.test_db_path)["c"]
        features_count = execute_one("SELECT COUNT(*) AS c FROM tool_features", db_path=self.test_db_path)["c"]
        tasks_count = execute_one("SELECT COUNT(*) AS c FROM task_categories", db_path=self.test_db_path)["c"]
        fit_count = execute_one("SELECT COUNT(*) AS c FROM tool_task_fit", db_path=self.test_db_path)["c"]

        self.assertEqual(tools_count, 30)
        self.assertEqual(features_count, 300)
        self.assertEqual(tasks_count, 15)
        self.assertEqual(fit_count, 450)


if __name__ == "__main__":
    unittest.main()
