"""
ml/feature_extraction.py
------------------------
Extracts structured features, multi-category user requirements, and TF-IDF representations
from natural language queries and AI tool metadata.
Aligned with Member 1's dataset and database schema.
"""

import re
import sys
import os
from typing import Dict, Any, List, Optional, Set
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from ml.preprocess import (
    clean_text,
    preprocess_text,
    normalize_difficulty,
    normalize_pricing
)

# Standard capability columns in ai_tools.csv & database schema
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

# Capability keywords mapping natural language signals to capabilities
CAPABILITY_KEYWORDS: Dict[str, List[str]] = {
    "presentation": [
        "presentation", "presentations", "slide", "slides", "deck", "decks",
        "powerpoint", "pitch deck", "seminar", "slideshow", "keynote", "ppt", "pptx"
    ],
    "data_analysis": [
        "data", "dataset", "datasets", "csv", "excel", "spreadsheet", "graph", "graphs",
        "chart", "charts", "analysis", "analyze", "analyzing", "statistics", "statistical",
        "dataframe", "analytics", "plot", "plots", "visualization", "visualize", "pandas"
    ],
    "coding": [
        "code", "coding", "programmer", "programming", "python", "javascript", "website",
        "web app", "web development", "html", "css", "bug", "debug", "debugging",
        "algorithm", "software", "frontend", "backend", "script", "scripts", "api", "developer",
        "pair programmer", "ide", "autocomplete"
    ],
    "image_generation": [
        "image", "images", "poster", "posters", "art", "photo", "photos",
        "illustration", "illustrations", "drawing", "graphics", "logo", "banner",
        "visual art", "render", "picture", "pictures", "thumbnail", "artwork"
    ],
    "video_generation": [
        "video", "videos", "animation", "animated", "clip", "clips", "movie",
        "avatar", "cinematic", "reel", "shorts", "video generator", "scenes",
        "text-to-video", "image-to-video"
    ],
    "audio_generation": [
        "audio", "voiceover", "voiceovers", "voice", "voices", "speech", "narration",
        "podcast", "sound", "tts", "speech synthesis", "dubbing", "audio track", "music", "song"
    ],
    "research": [
        "research", "paper", "papers", "academic", "study", "studies", "literature",
        "citations", "citation", "literature review", "scientific", "journal", "scholarly",
        "consensus", "peer reviewed", "thesis", "sources", "fact finding", "evidence"
    ],
    "writing": [
        "write", "writing", "report", "reports", "essay", "essays", "article", "articles",
        "blog", "content", "copywriting", "document", "documentation", "proofreading",
        "grammar", "paraphrase", "summary", "summarize", "draft", "rewriting"
    ],
    "design": [
        "design", "designer", "ui", "ux", "wireframe", "mockup", "layout",
        "branding", "prototype", "canvas", "graphic design", "poster design", "creative"
    ],
    "text_generation": [
        "text", "generate text", "dialogue", "chat", "brainstorm", "prompt"
    ]
}

# High-precision input signals extracted from natural language
INPUT_SIGNALS: Dict[str, List[str]] = {
    "csv": ["csv", "dataset", "datasets", "tabular", "data file", "tabular dataset"],
    "spreadsheet": ["excel", "spreadsheet", "sheets", "workbook", "excel spreadsheet"],
    "pdf": ["pdf", "large pdf", "document file", "contract", "contracts"],
    "code": ["source code", "programming script", "repo", "repository", "python file", "codebase"],
    "image": ["upload image", "photo file", "reference image", "image input", "sketch"],
    "video": ["upload video", "raw video", "footage", "video clip input", "video file"],
    "audio": ["voice sample", "audio recording", "voice clone sample", "audio file"],
    "text": ["prompt", "text prompt", "notes", "outline", "topic", "brief", "draft", "script"]
}

# High-precision output signals extracted from natural language
OUTPUT_SIGNALS: Dict[str, List[str]] = {
    "slides": ["slide", "slides", "presentation", "deck", "powerpoint", "ppt", "speaker notes"],
    "graphs": ["graph", "graphs", "chart", "charts", "plots", "visualization", "dashboard", "table"],
    "code": ["code", "website", "web app", "backend", "frontend", "script", "application", "tests"],
    "poster": ["poster", "posters", "artwork", "illustration", "banner", "flyer", "thumbnail"],
    "image": ["generate image", "create image", "ai image", "generated image", "photo", "drawing"],
    "video": ["generate video", "create video", "make video", "ai video", "animation", "movie", "reel", "video generator"],
    "report": ["report", "project report", "essay", "article", "thesis", "documentation", "summary", "summarize"],
    "voiceover": ["voiceover", "voiceovers", "speech", "narration", "tts", "voice track", "voice narration", "audio"]
}

BUDGET_SIGNALS: Dict[str, List[str]] = {
    "free": ["free", "no cost", "without paying", "zero cost", "open source", "budget friendly", "free plan", "free tool"],
    "paid": ["paid", "enterprise", "premium", "commercial", "subscription"]
}

DIFFICULTY_SIGNALS: Dict[str, List[str]] = {
    "Easy": ["easy", "simple", "beginner", "novice", "quick", "no-code", "no code", "non technical", "user friendly"],
    "Medium": ["medium", "intermediate", "moderate"],
    "Hard": ["hard", "advanced", "expert", "complex", "professional"]
}

# The 15 canonical work task categories from data/task_categories.csv
TASK_CATEGORIES_METADATA: Dict[str, Dict[str, Any]] = {
    "Writing": {
        "keywords": ["essay", "report", "article", "blog", "content", "write", "writing", "rewriting", "proofread", "grammar", "copywriting", "draft"],
        "inputs": ["Text", "File"],
        "outputs": ["Text", "Rewrite", "Summary", "Report"],
        "capabilities": ["writing", "text_generation"]
    },
    "Coding": {
        "keywords": ["code", "coding", "programming", "developer", "debug", "debugging", "bug", "software", "website", "script", "python", "java", "javascript", "app", "api", "web app", "pair programmer", "ide"],
        "inputs": ["Text", "Code", "File"],
        "outputs": ["Code", "Application", "Tests", "Explanation"],
        "capabilities": ["coding"]
    },
    "Presentation": {
        "keywords": ["ppt", "pptx", "slides", "presentation", "seminar", "deck", "slide", "lecture", "keynote", "powerpoint", "slideshow", "pitch deck"],
        "inputs": ["Text", "File", "Image"],
        "outputs": ["Presentation", "Slides", "Speaker notes"],
        "capabilities": ["presentation", "design"]
    },
    "Image Generation": {
        "keywords": ["image", "picture", "poster", "illustration", "logo", "art", "graphic", "photo", "thumbnail", "drawing", "artwork"],
        "inputs": ["Text", "Image"],
        "outputs": ["Image", "Graphic", "Artwork"],
        "capabilities": ["image_generation", "design"]
    },
    "Video Generation": {
        "keywords": ["video", "reel", "animation", "clip", "movie", "avatar", "text-to-video", "image-to-video", "cinematic", "video generator"],
        "inputs": ["Text", "Image", "Video"],
        "outputs": ["Video", "Animation", "Avatar"],
        "capabilities": ["video_generation"]
    },
    "Data Analysis": {
        "keywords": ["csv", "excel", "data", "analysis", "analyze", "analyzing", "graph", "graphs", "chart", "charts", "dataset", "datasets", "statistics", "statistical", "visualization", "visualize", "table", "pandas", "plot", "plots"],
        "inputs": ["File", "Text"],
        "outputs": ["Analysis", "Chart", "Summary", "Table", "Graphs"],
        "capabilities": ["data_analysis"]
    },
    "Research": {
        "keywords": ["research", "paper", "study", "source", "citation", "citations", "literature", "academic", "information", "evidence", "scholarly", "fact finding"],
        "inputs": ["Text", "File"],
        "outputs": ["Summary", "Research notes", "Sources"],
        "capabilities": ["research"]
    },
    "Audio": {
        "keywords": ["voice", "podcast", "music", "song", "voiceover", "voiceovers", "tts", "speech", "audio", "narration"],
        "inputs": ["Text", "Audio"],
        "outputs": ["Audio", "Music", "Voice"],
        "capabilities": ["audio_generation"]
    },
    "Productivity": {
        "keywords": ["notes", "meeting", "meetings", "summary", "summarize", "organize", "workflow", "task", "planning", "minutes", "action items"],
        "inputs": ["Text", "Audio", "File"],
        "outputs": ["Summary", "Workflow", "Document", "Action items"],
        "capabilities": ["text_generation", "writing"]
    },
    "Design": {
        "keywords": ["design", "ui", "graphic", "branding", "banner", "thumbnail", "creative", "ux", "wireframe", "canvas"],
        "inputs": ["Text", "Image", "File"],
        "outputs": ["Design", "Image", "Prototype", "Website"],
        "capabilities": ["design", "image_generation"]
    },
    "Document Analysis": {
        "keywords": ["pdf", "document", "documents", "summarize", "extract", "compare", "contract", "large pdf", "key points"],
        "inputs": ["File", "Text"],
        "outputs": ["Summary", "Analysis", "Table", "Key points"],
        "capabilities": ["research", "writing"]
    },
    "Study": {
        "keywords": ["learn", "study", "exam", "quiz", "explain", "flashcards", "student", "tutor", "practice"],
        "inputs": ["Text", "File"],
        "outputs": ["Explanation", "Notes", "Questions", "Study plan"],
        "capabilities": ["research", "text_generation"]
    },
    "Marketing": {
        "keywords": ["marketing", "advertising", "ad", "campaign", "social media", "seo"],
        "inputs": ["Text", "Image", "File"],
        "outputs": ["Copy", "Campaign", "Image", "Content"],
        "capabilities": ["writing", "design"]
    },
    "UI/UX": {
        "keywords": ["interface", "user flow", "app design", "figma", "wireframe design"],
        "inputs": ["Text", "Image", "File"],
        "outputs": ["UI", "Prototype", "Design", "Wireframe"],
        "capabilities": ["design", "coding"]
    },
    "Automation": {
        "keywords": ["automate", "automation", "zapier", "trigger", "integration", "app workflow"],
        "inputs": ["Text", "File", "App data"],
        "outputs": ["Workflow", "Automation", "Task"],
        "capabilities": ["coding"]
    }
}

# Dedicated category mapping from task categories to ai_tools.csv category values
TASK_TO_TOOL_CATEGORY: Dict[str, List[str]] = {
    "Writing": ["General AI", "Productivity"],
    "Coding": ["Coding"],
    "Presentation": ["Presentation"],
    "Image Generation": ["Image"],
    "Video Generation": ["Video"],
    "Data Analysis": ["General AI", "Research"],
    "Research": ["Research"],
    "Audio": ["Audio"],
    "Productivity": ["Productivity"],
    "Design": ["Design", "Image"],
    "Document Analysis": ["Research", "Productivity", "General AI"],
    "Study": ["Research", "General AI"],
    "Marketing": ["Productivity", "General AI"],
    "UI/UX": ["Design", "Coding"],
    "Automation": ["Productivity"]
}


class TaskRequirementExtractor:
    """
    Extracts structured requirements and multi-signal task categories from user text:
    - Primary task category & all detected categories (multi-category support)
    - Task-dependent capability weights (0 or 1 binary signals with domain importance)
    - Expected input and output formats
    - Budget / pricing preference
    - Difficulty preference
    """

    def __init__(self, task_categories_df: Optional[pd.DataFrame] = None):
        self.task_categories_df = task_categories_df
        self.categories_metadata = dict(TASK_CATEGORIES_METADATA)

        if task_categories_df is not None and not task_categories_df.empty:
            for _, row in task_categories_df.iterrows():
                cat_name = str(row.get("task_category", "")).strip()
                if cat_name in self.categories_metadata:
                    raw_kws = str(row.get("keywords", ""))
                    if raw_kws and raw_kws != "nan":
                        extra_kws = [k.strip() for k in raw_kws.split(",") if k.strip()]
                        existing = set(self.categories_metadata[cat_name]["keywords"])
                        self.categories_metadata[cat_name]["keywords"] = list(existing.union(extra_kws))

    def extract(self, query: str) -> Dict[str, Any]:
        """
        Parses query into structured intent and requirement representation.
        """
        cleaned = clean_text(query)
        if not cleaned:
            return self._empty_requirements()

        # 1. Multi-signal task category detection
        category_scores: Dict[str, float] = {}
        for cat, meta in self.categories_metadata.items():
            score = 0.0
            for kw in meta["keywords"]:
                pattern = r"\b" + re.escape(kw) + r"\b"
                matches = len(re.findall(pattern, cleaned))
                if matches > 0:
                    kw_weight = 2.5 if len(kw.split()) > 1 or len(kw) > 6 else 1.5
                    score += matches * kw_weight
            if score > 0:
                category_scores[cat] = round(score, 2)

        # High-intent disambiguation boosts
        if re.search(r"\b(csv|dataset|datasets|statistics|dataframe|pandas)\b", cleaned):
            category_scores["Data Analysis"] = category_scores.get("Data Analysis", 0.0) + 5.0
        if re.search(r"\b(ppt|pptx|slide|slides|presentation|deck)\b", cleaned):
            category_scores["Presentation"] = category_scores.get("Presentation", 0.0) + 5.0
        if re.search(r"\b(python|code|coding|script|debug|programming|ide|pair programmer)\b", cleaned):
            category_scores["Coding"] = category_scores.get("Coding", 0.0) + 5.0
        if re.search(r"\b(poster|illustration|art|image|drawing|photo)\b", cleaned) and "video" not in cleaned:
            category_scores["Image Generation"] = category_scores.get("Image Generation", 0.0) + 5.0
        if re.search(r"\b(voiceover|voiceovers|narration|speech synthesis|tts)\b", cleaned):
            category_scores["Audio"] = category_scores.get("Audio", 0.0) + 6.0
            # Suppress spurious video generation match if intent is solely voiceover for video
            if "make video" not in cleaned and "generate video" not in cleaned and "create video" not in cleaned:
                category_scores.pop("Video Generation", None)
        if re.search(r"\b(pdf|document|contracts)\b", cleaned):
            category_scores["Document Analysis"] = category_scores.get("Document Analysis", 0.0) + 4.0
        if re.search(r"\b(write a project report|project report|write a report|writing)\b", cleaned):
            category_scores["Writing"] = category_scores.get("Writing", 0.0) + 5.0

        # Sort detected categories by match score descending
        sorted_cats = sorted(category_scores.items(), key=lambda item: item[1], reverse=True)
        detected_categories = [cat for cat, s in sorted_cats if s > 0]
        primary_category = sorted_cats[0][0] if sorted_cats else "General"

        # 2. Extract capabilities (binary flags + task-dependent weights)
        detected_capabilities: Dict[str, int] = {}
        capability_weights: Dict[str, float] = {}
        matched_capability_keywords: Dict[str, List[str]] = {}

        for cap in CAPABILITY_COLUMNS:
            kws = CAPABILITY_KEYWORDS.get(cap, [])
            matched = []
            for kw in kws:
                pattern = r"\b" + re.escape(kw) + r"\b"
                if re.search(pattern, cleaned):
                    matched.append(kw)

            if matched:
                detected_capabilities[cap] = 1
                capability_weights[cap] = 0.8
                matched_capability_keywords[cap] = matched
            else:
                detected_capabilities[cap] = 0
                capability_weights[cap] = 0.0

        # Task-dependent capability reinforcement proportional to category score
        max_c_score = max(category_scores.values()) if category_scores else 1.0
        for cat, c_score in category_scores.items():
            req_caps = self.categories_metadata.get(cat, {}).get("capabilities", [])
            weight_factor = c_score / max_c_score
            for rc in req_caps:
                detected_capabilities[rc] = 1
                capability_weights[rc] = max(capability_weights.get(rc, 0.0), weight_factor)

        # 3. Detect inputs
        detected_inputs = []
        for input_key, kws in INPUT_SIGNALS.items():
            for kw in kws:
                if re.search(r"\b" + re.escape(kw) + r"\b", cleaned):
                    detected_inputs.append(input_key)
                    break

        # 4. Detect outputs
        detected_outputs = []
        for output_key, kws in OUTPUT_SIGNALS.items():
            for kw in kws:
                if re.search(r"\b" + re.escape(kw) + r"\b", cleaned):
                    detected_outputs.append(output_key)
                    break

        # 5. Detect budget
        budget_pref = None
        for b_type, kws in BUDGET_SIGNALS.items():
            for kw in kws:
                if re.search(r"\b" + re.escape(kw) + r"\b", cleaned):
                    budget_pref = b_type
                    break
            if budget_pref:
                break

        # 6. Detect difficulty
        difficulty_pref = None
        for diff_level, kws in DIFFICULTY_SIGNALS.items():
            for kw in kws:
                if re.search(r"\b" + re.escape(kw) + r"\b", cleaned):
                    difficulty_pref = diff_level
                    break
            if difficulty_pref:
                break

        return {
            "query": query,
            "cleaned_query": cleaned,
            "preprocessed_query": preprocess_text(query),
            "primary_category": primary_category,
            "detected_categories": detected_categories,
            "category_scores": category_scores,
            "capabilities": detected_capabilities,
            "capability_weights": capability_weights,
            "matched_keywords": matched_capability_keywords,
            "detected_inputs": detected_inputs,
            "detected_outputs": detected_outputs,
            "budget_preference": budget_pref,
            "difficulty_preference": difficulty_pref
        }

    def _empty_requirements(self) -> Dict[str, Any]:
        return {
            "query": "",
            "cleaned_query": "",
            "preprocessed_query": "",
            "primary_category": "General",
            "detected_categories": [],
            "category_scores": {},
            "capabilities": {c: 0 for c in CAPABILITY_COLUMNS},
            "capability_weights": {c: 0.0 for c in CAPABILITY_COLUMNS},
            "matched_keywords": {},
            "detected_inputs": [],
            "detected_outputs": [],
            "budget_preference": None,
            "difficulty_preference": None
        }


def build_tool_document(row: pd.Series) -> str:
    """
    Constructs a rich textual representation for an AI tool using the actual
    dataset columns in data/ai_tools.csv.
    """
    parts = []

    def _val(col):
        v = row.get(col, "")
        return "" if pd.isna(v) else str(v).strip()

    tool_name = _val("tool_name")
    category = _val("category")
    subcategory = _val("subcategory")
    description = _val("description")
    best_for = _val("best_for")
    use_cases = _val("use_cases")
    keywords = _val("keywords")
    strengths = _val("strengths")
    input_types = _val("input_types")
    output_types = _val("output_types")
    difficulty = _val("difficulty")
    platform = _val("platform")
    pricing = _val("pricing_type")
    search_text = _val("search_text")

    parts.extend([
        tool_name, tool_name, tool_name,
        category, category, subcategory,
        description, description,
        best_for, best_for,
        use_cases, keywords, strengths
    ])
    parts.append(f"inputs {input_types} outputs {output_types}")
    parts.append(f"platform {platform} difficulty {difficulty} pricing {pricing}")

    if search_text:
        parts.append(search_text)

    for cap in CAPABILITY_COLUMNS:
        if row.get(cap, 0) == 1:
            kws = " ".join(CAPABILITY_KEYWORDS.get(cap, [])[:6])
            parts.append(kws)

    combined_text = " ".join(parts)
    return preprocess_text(combined_text)


def create_tool_corpus(df_tools: pd.DataFrame) -> List[str]:
    """
    Creates processed document strings for all tools in the dataframe.
    """
    return [build_tool_document(row) for _, row in df_tools.iterrows()]


class FeaturePipeline:
    """
    Orchestrates TF-IDF vectorization and cosine similarity calculations.
    """

    def __init__(self, vectorizer: Optional[TfidfVectorizer] = None):
        self.vectorizer = vectorizer or TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
            max_features=2500
        )
        self.tool_tfidf_matrix = None

    def fit_transform(self, corpus: List[str]) -> np.ndarray:
        self.tool_tfidf_matrix = self.vectorizer.fit_transform(corpus)
        return self.tool_tfidf_matrix

    def transform_query(self, query: str) -> np.ndarray:
        preprocessed = preprocess_text(query)
        if not preprocessed:
            preprocessed = clean_text(query)
        if not preprocessed:
            preprocessed = "ai tool"
        return self.vectorizer.transform([preprocessed])

    def compute_similarity(self, query: str) -> np.ndarray:
        """
        Computes cosine similarity between user query and all tools in the corpus.
        Returns 1D numpy array of similarity scores in [0.0, 1.0].
        """
        if self.tool_tfidf_matrix is None:
            raise ValueError("FeaturePipeline is not fitted yet. Call fit_transform first.")
        query_vec = self.transform_query(query)
        sim = cosine_similarity(query_vec, self.tool_tfidf_matrix).flatten()
        return sim
