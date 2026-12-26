"""
ml/ranking.py
-------------
Multi-factor compatibility scoring, candidate filtering, ranking,
data-driven explainability generation, and similar tool recommendations.
Aligned with Member 1's dataset, database schema, and scoring specifications.
"""

import sys
import os
from typing import Dict, Any, List, Optional, Tuple, Set
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ml.preprocess import normalize_difficulty, normalize_pricing
from ml.feature_extraction import (
    CAPABILITY_COLUMNS,
    TASK_TO_TOOL_CATEGORY,
    INPUT_SIGNALS,
    OUTPUT_SIGNALS
)

# Configurable default scoring weights (summing to 1.00)
# - nlp_score (0.25): Semantic relevance of query text to tool document
# - capability_score (0.25): Verified functional capability flags
# - task_fit_score (0.15): Structured tool-task knowledge prior
# - input_output_score (0.15): Data format and workflow compatibility
# - preference_score (0.10): Pricing, difficulty, and platform alignment
# - rating_score (0.10): Normalized community quality endorsement
DEFAULT_WEIGHTS: Dict[str, float] = {
    "nlp_score": 0.25,
    "capability_score": 0.25,
    "task_fit_score": 0.15,
    "input_output_score": 0.15,
    "preference_score": 0.10,
    "rating_score": 0.10
}


def compute_capability_score(tool_row: pd.Series, user_reqs: Dict[str, Any]) -> float:
    """
    Computes capability alignment using the 0/1 binary flags in ai_tools.csv.
    Weights are task-dependent based on the user's requirements.
    Values of 1 indicate capability presence; 0 indicates absence.
    Does NOT invent fake 0-5 ratings.
    """
    cap_weights = user_reqs.get("capability_weights", {})
    active_caps = [c for c, w in cap_weights.items() if w > 0.0]

    tool_cat = str(tool_row.get("category", "")).strip()
    primary_cat = str(user_reqs.get("primary_category", "")).strip()
    detected_cats = user_reqs.get("detected_categories", [])

    # Check direct primary category match
    is_direct_cat_match = False
    for d_cat in detected_cats[:2]:
        allowed_tool_cats = TASK_TO_TOOL_CATEGORY.get(d_cat, [])
        if tool_cat in allowed_tool_cats:
            is_direct_cat_match = True
            break

    if not active_caps:
        return 0.90 if is_direct_cat_match else 0.50

    total_weight = sum(cap_weights[c] for c in active_caps)
    if total_weight == 0.0:
        return 0.70

    matched_weight = 0.0
    for c in active_caps:
        flag = int(tool_row.get(c, 0))
        if flag == 1:
            matched_weight += cap_weights[c]

    raw_ratio = matched_weight / total_weight

    if is_direct_cat_match:
        return min(1.0, 0.75 + (0.25 * raw_ratio))
    else:
        return raw_ratio * 0.70


def compute_task_fit_score(
    tool_row: pd.Series,
    user_reqs: Dict[str, Any],
    tool_task_fit_df: Optional[pd.DataFrame] = None
) -> float:
    """
    Computes structured task-fit compatibility prior using data/tool_task_fit.csv.
    Maps tool_id and detected task categories.
    fit_score (1 to 5) is normalized to [0.2, 1.0].
    """
    tool_id = tool_row.get("tool_id")
    detected_cats = user_reqs.get("detected_categories", [])
    primary_cat = user_reqs.get("primary_category", "General")
    tool_cat = str(tool_row.get("category", "")).strip()

    # Direct dedicated category congruence check
    is_dedicated = False
    for d_cat in detected_cats[:1]:
        allowed = TASK_TO_TOOL_CATEGORY.get(d_cat, [])
        if tool_cat in allowed:
            is_dedicated = True
            break

    # If tool_task_fit_df is available, query prior
    if tool_task_fit_df is not None and not tool_task_fit_df.empty and tool_id is not None:
        try:
            tool_fit_rows = tool_task_fit_df[tool_task_fit_df["tool_id"] == int(tool_id)]
            if not tool_fit_rows.empty and detected_cats:
                scores = []
                for d_cat in detected_cats:
                    match_row = tool_fit_rows[tool_fit_rows["task_category"] == d_cat]
                    if not match_row.empty:
                        raw_fit = float(match_row["fit_score"].iloc[0])
                        # Normalize: fit_score 5 -> 1.0, fit_score 1 -> 0.20
                        norm_fit = min(1.0, max(0.20, raw_fit / 5.0))
                        scores.append(norm_fit)

                if scores:
                    return max(scores)
        except Exception:
            pass

    # Category prior fallback
    if is_dedicated:
        return 0.95
    elif tool_cat == "General AI":
        return 0.75
    else:
        return 0.30


def compute_io_score(tool_row: pd.Series, user_reqs: Dict[str, Any]) -> float:
    """
    Computes compatibility between detected input/output formats and tool capabilities.
    """
    tool_inputs = str(tool_row.get("input_types", "")).lower()
    tool_outputs = str(tool_row.get("output_types", "")).lower()
    file_analysis_flag = int(tool_row.get("file_analysis", 0))

    detected_inputs = user_reqs.get("detected_inputs", [])
    detected_outputs = user_reqs.get("detected_outputs", [])

    if not detected_inputs and not detected_outputs:
        return 0.75

    input_score = 0.75
    if detected_inputs:
        matched_in = 0
        for inp in detected_inputs:
            signals = INPUT_SIGNALS.get(inp, [inp])
            if any(sig in tool_inputs for sig in signals):
                matched_in += 1
            elif inp in ["csv", "spreadsheet", "pdf"] and file_analysis_flag == 1:
                matched_in += 1
        input_score = matched_in / len(detected_inputs)

    output_score = 0.75
    if detected_outputs:
        matched_out = 0
        for out in detected_outputs:
            signals = OUTPUT_SIGNALS.get(out, [out])
            if any(sig in tool_outputs for sig in signals):
                matched_out += 1
            elif out == "graphs" and (int(tool_row.get("data_analysis", 0)) == 1 or "analysis" in tool_outputs):
                matched_out += 1
        output_score = matched_out / len(detected_outputs)

    return round((input_score * 0.5) + (output_score * 0.5), 3)


def compute_preference_score(tool_row: pd.Series, user_reqs: Dict[str, Any]) -> float:
    """
    Computes preference alignment for pricing, difficulty, and platform.
    """
    pricing = str(tool_row.get("pricing_type", "Freemium")).strip().capitalize()
    free_plan = int(tool_row.get("free_plan", 0))
    user_budget = user_reqs.get("budget_preference")

    if user_budget == "free":
        if pricing == "Free":
            budget_s = 1.0
        elif pricing == "Freemium" or free_plan == 1:
            budget_s = 0.90
        else:
            budget_s = 0.15
    elif user_budget == "paid":
        if pricing == "Paid":
            budget_s = 1.0
        elif pricing == "Freemium":
            budget_s = 0.85
        else:
            budget_s = 0.50
    else:
        budget_s = 1.0 if pricing in ["Free", "Freemium"] else 0.80

    tool_diff = normalize_difficulty(tool_row.get("difficulty", "Easy"))
    user_diff = user_reqs.get("difficulty_preference")

    if not user_diff:
        diff_s = 0.95 if tool_diff == "Easy" else (0.85 if tool_diff == "Medium" else 0.75)
    else:
        user_diff_norm = normalize_difficulty(user_diff)
        if user_diff_norm == tool_diff:
            diff_s = 1.0
        elif (user_diff_norm, tool_diff) in [("Easy", "Medium"), ("Medium", "Easy"), ("Medium", "Hard")]:
            diff_s = 0.70
        else:
            diff_s = 0.40

    return round((budget_s * 0.6) + (diff_s * 0.4), 3)


def compute_rating_score(tool_row: pd.Series) -> float:
    """
    Normalizes community rating (0.0 - 5.0) to [0.0, 1.0].
    """
    try:
        rating = float(tool_row.get("rating", 4.0))
        return min(1.0, max(0.0, rating / 5.0))
    except (ValueError, TypeError):
        return 0.8


def generate_explanations(
    tool_row: pd.Series,
    user_reqs: Dict[str, Any],
    component_scores: Dict[str, float]
) -> List[str]:
    """
    Generates dynamic, data-driven explanation reasons derived from actual matched signals.
    """
    reasons: List[str] = []
    tool_name = str(tool_row.get("tool_name", "This tool"))
    tool_cat = str(tool_row.get("category", ""))
    pricing = str(tool_row.get("pricing_type", "Freemium"))
    difficulty = str(tool_row.get("difficulty", "Easy"))
    rating = float(tool_row.get("rating", 4.5))
    best_for = str(tool_row.get("best_for", ""))

    detected_cats = user_reqs.get("detected_categories", [])
    primary_cat = user_reqs.get("primary_category", "")

    # 1. Task compatibility explanation
    if component_scores.get("task_fit_score", 0.0) >= 0.80:
        if primary_cat and primary_cat != "General":
            reasons.append(f"Highly optimized for detected {primary_cat} workflows")
        else:
            reasons.append(f"Built specifically for {tool_cat} tasks")

    # 2. Capability explanation
    cap_labels = {
        "presentation": "presentation and slide deck generation",
        "data_analysis": "structured data analysis and statistical computation",
        "coding": "code generation, software development, and debugging",
        "image_generation": "high-quality image creation and visual design",
        "video_generation": "AI video generation and multimedia editing",
        "audio_generation": "realistic voiceover synthesis and speech generation",
        "research": "academic research, citation discovery, and literature search",
        "writing": "long-form writing, document drafting, and report editing",
        "design": "visual UI/UX layout and graphic design"
    }

    matched_caps = []
    for cap, active in user_reqs.get("capabilities", {}).items():
        if active == 1 and int(tool_row.get(cap, 0)) == 1 and cap in cap_labels:
            matched_caps.append(cap_labels[cap])

    if matched_caps:
        reasons.append(f"Strongly supports {matched_caps[0]}")

    # 3. Input / Output explanation
    detected_inputs = user_reqs.get("detected_inputs", [])
    tool_inputs = str(tool_row.get("input_types", "")).lower()
    for inp in detected_inputs:
        if inp in ["csv", "spreadsheet"] and ("file" in tool_inputs or "csv" in tool_inputs):
            reasons.append("Accepts structured tabular datasets (CSV / Excel)")
            break
        elif inp == "pdf" and ("file" in tool_inputs or "text" in tool_inputs):
            reasons.append("Processes documents and PDF files directly")
            break
        elif inp == "code" and "code" in tool_inputs:
            reasons.append("Accepts source code repositories and programming scripts")
            break

    detected_outputs = user_reqs.get("detected_outputs", [])
    tool_outputs = str(tool_row.get("output_types", "")).lower()
    for out in detected_outputs:
        if out == "graphs":
            reasons.append("Generates visual analytical charts and data graphs")
            break
        elif out == "slides":
            reasons.append("Outputs structured seminar presentations and slide decks")
            break
        elif out == "code":
            reasons.append("Generates executable application code and scripts")
            break
        elif out in ["image", "poster"]:
            reasons.append("Outputs rendered poster illustrations and graphic assets")
            break
        elif out == "video":
            reasons.append("Renders animated video clips and cinematic scenes")
            break
        elif out == "voiceover":
            reasons.append("Outputs natural voice narration audio tracks")
            break

    # 4. Best-for context
    if best_for and len(reasons) < 3:
        reasons.append(f"Excels at: {best_for}")

    # 5. Pricing / Budget alignment
    if user_reqs.get("budget_preference") == "free" or pricing == "Free":
        if pricing == "Free":
            reasons.append("100% free with no subscription required")
        elif pricing == "Freemium" or int(tool_row.get("free_plan", 0)) == 1:
            reasons.append("Includes a free tier (Freemium)")
    elif pricing == "Freemium":
        reasons.append("Free plan available to get started immediately")

    # 6. Accessibility & Community rating
    diff_norm = normalize_difficulty(difficulty)
    if diff_norm == "Easy":
        reasons.append("Beginner-friendly with minimal learning curve")
    elif diff_norm == "Medium":
        reasons.append("Balanced intermediate workflow for students and professionals")

    if rating >= 4.6:
        reasons.append(f"Top community rated tool ({rating}/5.0)")

    seen: Set[str] = set()
    unique_reasons: List[str] = []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            unique_reasons.append(r)

    return unique_reasons[:4]


def apply_filters(
    df: pd.DataFrame,
    free_only: Optional[bool] = None,
    difficulty: Optional[str] = None,
    category: Optional[str] = None,
    platform: Optional[str] = None,
    custom_filters: Optional[Dict[str, Any]] = None
) -> pd.DataFrame:
    """
    Applies hard constraints to filter candidates prior to ranking.
    """
    filtered = df.copy()

    if custom_filters:
        if "free_only" in custom_filters and free_only is None:
            free_only = custom_filters["free_only"]
        if "difficulty" in custom_filters and difficulty is None:
            difficulty = custom_filters["difficulty"]
        if "category" in custom_filters and category is None:
            category = custom_filters["category"]
        if "platform" in custom_filters and platform is None:
            platform = custom_filters["platform"]

    # Hard filter: free_only
    if free_only:
        filtered = filtered[
            (filtered["pricing_type"].isin(["Free", "Freemium"])) |
            (filtered["free_plan"] == 1)
        ]

    # Hard filter: difficulty
    if difficulty:
        target_diff = normalize_difficulty(difficulty).lower()
        filtered = filtered[
            filtered["difficulty"].apply(lambda d: normalize_difficulty(str(d)).lower()) == target_diff
        ]

    # Hard filter: category
    if category:
        target_cat = str(category).strip().lower()
        allowed_cats = [target_cat]
        for task_cat, tool_cats in TASK_TO_TOOL_CATEGORY.items():
            if task_cat.lower() == target_cat:
                allowed_cats.extend([tc.lower() for tc in tool_cats])

        filtered = filtered[
            filtered["category"].str.lower().isin(allowed_cats) |
            filtered["category"].str.lower().str.contains(target_cat, na=False)
        ]

    # Hard filter: platform
    if platform:
        target_plat = str(platform).strip().lower()
        filtered = filtered[
            filtered["platform"].str.lower().str.contains(target_plat, na=False)
        ]

    return filtered


def rank_tools(
    df_tools: pd.DataFrame,
    user_reqs: Dict[str, Any],
    text_similarities: np.ndarray,
    tool_task_fit_df: Optional[pd.DataFrame] = None,
    weights: Optional[Dict[str, float]] = None,
    filters: Optional[Dict[str, Any]] = None,
    top_k: int = 3
) -> List[Dict[str, Any]]:
    """
    Calculates multi-factor compatibility scores, filters candidates,
    ranks them by final score descending, and returns top_k structured recommendations.
    """
    active_weights = dict(DEFAULT_WEIGHTS)
    if weights:
        active_weights.update(weights)

    total_w = sum(active_weights.values())
    norm_w = {k: v / total_w for k, v in active_weights.items()}

    df = df_tools.copy()
    df["nlp_sim"] = text_similarities

    # Apply hard filters
    if filters:
        df = apply_filters(df, custom_filters=filters)

    if df.empty:
        return []

    records: List[Dict[str, Any]] = []

    for idx, row in df.iterrows():
        nlp_s = float(row.get("nlp_sim", 0.0))
        cap_s = compute_capability_score(row, user_reqs)
        fit_s = compute_task_fit_score(row, user_reqs, tool_task_fit_df)
        io_s = compute_io_score(row, user_reqs)
        pref_s = compute_preference_score(row, user_reqs)
        rate_s = compute_rating_score(row)

        comp_scores = {
            "nlp_score": round(nlp_s, 3),
            "capability_score": round(cap_s, 3),
            "task_fit_score": round(fit_s, 3),
            "input_output_score": round(io_s, 3),
            "preference_score": round(pref_s, 3),
            "rating_score": round(rate_s, 3)
        }

        # Weighted final score combination
        final_s = (
            (nlp_s * norm_w["nlp_score"]) +
            (cap_s * norm_w["capability_score"]) +
            (fit_s * norm_w["task_fit_score"]) +
            (io_s * norm_w["input_output_score"]) +
            (pref_s * norm_w["preference_score"]) +
            (rate_s * norm_w["rating_score"])
        )

        # Calibrated user-facing percentage (0-100%)
        calibrated_pct = min(98.8, max(15.0, final_s * 105.0))
        match_score = round(calibrated_pct, 1)

        # Generate data-driven explanations
        reasons = generate_explanations(row, user_reqs, comp_scores)

        records.append({
            "tool_id": int(row.get("tool_id", 0)),
            "tool_name": str(row.get("tool_name", "")),
            "category": str(row.get("category", "")),
            "subcategory": str(row.get("subcategory", "")),
            "description": str(row.get("description", "")),
            "website": str(row.get("website", "")),
            "pricing_type": str(row.get("pricing_type", "")),
            "difficulty": str(row.get("difficulty", "")),
            "platform": str(row.get("platform", "")),
            "best_for": str(row.get("best_for", "")),
            "rating": float(row.get("rating", 0.0)),
            "match_score": match_score,
            "final_score": round(final_s, 3),
            "nlp_score": comp_scores["nlp_score"],
            "capability_score": comp_scores["capability_score"],
            "task_fit_score": comp_scores["task_fit_score"],
            "input_output_score": comp_scores["input_output_score"],
            "preference_score": comp_scores["preference_score"],
            "rating_score": comp_scores["rating_score"],
            "reasons": reasons
        })

    # Sort primarily by final_score descending, secondarily by rating descending
    ranked_records = sorted(records, key=lambda x: (x["final_score"], x["rating"]), reverse=True)

    top_results: List[Dict[str, Any]] = []
    for rank, item in enumerate(ranked_records[:top_k], start=1):
        item["rank"] = rank
        top_results.append(item)

    return top_results


def find_similar_tools(
    df_tools: pd.DataFrame,
    target_tool_id: int,
    tool_tfidf_matrix: Optional[np.ndarray] = None,
    top_n: int = 3
) -> List[Dict[str, Any]]:
    """
    Finds alternative/similar tools based on category overlap, capability vector
    cosine similarity, and TF-IDF document similarity.
    """
    target_matches = df_tools[df_tools["tool_id"] == target_tool_id]
    if target_matches.empty:
        return []

    target_row = target_matches.iloc[0]
    target_idx = target_matches.index[0]
    target_cat = str(target_row.get("category", "")).strip().lower()

    target_cap_vec = np.array([int(target_row.get(c, 0)) for c in CAPABILITY_COLUMNS], dtype=float)
    target_cap_norm = np.linalg.norm(target_cap_vec)

    alternatives: List[Dict[str, Any]] = []

    for idx, row in df_tools.iterrows():
        tool_id = int(row.get("tool_id", 0))
        if tool_id == target_tool_id:
            continue

        row_cat = str(row.get("category", "")).strip().lower()
        cat_sim = 1.0 if row_cat == target_cat else 0.35

        row_cap_vec = np.array([int(row.get(c, 0)) for c in CAPABILITY_COLUMNS], dtype=float)
        row_cap_norm = np.linalg.norm(row_cap_vec)
        if target_cap_norm > 0 and row_cap_norm > 0:
            cap_sim = float(np.dot(target_cap_vec, row_cap_vec) / (target_cap_norm * row_cap_norm))
        else:
            cap_sim = 0.5

        text_sim = 0.5
        if tool_tfidf_matrix is not None:
            try:
                t_vec = tool_tfidf_matrix[target_idx]
                r_vec = tool_tfidf_matrix[idx]
                text_sim = float(cosine_similarity(t_vec, r_vec)[0][0])
            except Exception:
                text_sim = 0.5

        composite_sim = (0.35 * cat_sim) + (0.35 * cap_sim) + (0.30 * text_sim)
        sim_percentage = round(min(98.0, max(20.0, composite_sim * 100.0)), 1)

        alternatives.append({
            "tool_id": tool_id,
            "tool_name": str(row.get("tool_name", "")),
            "category": str(row.get("category", "")),
            "similarity_score": sim_percentage,
            "website": str(row.get("website", "")),
            "pricing_type": str(row.get("pricing_type", "")),
            "difficulty": str(row.get("difficulty", "")),
            "rating": float(row.get("rating", 0.0)),
            "description": str(row.get("description", "")),
            "reasons": [
                f"Shares similar {row.get('category')} capabilities",
                f"Comparable workflow with {row.get('pricing_type')} pricing"
            ]
        })

    alternatives = sorted(alternatives, key=lambda x: x["similarity_score"], reverse=True)
    return alternatives[:top_n]
