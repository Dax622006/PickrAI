-- ====================================================================
-- AI Recommendation System - Database Schema
-- Member 1: Data Engineering + Database + Recommendation Data Layer
-- Technology: SQLite (PRAGMA foreign_keys = ON enforced)
-- ====================================================================

PRAGMA foreign_keys = ON;

-- --------------------------------------------------------------------
-- TABLE 1: USERS
-- Stores core user identity and account tracking
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    username TEXT COLLATE NOCASE,
    password_hash TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- --------------------------------------------------------------------
-- TABLE 2: USER PREFERENCES
-- Normalized and extensible preferences per user
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_preferences (
    preference_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    preferred_pricing TEXT,
    preferred_difficulty TEXT,
    preferred_platform TEXT,
    preferred_categories TEXT,
    preferred_input_types TEXT,
    preferred_output_types TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- --------------------------------------------------------------------
-- TABLE 3: AI TOOLS
-- Core metadata for all AI tools imported from data/ai_tools.csv
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ai_tools (
    tool_id INTEGER PRIMARY KEY,
    tool_name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    subcategory TEXT,
    description TEXT,
    website TEXT,
    pricing_type TEXT NOT NULL CHECK(pricing_type IN ('Free', 'Freemium', 'Paid', 'Free Trial')),
    difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy', 'Medium', 'Hard')),
    platform TEXT,
    input_types TEXT,
    output_types TEXT,
    best_for TEXT,
    rating REAL CHECK(rating >= 0.0 AND rating <= 5.0),
    multimodal INTEGER DEFAULT 0 CHECK(multimodal IN (0, 1)),
    web_search INTEGER DEFAULT 0 CHECK(web_search IN (0, 1)),
    file_analysis INTEGER DEFAULT 0 CHECK(file_analysis IN (0, 1)),
    automation INTEGER DEFAULT 0 CHECK(automation IN (0, 1)),
    collaboration INTEGER DEFAULT 0 CHECK(collaboration IN (0, 1)),
    api_available INTEGER DEFAULT 0 CHECK(api_available IN (0, 1)),
    free_plan INTEGER DEFAULT 0 CHECK(free_plan IN (0, 1)),
    keywords TEXT,
    strengths TEXT,
    limitations TEXT,
    use_cases TEXT,
    search_text TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- --------------------------------------------------------------------
-- TABLE 4: TOOL FEATURES (Capabilities)
-- Normalized capability table populated from 0/1 capability flags
-- Preserves binary source values without invented ratings
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tool_features (
    feature_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_id INTEGER NOT NULL,
    feature_name TEXT NOT NULL,
    feature_score INTEGER NOT NULL DEFAULT 0 CHECK(feature_score IN (0, 1)),
    FOREIGN KEY (tool_id) REFERENCES ai_tools(tool_id) ON DELETE CASCADE,
    UNIQUE (tool_id, feature_name)
);

-- --------------------------------------------------------------------
-- TABLE 5: TASK CATEGORIES
-- Work task classification taxonomy loaded from data/task_categories.csv
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS task_categories (
    task_id INTEGER PRIMARY KEY,
    task_category TEXT NOT NULL UNIQUE,
    keywords TEXT,
    common_inputs TEXT,
    expected_outputs TEXT,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- --------------------------------------------------------------------
-- TABLE 6: TOOL TASK FIT
-- Knowledge prior mapping tool suitability to work tasks (0.0 to 1.0)
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tool_task_fit (
    fit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_id INTEGER NOT NULL,
    task_id INTEGER NOT NULL,
    fit_score REAL NOT NULL CHECK(fit_score >= 0.0 AND fit_score <= 5.0),
    FOREIGN KEY (tool_id) REFERENCES ai_tools(tool_id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES task_categories(task_id) ON DELETE CASCADE,
    UNIQUE (tool_id, task_id)
);

-- --------------------------------------------------------------------
-- TABLE 7: RECOMMENDATION SESSIONS
-- Tracks user recommendation requests for history and analytics
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendation_sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    task_description TEXT NOT NULL,
    detected_category TEXT,
    detected_keywords TEXT,
    detected_input_type TEXT,
    detected_output_type TEXT,
    free_only INTEGER DEFAULT 0 CHECK(free_only IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- --------------------------------------------------------------------
-- TABLE 8: RECOMMENDATION ITEMS
-- Explainable multi-factor scoring breakdowns for each recommendation
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendation_items (
    recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    tool_id INTEGER NOT NULL,
    rank INTEGER,
    match_score REAL,
    nlp_score REAL,
    capability_score REAL,
    task_fit_score REAL,
    preference_score REAL,
    rating_score REAL,
    input_output_score REAL,
    final_score REAL,
    explanation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES recommendation_sessions(session_id) ON DELETE CASCADE,
    FOREIGN KEY (tool_id) REFERENCES ai_tools(tool_id) ON DELETE CASCADE,
    UNIQUE (session_id, tool_id)
);

-- --------------------------------------------------------------------
-- TABLE 9: FEEDBACK
-- Captures user evaluation of tool recommendation accuracy
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    session_id INTEGER,
    tool_id INTEGER NOT NULL,
    rating INTEGER CHECK(rating IS NULL OR (rating >= 1 AND rating <= 5)),
    helpful INTEGER CHECK(helpful IS NULL OR helpful IN (0, 1)),
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL,
    FOREIGN KEY (session_id) REFERENCES recommendation_sessions(session_id) ON DELETE SET NULL,
    FOREIGN KEY (tool_id) REFERENCES ai_tools(tool_id) ON DELETE CASCADE
);

-- --------------------------------------------------------------------
-- TABLE 10: SAVED TOOLS
-- Bookmarked/saved tools by user with duplicate prevention
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS saved_tools (
    saved_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    tool_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (tool_id) REFERENCES ai_tools(tool_id) ON DELETE CASCADE,
    UNIQUE (user_id, tool_id)
);

-- --------------------------------------------------------------------
-- TABLE 11: DATASET VERSIONS
-- Version audit trail and dataset metadata records
-- --------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dataset_versions (
    version_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_name TEXT NOT NULL,
    version TEXT NOT NULL,
    row_count INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    description TEXT
);

-- ====================================================================
-- PERFORMANCE INDEXES
-- Indexing high-frequency query, join, and filter attributes
-- ====================================================================
CREATE INDEX IF NOT EXISTS idx_ai_tools_name ON ai_tools(tool_name);
CREATE INDEX IF NOT EXISTS idx_ai_tools_category ON ai_tools(category);
CREATE INDEX IF NOT EXISTS idx_ai_tools_pricing ON ai_tools(pricing_type);
CREATE INDEX IF NOT EXISTS idx_ai_tools_difficulty ON ai_tools(difficulty);

CREATE INDEX IF NOT EXISTS idx_task_categories_name ON task_categories(task_category);

CREATE INDEX IF NOT EXISTS idx_tool_features_tool_id ON tool_features(tool_id);
CREATE INDEX IF NOT EXISTS idx_tool_features_name ON tool_features(feature_name);

CREATE INDEX IF NOT EXISTS idx_tool_task_fit_tool_id ON tool_task_fit(tool_id);
CREATE INDEX IF NOT EXISTS idx_tool_task_fit_task_id ON tool_task_fit(task_id);

CREATE INDEX IF NOT EXISTS idx_rec_sessions_user_id ON recommendation_sessions(user_id);

CREATE INDEX IF NOT EXISTS idx_rec_items_session_id ON recommendation_items(session_id);
CREATE INDEX IF NOT EXISTS idx_rec_items_tool_id ON recommendation_items(tool_id);

CREATE INDEX IF NOT EXISTS idx_feedback_tool_id ON feedback(tool_id);
CREATE INDEX IF NOT EXISTS idx_feedback_user_id ON feedback(user_id);

CREATE INDEX IF NOT EXISTS idx_saved_tools_user_id ON saved_tools(user_id);
