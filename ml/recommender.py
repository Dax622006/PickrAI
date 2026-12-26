"""
ml/recommender.py
-----------------
Main recommendation engine for the AI Recommendation System.
Provides clean, high-performance, modular APIs for Member 3 (Flask backend):

    from ml.recommender import recommend_tools, get_similar_tools

    results = recommend_tools("I want to create a presentation for college", top_k=3)
    alternatives = get_similar_tools(tool_id=7, limit=3)

Fully aligned with Member 1's dataset and database schema.
"""

import os
import sys
from typing import Dict, Any, List, Optional
import joblib
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ml.feature_extraction import (
    TaskRequirementExtractor,
    FeaturePipeline,
    create_tool_corpus
)
from ml.ranking import rank_tools, find_similar_tools, DEFAULT_WEIGHTS
from ml.preprocess import preprocess_text, clean_text


class AIRecommender:
    """
    Cached AI Tool Recommendation Engine.
    Loads serialized model artifacts from disk or trains in-memory on demand.
    Integrates NLP similarity, task-category priors, verified capabilities,
    and user preferences with the database layer.
    """

    def __init__(
        self,
        models_dir: str = "models",
        data_dir: str = "data",
        auto_load: bool = True
    ):
        self.models_dir = os.path.join(PROJECT_ROOT, models_dir) if not os.path.isabs(models_dir) else models_dir
        self.data_dir = os.path.join(PROJECT_ROOT, data_dir) if not os.path.isabs(data_dir) else data_dir
        self.vectorizer = None
        self.df_tools = None
        self.df_categories = None
        self.df_tool_task_fit = None
        self.tool_tfidf_matrix = None
        self.extractor = None
        self.weights = dict(DEFAULT_WEIGHTS)
        self.is_loaded = False

        if auto_load:
            self.load_or_train()

    def load_or_train(self):
        """
        Attempts to load persisted model bundle; if missing or invalid, trains on demand.
        """
        model_path = os.path.join(self.models_dir, "recommendation_model.pkl")
        vectorizer_path = os.path.join(self.models_dir, "vectorizer.pkl")

        if os.path.exists(model_path) and os.path.exists(vectorizer_path):
            try:
                model_bundle = joblib.load(model_path)
                self.vectorizer = joblib.load(vectorizer_path)
                self.df_tools = model_bundle["df_tools"]
                self.df_categories = model_bundle.get("df_categories")
                self.df_tool_task_fit = model_bundle.get("df_tool_task_fit")
                self.tool_tfidf_matrix = model_bundle["tool_tfidf_matrix"]
                self.weights = model_bundle.get("default_weights", DEFAULT_WEIGHTS)
                self.extractor = TaskRequirementExtractor(self.df_categories)
                self.is_loaded = True
                return
            except Exception as e:
                print(f"[Warning] Failed loading cached model: {e}. Retraining...")

        # Fallback to train
        from ml.train_model import train_and_save_model
        model_bundle = train_and_save_model(
            data_dir=self.data_dir,
            models_dir=self.models_dir
        )
        self.df_tools = model_bundle["df_tools"]
        self.df_categories = model_bundle["df_categories"]
        self.df_tool_task_fit = model_bundle.get("df_tool_task_fit")
        self.tool_tfidf_matrix = model_bundle["tool_tfidf_matrix"]
        self.vectorizer = joblib.load(vectorizer_path)
        self.extractor = TaskRequirementExtractor(self.df_categories)
        self.is_loaded = True

    def recommend(
        self,
        task_description: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 3,
        weights: Optional[Dict[str, float]] = None,
        user_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Generates Top-K AI tool recommendations for a natural language task description.
        Returns structured results with individual score components and data-driven explanations.
        """
        if not self.is_loaded:
            self.load_or_train()

        # Handle empty/whitespace input cleanly
        if not task_description or not str(task_description).strip():
            return []

        clean_desc = str(task_description).strip()

        # 1. Extract requirements & multi-signal task categories
        user_reqs = self.extractor.extract(clean_desc)

        # 2. Integrate user profile from database if user_id is provided
        active_filters = dict(filters) if filters else {}
        if user_id is not None:
            user_reqs, active_filters = self._enrich_with_user_profile(user_id, user_reqs, active_filters)

        # 3. Text preprocessing & TF-IDF query transform
        preprocessed_q = preprocess_text(clean_desc)
        if not preprocessed_q:
            preprocessed_q = clean_text(clean_desc)
        if not preprocessed_q:
            preprocessed_q = "ai tool"

        query_vec = self.vectorizer.transform([preprocessed_q])

        # 4. Compute cosine similarity
        similarities = cosine_similarity(query_vec, self.tool_tfidf_matrix).flatten()

        # 5. Multi-factor compatibility scoring, ranking & reason generation
        active_weights = weights or self.weights
        ranked_results = rank_tools(
            df_tools=self.df_tools,
            user_reqs=user_reqs,
            text_similarities=similarities,
            tool_task_fit_df=self.df_tool_task_fit,
            weights=active_weights,
            filters=active_filters,
            top_k=top_k
        )

        return ranked_results

    def get_similar_tools(self, tool_id: int, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Calculates similarity from available data (category, capabilities, TF-IDF text)
        to return alternative tools for the given tool_id.
        """
        if not self.is_loaded:
            self.load_or_train()

        return find_similar_tools(
            df_tools=self.df_tools,
            target_tool_id=int(tool_id),
            tool_tfidf_matrix=self.tool_tfidf_matrix,
            top_n=limit
        )

    def _enrich_with_user_profile(
        self,
        user_id: int,
        user_reqs: Dict[str, Any],
        filters: Dict[str, Any]
    ) -> (Dict[str, Any], Dict[str, Any]):
        """
        Safely retrieves stored user preferences and history from Member 1's database layer.
        Gracefully falls back to cold-start defaults if user is new or database is offline.
        """
        try:
            from database.queries import get_user_preferences
            prefs = get_user_preferences(user_id)
            if prefs:
                # Merge pricing preference if not overridden by query
                if not user_reqs.get("budget_preference") and prefs.get("preferred_pricing"):
                    user_reqs["budget_preference"] = str(prefs["preferred_pricing"]).lower()
                # Merge difficulty preference if not overridden
                if not user_reqs.get("difficulty_preference") and prefs.get("preferred_difficulty"):
                    user_reqs["difficulty_preference"] = prefs["preferred_difficulty"]
                # Soft platform preference
                if not filters.get("platform") and prefs.get("preferred_platform"):
                    user_reqs["platform_preference"] = prefs["preferred_platform"]
        except Exception:
            # Cold-start fallback: Proceed safely without database profile
            pass

        return user_reqs, filters


# Global singleton instance for high-performance Flask reuse
_RECOMMENDER_INSTANCE: Optional[AIRecommender] = None


def get_recommender() -> AIRecommender:
    """
    Returns the singleton AIRecommender instance.
    """
    global _RECOMMENDER_INSTANCE
    if _RECOMMENDER_INSTANCE is None:
        _RECOMMENDER_INSTANCE = AIRecommender()
    return _RECOMMENDER_INSTANCE


def recommend_tools(
    task_description: str,
    filters: Optional[Dict[str, Any]] = None,
    top_k: int = 3,
    weights: Optional[Dict[str, float]] = None,
    user_id: Optional[int] = None,
    **kwargs
) -> List[Dict[str, Any]]:
    """
    Primary API entry point for Member 3 (Flask Backend) and external modules.

    Usage Example:
    --------------
    from ml.recommender import recommend_tools

    # Basic usage:
    results = recommend_tools("I need to analyze a CSV dataset and create graphs")

    # With optional filters:
    results = recommend_tools(
        "I need an AI image generator",
        filters={"free_only": True, "difficulty": "Easy"},
        top_k=5
    )

    Returns:
    --------
    List of recommendation dictionaries:
    [
        {
            "tool_id": 1,
            "tool_name": "ChatGPT",
            "rank": 1,
            "match_score": 93.4,
            "nlp_score": 0.88,
            "capability_score": 0.95,
            "task_fit_score": 0.90,
            "input_output_score": 0.92,
            "preference_score": 0.95,
            "rating_score": 0.94,
            "final_score": 0.921,
            "category": "General AI",
            "subcategory": "AI Assistant",
            "description": "...",
            "website": "https://chatgpt.com",
            "pricing_type": "Freemium",
            "difficulty": "Easy",
            "platform": "Web,Windows,macOS,Android,iOS",
            "rating": 4.7,
            "reasons": [
                "Highly optimized for detected Data Analysis workflows",
                "Strongly supports structured data analysis and statistical computation",
                "Accepts structured tabular datasets (CSV / Excel)",
                "Includes a free tier (Freemium)"
            ]
        },
        ...
    ]
    """
    # Merge convenience kwargs (free_only, difficulty, category, platform)
    combined_filters = dict(filters) if filters else {}
    for k in ["free_only", "difficulty", "category", "platform"]:
        if k in kwargs and kwargs[k] is not None:
            combined_filters[k] = kwargs[k]

    recommender = get_recommender()
    return recommender.recommend(
        task_description=task_description,
        filters=combined_filters if combined_filters else None,
        top_k=top_k,
        weights=weights,
        user_id=user_id
    )


def recommend_products(
    user_id: Optional[int] = None,
    task_description: str = "",
    top_n: int = 5,
    **kwargs
) -> List[Dict[str, Any]]:
    """
    Backward-compatible alias for recommend_tools with (user_id, top_n) signature.
    """
    return recommend_tools(
        task_description=task_description,
        user_id=user_id,
        top_k=top_n,
        **kwargs
    )


def get_similar_tools(tool_id: int, limit: int = 3) -> List[Dict[str, Any]]:
    """
    Public API for finding alternative tools given a tool_id.
    """
    recommender = get_recommender()
    return recommender.get_similar_tools(tool_id=tool_id, limit=limit)
