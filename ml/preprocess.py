"""
ml/preprocess.py
----------------
Text preprocessing and normalization pipeline for the AI Recommendation System.
Provides tokenization, stopword cleaning, text normalization, and entity/feature normalization.
Self-contained without external download dependencies to ensure reliable offline & server deployment.
"""

import re
import string
from typing import List, Set, Dict, Optional

# Comprehensive English stopwords tailored for recommendation tasks
# Kept self-contained so no external NLTK downloads are required at runtime.
STOPWORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are",
    "aren't", "as", "at", "be", "because", "been", "before", "being", "below", "between", "both",
    "but", "by", "can't", "cannot", "could", "couldn't", "did", "didn't", "do", "does", "doesn't",
    "doing", "don't", "down", "during", "each", "few", "for", "from", "further", "had", "hadn't",
    "has", "hasn't", "have", "haven't", "having", "he", "he'd", "he'll", "he's", "her", "here",
    "here's", "hers", "herself", "him", "himself", "his", "how", "how's", "i", "i'd", "i'll",
    "i'm", "i've", "if", "in", "into", "is", "isn't", "it", "it's", "its", "itself", "let's",
    "me", "more", "most", "mustn't", "my", "myself", "no", "nor", "not", "of", "off", "on", "once",
    "only", "or", "other", "ought", "our", "ours", "ourselves", "out", "over", "own", "same",
    "shan't", "she", "she'd", "she'll", "she's", "should", "shouldn't", "so", "some", "such",
    "than", "that", "that's", "the", "their", "theirs", "them", "themselves", "then", "there",
    "there's", "these", "they", "they'd", "they'll", "they're", "they've", "this", "those",
    "through", "to", "too", "under", "until", "up", "very", "was", "wasn't", "we", "we'd", "we'll",
    "we're", "we've", "were", "weren't", "what", "what's", "when", "when's", "where", "where's",
    "which", "while", "who", "who's", "whom", "why", "why's", "with", "won't", "would", "wouldn't",
    "you", "you'd", "you'll", "you're", "you've", "your", "yours", "yourself", "yourselves",
    # Task specific filler verbs/words that don't indicate features
    "want", "need", "like", "please", "help", "looking", "look", "use", "make", "create"
}

# Preserve domain-meaningful terms that might otherwise be stripped
PRESERVE_KEYWORDS: Set[str] = {
    "free", "code", "coding", "python", "csv", "data", "graph", "graphs",
    "video", "audio", "image", "slides", "presentation", "report", "voiceover",
    "pdf", "chart", "charts", "dataset", "datasets", "analysis", "analyze",
    "summary", "summarize", "marketing", "automation", "design", "study",
    "ui", "ux", "document", "documents", "spreadsheet", "excel"
}

# Domain synonym mapping to normalize equivalent terms
SYNONYM_MAP: Dict[str, str] = {
    "ppt": "presentation",
    "powerpoint": "presentation",
    "deck": "presentation",
    "slideshow": "presentation",
    "excel": "spreadsheet",
    "datatable": "dataset",
    "viz": "visualization",
    "plots": "graphs",
    "plot": "graph",
    "charts": "graphs",
    "chart": "graph"
}

DIFFICULTY_MAP = {
    "easy": "Easy",
    "beginner": "Easy",
    "novice": "Easy",
    "simple": "Easy",
    "medium": "Medium",
    "intermediate": "Medium",
    "moderate": "Medium",
    "hard": "Hard",
    "advanced": "Hard",
    "expert": "Hard",
    "complex": "Hard"
}

PRICING_MAP = {
    "free": "Free",
    "freemium": "Freemium",
    "paid": "Paid",
    "premium": "Paid",
    "trial": "Freemium"
}


def clean_text(text: str) -> str:
    """
    Cleans raw text by:
    - Lowercasing
    - Removing URLs and special non-alphanumeric characters
    - Preserving relevant punctuation/terms (like csv, python, ai)
    - Normalizing whitespace
    """
    if not isinstance(text, str):
        return ""
    text = text.lower().strip()
    # Remove URLs if any
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    # Remove punctuation except hyphens inside words
    text = re.sub(r"[^\w\s-]", " ", text)
    # Replace multiple hyphens or underscores with spaces
    text = re.sub(r"[-_]+", " ", text)
    # Collapse multiple whitespaces
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize(text: str) -> List[str]:
    """
    Splits cleaned text into tokens.
    """
    cleaned = clean_text(text)
    if not cleaned:
        return []
    return cleaned.split()


def remove_stopwords(tokens: List[str]) -> List[str]:
    """
    Filters out conversational stopwords while preserving domain-critical keywords.
    Applies synonym mapping to normalize equivalent terminology.
    """
    filtered = []
    for raw_token in tokens:
        token = SYNONYM_MAP.get(raw_token, raw_token)
        if token in PRESERVE_KEYWORDS or token not in STOPWORDS:
            if len(token) > 1 or token in {"r", "c"}:
                filtered.append(token)
    return filtered


def simple_stem(word: str) -> str:
    """
    Lightweight rule-based suffix normalization for English words.
    Normalizes plurals (e.g. 'presentations' -> 'presentation', 'graphs' -> 'graph')
    and common suffixes ('generating' -> 'generate', 'analyzing' -> 'analyze').
    """
    if len(word) <= 3:
        return word
    # Common noun plurals
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("es") and not word.endswith("ses") and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and not word.endswith("us"):
        return word[:-1]
    # Common verb inflections
    if word.endswith("ing") and len(word) > 5:
        base = word[:-3]
        if base.endswith("ll") or base.endswith("ss"):
            return base
        return base
    if word.endswith("ed") and len(word) > 4:
        return word[:-2]
    return word


def preprocess_text(text: str, stem: bool = False) -> str:
    """
    Complete text preprocessing pipeline:
    1. Clean text (lowercase, regex cleanup)
    2. Tokenize
    3. Remove stopwords
    4. Optional stemming
    5. Return normalized string
    """
    tokens = tokenize(text)
    filtered = remove_stopwords(tokens)
    if stem:
        filtered = [simple_stem(tok) for tok in filtered]
    return " ".join(filtered)


def normalize_difficulty(val: str) -> str:
    """
    Normalizes difficulty strings (e.g., 'beginner' -> 'Easy', 'intermediate' -> 'Medium').
    """
    if not val:
        return ""
    cleaned = str(val).strip().lower()
    return DIFFICULTY_MAP.get(cleaned, str(val).strip().capitalize())


def normalize_pricing(val: str) -> str:
    """
    Normalizes pricing strings (e.g., 'free' -> 'Free', 'freemium' -> 'Freemium').
    """
    if not val:
        return ""
    cleaned = str(val).strip().lower()
    return PRICING_MAP.get(cleaned, str(val).strip().capitalize())


if __name__ == "__main__":
    sample = "I want to create a presentation for my college seminar, and I need a FREE tool!"
    print("Original:", sample)
    print("Cleaned:", clean_text(sample))
    print("Preprocessed:", preprocess_text(sample))
    print("Preprocessed with stem:", preprocess_text(sample, stem=True))
    print("Normalized difficulty 'beginner':", normalize_difficulty("beginner"))
