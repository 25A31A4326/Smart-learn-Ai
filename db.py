import os
import json
import sqlite3
import secrets
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("SMARTLEARN_DB_PATH", os.path.join(BASE_DIR, "smartlearn.db"))
UPLOAD_ROOT = os.environ.get("SMARTLEARN_UPLOAD_DIR", os.path.join(BASE_DIR, "uploads"))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db() -> None:
    os.makedirs(UPLOAD_ROOT, exist_ok=True)
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            avatar_data TEXT,
            institution TEXT DEFAULT '',
            department TEXT DEFAULT '',
            year_of_study TEXT DEFAULT '',
            knowledge_level TEXT DEFAULT 'Intermediate',
            preferred_language TEXT DEFAULT 'English',
            preferred_method TEXT DEFAULT 'Practical Examples',
            daily_goal INTEGER DEFAULT 5,
            preferred_difficulty TEXT DEFAULT 'Adaptive',
            topics_of_interest TEXT DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS auth_tokens (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_user_id INTEGER,
            slug TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            category TEXT DEFAULT 'Computer Science',
            is_custom INTEGER DEFAULT 0,
            knowledge_level TEXT DEFAULT 'Beginner',
            status TEXT DEFAULT 'Knowledge Ready',
            status_message TEXT DEFAULT '',
            source_summary TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (owner_user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS user_subjects (
            user_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            added_at TEXT NOT NULL,
            PRIMARY KEY (user_id, subject_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            order_index INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            explanation TEXT DEFAULT '',
            key_concepts_json TEXT DEFAULT '[]',
            examples_json TEXT DEFAULT '[]',
            prerequisite_topic_id INTEGER,
            is_custom INTEGER DEFAULT 0,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (prerequisite_topic_id) REFERENCES topics(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS subject_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            file_ext TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            extraction_status TEXT NOT NULL,
            extracted_chars INTEGER DEFAULT 0,
            chunk_count INTEGER DEFAULT 0,
            error_message TEXT DEFAULT '',
            uploaded_at TEXT NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS document_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            document_id INTEGER,
            user_id INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            source_label TEXT NOT NULL,
            keywords_json TEXT DEFAULT '[]',
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (document_id) REFERENCES subject_documents(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            topic_id INTEGER NOT NULL,
            owner_user_id INTEGER,
            question_type TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            prompt TEXT NOT NULL,
            code_starter TEXT DEFAULT '',
            options_json TEXT DEFAULT '[]',
            correct_answer TEXT NOT NULL,
            rubric_keywords_json TEXT DEFAULT '[]',
            expected_output TEXT DEFAULT '',
            explanation TEXT NOT NULL,
            hints_json TEXT DEFAULT '[]',
            source_type TEXT DEFAULT 'verified_bank',
            source_ref TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE,
            FOREIGN KEY (owner_user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS topic_mastery (
            user_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            topic_id INTEGER NOT NULL,
            mastery_score REAL DEFAULT 0.0,
            attempts_count INTEGER DEFAULT 0,
            correct_count INTEGER DEFAULT 0,
            incorrect_count INTEGER DEFAULT 0,
            consecutive_misses INTEGER DEFAULT 0,
            avg_response_time_ms REAL DEFAULT 0.0,
            current_difficulty TEXT DEFAULT 'easy',
            is_gap_flagged INTEGER DEFAULT 0,
            last_practiced_at TEXT,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (user_id, topic_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS assessment_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject_id INTEGER,
            topic_id INTEGER,
            session_type TEXT NOT NULL,
            difficulty_mode TEXT DEFAULT 'Adaptive',
            target_count INTEGER NOT NULL,
            current_count INTEGER DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'in_progress',
            current_difficulty TEXT DEFAULT 'easy',
            score_percent REAL DEFAULT 0.0,
            report_json TEXT DEFAULT '{}',
            challenge_date TEXT,
            started_at TEXT NOT NULL,
            completed_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS question_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            user_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            topic_id INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            user_answer TEXT NOT NULL,
            is_correct INTEGER NOT NULL,
            score REAL NOT NULL,
            difficulty TEXT NOT NULL,
            question_type TEXT NOT NULL,
            response_time_ms INTEGER DEFAULT 0,
            hint_used_count INTEGER DEFAULT 0,
            selection_reason TEXT DEFAULT '',
            ai_feedback_json TEXT DEFAULT '{}',
            attempted_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES assessment_sessions(id) ON DELETE SET NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE,
            FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject_id INTEGER,
            topic_id INTEGER,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            priority TEXT DEFAULT 'medium',
            reason_type TEXT DEFAULT 'knowledge_gap',
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
            FOREIGN KEY (topic_id) REFERENCES topics(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            notif_type TEXT DEFAULT 'insight',
            is_read INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chat_conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT 'New Chat',
            provider_id TEXT DEFAULT '',
            model_name TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            provider_id TEXT DEFAULT '',
            model_name TEXT DEFAULT '',
            attachments_json TEXT DEFAULT '[]',
            status TEXT DEFAULT 'complete',
            created_at TEXT NOT NULL,
            FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chat_attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            file_ext TEXT NOT NULL,
            mime_type TEXT DEFAULT '',
            file_size INTEGER NOT NULL,
            is_image INTEGER DEFAULT 0,
            extracted_text TEXT DEFAULT '',
            extraction_status TEXT NOT NULL,
            error_message TEXT DEFAULT '',
            uploaded_at TEXT NOT NULL,
            FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS chat_attachment_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attachment_id INTEGER NOT NULL,
            conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            source_label TEXT NOT NULL,
            FOREIGN KEY (attachment_id) REFERENCES chat_attachments(id) ON DELETE CASCADE,
            FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS ai_provider_configs (
            provider_id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            api_key_secret TEXT DEFAULT '',
            base_url TEXT DEFAULT '',
            default_model TEXT DEFAULT '',
            available_models_json TEXT DEFAULT '[]',
            enabled INTEGER DEFAULT 1,
            is_default INTEGER DEFAULT 0,
            last_status TEXT DEFAULT 'Not Configured',
            last_message TEXT DEFAULT '',
            last_latency_ms INTEGER DEFAULT 0,
            last_tested_at TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_shares (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            share_token TEXT UNIQUE NOT NULL,
            conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            snapshot_json TEXT NOT NULL,
            revoked INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS coding_problems (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            description TEXT NOT NULL,
            examples_json TEXT DEFAULT '[]',
            constraints_json TEXT DEFAULT '[]',
            starter_code_json TEXT DEFAULT '{}',
            solution_code_json TEXT DEFAULT '{}',
            approach TEXT DEFAULT '',
            step_by_step_json TEXT DEFAULT '[]',
            algorithm TEXT DEFAULT '',
            time_complexity TEXT DEFAULT '',
            space_complexity TEXT DEFAULT '',
            common_mistakes_json TEXT DEFAULT '[]',
            hints_json TEXT DEFAULT '[]',
            math_spec_json TEXT DEFAULT '{}',
            test_cases_json TEXT DEFAULT '[]',
            supported_languages_json TEXT DEFAULT '["python","java","c","cpp","javascript"]',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS coding_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            problem_id INTEGER NOT NULL,
            language TEXT NOT NULL,
            code TEXT NOT NULL,
            mode TEXT NOT NULL DEFAULT 'submit',
            execution_status TEXT NOT NULL,
            error_category TEXT DEFAULT '',
            passed_count INTEGER DEFAULT 0,
            total_count INTEGER DEFAULT 0,
            syntax_error_count INTEGER DEFAULT 0,
            execution_time_ms REAL DEFAULT 0.0,
            stdout TEXT DEFAULT '',
            stderr TEXT DEFAULT '',
            errors_json TEXT DEFAULT '[]',
            test_results_json TEXT DEFAULT '[]',
            review_json TEXT DEFAULT '{}',
            math_verification_json TEXT DEFAULT '{}',
            is_solved INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (problem_id) REFERENCES coding_problems(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS coding_bookmarks (
            user_id INTEGER NOT NULL,
            problem_id INTEGER NOT NULL,
            is_saved INTEGER DEFAULT 0,
            is_bookmarked INTEGER DEFAULT 0,
            last_viewed_at TEXT DEFAULT '',
            PRIMARY KEY (user_id, problem_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (problem_id) REFERENCES coding_problems(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_attempts_user_time ON question_attempts(user_id, attempted_at);
        CREATE INDEX IF NOT EXISTS idx_attempts_user_topic ON question_attempts(user_id, topic_id);
        CREATE INDEX IF NOT EXISTS idx_questions_subject_topic ON questions(subject_id, topic_id, difficulty);
        CREATE INDEX IF NOT EXISTS idx_chunks_subject ON document_chunks(subject_id, user_id);
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON assessment_sessions(user_id, started_at);
        CREATE INDEX IF NOT EXISTS idx_chat_conv_user ON chat_conversations(user_id, updated_at);
        CREATE INDEX IF NOT EXISTS idx_chat_msg_conv ON chat_messages(conversation_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_chat_att_conv ON chat_attachments(conversation_id, user_id);
        CREATE INDEX IF NOT EXISTS idx_chat_shares_token ON chat_shares(share_token);
        CREATE INDEX IF NOT EXISTS idx_coding_sub_user ON coding_submissions(user_id, created_at);
        CREATE INDEX IF NOT EXISTS idx_coding_sub_prob ON coding_submissions(user_id, problem_id, language);
        """
    )

    # Safe column migrations for existing databases
    user_cols = {
        r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
    }
    if "username" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT DEFAULT ''")
    # Ensure existing seeded demo student has username 'rahul'
    conn.execute(
        "UPDATE users SET username = 'rahul' WHERE email = 'rahul@smartlearn.ai' AND (username IS NULL OR username = '')"
    )
    # Backfill empty usernames for any other existing accounts from email local-part
    empties = conn.execute("SELECT id, email FROM users WHERE username IS NULL OR username = ''").fetchall()
    for row in empties:
        base = row["email"].split("@")[0].lower()
        cand = base
        suffix = 1
        while conn.execute("SELECT 1 FROM users WHERE lower(username) = ? AND id != ?", (cand, row["id"])).fetchone():
            suffix += 1
            cand = f"{base}{suffix}"
        conn.execute("UPDATE users SET username = ? WHERE id = ?", (cand, row["id"]))

    existing_cols = {
        r["name"] for r in conn.execute("PRAGMA table_info(ai_provider_configs)").fetchall()
    }
    migrations = {
        "last_status": "TEXT DEFAULT 'Not Configured'",
        "last_message": "TEXT DEFAULT ''",
        "last_latency_ms": "INTEGER DEFAULT 0",
        "last_tested_at": "TEXT DEFAULT ''",
    }
    for col, col_def in migrations.items():
        if col not in existing_cols:
            conn.execute(f"ALTER TABLE ai_provider_configs ADD COLUMN {col} {col_def}")

    conn.commit()
    conn.close()


def create_auth_token(conn: sqlite3.Connection, user_id: int, days: int = 30) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=days)
    conn.execute(
        "INSERT INTO auth_tokens (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now.isoformat(), expires.isoformat()),
    )
    return token


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def safe_json_loads(raw: str, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default
