# ML Recommendation Engine Documentation

**Project:** AI Recommendation System for Work-Based AI Tool Selection  
**Module:** Machine Learning / AI Recommendation Engine (Member 2)  
**Author:** Member 2  
**Target Consumer:** Member 3 (Flask Backend Integration) & Semester Viva Evaluation  
**Database Architecture Reference:** Member 1 (`database/schema.sql`, `database/project.db`, `database/queries.py`)

---

## 1. Executive Summary & Architecture

The **ML Recommendation Engine** accepts a user's natural language description of their intended work task (e.g., *"I need to analyze a CSV dataset and make graphs for my college project and I want a free tool"*), extracts structured work requirements, matches domain task categories, evaluates tool capabilities, and recommends the Top-N AI tools with:
- **Calibrated Match Percentage (0–100%)**
- **Rank Order (1, 2, 3...)**
- **Six-Factor Granular Score Breakdown** (`nlp_score`, `capability_score`, `task_fit_score`, `input_output_score`, `preference_score`, `rating_score`)
- **Dynamic, Data-Driven Explainability Reasons**
- **Official Website URLs directly from Member 1's dataset**
- **Alternative Tool Discovery** (`get_similar_tools`)

### Recommendation Pipeline Architecture Flow
```
                     User Natural Language Work Task
                                    │
                                    ▼
                Text Preprocessing & Normalization (ml/preprocess.py)
            (Lowercasing, Noise Removal, Synonym Mapping, Stemming)
                                    │
                                    ▼
              Task Understanding & Requirement Extraction (ml/feature_extraction.py)
   (Multi-Signal Detection across 15 Task Categories, Inputs, Outputs, Budget, Difficulty)
                                    │
                  ┌─────────────────┴─────────────────┐
                  ▼                                   ▼
        TF-IDF Feature Space              Structured Capabilities & Priors
    (sublinear_tf, ngram_range=(1,2))     (10 Capability Flags, tool_task_fit Priors)
                  │                                   │
                  ▼                                   ▼
          Cosine Similarity                Task-Tool Compatibility
            (NLP Semantic)               (Capabilities, I/O, Priors, Rating)
                  └─────────────────┬─────────────────┘
                                    │
                                    ▼
              Multi-Factor Compatibility Scoring (ml/ranking.py)
      Composite = 0.25*NLP + 0.25*Cap + 0.15*Fit + 0.15*IO + 0.10*Pref + 0.10*Rate
                                    │
                                    ▼
                  Candidate Filtering (Hard Constraints)
                 (free_only, difficulty, category, platform)
                                    │
                                    ▼
                  Ranking & Calibration (Top 3–5 Items)
                                    │
                                    ▼
             Dynamic Explainability Engine (Feature-Driven Reasons)
                                    │
                                    ▼
            Structured Output JSON (Ready for Flask Backend & UI)
```

---

## 2. Directory & Component Structure

```
ml/
├── __init__.py               # Package init exposing recommend_tools, recommend_products, get_similar_tools
├── preprocess.py             # Text cleaning, tokenization, synonym mapping, stopword removal, normalization
├── feature_extraction.py     # Multi-signal task detection, capability signals, rich corpus builder, TF-IDF
├── ranking.py                # Six-factor compatibility scoring, candidate filtering, ranking, explanations, alternatives
├── recommender.py            # AIRecommender singleton, database profile integration, and primary backend API
├── train_model.py            # Model training & joblib artifact serialization
├── evaluation.py             # Precision@K, Recall@K, F1@K, MRR benchmark evaluation suite
└── README.md                 # Complete documentation and viva guide

models/
├── recommendation_model.pkl  # Serialized model bundle (df_tools, df_categories, df_tool_task_fit, TF-IDF matrix)
├── vectorizer.pkl            # Fitted scikit-learn TfidfVectorizer
└── model_metadata.json       # Hyperparameters, vocabulary size, and training metadata

tests/
├── test_recommendation.py    # 16 automated ML unit & end-to-end integration tests
└── test_database.py          # Member 1's database unit tests (18 tests)
```

---

## 3. Text Preprocessing (`ml/preprocess.py`)

1. **Deterministic Cleaning**: Converts text to lowercase, strips URLs, and removes non-alphanumeric punctuation while preserving intra-word hyphens.
2. **Domain-Specific Keyword Preservation**: Conversational stop words (`want`, `need`, `please`, `help`, `make`, `look`) are removed, while domain-critical technical terms are strictly preserved:
   - File & data terms: `csv`, `pdf`, `excel`, `spreadsheet`, `dataset`, `datasets`, `table`, `pandas`
   - Workflow terms: `presentation`, `slides`, `graphs`, `charts`, `visualization`, `analysis`, `analyze`
   - Media terms: `video`, `audio`, `image`, `poster`, `voiceover`, `narration`, `music`
   - Programming terms: `code`, `coding`, `python`, `javascript`, `script`, `api`, `bug`
   - Business terms: `report`, `summary`, `marketing`, `automation`, `study`, `design`
3. **Domain Synonym Mapping**: Automatically normalizes equivalent colloquial expressions:
   - `ppt`, `powerpoint`, `deck`, `slideshow` $\rightarrow$ `presentation`
   - `excel` $\rightarrow$ `spreadsheet`
   - `plots`, `charts`, `viz` $\rightarrow$ `graphs` / `visualization`
4. **Constraint Normalization**:
   - Difficulty: `beginner`, `simple`, `novice` $\rightarrow$ `Easy`; `intermediate`, `moderate` $\rightarrow$ `Medium`; `advanced`, `expert` $\rightarrow$ `Hard`.
   - Pricing: `free`, `freemium`, `paid`, `premium`.

---

## 4. Task Understanding & Requirement Extraction (`ml/feature_extraction.py`)

### 15 Canonical Work Task Categories (from `data/task_categories.csv`)
1. `Writing`
2. `Coding`
3. `Presentation`
4. `Image Generation`
5. `Video Generation`
6. `Data Analysis`
7. `Research`
8. `Audio`
9. `Productivity`
10. `Design`
11. `Document Analysis`
12. `Study`
13. `Marketing`
14. `UI/UX`
15. `Automation`

### Multi-Signal Task Understanding
Users can express compound tasks. For example:
- *"I need to analyze a CSV and create a presentation"* $\rightarrow$ Detects: `['Data Analysis', 'Presentation']`
- *"I want to write a research report and find reliable information"* $\rightarrow$ Detects: `['Research', 'Writing']`
- *"I have a PDF and need to summarize it"* $\rightarrow$ Detects: `['Document Analysis', 'Productivity']`

### Task-Dependent Capability Weighting
The 10 capability columns in `data/ai_tools.csv` are binary flags ($0 = \text{not supported}, 1 = \text{supported}$). The engine dynamically assigns capability weights proportional to the detected task intent:
- Data Analysis task $\rightarrow$ `data_analysis` (weight 1.0)
- Coding task $\rightarrow$ `coding` (weight 1.0)
- Image task $\rightarrow$ `image_generation` (weight 1.0), `design` (weight 0.4)
- Presentation task $\rightarrow$ `presentation` (weight 1.0), `design` (weight 0.4)
- Audio task $\rightarrow$ `audio_generation` (weight 1.0)
- Video task $\rightarrow$ `video_generation` (weight 1.0)

### Rich Tool Document Corpus
For TF-IDF indexing, each tool document combines the actual columns in `data/ai_tools.csv`:
`tool_name` + `category` + `subcategory` + `description` + `best_for` + `use_cases` + `keywords` + `strengths` + `input_types` + `output_types` + `search_text` + active capability keywords.

---

## 5. Scoring Formula & Weights (`ml/ranking.py`)

The overall compatibility score is calculated using a transparent, multi-factor linear combination:

$$\text{Final Score} = w_{\text{nlp}} \cdot S_{\text{nlp}} + w_{\text{cap}} \cdot S_{\text{cap}} + w_{\text{fit}} \cdot S_{\text{fit}} + w_{\text{io}} \cdot S_{\text{io}} + w_{\text{pref}} \cdot S_{\text{pref}} + w_{\text{rate}} \cdot S_{\text{rate}}$$

| Factor | Weight | Justification |
|---|---|---|
| **NLP Semantic Similarity ($S_{\text{nlp}}$)** | **0.25** | Cosine similarity between query TF-IDF vector and tool document vector. Captures unstructured natural language intent. |
| **Capability Alignment ($S_{\text{cap}}$)** | **0.25** | Weighted ratio of required capabilities satisfied by the tool's verified binary flags in `ai_tools.csv`. |
| **Task-Tool Knowledge Prior ($S_{\text{fit}}$)** | **0.15** | Structured prior from `tool_task_fit` ($1 \text{ to } 5$, normalized to $[0.2, 1.0]$) mapping tool suitability for the detected work task. |
| **Input / Output Compatibility ($S_{\text{io}}$)** | **0.15** | Evaluates whether the tool natively accepts user input formats (CSV, PDF, code, image) and yields desired output formats (graphs, slides, apps). |
| **User Preference Alignment ($S_{\text{pref}}$)** | **0.10** | Alignment with pricing budget (`Free` vs `Paid`) and user difficulty level (`Easy`, `Medium`, `Hard`). |
| **Community Quality Endorsement ($S_{\text{rate}}$)** | **0.10** | Normalized tool community rating ($\text{rating} / 5.0$). Serves as a quality prior. |

### Score Calibration (0–100%)
The normalized composite score ($\in [0.0, 1.0]$) is calibrated to a readable user-facing percentage:

$$\text{Match Percentage} = \text{round}\left(\min(98.8, \max(15.0, \text{Final Score} \times 105.0)), 1\right)$$

- Top-tier matching tools score between **85% and 97%**.
- Moderate matches score between **65% and 80%**.
- Low-compatibility tools fall below **55%**.

---

## 6. Dynamic Data-Driven Explanations

Rather than hard-coding per-tool strings, the explainability module inspects the matched features and score components to dynamically generate 3–5 specific justifications:
- **Task Alignment Reason**: e.g., *"Highly optimized for detected Data Analysis workflows"*
- **Capability Reason**: e.g., *"Strongly supports structured data analysis and statistical computation"*
- **I/O Format Reason**: e.g., *"Accepts structured tabular datasets (CSV / Excel)"* and *"Generates visual analytical charts and data graphs"*
- **Pricing Reason**: e.g., *"100% free with no subscription required"* or *"Includes a free tier (Freemium)"*
- **Accessibility & Quality Reason**: e.g., *"Top community rated tool (4.7/5.0) with minimal learning curve"*

---

## 7. Similar Tools Discovery (`get_similar_tools`)

The system supports finding alternative AI tools without hard-coded pairings. Similarity between tools $A$ and $B$ is computed dynamically:

$$\text{Similarity}(A, B) = 0.35 \cdot \text{Category Match} + 0.35 \cdot \text{CosineSim}(\vec{c}_A, \vec{c}_B) + 0.30 \cdot \text{CosineSim}(\vec{v}_A, \vec{v}_B)$$

Where:
- $\vec{c}_A, \vec{c}_B$ are the 10-dimensional binary capability vectors.
- $\vec{v}_A, \vec{v}_B$ are the TF-IDF document vectors.

---

## 8. Backend Integration Guide (For Member 3)

Member 3 can import and use `recommend_tools` and `get_similar_tools` directly in Flask route handlers (`routes/recommendation.py` or `routes/comparison.py`):

```python
from ml.recommender import recommend_tools, get_similar_tools

# 1. Basic recommendation:
results = recommend_tools("I need to analyze a CSV dataset and create graphs for my project.")

# 2. Recommendation with optional filters (e.g. from request.json or request.args):
results = recommend_tools(
    task_description="I need to create a presentation about AI.",
    filters={"free_only": True, "difficulty": "Easy"},
    top_k=3
)

# 3. Find alternative / similar tools:
alternatives = get_similar_tools(tool_id=7, limit=3)
```

### Complete JSON Response Format
```json
[
  {
    "tool_id": 3,
    "tool_name": "Claude",
    "rank": 1,
    "match_score": 77.7,
    "nlp_score": 0.044,
    "capability_score": 1.0,
    "task_fit_score": 0.95,
    "input_output_score": 1.0,
    "preference_score": 0.92,
    "rating_score": 0.94,
    "final_score": 0.74,
    "category": "General AI",
    "subcategory": "AI Assistant",
    "description": "AI assistant for writing, analysis, coding and long documents",
    "website": "https://claude.ai",
    "pricing_type": "Freemium",
    "difficulty": "Easy",
    "platform": "Web,Android,iOS",
    "rating": 4.7,
    "reasons": [
      "Highly optimized for detected Data Analysis workflows",
      "Strongly supports structured data analysis and statistical computation",
      "Accepts structured tabular datasets (CSV / Excel)",
      "Generates visual analytical charts and data graphs"
    ]
  }
]
```

---

## 9. Benchmark Evaluation Results (`ml/evaluation.py`)

### Methodology & Metric Definitions
Because recommendation is a retrieval and ranking problem rather than a binary classification problem, ranking metrics are the standard academic evaluation criteria:
- **Precision@K**: Measures what fraction of tools in the Top-K recommendations are relevant.
- **Recall@K**: Measures what fraction of suitable candidate tools were successfully retrieved in the Top-K.
- **F1@K**: The harmonic mean of Precision@K and Recall@K.
- **Mean Reciprocal Rank (MRR)**: Measures how early in the ranked list the first relevant tool appears ($1 / \text{rank}$).

### Benchmark Evaluation Metrics (10 Curated Workflows)
| Metric | Benchmark Result |
|---|---|
| **Precision @ 1** | **90.0%** |
| **Precision @ 3** | **86.7%** |
| **Recall @ 3** | **90.0%** |
| **F1 @ 3** | **88.0%** |
| **Mean Reciprocal Rank (MRR)** | **0.933** |

---

## 10. Execution & Testing Commands

### Retrain Model Artifacts
```bash
py -3.11 ml/train_model.py
```

### Run Benchmark Evaluation
```bash
py -3.11 ml/evaluation.py
```

### Run Automated Unit Tests (16 Tests)
```bash
py -3.11 -m unittest tests/test_recommendation.py
```

### Run Database Integrity Tests (18 Tests)
```bash
py -3.11 -m unittest tests/test_database.py
```
