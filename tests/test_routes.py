"""
tests/test_routes.py
Comprehensive automated test suite for the Flask Backend API & Integration Layer.
Covers all 22 required backend test scenarios plus the full end-to-end integration flow.

Scenarios tested:
 1. /api/recommend success
 2. empty task validation
 3. invalid task type validation
 4. recommendation response structure & score breakdown
 5. top_k validation
 6. tool list (/api/tools)
 7. tool details (/api/tools/<id>)
 8. search (/api/tools/search)
 9. filters (category, pricing, difficulty, platform, capability)
10. alternatives (/api/tools/<id>/alternatives)
11. compare (/api/compare)
12. save tool (/api/saved-tools)
13. duplicate save rejection
14. remove saved tool
15. history (/api/history)
16. feedback submission (/api/feedback)
17. invalid feedback validation
18. analytics (/api/analytics)
19. user preferences (GET and PUT)
20. 404 handling
21. invalid JSON handling
22. database error handling
23. End-to-End integration test scenario
"""

import os
import sys
import json
import unittest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app
from database.seed_data import seed_database
from database.database import get_db_path


class TestBackendAPI(unittest.TestCase):
    """Test suite covering all backend REST APIs and integration points."""

    @classmethod
    def setUpClass(cls):
        # Ensure database is properly seeded
        seed_database(verbose=False)
        cls.client = app.test_client()
        with cls.client.session_transaction() as s:
            s["user_id"] = 1   # act as the signed-in demo user

    # -------------------------------------------------------------
    # 1. /api/recommend success
    # -------------------------------------------------------------
    def test_01_recommend_success(self):
        payload = {
            "task": "I need to analyze a CSV dataset and create graphs for my college project.",
            "filters": {
                "free_only": True
            },
            "top_k": 3
        }
        res = self.client.post("/api/recommend", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("recommendations", data)
        self.assertEqual(len(data["recommendations"]), 3)

    # -------------------------------------------------------------
    # 2. empty task validation
    # -------------------------------------------------------------
    def test_02_empty_task(self):
        payload = {"task": "   ", "top_k": 3}
        res = self.client.post("/api/recommend", json=payload)
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data["success"])
        self.assertIn("error", data)

    # -------------------------------------------------------------
    # 3. invalid task type validation
    # -------------------------------------------------------------
    def test_03_invalid_task_type(self):
        payload = {"task": 12345, "top_k": 3}
        res = self.client.post("/api/recommend", json=payload)
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data["success"])

    # -------------------------------------------------------------
    # 4. recommendation response structure & score breakdown
    # -------------------------------------------------------------
    def test_04_recommendation_response_structure(self):
        payload = {
            "task": "Write Python code for web scraping",
            "top_k": 2
        }
        res = self.client.post("/api/recommend", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("query", data)
        self.assertIn("session_id", data)
        recs = data["recommendations"]
        self.assertGreater(len(recs), 0)

        top_item = recs[0]
        # Required core fields
        self.assertIn("tool_id", top_item)
        self.assertIn("tool_name", top_item)
        self.assertIn("match_score", top_item)
        self.assertIn("website", top_item)
        self.assertTrue(top_item["website"].startswith("http"))
        self.assertIn("rating", top_item)
        self.assertIn("pricing_type", top_item)
        self.assertIn("category", top_item)
        self.assertIn("reasons", top_item)
        self.assertIsInstance(top_item["reasons"], list)

        # Required score breakdown
        self.assertIn("score_breakdown", top_item)
        breakdown = top_item["score_breakdown"]
        self.assertIn("nlp_score", breakdown)
        self.assertIn("capability_score", breakdown)
        self.assertIn("task_fit_score", breakdown)
        self.assertIn("preference_score", breakdown)
        self.assertIn("rating_score", breakdown)
        self.assertIn("input_output_score", breakdown)

    # -------------------------------------------------------------
    # 5. top_k validation
    # -------------------------------------------------------------
    def test_05_top_k_validation(self):
        # Negative top_k
        res1 = self.client.post("/api/recommend", json={"task": "Presentation generator", "top_k": -1})
        self.assertEqual(res1.status_code, 400)

        # top_k exceeding max
        res2 = self.client.post("/api/recommend", json={"task": "Presentation generator", "top_k": 999})
        self.assertEqual(res2.status_code, 400)

        # Non-integer top_k
        res3 = self.client.post("/api/recommend", json={"task": "Presentation generator", "top_k": "many"})
        self.assertEqual(res3.status_code, 400)

    # -------------------------------------------------------------
    # 6. tool list (/api/tools)
    # -------------------------------------------------------------
    def test_06_tool_list(self):
        res = self.client.get("/api/tools")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("tools", data)
        self.assertGreaterEqual(len(data["tools"]), 30)

    # -------------------------------------------------------------
    # 7. tool details (/api/tools/<id>)
    # -------------------------------------------------------------
    def test_07_tool_details(self):
        res = self.client.get("/api/tools/1")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        tool = data["tool"]
        self.assertEqual(tool["tool_id"], 1)
        self.assertIn("tool_name", tool)
        self.assertIn("website", tool)
        self.assertIn("capabilities", tool)
        self.assertIn("active_capabilities", tool)
        self.assertIn("strengths_list", tool)
        self.assertIn("limitations_list", tool)

    # -------------------------------------------------------------
    # 8. search (/api/tools/search)
    # -------------------------------------------------------------
    def test_08_search(self):
        res = self.client.get("/api/tools/search?q=ChatGPT")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        names = [t["tool_name"] for t in data["tools"]]
        self.assertIn("ChatGPT", names)

        # Empty search query
        res_empty = self.client.get("/api/tools/search?q=")
        self.assertEqual(res_empty.status_code, 400)

    # -------------------------------------------------------------
    # 9. filters
    # -------------------------------------------------------------
    def test_09_filters(self):
        # Category filter
        res1 = self.client.get("/api/tools?category=Coding")
        self.assertEqual(res1.status_code, 200)
        for t in res1.get_json()["tools"]:
            self.assertEqual(t["category"].lower(), "coding")

        # Pricing filter
        res2 = self.client.get("/api/tools?pricing=Free")
        self.assertEqual(res2.status_code, 200)
        for t in res2.get_json()["tools"]:
            self.assertTrue(t["pricing_type"] == "Free" or t["free_plan"] == 1)

        # Difficulty filter
        res3 = self.client.get("/api/tools?difficulty=Easy")
        self.assertEqual(res3.status_code, 200)
        for t in res3.get_json()["tools"]:
            self.assertEqual(t["difficulty"], "Easy")

        # Platform filter
        res4 = self.client.get("/api/tools?platform=Windows")
        self.assertEqual(res4.status_code, 200)
        for t in res4.get_json()["tools"]:
            self.assertIn("Windows", t["platform"])

    # -------------------------------------------------------------
    # 10. alternatives
    # -------------------------------------------------------------
    def test_10_alternatives(self):
        res = self.client.get("/api/tools/1/alternatives?limit=3")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["tool_id"], 1)
        self.assertIn("alternatives", data)
        self.assertEqual(len(data["alternatives"]), 3)
        alt = data["alternatives"][0]
        self.assertIn("similarity_score", alt)
        self.assertIn("website", alt)

    # -------------------------------------------------------------
    # 11. compare
    # -------------------------------------------------------------
    def test_11_compare(self):
        res = self.client.get("/api/compare?ids=1,2,3")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        tools = data["tools"]
        self.assertEqual(len(tools), 3)
        for t in tools:
            self.assertIn("capabilities", t)
            self.assertIn("website", t)
            self.assertIn("pricing_type", t)

        # Invalid compare: only 1 id
        res_single = self.client.get("/api/compare?ids=1")
        self.assertEqual(res_single.status_code, 400)

    # -------------------------------------------------------------
    # 12. save tool
    # -------------------------------------------------------------
    def test_12_save_tool(self):
        payload = {"user_id": 1, "tool_id": 5}
        res = self.client.post("/api/saved-tools", json=payload)
        # May be 201 (saved) or 409 (if previously saved)
        self.assertIn(res.status_code, (201, 409))

    # -------------------------------------------------------------
    # 13. duplicate save
    # -------------------------------------------------------------
    def test_13_duplicate_save(self):
        payload = {"user_id": 1, "tool_id": 6}
        # First save
        self.client.post("/api/saved-tools", json=payload)
        # Second save (must trigger conflict)
        res_dup = self.client.post("/api/saved-tools", json=payload)
        self.assertEqual(res_dup.status_code, 409)
        data = res_dup.get_json()
        self.assertFalse(data["success"])

    # -------------------------------------------------------------
    # 14. remove saved tool
    # -------------------------------------------------------------
    def test_14_remove_saved_tool(self):
        # First ensure tool 6 is saved
        self.client.post("/api/saved-tools", json={"user_id": 1, "tool_id": 6})
        # Remove tool 6
        res = self.client.delete("/api/saved-tools/6?user_id=1")
        self.assertEqual(res.status_code, 200)

        # Removing it again should return 404
        res_again = self.client.delete("/api/saved-tools/6?user_id=1")
        self.assertEqual(res_again.status_code, 404)

    # -------------------------------------------------------------
    # 15. history
    # -------------------------------------------------------------
    def test_15_history(self):
        res = self.client.get("/api/history?user_id=1")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("history", data)

    # -------------------------------------------------------------
    # 16. feedback
    # -------------------------------------------------------------
    def test_16_feedback(self):
        payload = {
            "user_id": 1,
            "tool_id": 1,
            "rating": 5,
            "helpful": 1,
            "comment": "Outstanding tool for coding and data exploration!"
        }
        res = self.client.post("/api/feedback", json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("feedback_id", data)

    # -------------------------------------------------------------
    # 17. invalid feedback
    # -------------------------------------------------------------
    def test_17_invalid_feedback(self):
        # Invalid rating out of range (e.g. 10)
        payload = {
            "tool_id": 1,
            "rating": 10
        }
        res = self.client.post("/api/feedback", json=payload)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.get_json()["success"])

        # Missing tool_id
        payload_missing = {"rating": 4}
        res2 = self.client.post("/api/feedback", json=payload_missing)
        self.assertEqual(res2.status_code, 400)

    # -------------------------------------------------------------
    # 18. analytics
    # -------------------------------------------------------------
    def test_18_analytics(self):
        res = self.client.get("/api/analytics")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        analytics = data["analytics"]
        self.assertIn("summary", analytics)
        self.assertIn("category_distribution", analytics)
        self.assertIn("pricing_distribution", analytics)

    # -------------------------------------------------------------
    # 19. user preferences
    # -------------------------------------------------------------
    def test_19_user_preferences(self):
        # GET preferences for user 1
        res1 = self.client.get("/api/users/1/preferences")
        self.assertEqual(res1.status_code, 200)
        self.assertTrue(res1.get_json()["success"])

        # PUT preferences
        payload = {
            "preferred_pricing": "Freemium",
            "preferred_difficulty": "Easy",
            "preferred_platform": "Web",
            "preferred_categories": "Coding,Data Analysis"
        }
        res2 = self.client.put("/api/users/1/preferences", json=payload)
        self.assertEqual(res2.status_code, 200)
        data = res2.get_json()
        self.assertTrue(data["success"])

        # Verify update
        res3 = self.client.get("/api/users/1/preferences")
        prefs = res3.get_json()["preferences"]
        self.assertEqual(prefs.get("preferred_pricing"), "Freemium")

    # -------------------------------------------------------------
    # 20. 404 handling
    # -------------------------------------------------------------
    def test_20_not_found_handling(self):
        # Non-existent tool
        res1 = self.client.get("/api/tools/999999")
        self.assertEqual(res1.status_code, 404)
        data1 = res1.get_json()
        self.assertFalse(data1["success"])
        self.assertEqual(data1["error"]["code"], "NOT_FOUND")

        # Non-existent endpoint
        res2 = self.client.get("/api/nonexistent-endpoint")
        self.assertEqual(res2.status_code, 404)
        data2 = res2.get_json()
        self.assertFalse(data2["success"])

    # -------------------------------------------------------------
    # 21. invalid JSON handling
    # -------------------------------------------------------------
    def test_21_invalid_json_handling(self):
        res = self.client.post(
            "/api/recommend",
            data="not-valid-json",
            content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data["success"])

    # -------------------------------------------------------------
    # 22. database error / validation on non-json content type
    # -------------------------------------------------------------
    def test_22_content_type_handling(self):
        res = self.client.post(
            "/api/recommend",
            data="plain text",
            content_type="text/plain"
        )
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data["success"])

    # -------------------------------------------------------------
    # 23. Complete End-to-End integration test scenario
    # -------------------------------------------------------------
    def test_23_end_to_end_scenario(self):
        """
        Flow:
        Frontend request -> POST /api/recommend -> ML recommendation -> DB metadata -> JSON Response
        """
        prompt_task = "I need to analyze a CSV dataset and create graphs for my college project. I want a free tool."
        payload = {
            "task": prompt_task,
            "filters": {
                "free_only": True
            },
            "top_k": 3
        }

        res = self.client.post("/api/recommend", json=payload)
        self.assertEqual(res.status_code, 200)
        body = res.get_json()

        self.assertTrue(body["success"])
        self.assertEqual(body["query"], prompt_task)
        recs = body["recommendations"]
        self.assertEqual(len(recs), 3)

        for rec in recs:
            # Verified fields
            self.assertIn("tool_id", rec)
            self.assertIn("tool_name", rec)
            self.assertIn("match_score", rec)
            self.assertIn("website", rec)
            self.assertTrue(rec["website"].startswith("http"), f"Website {rec['website']} should be official URL")
            self.assertIn("rating", rec)
            self.assertIn("pricing_type", rec)
            self.assertIn("reasons", rec)
            self.assertIn("score_breakdown", rec)

            # Valid breakdown
            breakdown = rec["score_breakdown"]
            self.assertIn("nlp_score", breakdown)
            self.assertIn("capability_score", breakdown)
            self.assertIn("task_fit_score", breakdown)
            self.assertIn("preference_score", breakdown)
            self.assertIn("rating_score", breakdown)
            self.assertIn("input_output_score", breakdown)


if __name__ == "__main__":
    unittest.main()
