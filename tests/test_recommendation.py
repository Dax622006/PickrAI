"""
tests/test_recommendation.py
----------------------------
Comprehensive automated unit and integration tests for the ML Recommendation Engine.
Aligned with Member 1's dataset and database schema.

Executes tests for:
1. Text Preprocessing
2. Multi-Signal Task Category Detection
3. Keyword & Entity Signal Extraction
4. TF-IDF Feature Extraction & Similarity
5. Recommendation Pipeline & Public API
6. Recommendation Ranking Order
7. Free-Only Filtering
8. Category Filtering
9. Difficulty Filtering
10. Recommendation Output Structure & Score Breakdown
11. Score Normalization Range (0 - 100%)
12. Data-Driven Dynamic Explanation Generation
13. Similar / Alternative Tools Recommendation
14. Empty and Whitespace Input Handling
15. Invalid / Non-Existent Filters Handling
16. All 6 User-Required End-to-End Scenarios

Execute via:
    py -3.11 -m unittest tests/test_recommendation.py
"""

import unittest
import sys
import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ml.recommender import recommend_tools, get_similar_tools, get_recommender, recommend_products
from ml.preprocess import preprocess_text, clean_text, normalize_difficulty, normalize_pricing
from ml.feature_extraction import TaskRequirementExtractor, FeaturePipeline, create_tool_corpus


class TestMLRecommendationEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.recommender = get_recommender()

    # 1. Text Preprocessing
    def test_01_preprocessing(self):
        sample = "I want to create a PRESENTATION for my college seminar, and I need a FREE tool!"
        cleaned = clean_text(sample)
        self.assertNotIn("!", cleaned)
        self.assertEqual(cleaned, cleaned.lower())

        processed = preprocess_text(sample)
        self.assertIn("presentation", processed)
        self.assertIn("free", processed)
        # Conversational filler words like 'want', 'need' filtered out
        self.assertNotIn("want", processed.split())

    # 2. Multi-Signal Task Category Detection
    def test_02_task_category_detection(self):
        extractor = TaskRequirementExtractor()

        # Single category
        res1 = extractor.extract("I need an AI tool to write an essay")
        self.assertEqual(res1["primary_category"], "Writing")

        # Multi-category
        res2 = extractor.extract("I need to analyze a CSV and create a presentation")
        self.assertIn("Data Analysis", res2["detected_categories"])
        self.assertIn("Presentation", res2["detected_categories"])
        self.assertGreaterEqual(len(res2["detected_categories"]), 2)

    # 3. Keyword / Signal Extraction
    def test_03_keyword_extraction(self):
        extractor = TaskRequirementExtractor()
        res = extractor.extract("I need a free beginner-friendly tool to analyze CSV files and create graphs")
        self.assertEqual(res["budget_preference"], "free")
        self.assertEqual(res["difficulty_preference"], "Easy")
        self.assertIn("csv", res["detected_inputs"])
        self.assertIn("graphs", res["detected_outputs"])

    # 4. TF-IDF Feature Extraction & Similarity
    def test_04_tfidf_feature_extraction(self):
        df_tools = self.recommender.df_tools
        self.assertIsNotNone(df_tools)
        self.assertGreaterEqual(len(df_tools), 30)

        corpus = create_tool_corpus(df_tools)
        self.assertEqual(len(corpus), len(df_tools))

        pipeline = FeaturePipeline()
        matrix = pipeline.fit_transform(corpus)
        self.assertEqual(matrix.shape[0], len(df_tools))

        sims = pipeline.compute_similarity("presentation slides pitch deck")
        self.assertEqual(len(sims), len(df_tools))
        self.assertGreater(max(sims), 0.0)

    # 5. Recommendation Function & Public API
    def test_05_recommendation_function(self):
        results = recommend_tools("I need help coding a web application", top_k=3)
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 3)

        # Verify recommend_products alias as well
        results_alias = recommend_products(task_description="I need help coding a web application", top_n=3)
        self.assertIsInstance(results_alias, list)
        self.assertEqual(len(results_alias), 3)

    # 6. Ranking Order
    def test_06_ranking_order(self):
        results = recommend_tools("I need an AI tool for graphic design and posters", top_k=5)
        self.assertGreaterEqual(len(results), 2)

        for i in range(len(results) - 1):
            curr_score = results[i]["final_score"]
            next_score = results[i + 1]["final_score"]
            self.assertGreaterEqual(curr_score, next_score)
            self.assertEqual(results[i]["rank"], i + 1)

    # 7. Free-Only Filtering
    def test_07_free_only_filtering(self):
        results = recommend_tools("AI tool for image generation", free_only=True, top_k=10)
        self.assertGreater(len(results), 0)
        for r in results:
            self.assertIn(r["pricing_type"], ["Free", "Freemium"])

    # 8. Category Filtering
    def test_08_category_filtering(self):
        results = recommend_tools("AI assistant", category="Presentation", top_k=3)
        self.assertGreater(len(results), 0)
        for r in results:
            self.assertEqual(r["category"], "Presentation")

    # 9. Difficulty Filtering
    def test_09_difficulty_filtering(self):
        results = recommend_tools("AI assistant", difficulty="Easy", top_k=5)
        self.assertGreater(len(results), 0)
        for r in results:
            self.assertEqual(normalize_difficulty(r["difficulty"]), "Easy")

    # 10. Output Structure & Score Breakdown
    def test_10_output_structure_and_score_breakdown(self):
        results = recommend_tools("Analyze CSV dataset and make charts", top_k=1)
        self.assertEqual(len(results), 1)
        item = results[0]

        # Verify all essential fields required by Member 1's database and frontend
        expected_fields = [
            "tool_id", "tool_name", "rank", "match_score", "nlp_score",
            "capability_score", "task_fit_score", "input_output_score",
            "preference_score", "rating_score", "final_score",
            "category", "website", "pricing_type", "difficulty", "rating", "reasons"
        ]
        for field in expected_fields:
            self.assertIn(field, item)

        # Website must not be empty
        self.assertTrue(item["website"].startswith("http"))

    # 11. Score Normalization Range (0 - 100%)
    def test_11_score_normalization(self):
        results = recommend_tools("Generate video scenes with animation", top_k=3)
        for r in results:
            self.assertGreaterEqual(r["match_score"], 0.0)
            self.assertLessEqual(r["match_score"], 100.0)
            self.assertGreaterEqual(r["final_score"], 0.0)
            self.assertLessEqual(r["final_score"], 1.0)

    # 12. Dynamic Data-Driven Explanations
    def test_12_explanation_generation(self):
        results = recommend_tools(
            "I need to analyze a CSV dataset and create graphs for my project. I want a free tool.",
            top_k=1
        )
        self.assertGreater(len(results), 0)
        reasons_text = " ".join(results[0]["reasons"]).lower()
        self.assertTrue(
            "data" in reasons_text or "csv" in reasons_text or "charts" in reasons_text or "graphs" in reasons_text
        )
        self.assertTrue("free" in reasons_text or "freemium" in reasons_text)

    # 13. Similar / Alternative Tools
    def test_13_similar_tools(self):
        # Tool ID 7 is Gamma (Presentation)
        sim_tools = get_similar_tools(tool_id=7, limit=3)
        self.assertIsInstance(sim_tools, list)
        self.assertGreaterEqual(len(sim_tools), 1)

        for s in sim_tools:
            self.assertIn("tool_id", s)
            self.assertIn("tool_name", s)
            self.assertIn("similarity_score", s)
            self.assertIn("website", s)
            self.assertNotEqual(s["tool_id"], 7)  # Cannot be the same tool

    # 14. Empty and Whitespace Input Handling
    def test_14_empty_input(self):
        self.assertEqual(recommend_tools(""), [])
        self.assertEqual(recommend_tools("   "), [])
        self.assertEqual(recommend_tools(None), [])

    # 15. Invalid / Non-Existent Filters Handling
    def test_15_invalid_filters(self):
        # A category that has zero tools should return empty list gracefully without throwing exception
        res = recommend_tools("coding python", category="NonExistentCategory999", top_k=3)
        self.assertEqual(res, [])

    # 16. End-to-End Scenarios from Section 26
    def test_16_end_to_end_scenarios(self):
        # Scenario 1: CSV dataset + graphs + free
        res1 = recommend_tools("I need to analyze a CSV dataset and create graphs for my college project. I want a free tool.", top_k=3)
        self.assertGreaterEqual(len(res1), 1)
        r1_names = [t["tool_name"] for t in res1]
        self.assertTrue(any(t in r1_names for t in ["ChatGPT", "Claude", "Google Gemini", "Perplexity"]))

        # Scenario 2: presentation about artificial intelligence
        res2 = recommend_tools("I need to make a presentation about artificial intelligence.", top_k=3)
        self.assertGreaterEqual(len(res2), 1)
        r2_cats = [t["category"] for t in res2]
        self.assertIn("Presentation", r2_cats)

        # Scenario 3: write a research report
        res3 = recommend_tools("I want to write a research report and find reliable information.", top_k=3)
        self.assertGreaterEqual(len(res3), 1)
        r3_names = [t["tool_name"] for t in res3]
        self.assertTrue(any(t in r3_names for t in ["Perplexity", "NotebookLM", "Consensus", "Claude", "ChatGPT"]))

        # Scenario 4: create an AI-generated image
        res4 = recommend_tools("I need to create an AI-generated image for my project.", top_k=3)
        self.assertGreaterEqual(len(res4), 1)
        r4_cats = [t["category"] for t in res4]
        self.assertIn("Image", r4_cats)

        # Scenario 5: build a Python application using AI coding assistance
        res5 = recommend_tools("I need to build a Python application using AI coding assistance.", top_k=3)
        self.assertGreaterEqual(len(res5), 1)
        r5_cats = [t["category"] for t in res5]
        self.assertIn("Coding", r5_cats)

        # Scenario 6: PDF document summarization
        res6 = recommend_tools("I have a PDF and need to summarize it.", top_k=3)
        self.assertGreaterEqual(len(res6), 1)
        r6_names = [t["tool_name"] for t in res6]
        self.assertTrue(any(t in r6_names for t in ["NotebookLM", "Notion AI", "Perplexity", "Claude", "ChatGPT"]))


if __name__ == "__main__":
    unittest.main()
