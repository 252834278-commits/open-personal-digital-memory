-- OPDM memory schema 0.2.0.
-- Initialize only a new or empty database. Never run against a populated user database.
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS memory_records (
    memory_id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    subcategory TEXT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    memory_type TEXT NOT NULL CHECK (memory_type IN ('confirmed_fact','personal_opinion','ai_observation','needs_confirmation')),
    source_type TEXT NOT NULL CHECK (source_type IN ('interview','weibo','wechat_moments','document','user_correction','other')),
    source_ref TEXT,
    source_context TEXT,
    event_date_start TEXT,
    event_date_end TEXT,
    recorded_at TEXT NOT NULL,
    last_confirmed_at TEXT,
    valid_from TEXT,
    valid_until TEXT,
    status TEXT NOT NULL DEFAULT 'pending_review' CHECK (status IN ('pending_review','confirmed','superseded','rejected','needs_clarification')),
    is_current INTEGER NOT NULL DEFAULT 1 CHECK (is_current IN (0,1)),
    privacy_level TEXT NOT NULL DEFAULT 'private' CHECK (privacy_level IN ('normal','private','sensitive')),
    confidence REAL CHECK (confidence >= 0 AND confidence <= 1),
    supersedes_memory_id TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (supersedes_memory_id) REFERENCES memory_records(memory_id)
);
CREATE INDEX IF NOT EXISTS idx_memory_category ON memory_records(category);
CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_records(memory_type);
CREATE INDEX IF NOT EXISTS idx_memory_status ON memory_records(status);
CREATE INDEX IF NOT EXISTS idx_memory_event_dates ON memory_records(event_date_start,event_date_end);
CREATE INDEX IF NOT EXISTS idx_memory_current ON memory_records(is_current);

CREATE TABLE IF NOT EXISTS sources (
    source_id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_uri TEXT,
    collected_at TEXT NOT NULL,
    collection_method TEXT,
    processing_location TEXT CHECK (processing_location IN ('local','cloud','unknown')),
    notes TEXT
);
CREATE TABLE IF NOT EXISTS people (
    person_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    relationship_type TEXT,
    notes TEXT,
    privacy_level TEXT NOT NULL DEFAULT 'private',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS memory_people (
    memory_id TEXT NOT NULL,
    person_id TEXT NOT NULL,
    role_in_memory TEXT,
    PRIMARY KEY (memory_id,person_id,role_in_memory),
    FOREIGN KEY (memory_id) REFERENCES memory_records(memory_id) ON DELETE CASCADE,
    FOREIGN KEY (person_id) REFERENCES people(person_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS life_events (
    event_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    start_date TEXT,
    end_date TEXT,
    date_precision TEXT NOT NULL DEFAULT 'unknown' CHECK (date_precision IN ('exact_day','month','year','life_stage','unknown')),
    location_text TEXT,
    status TEXT NOT NULL DEFAULT 'pending_review' CHECK (status IN ('pending_review','confirmed','needs_clarification')),
    source_ref TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS event_memories (
    event_id TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    PRIMARY KEY (event_id,memory_id),
    FOREIGN KEY (event_id) REFERENCES life_events(event_id) ON DELETE CASCADE,
    FOREIGN KEY (memory_id) REFERENCES memory_records(memory_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS media_assets (
    media_id TEXT PRIMARY KEY,
    source_id TEXT,
    source_post_id TEXT,
    original_url TEXT,
    local_path TEXT,
    media_type TEXT,
    download_status TEXT NOT NULL DEFAULT 'not_downloaded' CHECK (download_status IN ('not_downloaded','downloaded','failed','not_authorized')),
    checksum_sha256 TEXT,
    notes TEXT,
    FOREIGN KEY (source_id) REFERENCES sources(source_id)
);
CREATE TABLE IF NOT EXISTS change_log (
    change_id INTEGER PRIMARY KEY AUTOINCREMENT,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    old_value_json TEXT,
    new_value_json TEXT,
    reason TEXT
);
CREATE TABLE IF NOT EXISTS schema_version (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT OR IGNORE INTO schema_version(version) VALUES ('0.2.0');
