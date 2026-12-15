HISTORY_SCHEMA = """
CREATE TABLE games (
    game_id TEXT PRIMARY KEY,
    identifier_hash TEXT NULL,
    build INTEGER NULL,
    participants_fingerprint TEXT NULL,
    UNIQUE (identifier_hash, build, participants_fingerprint)
);
CREATE TABLE recordings (
    sha TEXT PRIMARY KEY,
    match_id TEXT NOT NULL UNIQUE,
    game_id TEXT NOT NULL REFERENCES games (game_id),
    player INTEGER NULL,
    played_at TEXT NULL,
    played_at_source TEXT NULL CHECK (played_at_source = 'file_name'),
    imported_at TEXT NOT NULL,
    analysis_signature TEXT NULL,
    summary_json TEXT NULL,
    identity_version INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX recordings_game ON recordings (game_id);
CREATE TABLE external_refs (
    game_id TEXT NOT NULL REFERENCES games (game_id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    external_id TEXT NOT NULL,
    PRIMARY KEY (game_id, provider, external_id)
);
ALTER TABLE jobs ADD COLUMN played_at TEXT NULL;
ALTER TABLE jobs ADD COLUMN identity_only INTEGER NOT NULL DEFAULT 0;
CREATE TABLE engine_results_history AS SELECT * FROM engine_results WHERE 0;
CREATE INDEX engine_results_history_match ON engine_results_history (match_id, engine);
CREATE TRIGGER archive_engine_result BEFORE UPDATE ON engine_results
WHEN OLD.engine_version IS NOT NEW.engine_version OR OLD.configuration IS NOT NEW.configuration
    OR OLD.payload_version IS NOT NEW.payload_version OR OLD.build IS NOT NEW.build
    OR OLD.save_version IS NOT NEW.save_version OR OLD.catalog_id IS NOT NEW.catalog_id
    OR OLD.status IS NOT NEW.status OR OLD.reason IS NOT NEW.reason OR OLD.start IS NOT NEW.start
BEGIN
    INSERT INTO engine_results_history
        SELECT * FROM engine_results WHERE match_id = OLD.match_id AND engine = OLD.engine;
END;
"""
