# Backend API & Integration Layer Documentation

**Member 3: Backend API + Integration Layer**  
Project: **AI Recommendation System for Work-Based AI Tool Selection**  
Technology: **Python 3.11+, Flask, Flask-CORS, SQLite**

---

## 1. Architecture & Data Flow

The backend serves as the central orchestration and integration bridge connecting the User Interface (Frontend), the Machine Learning Engine (Member 2), and the SQLite Database Layer (Member 1).

```
                      ┌────────────────────────────┐
                      │    Frontend UI (Member 4)  │
                      └──────────────┬─────────────┘
                                     │ HTTP / JSON
                                     ▼
                      ┌────────────────────────────┐
                      │   Flask API & Blueprints   │
                      │       (Member 3)           │
                      └──────┬──────────────┬──────┘
                             │              │
              recommend_tools()             │ Parameterized SQL
                             ▼              ▼
       ┌────────────────────────┐      ┌────────────────────────┐
       │ ML / NLP Engine (M2)   │      │ Database Layer (M1)    │
       │ - TF-IDF / Cosine Sim  │      │ - SQLite project.db    │
       │ - Task-Category Match  │      │ - ai_tools & features  │
       │ - Multi-factor Scoring │      │ - sessions & feedback  │
       └────────────────────────┘      └────────────────────────┘
```

### Module Layout
```
backend/
├── __init__.py                 # Application factory (create_app) & CORS setup
├── routes/
│   ├── __init__.py
│   ├── recommendation_routes.py # POST /api/recommend, GET /api/history
│   ├── tool_routes.py           # /api/tools, search, alternatives, compare
│   ├── user_routes.py           # /api/users, /api/users/<id>/preferences
│   ├── feedback_routes.py       # /api/feedback, /api/tools/<id>/feedback
│   ├── saved_tool_routes.py     # /api/saved-tools (CRUD)
│   └── analytics_routes.py      # /api/analytics
├── services/
│   ├── __init__.py
│   ├── recommendation_service.py # Bridges ML engine & session persistence
│   ├── tool_service.py           # Tool queries, search, comparison
│   └── user_service.py           # User management, bookmarks, feedback
├── utils/
│   ├── __init__.py
│   ├── validation.py            # Strict payload and parameter validation
│   └── responses.py             # Standardized JSON response formatting
└── README.md                    # Complete frontend integration contract
```

---

## 2. API Endpoints Summary

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/api/recommend` | Natural-language AI tool recommendation |
| `GET` | `/api/tools` | List tools with multi-attribute filtering & pagination |
| `GET` | `/api/tools/<tool_id>` | Complete tool metadata, features, and capabilities |
| `GET` | `/api/tools/search` | Full-text and keyword search across tools |
| `GET` | `/api/tools/<tool_id>/alternatives` | Similar / alternative tools computed via ML |
| `GET` | `/api/compare` | Side-by-side comparison of 2–10 tools |
| `POST` | `/api/saved-tools` | Bookmark a tool for a user |
| `DELETE` | `/api/saved-tools/<tool_id>` | Remove a bookmarked tool |
| `GET` | `/api/saved-tools` | Retrieve all bookmarked tools for a user |
| `GET` | `/api/history` | List recommendation sessions |
| `GET` | `/api/history/<session_id>` | Session details and scoring breakdown |
| `POST` | `/api/feedback` | Submit user feedback and ratings on recommendations |
| `GET` | `/api/tools/<tool_id>/feedback` | Get user feedback entries for a tool |
| `GET` | `/api/analytics` | Project KPI metrics, distributions, and popularity stats |
| `POST` | `/api/users` | Register / create a user |
| `GET` | `/api/users/<user_id>` | Retrieve user profile |
| `GET` | `/api/users/<user_id>/preferences` | Get user's saved preferences |
| `PUT` | `/api/users/<user_id>/preferences` | Update user's personalized preferences |
| `GET` | `/api/health` | Backend health check |

---

## 3. Standard Response Format

### Success Response
```json
{
    "success": true,
    "data": { ... }
}
```

### Error Response
```json
{
    "success": false,
    "error": {
        "code": "VALIDATION_ERROR",
        "message": "Task description is required."
    }
}
```

### HTTP Status Codes
- `200 OK`: Request succeeded.
- `201 Created`: Resource successfully created.
- `400 Bad Request`: Missing or malformed parameters.
- `404 Not Found`: Resource does not exist.
- `409 Conflict`: Duplicate entry (e.g. duplicate bookmark).
- `500 Internal Server Error`: Unexpected server issue.

---

## 4. Detailed Endpoint Specifications

### 4.1. Recommendations: `POST /api/recommend`

Generates Top-K AI tool recommendations using Member 2's multi-factor scoring engine and Member 1's database metadata.

- **URL**: `/api/recommend`
- **Method**: `POST`
- **Headers**: `Content-Type: application/json`

#### Request Body
```json
{
    "task": "I need to analyze a CSV dataset and create graphs for my college project.",
    "filters": {
        "free_only": true,
        "category": null,
        "difficulty": null,
        "platform": null
    },
    "top_k": 3,
    "user_id": 1
}
```

#### Response (`200 OK`)
```json
{
    "success": true,
    "query": "I need to analyze a CSV dataset and create graphs for my college project.",
    "session_id": 14,
    "recommendations": [
        {
            "rank": 1,
            "tool_id": 3,
            "tool_name": "Claude",
            "match_score": 65.8,
            "website": "https://claude.ai",
            "rating": 4.7,
            "pricing_type": "Freemium",
            "category": "General AI",
            "subcategory": "AI Assistant",
            "description": "AI assistant for writing, analysis, coding and long documents",
            "difficulty": "Easy",
            "platform": "Web,Android,iOS",
            "reasons": [
                "Strongly supports structured data analysis and statistical computation",
                "Accepts structured tabular datasets (CSV / Excel)",
                "Generates visual analytical charts and data graphs",
                "Includes a free tier (Freemium)"
            ],
            "score_breakdown": {
                "nlp_score": 0.044,
                "capability_score": 1.0,
                "task_fit_score": 0.2,
                "preference_score": 0.92,
                "rating_score": 0.94,
                "input_output_score": 1.0
            }
        }
    ]
}
```

---

### 4.2. List Tools: `GET /api/tools`

Retrieves tools with optional multi-attribute filtering.

- **URL**: `/api/tools`
- **Method**: `GET`
- **Query Parameters**:
  - `category` (string, optional): e.g. `Coding`, `General AI`, `Data Analysis`
  - `subcategory` (string, optional)
  - `pricing` (string, optional): `Free`, `Freemium`, `Paid`, `Free Trial`
  - `difficulty` (string, optional): `Easy`, `Medium`, `Hard`
  - `platform` (string, optional): e.g. `Web`, `Windows`, `macOS`
  - `capability` (string, optional): e.g. `file_analysis`, `web_search`, `multimodal`
  - `search` / `q` (string, optional): search text
  - `limit` (int, optional): pagination limit
  - `offset` (int, optional): pagination offset

#### Example Request
`GET /api/tools?category=Coding&difficulty=Easy`

#### Response (`200 OK`)
```json
{
    "success": true,
    "count": 4,
    "tools": [
        {
            "tool_id": 6,
            "tool_name": "GitHub Copilot",
            "category": "Coding",
            "subcategory": "Code Completion",
            "description": "AI pair programmer for code completion and chat in IDEs",
            "website": "https://github.com/features/copilot",
            "pricing_type": "Paid",
            "free_plan": 0,
            "difficulty": "Easy",
            "platform": "Windows,macOS,Linux",
            "rating": 4.6
        }
    ]
}
```

---

### 4.3. Tool Details: `GET /api/tools/<tool_id>`

Retrieves complete metadata and active capability flags for a specific tool.

- **URL**: `/api/tools/1`
- **Method**: `GET`

#### Response (`200 OK`)
```json
{
    "success": true,
    "tool": {
        "tool_id": 1,
        "tool_name": "ChatGPT",
        "category": "General AI",
        "subcategory": "AI Assistant",
        "description": "General-purpose assistant for writing, coding, research and data tasks",
        "website": "https://chatgpt.com",
        "pricing_type": "Freemium",
        "difficulty": "Easy",
        "platform": "Web,Windows,macOS,Android,iOS",
        "rating": 4.7,
        "capabilities": {
            "api_available": 1,
            "automation": 1,
            "collaboration": 1,
            "file_analysis": 1,
            "multimodal": 1,
            "web_search": 1
        },
        "active_capabilities": [
            "api_available", "automation", "collaboration", "file_analysis", "multimodal", "web_search"
        ],
        "strengths_list": ["Versatile", "Large context", "Code execution"],
        "limitations_list": ["Rate limits on free tier"]
    }
}
```

---

### 4.4. Search Tools: `GET /api/tools/search`

Full-text multi-attribute search across tool names, categories, descriptions, best-for, and consolidated search text.

- **URL**: `/api/tools/search?q=python`
- **Method**: `GET`

#### Response (`200 OK`)
```json
{
    "success": true,
    "query": "python",
    "count": 5,
    "tools": [ ... ]
}
```

---

### 4.5. Similar / Alternative Tools: `GET /api/tools/<tool_id>/alternatives`

Finds alternative tools using Member 2's similarity engine based on category overlap, capability vectors, and TF-IDF document similarity.

- **URL**: `/api/tools/1/alternatives?limit=3`
- **Method**: `GET`

#### Response (`200 OK`)
```json
{
    "success": true,
    "tool_id": 1,
    "alternatives": [
        {
            "tool_id": 2,
            "tool_name": "Google Gemini",
            "category": "General AI",
            "similarity_score": 76.7,
            "website": "https://gemini.google.com",
            "pricing_type": "Freemium",
            "difficulty": "Easy",
            "rating": 4.6,
            "description": "AI assistant for writing, research, coding and multimodal tasks",
            "reasons": [
                "Shares similar General AI capabilities",
                "Comparable workflow with Freemium pricing"
            ]
        }
    ]
}
```

---

### 4.6. Compare Tools: `GET /api/compare`

Compares 2–10 tools side-by-side using official database data.

- **URL**: `/api/compare?ids=1,2,3`
- **Method**: `GET`

#### Response (`200 OK`)
```json
{
    "success": true,
    "count": 3,
    "tools": [
        {
            "tool_id": 1,
            "tool_name": "ChatGPT",
            "category": "General AI",
            "rating": 4.7,
            "pricing_type": "Freemium",
            "difficulty": "Easy",
            "website": "https://chatgpt.com",
            "capabilities": { ... },
            "strengths": [ ... ],
            "limitations": [ ... ]
        }
    ]
}
```

---

### 4.7. Saved Tools (Bookmarks)

#### Save a Tool: `POST /api/saved-tools`
- **Body**: `{"user_id": 1, "tool_id": 5}`
- **Response**: `201 Created`
```json
{
    "success": true,
    "message": "Tool successfully saved.",
    "user_id": 1,
    "tool_id": 5
}
```
*(Returns `409 Conflict` if the tool is already bookmarked).*

#### Remove a Saved Tool: `DELETE /api/saved-tools/<tool_id>?user_id=1`
- **Response**: `200 OK`
```json
{
    "success": true,
    "message": "Tool successfully removed from saved bookmarks.",
    "user_id": 1,
    "tool_id": 5
}
```

#### List Saved Tools: `GET /api/saved-tools?user_id=1`
- **Response**: `200 OK`
```json
{
    "success": true,
    "user_id": 1,
    "count": 2,
    "saved_tools": [ ... ]
}
```

---

### 4.8. Recommendation History: `GET /api/history`

- **URL**: `/api/history?user_id=1&limit=20`
- **Method**: `GET`

#### Response (`200 OK`)
```json
{
    "success": true,
    "history": [
        {
            "session_id": 14,
            "task_description": "Analyze CSV dataset and create graphs",
            "detected_category": "Data Analysis",
            "detected_keywords": "analyze, csv, graphs",
            "free_only": 1,
            "items_count": 3,
            "created_at": "2026-10-08 17:45:00"
        }
    ]
}
```

---

### 4.9. Feedback: `POST /api/feedback`

Records user satisfaction and feedback ratings.

- **URL**: `/api/feedback`
- **Method**: `POST`

#### Request Body
```json
{
    "user_id": 1,
    "session_id": 14,
    "tool_id": 3,
    "rating": 5,
    "helpful": 1,
    "comment": "Very accurate recommendation for CSV visualization!"
}
```

#### Response (`201 Created`)
```json
{
    "success": true,
    "message": "Feedback successfully submitted.",
    "feedback_id": 1
}
```

---

### 4.10. User Preferences: `GET` & `PUT /api/users/<user_id>/preferences`

#### Retrieve Preferences: `GET /api/users/1/preferences`
```json
{
    "success": true,
    "preferences": {
        "user_id": 1,
        "preferred_pricing": "Freemium",
        "preferred_difficulty": "Easy",
        "preferred_platform": "Web",
        "preferred_categories": "Coding,Data Analysis"
    }
}
```

#### Update Preferences: `PUT /api/users/1/preferences`
```json
{
    "preferred_pricing": "Free",
    "preferred_difficulty": "Easy",
    "preferred_platform": "Web"
}
```

---

### 4.11. Analytics: `GET /api/analytics`

Provides dashboard statistics computed via `database/analytics.py`.

- **URL**: `/api/analytics`
- **Method**: `GET`

#### Response (`200 OK`)
```json
{
    "success": true,
    "analytics": {
        "summary": {
            "total_tools": 30,
            "average_tool_rating": 4.41,
            "total_recommendation_sessions": 15,
            "total_saved_bookmarks": 4,
            "total_feedback_submissions": 6,
            "free_plan_tools_count": 22,
            "free_plan_percentage": 73.3
        },
        "category_distribution": [ ... ],
        "pricing_distribution": { ... },
        "most_recommended_tools": [ ... ],
        "most_saved_tools": [ ... ],
        "average_recommendation_score": 78.4
    }
}
```

---

## 5. How to Run the Backend

### Prerequisites
Install dependencies using Python 3.11+:
```bash
py -3.11 -m pip install -r requirements.txt
```

### Initialize Database
The database seeds directly from `data/*.csv`:
```bash
py -3.11 database/seed_data.py
```

### Start Development Server
```bash
py -3.11 app.py
```
Or with Flask CLI:
```bash
flask --app app run --port 5000
```
Server runs on: `http://localhost:5000`

---

## 6. How to Run Tests

### Run Backend API Tests (23 Tests)
```bash
py -3.11 -m unittest tests/test_routes.py
```

### Run Entire Project Test Suite (57 Tests)
```bash
py -3.11 -m unittest discover tests
```
- Member 1 Database Tests: 18/18 PASSED
- Member 2 ML Engine Tests: 16/16 PASSED
- Member 3 Backend API Tests: 23/23 PASSED
- Total: **57 / 57 PASSED**
