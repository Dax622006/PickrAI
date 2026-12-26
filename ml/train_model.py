"""
ml/train_model.py
-----------------
Trains and persists the TF-IDF vectorizer, precomputed corpus embeddings,
and model metadata for the AI Recommendation System using joblib.
"""

import os
import sys
import json
from datetime import datetime
import joblib
import pandas as pd

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ml.feature_extraction import (
    FeaturePipeline,
    TaskRequirementExtractor,
    create_tool_corpus,
    CAPABILITY_COLUMNS
)
from ml.ranking import DEFAULT_WEIGHTS


def train_and_save_model(
    data_dir: str = "data",
    models_dir: str = "models",
    tools_filename: str = "ai_tools.csv",
    categories_filename: str = "task_categories.csv",
    fit_filename: str = "tool_task_fit.csv"
):
    """
    Trains the vectorizer on the AI tools dataset, pre-computes TF-IDF representations,
    and saves the model artifacts to the models directory.
    """
    print("=" * 60)
    print("Starting ML Model Training Pipeline")
    print("=" * 60)

    resolved_data_dir = os.path.join(PROJECT_ROOT, data_dir) if not os.path.isabs(data_dir) else data_dir
    resolved_models_dir = os.path.join(PROJECT_ROOT, models_dir) if not os.path.isabs(models_dir) else models_dir

    # 1. Load data
    tools_path = os.path.join(resolved_data_dir, tools_filename)
    cat_path = os.path.join(resolved_data_dir, categories_filename)
    fit_path = os.path.join(resolved_data_dir, fit_filename)

    if not os.path.exists(tools_path):
        raise FileNotFoundError(f"Tools dataset not found at {tools_path}")
    if not os.path.exists(cat_path):
        raise FileNotFoundError(f"Categories dataset not found at {cat_path}")

    df_tools = pd.read_csv(tools_path)
    df_cat = pd.read_csv(cat_path)
    df_fit = pd.read_csv(fit_path) if os.path.exists(fit_path) else None

    print(f"Loaded {len(df_tools)} AI tools from {tools_path}")
    print(f"Loaded {len(df_cat)} task categories from {cat_path}")
    if df_fit is not None:
        print(f"Loaded {len(df_fit)} tool-task fit mappings from {fit_path}")

    # 2. Build enriched corpus
    tool_corpus = create_tool_corpus(df_tools)
    print(f"Built corpus with {len(tool_corpus)} documents")

    # 3. Fit TF-IDF Feature Pipeline
    pipeline = FeaturePipeline()
    tool_tfidf_matrix = pipeline.fit_transform(tool_corpus)
    vocab_size = len(pipeline.vectorizer.vocabulary_)
    print(f"Fitted TF-IDF Vectorizer. Vocabulary size: {vocab_size} tokens")

    # 4. Prepare model bundle
    model_payload = {
        "df_tools": df_tools,
        "df_categories": df_cat,
        "df_tool_task_fit": df_fit,
        "tool_corpus": tool_corpus,
        "tool_tfidf_matrix": tool_tfidf_matrix,
        "default_weights": DEFAULT_WEIGHTS,
        "capability_columns": CAPABILITY_COLUMNS,
        "version": "1.0.0",
        "trained_at": datetime.now().isoformat()
    }

    os.makedirs(resolved_models_dir, exist_ok=True)

    # 5. Save vectorizer.pkl
    vectorizer_path = os.path.join(resolved_models_dir, "vectorizer.pkl")
    joblib.dump(pipeline.vectorizer, vectorizer_path)
    print(f"Saved vectorizer to: {vectorizer_path}")

    # 6. Save recommendation_model.pkl
    model_path = os.path.join(resolved_models_dir, "recommendation_model.pkl")
    joblib.dump(model_payload, model_path)
    print(f"Saved recommendation model bundle to: {model_path}")

    # 7. Save model_metadata.json
    metadata = {
        "model_version": "1.0.0",
        "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_tools": int(len(df_tools)),
        "total_categories": int(len(df_cat)),
        "vocabulary_size": int(vocab_size),
        "vectorizer_config": {
            "ngram_range": [1, 2],
            "sublinear_tf": True,
            "max_features": 2500
        },
        "scoring_weights": DEFAULT_WEIGHTS,
        "categories": df_cat["task_category"].tolist(),
        "capability_columns": CAPABILITY_COLUMNS
    }

    metadata_path = os.path.join(resolved_models_dir, "model_metadata.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=4)
    print(f"Saved model metadata to: {metadata_path}")

    print("=" * 60)
    print("Model Training & Serialization Completed Successfully!")
    print("=" * 60)
    return model_payload


if __name__ == "__main__":
    train_and_save_model()
