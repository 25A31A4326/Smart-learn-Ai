"""
SmartLearn AI — Flask REST API Backend
Intelligent Diagnostic Question Selection for Personalised Learning
"""

import os
import re
import json
import uuid
from datetime import datetime, timezone
from functools import wraps

from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS
from werkzeug.utils import secure_filename

# Optional .env loader without requiring python-dotenv
def _load_dotenv_simple():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass


_load_dotenv_simple()

from db import (
    init_db,
    get_conn,
    utc_now_iso,
    create_auth_token,
    hash_password,
    verify_password,
    safe_json_loads,
    UPLOAD_ROOT,
)
from seed import ensure_seeded
from coding_bank import CODING_CATEGORIES, CODING_LANGUAGES, seed_coding_problems
from code_executor import detect_runtimes, execute_student_code
from math_verifier import verify_calculation
from adaptive_engine import (
    evaluate_answer,
    update_mastery_state,
    select_next_adaptive_question,
    build_session_report,
    compute_learning_path_for_subject,
    compute_predictions_and_analytics,
    generate_daily_insight,
)
from rag_engine import (
    ALLOWED_EXTENSIONS,
    get_ai_status,
    rebuild_custom_subject_knowledge,
    generate_answer_feedback,
    retrieve_relevant_chunks,
)
from ai_providers import (
    CHAT_ALLOWED_EXTS,
    CHAT_ALLOWED_IMAGE_EXTS,
    MAX_CHAT_FILE_BYTES,
    MIME_BY_EXT,
    _load_image_b64,
    build_personalized_system_prompt,
    chunk_chat_text,
    extract_chat_file,
    list_providers_public,
    retrieve_chat_context,
    stream_chat_with_fallback,
    test_provider_connection,
    upsert_provider_config,
)

CHAT_UPLOAD_ROOT = os.path.join(UPLOAD_ROOT, "chat")
os.makedirs(CHAT_UPLOAD_ROOT, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB upload cap
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "smartlearn-dev-secret-change-in-prod")

cors_origins = [
    o.strip()
    for o in os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
    ).split(",")
    if o.strip()
]
CORS(app, resources={r"/api/*": {"origins": cors_origins or "*"}}, supports_credentials=False)

init_db()
ensure_seeded()
with get_conn() as _seed_conn:
    seed_coding_problems(_seed_conn)


def _serialize_user(row) -> dict:
    username_val = ""
    try:
        username_val = row["username"] or ""
    except Exception:
        username_val = ""
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "username": username_val,
        "email": row["email"],
        "avatar_data": row["avatar_data"],
        "institution": row["institution"] or "",
        "department": row["department"] or "",
        "year_of_study": row["year_of_study"] or "",
        "knowledge_level": row["knowledge_level"] or "Intermediate",
        "preferred_language": row["preferred_language"] or "English",
        "preferred_method": row["preferred_method"] or "Practical Examples",
        "daily_goal": int(row["daily_goal"] or 5),
        "preferred_difficulty": row["preferred_difficulty"] or "Adaptive",
        "topics_of_interest": safe_json_loads(row["topics_of_interest"], []),
        "created_at": row["created_at"],
    }


def _get_current_user(conn):
    """
    Authenticates via Bearer token. For seamless out-of-the-box demo experience,
    explicit `/api/auth/demo` issues a real token for Rahul; protected calls with
    an invalid token return 401.
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token:
            row = conn.execute(
                """
                SELECT u.* FROM auth_tokens t
                JOIN users u ON u.id = t.user_id
                WHERE t.token = ? AND t.expires_at > ?
                """,
                (token, utc_now_iso()),
            ).fetchone()
            return row
    return None


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        conn = get_conn()
        try:
            user = _get_current_user(conn)
            if not user:
                return jsonify({"error": "Authentication required"}), 401
            return fn(conn, user, *args, **kwargs)
        finally:
            conn.close()
    return wrapper


# ───────────────────────────── Health & AI Status ─────────────────────────────

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "SmartLearn AI API", "ai": get_ai_status()})


# ───────────────────────────── Authentication ─────────────────────────────

@app.route("/api/auth/demo", methods=["POST"])
def auth_demo():
    conn = get_conn()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", ("rahul@smartlearn.ai",)).fetchone()
        if not user:
            ensure_seeded()
            user = conn.execute("SELECT * FROM users WHERE email = ?", ("rahul@smartlearn.ai",)).fetchone()
        token = create_auth_token(conn, user["id"])
        conn.commit()
        return jsonify({"token": token, "user": _serialize_user(user), "ai_status": get_ai_status()})
    finally:
        conn.close()


@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    raw_username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""
    if not full_name or not email or len(password) < 6:
        return jsonify({"error": "Full name, valid email, and password (6+ chars) are required."}), 400
    username = re.sub(r"[^a-z0-9._-]", "", raw_username or email.split("@")[0])[:32] or f"student{uuid.uuid4().hex[:5]}"

    conn = get_conn()
    try:
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            return jsonify({"error": "An account with this email already exists."}), 409
        if raw_username and conn.execute("SELECT id FROM users WHERE lower(username) = ?", (username,)).fetchone():
            return jsonify({"error": "That username is already taken."}), 409
        # Ensure auto-derived username is unique
        base_u = username
        sfx = 1
        while conn.execute("SELECT id FROM users WHERE lower(username) = ?", (username,)).fetchone():
            sfx += 1
            username = f"{base_u}{sfx}"
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO users (
                full_name, username, email, password_hash, institution, department, year_of_study,
                knowledge_level, preferred_language, preferred_method, daily_goal,
                preferred_difficulty, topics_of_interest, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'English', 'Practical Examples', 5, 'Adaptive', '[]', ?, ?)
            """,
            (
                full_name,
                username,
                email,
                hash_password(password),
                (data.get("institution") or "").strip(),
                (data.get("department") or "").strip(),
                (data.get("year_of_study") or "").strip(),
                data.get("knowledge_level") or "Beginner",
                now,
                now,
            ),
        )
        user_id = cur.lastrowid
        # Auto-enroll in Python so new students can begin quickly
        py = conn.execute("SELECT id FROM subjects WHERE slug = 'python' AND is_custom = 0").fetchone()
        if py:
            conn.execute("INSERT OR IGNORE INTO user_subjects (user_id, subject_id, added_at) VALUES (?, ?, ?)", (user_id, py["id"], now))
        token = create_auth_token(conn, user_id)
        conn.execute(
            "INSERT INTO notifications (user_id, title, message, notif_type, is_read, created_at) VALUES (?, ?, ?, 'insight', 0, ?)",
            (user_id, "Welcome to SmartLearn AI", "Take your first diagnostic assessment to build your personalised knowledge profile.", now),
        )
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return jsonify({"token": token, "user": _serialize_user(user), "ai_status": get_ai_status()}), 201
    finally:
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("identifier") or data.get("email") or data.get("username") or "").strip().lower()
    password = data.get("password") or ""
    if not identifier or not password:
        return jsonify({"error": "Please enter both your email/username and password."}), 400
    conn = get_conn()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE lower(email) = ? OR lower(username) = ?",
            (identifier, identifier),
        ).fetchone()
        if not user or not verify_password(user["password_hash"], password):
            return jsonify({"error": "Invalid email/username or password."}), 401
        token = create_auth_token(conn, user["id"])
        conn.commit()
        return jsonify({"token": token, "user": _serialize_user(user), "ai_status": get_ai_status()})
    finally:
        conn.close()


@app.route("/api/auth/logout", methods=["POST"])
@require_auth
def auth_logout(conn, user):
    auth_header = request.headers.get("Authorization", "")
    token = auth_header[7:].strip()
    conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
    conn.commit()
    return jsonify({"ok": True})


@app.route("/api/auth/me", methods=["GET"])
@require_auth
def auth_me(conn, user):
    return jsonify({"user": _serialize_user(user), "ai_status": get_ai_status()})


# ───────────────────────────── Dashboard ─────────────────────────────

@app.route("/api/dashboard", methods=["GET"])
@require_auth
def get_dashboard(conn, user):
    analytics = compute_predictions_and_analytics(conn, user["id"])
    insight = generate_daily_insight(conn, user["id"])
    unread_count = conn.execute(
        "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND is_read = 0",
        (user["id"],),
    ).fetchone()["c"]
    actual = analytics["actual_metrics"]

    # Compute real per-subject mastery for Graph 2 (Subject Mastery)
    subj_rows = conn.execute(
        """
        SELECT s.name AS subject_name,
               ROUND(AVG(tm.mastery_score), 1) AS mastery_score,
               SUM(tm.attempts_count) AS attempts_count
        FROM topic_mastery tm
        JOIN subjects s ON s.id = tm.subject_id
        WHERE tm.user_id = ? AND tm.attempts_count > 0
        GROUP BY tm.subject_id, s.name
        ORDER BY mastery_score DESC
        """,
        (user["id"],),
    ).fetchall()
    subject_mastery = [
        {
            "subject": r["subject_name"],
            "mastery": round(float(r["mastery_score"] or 0), 1),
            "attempts": int(r["attempts_count"] or 0),
        }
        for r in subj_rows
    ]

    return jsonify(
        {
            "first_name": user["full_name"].split()[0],
            "insight": insight,
            "progress": {
                "overall_learning_progress": actual["overall_learning_progress"],
                "questions_completed": actual["total_questions_attempted"],
                "accuracy_percentage": actual["overall_accuracy"],
            },
            "graphs": {
                "learning_progress_trend": analytics.get("performance_trends", []),
                "subject_mastery": subject_mastery,
            },
            "unread_notifications": unread_count,
            "ai_status": get_ai_status(),
        }
    )


# ───────────────────────────── Notifications ─────────────────────────────

@app.route("/api/notifications", methods=["GET"])
@require_auth
def list_notifications(conn, user):
    rows = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 20",
        (user["id"],),
    ).fetchall()
    return jsonify(
        {
            "notifications": [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "message": r["message"],
                    "notif_type": r["notif_type"],
                    "is_read": bool(r["is_read"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        }
    )


@app.route("/api/notifications/read-all", methods=["POST"])
@require_auth
def read_all_notifications(conn, user):
    conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
    conn.commit()
    return jsonify({"ok": True})


# ───────────────────────────── Profile & Analytics ─────────────────────────────

@app.route("/api/profile", methods=["GET"])
@require_auth
def get_profile(conn, user):
    analytics = compute_predictions_and_analytics(conn, user["id"])
    enrolled_rows = conn.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id) AS topic_count,
               (SELECT COUNT(*) FROM subject_documents d WHERE d.subject_id = s.id AND d.user_id = ?) AS document_count,
               (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)) AS question_count
        FROM subjects s
        JOIN user_subjects us ON us.subject_id = s.id
        WHERE us.user_id = ?
        ORDER BY s.is_custom ASC, s.name ASC
        """,
        (user["id"], user["id"], user["id"]),
    ).fetchall()

    sessions = conn.execute(
        """
        SELECT a.id, a.session_type, a.score_percent, a.target_count, a.current_count,
               a.status, a.started_at, a.completed_at,
               s.name AS subject_name, t.name AS topic_name
        FROM assessment_sessions a
        LEFT JOIN subjects s ON s.id = a.subject_id
        LEFT JOIN topics t ON t.id = a.topic_id
        WHERE a.user_id = ?
        ORDER BY a.id DESC LIMIT 15
        """,
        (user["id"],),
    ).fetchall()

    return jsonify(
        {
            "user": _serialize_user(user),
            "enrolled_subjects": [_serialize_subject_row(r, enrolled=True) for r in enrolled_rows],
            "knowledge_profile": {
                "knowledge_level": user["knowledge_level"],
                "strong_topics": analytics["strong_topics"],
                "weak_topics": analytics["weak_topics"],
                "topic_profiles": analytics["topic_profiles"],
                "retention_alerts": analytics["retention_alerts"],
                "assessment_history": [dict(r) for r in sessions],
            },
            "analytics": analytics,
            "ai_status": get_ai_status(),
        }
    )


@app.route("/api/profile", methods=["PUT"])
@require_auth
def update_profile(conn, user):
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") if data.get("full_name") is not None else user["full_name"]).strip()
    email = (data.get("email") if data.get("email") is not None else user["email"]).strip().lower()
    if not full_name or not email:
        return jsonify({"error": "Full name and email are required."}), 400

    # Ensure email uniqueness if changed
    if email != user["email"]:
        clash = conn.execute("SELECT id FROM users WHERE email = ? AND id != ?", (email, user["id"])).fetchone()
        if clash:
            return jsonify({"error": "Email address is already in use."}), 409

    avatar = data.get("avatar_data", user["avatar_data"])
    if avatar and len(str(avatar)) > 1_500_000:
        return jsonify({"error": "Profile image is too large (max ~1MB)."}), 400

    interests = data.get("topics_of_interest", safe_json_loads(user["topics_of_interest"], []))
    if isinstance(interests, str):
        interests = [x.strip() for x in interests.split(",") if x.strip()]

    daily_goal = int(data.get("daily_goal", user["daily_goal"] or 5))
    daily_goal = max(1, min(30, daily_goal))

    conn.execute(
        """
        UPDATE users
        SET full_name = ?, email = ?, avatar_data = ?, institution = ?, department = ?,
            year_of_study = ?, knowledge_level = ?, preferred_language = ?, preferred_method = ?,
            daily_goal = ?, preferred_difficulty = ?, topics_of_interest = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            full_name,
            email,
            avatar,
            (data.get("institution") if data.get("institution") is not None else user["institution"]).strip(),
            (data.get("department") if data.get("department") is not None else user["department"]).strip(),
            (data.get("year_of_study") if data.get("year_of_study") is not None else user["year_of_study"]).strip(),
            data.get("knowledge_level") or user["knowledge_level"],
            data.get("preferred_language") or user["preferred_language"],
            data.get("preferred_method") or user["preferred_method"],
            daily_goal,
            data.get("preferred_difficulty") or user["preferred_difficulty"],
            json.dumps(interests),
            utc_now_iso(),
            user["id"],
        ),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    return jsonify({"user": _serialize_user(updated)})


# ───────────────────────────── Subjects & Custom Onboarding ─────────────────────────────

def _serialize_subject_row(r, enrolled=False) -> dict:
    keys = r.keys()
    return {
        "id": r["id"],
        "slug": r["slug"],
        "name": r["name"],
        "description": r["description"] or "",
        "category": r["category"] if "category" in keys else "Computer Science",
        "is_custom": bool(r["is_custom"]),
        "knowledge_level": r["knowledge_level"] or "Beginner",
        "status": r["status"],
        "status_message": r["status_message"] or "",
        "source_summary": r["source_summary"] or "",
        "topic_count": int(r["topic_count"]) if "topic_count" in keys else 0,
        "document_count": int(r["document_count"]) if "document_count" in keys else 0,
        "question_count": int(r["question_count"]) if "question_count" in keys else 0,
        "enrolled": enrolled,
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


@app.route("/api/subjects", methods=["GET"])
@require_auth
def list_subjects(conn, user):
    enrolled_ids = {
        r["subject_id"]
        for r in conn.execute("SELECT subject_id FROM user_subjects WHERE user_id = ?", (user["id"],)).fetchall()
    }
    rows = conn.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id) AS topic_count,
               (SELECT COUNT(*) FROM subject_documents d WHERE d.subject_id = s.id AND d.user_id = ?) AS document_count,
               (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)) AS question_count
        FROM subjects s
        WHERE s.is_custom = 0 OR s.owner_user_id = ?
        ORDER BY s.is_custom ASC, s.name ASC
        """,
        (user["id"], user["id"], user["id"]),
    ).fetchall()

    subjects = [_serialize_subject_row(r, enrolled=(r["id"] in enrolled_ids)) for r in rows]
    return jsonify(
        {
            "built_in": [s for s in subjects if not s["is_custom"]],
            "custom": [s for s in subjects if s["is_custom"]],
            "enrolled": [s for s in subjects if s["enrolled"]],
        }
    )


@app.route("/api/subjects/enroll", methods=["POST"])
@require_auth
def set_enrolled_subjects(conn, user):
    data = request.get_json(silent=True) or {}
    subject_ids = data.get("subject_ids")
    if not isinstance(subject_ids, list):
        return jsonify({"error": "subject_ids list required"}), 400
    now = utc_now_iso()
    # Keep custom subjects owned by the user enrolled unless explicitly unchecked
    allowed_ids = {
        r["id"]
        for r in conn.execute(
            "SELECT id FROM subjects WHERE is_custom = 0 OR owner_user_id = ?",
            (user["id"],),
        ).fetchall()
    }
    desired = [int(x) for x in subject_ids if int(x) in allowed_ids]
    conn.execute("DELETE FROM user_subjects WHERE user_id = ?", (user["id"],))
    for sid in desired:
        conn.execute(
            "INSERT OR IGNORE INTO user_subjects (user_id, subject_id, added_at) VALUES (?, ?, ?)",
            (user["id"], sid, now),
        )
    conn.commit()
    return jsonify({"enrolled_subject_ids": desired})


@app.route("/api/subjects/toggle", methods=["POST"])
@require_auth
def toggle_subject_enrollment(conn, user):
    data = request.get_json(silent=True) or {}
    subject_id = int(data.get("subject_id") or 0)
    subj = conn.execute(
        "SELECT id FROM subjects WHERE id = ? AND (is_custom = 0 OR owner_user_id = ?)",
        (subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Subject not found"}), 404
    existing = conn.execute(
        "SELECT 1 FROM user_subjects WHERE user_id = ? AND subject_id = ?",
        (user["id"], subject_id),
    ).fetchone()
    if existing:
        conn.execute("DELETE FROM user_subjects WHERE user_id = ? AND subject_id = ?", (user["id"], subject_id))
        enrolled = False
    else:
        conn.execute("INSERT INTO user_subjects (user_id, subject_id, added_at) VALUES (?, ?, ?)", (user["id"], subject_id, utc_now_iso()))
        enrolled = True
    conn.commit()
    return jsonify({"subject_id": subject_id, "enrolled": enrolled})


@app.route("/api/subjects/custom", methods=["POST"])
@require_auth
def create_custom_subject(conn, user):
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    topics_raw = data.get("topics") or ""
    knowledge_level = data.get("knowledge_level") or "Beginner"
    if not name:
        return jsonify({"error": "Subject name is required."}), 400

    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + "-" + uuid.uuid4().hex[:6]
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO subjects (
            owner_user_id, slug, name, description, category, is_custom,
            knowledge_level, status, status_message, source_summary, created_at, updated_at
        ) VALUES (?, ?, ?, ?, 'Custom Subject', 1, ?, 'Processing', 'Preparing subject knowledge base...', '', ?, ?)
        """,
        (user["id"], slug, name, description, knowledge_level, now, now),
    )
    subject_id = cur.lastrowid

    # Auto-enroll creator
    conn.execute("INSERT INTO user_subjects (user_id, subject_id, added_at) VALUES (?, ?, ?)", (user["id"], subject_id, now))

    # Parse topics list (accepts newline/comma separated string or list)
    topic_names = []
    if isinstance(topics_raw, list):
        topic_names = [str(x).strip() for x in topics_raw if str(x).strip()]
    else:
        topic_names = [x.strip() for x in re.split(r"[\n,;]+", str(topics_raw)) if x.strip()]

    prev_id = None
    for idx, tname in enumerate(topic_names[:15]):
        t_cur = conn.execute(
            """
            INSERT INTO topics (
                subject_id, order_index, name, description, explanation,
                key_concepts_json, examples_json, prerequisite_topic_id, is_custom
            ) VALUES (?, ?, ?, ?, '', '[]', '[]', ?, 1)
            """,
            (subject_id, idx + 1, tname, f"Custom topic under {name}.", prev_id),
        )
        prev_id = t_cur.lastrowid

    conn.commit()
    result = rebuild_custom_subject_knowledge(conn, subject_id, user["id"])
    subj_row = conn.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id) AS topic_count,
               (SELECT COUNT(*) FROM subject_documents d WHERE d.subject_id = s.id AND d.user_id = ?) AS document_count,
               (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id AND q.owner_user_id = ?) AS question_count
        FROM subjects s WHERE s.id = ?
        """,
        (user["id"], user["id"], subject_id),
    ).fetchone()
    return jsonify({"subject": _serialize_subject_row(subj_row, enrolled=True), "processing": result}), 201


@app.route("/api/subjects/custom/<int:subject_id>", methods=["GET"])
@require_auth
def get_custom_subject(conn, user, subject_id):
    subj = conn.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id) AS topic_count,
               (SELECT COUNT(*) FROM subject_documents d WHERE d.subject_id = s.id AND d.user_id = ?) AS document_count,
               (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id AND q.owner_user_id = ?) AS question_count
        FROM subjects s
        WHERE s.id = ? AND s.owner_user_id = ? AND s.is_custom = 1
        """,
        (user["id"], user["id"], subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Custom subject not found"}), 404
    docs = conn.execute(
        "SELECT id, original_filename, file_ext, file_size, extraction_status, extracted_chars, chunk_count, error_message, uploaded_at FROM subject_documents WHERE subject_id = ? AND user_id = ? ORDER BY id DESC",
        (subject_id, user["id"]),
    ).fetchall()
    topics = conn.execute("SELECT id, name, order_index FROM topics WHERE subject_id = ? ORDER BY order_index ASC", (subject_id,)).fetchall()
    return jsonify(
        {
            "subject": _serialize_subject_row(subj, enrolled=True),
            "documents": [dict(d) for d in docs],
            "topics": [dict(t) for t in topics],
        }
    )


@app.route("/api/subjects/custom/<int:subject_id>", methods=["PUT"])
@require_auth
def update_custom_subject(conn, user, subject_id):
    subj = conn.execute(
        "SELECT * FROM subjects WHERE id = ? AND owner_user_id = ? AND is_custom = 1",
        (subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Custom subject not found"}), 404
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or subj["name"]).strip()
    description = (data.get("description") if data.get("description") is not None else subj["description"]).strip()
    level = data.get("knowledge_level") or subj["knowledge_level"]
    conn.execute(
        "UPDATE subjects SET name = ?, description = ?, knowledge_level = ?, status = 'Processing', updated_at = ? WHERE id = ?",
        (name, description, level, utc_now_iso(), subject_id),
    )
    if "topics" in data:
        topics_raw = data.get("topics") or ""
        topic_names = [x.strip() for x in re.split(r"[\n,;]+", str(topics_raw)) if x.strip()]
        existing_names = {r["name"].lower() for r in conn.execute("SELECT name FROM topics WHERE subject_id = ?", (subject_id,)).fetchall()}
        max_ord = conn.execute("SELECT COALESCE(MAX(order_index), 0) AS m FROM topics WHERE subject_id = ?", (subject_id,)).fetchone()["m"]
        for tname in topic_names:
            if tname.lower() not in existing_names:
                max_ord += 1
                conn.execute(
                    "INSERT INTO topics (subject_id, order_index, name, description, is_custom) VALUES (?, ?, ?, ?, 1)",
                    (subject_id, max_ord, tname, f"Custom topic under {name}."),
                )
    conn.commit()
    result = rebuild_custom_subject_knowledge(conn, subject_id, user["id"])
    return jsonify({"ok": True, "processing": result})


@app.route("/api/subjects/custom/<int:subject_id>", methods=["DELETE"])
@require_auth
def delete_custom_subject(conn, user, subject_id):
    subj = conn.execute(
        "SELECT id FROM subjects WHERE id = ? AND owner_user_id = ? AND is_custom = 1",
        (subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Custom subject not found"}), 404
    conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    conn.commit()
    # Best effort cleanup of uploaded files
    import shutil
    subj_dir = os.path.join(UPLOAD_ROOT, str(user["id"]), str(subject_id))
    if os.path.isdir(subj_dir):
        shutil.rmtree(subj_dir, ignore_errors=True)
    return jsonify({"ok": True})


@app.route("/api/subjects/custom/<int:subject_id>/documents", methods=["POST"])
@require_auth
def upload_custom_subject_documents(conn, user, subject_id):
    subj = conn.execute(
        "SELECT * FROM subjects WHERE id = ? AND owner_user_id = ? AND is_custom = 1",
        (subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Custom subject not found"}), 404

    files = request.files.getlist("files")
    if not files:
        single = request.files.get("file")
        if single:
            files = [single]
    if not files:
        return jsonify({"error": "Please select at least one PDF, DOC, DOCX, PPT, or PPTX file."}), 400

    # Optional replacement target
    replace_doc_id = request.form.get("replace_doc_id")
    if replace_doc_id:
        old_doc = conn.execute(
            "SELECT * FROM subject_documents WHERE id = ? AND subject_id = ? AND user_id = ?",
            (int(replace_doc_id), subject_id, user["id"]),
        ).fetchone()
        if old_doc:
            old_path = os.path.join(UPLOAD_ROOT, str(user["id"]), str(subject_id), old_doc["stored_filename"])
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except OSError:
                    pass
            conn.execute("DELETE FROM subject_documents WHERE id = ?", (old_doc["id"],))

    subject_dir = os.path.join(UPLOAD_ROOT, str(user["id"]), str(subject_id))
    os.makedirs(subject_dir, exist_ok=True)

    saved = []
    rejected = []
    for f in files:
        orig_name = f.filename or ""
        safe_name = secure_filename(orig_name) or f"document_{uuid.uuid4().hex[:6]}"
        _, ext = os.path.splitext(safe_name)
        ext = ext.lower()
        if ext not in ALLOWED_EXTENSIONS:
            rejected.append({"filename": orig_name, "reason": f"Unsupported format ({ext or 'unknown'}). Allowed: PDF, DOC, DOCX, PPT, PPTX."})
            continue
        stored_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
        dest = os.path.join(subject_dir, stored_name)
        f.save(dest)
        size = os.path.getsize(dest)
        cur = conn.execute(
            """
            INSERT INTO subject_documents (
                subject_id, user_id, original_filename, stored_filename, file_ext,
                file_size, extraction_status, extracted_chars, chunk_count, error_message, uploaded_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'processing', 0, 0, '', ?)
            """,
            (subject_id, user["id"], orig_name or safe_name, stored_name, ext, size, utc_now_iso()),
        )
        saved.append({"id": cur.lastrowid, "original_filename": orig_name or safe_name, "file_size": size, "file_ext": ext})

    conn.execute("UPDATE subjects SET status = 'Processing', status_message = 'Extracting text and updating knowledge base...' WHERE id = ?", (subject_id,))
    conn.commit()

    processing = rebuild_custom_subject_knowledge(conn, subject_id, user["id"])
    docs = conn.execute(
        "SELECT id, original_filename, file_ext, file_size, extraction_status, extracted_chars, chunk_count, error_message, uploaded_at FROM subject_documents WHERE subject_id = ? AND user_id = ? ORDER BY id DESC",
        (subject_id, user["id"]),
    ).fetchall()
    return jsonify({"saved": saved, "rejected": rejected, "processing": processing, "documents": [dict(d) for d in docs]})


@app.route("/api/subjects/custom/<int:subject_id>/documents/<int:doc_id>", methods=["DELETE"])
@require_auth
def delete_custom_document(conn, user, subject_id, doc_id):
    doc = conn.execute(
        "SELECT * FROM subject_documents WHERE id = ? AND subject_id = ? AND user_id = ?",
        (doc_id, subject_id, user["id"]),
    ).fetchone()
    if not doc:
        return jsonify({"error": "Document not found"}), 404
    fpath = os.path.join(UPLOAD_ROOT, str(user["id"]), str(subject_id), doc["stored_filename"])
    if os.path.exists(fpath):
        try:
            os.remove(fpath)
        except OSError:
            pass
    conn.execute("DELETE FROM subject_documents WHERE id = ?", (doc_id,))
    conn.commit()
    processing = rebuild_custom_subject_knowledge(conn, subject_id, user["id"])
    docs = conn.execute(
        "SELECT id, original_filename, file_ext, file_size, extraction_status, extracted_chars, chunk_count, error_message, uploaded_at FROM subject_documents WHERE subject_id = ? AND user_id = ? ORDER BY id DESC",
        (subject_id, user["id"]),
    ).fetchall()
    return jsonify({"ok": True, "processing": processing, "documents": [dict(d) for d in docs]})


@app.route("/api/subjects/custom/<int:subject_id>/process", methods=["POST"])
@require_auth
def reprocess_custom_subject(conn, user, subject_id):
    res = rebuild_custom_subject_knowledge(conn, subject_id, user["id"])
    if "error" in res:
        return jsonify(res), 404
    return jsonify({"processing": res})


@app.route("/api/subjects/<int:subject_id>/topics", methods=["GET"])
@require_auth
def list_subject_topics(conn, user, subject_id):
    subj = conn.execute(
        "SELECT * FROM subjects WHERE id = ? AND (is_custom = 0 OR owner_user_id = ?)",
        (subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Subject not found"}), 404
    rows = conn.execute(
        """
        SELECT t.id, t.order_index, t.name, t.description,
               (SELECT COUNT(*) FROM questions q WHERE q.topic_id = t.id AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)) AS question_count,
               tm.mastery_score, tm.is_gap_flagged
        FROM topics t
        LEFT JOIN topic_mastery tm ON tm.topic_id = t.id AND tm.user_id = ?
        WHERE t.subject_id = ?
        ORDER BY t.order_index ASC
        """,
        (user["id"], user["id"], subject_id),
    ).fetchall()
    return jsonify(
        {
            "subject": {
                "id": subj["id"],
                "name": subj["name"],
                "status": subj["status"],
                "status_message": subj["status_message"],
                "is_custom": bool(subj["is_custom"]),
            },
            "topics": [
                {
                    "id": r["id"],
                    "order_index": r["order_index"],
                    "name": r["name"],
                    "description": r["description"],
                    "question_count": r["question_count"],
                    "mastery_score": round(float(r["mastery_score"]), 1) if r["mastery_score"] is not None else None,
                    "is_gap_flagged": bool(r["is_gap_flagged"]) if r["is_gap_flagged"] is not None else False,
                }
                for r in rows
            ],
        }
    )


# ───────────────────────────── Learning Path & Topic Details ─────────────────────────────

@app.route("/api/learning-path", methods=["GET"])
@require_auth
def get_learning_path(conn, user):
    subject_id = request.args.get("subject_id", type=int)
    enrolled = conn.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM topics t WHERE t.subject_id = s.id) AS topic_count,
               (SELECT COUNT(*) FROM subject_documents d WHERE d.subject_id = s.id AND d.user_id = ?) AS document_count,
               (SELECT COUNT(*) FROM questions q WHERE q.subject_id = s.id AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)) AS question_count
        FROM subjects s
        JOIN user_subjects us ON us.subject_id = s.id
        WHERE us.user_id = ?
        ORDER BY s.is_custom ASC, s.name ASC
        """,
        (user["id"], user["id"], user["id"]),
    ).fetchall()

    enrolled_list = [_serialize_subject_row(r, enrolled=True) for r in enrolled]
    if not enrolled_list:
        return jsonify({"subjects": [], "active_path": None})

    active_id = subject_id if (subject_id and any(s["id"] == subject_id for s in enrolled_list)) else enrolled_list[0]["id"]
    path_data = compute_learning_path_for_subject(conn, user["id"], active_id)
    return jsonify({"subjects": enrolled_list, "active_path": path_data})


@app.route("/api/topics/<int:topic_id>", methods=["GET"])
@require_auth
def get_topic_detail(conn, user, topic_id):
    topic = conn.execute(
        """
        SELECT t.*, s.name AS subject_name, s.is_custom, s.owner_user_id, s.status AS subject_status, s.status_message
        FROM topics t
        JOIN subjects s ON s.id = t.subject_id
        WHERE t.id = ? AND (s.is_custom = 0 OR s.owner_user_id = ?)
        """,
        (topic_id, user["id"]),
    ).fetchone()
    if not topic:
        return jsonify({"error": "Topic not found"}), 404

    mastery = conn.execute(
        "SELECT * FROM topic_mastery WHERE user_id = ? AND topic_id = ?",
        (user["id"], topic_id),
    ).fetchone()

    questions = conn.execute(
        """
        SELECT id, question_type, difficulty, prompt, code_starter, options_json, hints_json, source_type, source_ref
        FROM questions
        WHERE topic_id = ? AND (owner_user_id IS NULL OR owner_user_id = ?)
        ORDER BY CASE difficulty WHEN 'easy' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, id ASC
        """,
        (topic_id, user["id"]),
    ).fetchall()

    rag_sources = []
    if topic["is_custom"]:
        rag_sources = retrieve_relevant_chunks(conn, topic["subject_id"], user["id"], f"{topic['name']} {topic['description']}", top_k=3)

    return jsonify(
        {
            "topic": {
                "id": topic["id"],
                "subject_id": topic["subject_id"],
                "subject_name": topic["subject_name"],
                "is_custom": bool(topic["is_custom"]),
                "subject_status": topic["subject_status"],
                "status_message": topic["status_message"],
                "name": topic["name"],
                "description": topic["description"],
                "explanation": topic["explanation"],
                "key_concepts": safe_json_loads(topic["key_concepts_json"], []),
                "examples": safe_json_loads(topic["examples_json"], []),
            },
            "mastery": {
                "mastery_score": round(float(mastery["mastery_score"]), 1) if mastery else 0.0,
                "attempts_count": mastery["attempts_count"] if mastery else 0,
                "correct_count": mastery["correct_count"] if mastery else 0,
                "incorrect_count": mastery["incorrect_count"] if mastery else 0,
                "is_gap_flagged": bool(mastery["is_gap_flagged"]) if mastery else False,
                "current_difficulty": mastery["current_difficulty"] if mastery else "easy",
            },
            "practice_questions": [
                {
                    "id": q["id"],
                    "question_type": q["question_type"],
                    "difficulty": q["difficulty"],
                    "prompt": q["prompt"],
                    "code_starter": q["code_starter"] or "",
                    "options": safe_json_loads(q["options_json"], []),
                    "hints": safe_json_loads(q["hints_json"], []),
                    "source_type": q["source_type"],
                    "source_ref": q["source_ref"] or "",
                }
                for q in questions
            ],
            "rag_sources": rag_sources,
        }
    )


@app.route("/api/topics/<int:topic_id>/practice/submit", methods=["POST"])
@require_auth
def submit_topic_practice(conn, user, topic_id):
    data = request.get_json(silent=True) or {}
    question_id = int(data.get("question_id") or 0)
    user_answer = str(data.get("answer") or "")
    response_time_ms = int(data.get("response_time_ms") or 0)
    hint_used = int(data.get("hint_used_count") or 0)

    q = conn.execute(
        "SELECT * FROM questions WHERE id = ? AND topic_id = ? AND (owner_user_id IS NULL OR owner_user_id = ?)",
        (question_id, topic_id, user["id"]),
    ).fetchone()
    if not q:
        return jsonify({"error": "Question not found"}), 404

    subject = conn.execute("SELECT * FROM subjects WHERE id = ?", (q["subject_id"],)).fetchone()
    topic = conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone()
    is_correct, score = evaluate_answer(q, user_answer)
    mastery = update_mastery_state(conn, user["id"], q["subject_id"], topic_id, is_correct, score, q["difficulty"], response_time_ms)
    feedback = generate_answer_feedback(conn, user["id"], subject, topic, q, user_answer, is_correct, score, mastery["consecutive_misses"])

    conn.execute(
        """
        INSERT INTO question_attempts (
            session_id, user_id, subject_id, topic_id, question_id, user_answer,
            is_correct, score, difficulty, question_type, response_time_ms,
            hint_used_count, selection_reason, ai_feedback_json, attempted_at
        ) VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Topic detail practice', ?, ?)
        """,
        (
            user["id"], q["subject_id"], topic_id, q["id"], user_answer,
            1 if is_correct else 0, score, q["difficulty"], q["question_type"],
            response_time_ms, hint_used, json.dumps(feedback), utc_now_iso(),
        ),
    )
    conn.commit()
    return jsonify({"feedback": feedback, "mastery": mastery})


# ───────────────────────────── Adaptive Diagnostic Sessions ─────────────────────────────

@app.route("/api/assessments/start", methods=["POST"])
@require_auth
def start_assessment(conn, user):
    data = request.get_json(silent=True) or {}
    subject_id = data.get("subject_id")
    topic_id = data.get("topic_id")
    session_type = data.get("session_type") or "diagnostic"
    difficulty_mode = data.get("difficulty_mode") or user["preferred_difficulty"] or "Adaptive"
    target_count = max(2, min(12, int(data.get("target_count") or 6)))

    if not subject_id:
        return jsonify({"error": "Please select a subject to start the diagnostic assessment."}), 400
    subject_id = int(subject_id)
    topic_id = int(topic_id) if topic_id else None

    subj = conn.execute(
        "SELECT * FROM subjects WHERE id = ? AND (is_custom = 0 OR owner_user_id = ?)",
        (subject_id, user["id"]),
    ).fetchone()
    if not subj:
        return jsonify({"error": "Subject not found"}), 404

    if subj["status"] != "Knowledge Ready":
        return jsonify(
            {
                "error": subj["status_message"] or "Additional study materials are required before generating diagnostic questions for this subject.",
                "status": subj["status"],
            }
        ), 400

    # Ensure available question count caps target_count gracefully
    if topic_id:
        avail = conn.execute(
            "SELECT COUNT(*) AS c FROM questions WHERE subject_id = ? AND topic_id = ? AND (owner_user_id IS NULL OR owner_user_id = ?)",
            (subject_id, topic_id, user["id"]),
        ).fetchone()["c"]
    else:
        avail = conn.execute(
            "SELECT COUNT(*) AS c FROM questions WHERE subject_id = ? AND (owner_user_id IS NULL OR owner_user_id = ?)",
            (subject_id, user["id"]),
        ).fetchone()["c"]

    if avail == 0:
        return jsonify({"error": "No verified questions are available yet for this selection. Please upload study materials first."}), 400

    target_count = min(target_count, avail)
    start_diff = {
        "Beginner": "easy",
        "Easy": "easy",
        "Intermediate": "medium",
        "Medium": "medium",
        "Advanced": "hard",
        "Hard": "hard",
    }.get(difficulty_mode, "easy" if user["knowledge_level"] == "Beginner" else "medium")

    cur = conn.execute(
        """
        INSERT INTO assessment_sessions (
            user_id, subject_id, topic_id, session_type, difficulty_mode,
            target_count, current_count, status, current_difficulty, score_percent, started_at
        ) VALUES (?, ?, ?, ?, ?, ?, 0, 'in_progress', ?, 0.0, ?)
        """,
        (user["id"], subject_id, topic_id, session_type, difficulty_mode, target_count, start_diff, utc_now_iso()),
    )
    session_id = cur.lastrowid
    session_row = conn.execute("SELECT * FROM assessment_sessions WHERE id = ?", (session_id,)).fetchone()
    next_q, reason = select_next_adaptive_question(conn, user["id"], session_row)
    conn.commit()
    return jsonify(
        {
            "session": {
                "id": session_id,
                "subject_id": subject_id,
                "subject_name": subj["name"],
                "topic_id": topic_id,
                "session_type": session_type,
                "target_count": target_count,
                "current_count": 0,
                "current_difficulty": start_diff,
                "status": "in_progress",
            },
            "question": next_q,
            "selection_reason": reason,
        }
    )


@app.route("/api/assessments/<int:session_id>/answer", methods=["POST"])
@require_auth
def submit_assessment_answer(conn, user, session_id):
    session = conn.execute(
        "SELECT * FROM assessment_sessions WHERE id = ? AND user_id = ?",
        (session_id, user["id"]),
    ).fetchone()
    if not session:
        return jsonify({"error": "Assessment session not found"}), 404
    if session["status"] == "completed":
        return jsonify({"error": "This assessment is already completed", "report": safe_json_loads(session["report_json"], {})}), 400

    data = request.get_json(silent=True) or {}
    question_id = int(data.get("question_id") or 0)
    user_answer = str(data.get("answer") or "")
    response_time_ms = max(0, int(data.get("response_time_ms") or 0))
    hint_used = int(data.get("hint_used_count") or 0)
    selection_reason = str(data.get("selection_reason") or "")

    q = conn.execute(
        "SELECT * FROM questions WHERE id = ? AND (owner_user_id IS NULL OR owner_user_id = ?)",
        (question_id, user["id"]),
    ).fetchone()
    if not q:
        return jsonify({"error": "Question not found"}), 404

    subject = conn.execute("SELECT * FROM subjects WHERE id = ?", (q["subject_id"],)).fetchone()
    topic = conn.execute("SELECT * FROM topics WHERE id = ?", (q["topic_id"],)).fetchone()

    is_correct, score = evaluate_answer(q, user_answer)
    mastery = update_mastery_state(conn, user["id"], q["subject_id"], q["topic_id"], is_correct, score, q["difficulty"], response_time_ms)
    feedback = generate_answer_feedback(conn, user["id"], subject, topic, q, user_answer, is_correct, score, mastery["consecutive_misses"])

    conn.execute(
        """
        INSERT INTO question_attempts (
            session_id, user_id, subject_id, topic_id, question_id, user_answer,
            is_correct, score, difficulty, question_type, response_time_ms,
            hint_used_count, selection_reason, ai_feedback_json, attempted_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session_id, user["id"], q["subject_id"], q["topic_id"], q["id"], user_answer,
            1 if is_correct else 0, score, q["difficulty"], q["question_type"],
            response_time_ms, hint_used, selection_reason, json.dumps(feedback), utc_now_iso(),
        ),
    )

    new_count = session["current_count"] + 1
    next_diff = mastery["current_difficulty"]
    conn.execute(
        "UPDATE assessment_sessions SET current_count = ?, current_difficulty = ? WHERE id = ?",
        (new_count, next_diff, session_id),
    )

    # Check if gap should emit a recommendation & notification
    if mastery["consecutive_misses"] == 2:
        conn.execute(
            "INSERT INTO notifications (user_id, title, message, notif_type, is_read, created_at) VALUES (?, ?, ?, 'gap', 0, ?)",
            (user["id"], f"Knowledge Gap: {topic['name']}", f"Repeated mistakes detected in {topic['name']}. Difficulty adjusted to foundational level.", utc_now_iso()),
        )

    session_updated = conn.execute("SELECT * FROM assessment_sessions WHERE id = ?", (session_id,)).fetchone()
    completed = new_count >= session["target_count"]
    next_q = None
    next_reason = ""
    report = None

    if not completed:
        next_q, next_reason = select_next_adaptive_question(conn, user["id"], session_updated)
        if not next_q:
            completed = True

    if completed:
        report = build_session_report(conn, user["id"], session_id)
        conn.execute(
            "UPDATE assessment_sessions SET status = 'completed', score_percent = ?, report_json = ?, completed_at = ? WHERE id = ?",
            (report["overall_score"], json.dumps(report), utc_now_iso(), session_id),
        )
        # Store fresh top recommendation from report
        if report.get("weak_topics"):
            wt = report["weak_topics"][0]
            conn.execute(
                "INSERT INTO recommendations (user_id, subject_id, topic_id, title, message, priority, reason_type, is_read, created_at) VALUES (?, ?, ?, ?, ?, 'high', 'knowledge_gap', 0, ?)",
                (
                    user["id"],
                    session["subject_id"],
                    wt["topic_id"],
                    f"Improve {wt['topic_name']}",
                    f"Scored {wt['accuracy']}% in {wt['topic_name']}. Recommended next step before advancing.",
                    utc_now_iso(),
                ),
            )

    conn.commit()
    return jsonify(
        {
            "feedback": feedback,
            "mastery": mastery,
            "session": {
                "id": session_id,
                "current_count": new_count,
                "target_count": session["target_count"],
                "current_difficulty": next_diff,
                "status": "completed" if completed else "in_progress",
            },
            "next_question": next_q,
            "next_selection_reason": next_reason,
            "report": report,
        }
    )


@app.route("/api/assessments/<int:session_id>/report", methods=["GET"])
@require_auth
def get_assessment_report(conn, user, session_id):
    session = conn.execute(
        "SELECT * FROM assessment_sessions WHERE id = ? AND user_id = ?",
        (session_id, user["id"]),
    ).fetchone()
    if not session:
        return jsonify({"error": "Session not found"}), 404
    rep = safe_json_loads(session["report_json"], None)
    if not rep:
        rep = build_session_report(conn, user["id"], session_id)
    return jsonify({"report": rep, "session_type": session["session_type"]})


# ───────────────────────────── Daily Smart Challenge ─────────────────────────────

@app.route("/api/daily-challenge", methods=["GET"])
@require_auth
def get_daily_challenge(conn, user):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    difficulty_mode = request.args.get("difficulty") or user["preferred_difficulty"] or "Adaptive"

    # Check if student already has a challenge session for today
    today_session = conn.execute(
        """
        SELECT * FROM assessment_sessions
        WHERE user_id = ? AND session_type = 'daily_challenge' AND challenge_date = ?
        ORDER BY id DESC LIMIT 1
        """,
        (user["id"], today),
    ).fetchone()

    active_question = None
    report = None
    if today_session:
        if today_session["status"] == "in_progress":
            active_question, _ = select_next_adaptive_question(conn, user["id"], today_session)
        else:
            report = safe_json_loads(today_session["report_json"], None)

    history_rows = conn.execute(
        """
        SELECT id, challenge_date, score_percent, current_count, target_count, status, difficulty_mode, completed_at, started_at
        FROM assessment_sessions
        WHERE user_id = ? AND session_type = 'daily_challenge'
        ORDER BY id DESC LIMIT 10
        """,
        (user["id"],),
    ).fetchall()

    # Compute streak of distinct completed challenge dates
    completed_dates = sorted(
        {r["challenge_date"] for r in history_rows if r["status"] == "completed" and r["challenge_date"]},
        reverse=True,
    )
    streak = len(completed_dates)

    # Preview why today's challenge will target specific weak topics
    weak_targets = conn.execute(
        """
        SELECT t.name AS topic_name, s.name AS subject_name, tm.mastery_score, tm.is_gap_flagged
        FROM topic_mastery tm
        JOIN topics t ON t.id = tm.topic_id
        JOIN subjects s ON s.id = tm.subject_id
        WHERE tm.user_id = ?
        ORDER BY tm.is_gap_flagged DESC, tm.mastery_score ASC
        LIMIT 3
        """,
        (user["id"],),
    ).fetchall()

    return jsonify(
        {
            "today": today,
            "daily_goal": int(user["daily_goal"] or 5),
            "difficulty_mode": difficulty_mode,
            "streak_days": streak,
            "today_session": dict(today_session) if today_session else None,
            "active_question": active_question,
            "report": report,
            "focus_preview": [
                {
                    "topic_name": r["topic_name"],
                    "subject_name": r["subject_name"],
                    "mastery_score": round(float(r["mastery_score"]), 1),
                    "reason": "Flagged knowledge gap" if r["is_gap_flagged"] else "Priority reinforcement target",
                }
                for r in weak_targets
            ],
            "history": [dict(r) for r in history_rows],
        }
    )


@app.route("/api/daily-challenge/start", methods=["POST"])
@require_auth
def start_daily_challenge(conn, user):
    data = request.get_json(silent=True) or {}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    difficulty_mode = data.get("difficulty_mode") or "Adaptive"
    target_count = max(3, min(8, int(data.get("target_count") or user["daily_goal"] or 5)))

    # Resume existing in-progress challenge for today if present
    existing = conn.execute(
        """
        SELECT * FROM assessment_sessions
        WHERE user_id = ? AND session_type = 'daily_challenge' AND challenge_date = ? AND status = 'in_progress'
        ORDER BY id DESC LIMIT 1
        """,
        (user["id"], today),
    ).fetchone()

    if existing:
        q, reason = select_next_adaptive_question(conn, user["id"], existing)
        return jsonify({"session": dict(existing), "question": q, "selection_reason": reason})

    # Verify enrolled subjects have available questions
    avail = conn.execute(
        """
        SELECT COUNT(*) AS c FROM questions q
        JOIN subjects s ON s.id = q.subject_id
        JOIN user_subjects us ON us.subject_id = s.id AND us.user_id = ?
        WHERE s.status = 'Knowledge Ready' AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)
        """,
        (user["id"], user["id"]),
    ).fetchone()["c"]
    if avail == 0:
        return jsonify({"error": "Please enrol in at least one Knowledge Ready subject to start a Daily Smart Challenge."}), 400

    target_count = min(target_count, avail)
    start_diff = {"Easy": "easy", "Foundational": "easy", "Intermediate": "medium", "Hard": "hard", "Challenging": "hard"}.get(difficulty_mode, "medium")

    cur = conn.execute(
        """
        INSERT INTO assessment_sessions (
            user_id, subject_id, topic_id, session_type, difficulty_mode,
            target_count, current_count, status, current_difficulty, score_percent,
            challenge_date, started_at
        ) VALUES (?, NULL, NULL, 'daily_challenge', ?, ?, 0, 'in_progress', ?, 0.0, ?, ?)
        """,
        (user["id"], difficulty_mode, target_count, start_diff, today, utc_now_iso()),
    )
    session_id = cur.lastrowid
    session_row = conn.execute("SELECT * FROM assessment_sessions WHERE id = ?", (session_id,)).fetchone()
    q, reason = select_next_adaptive_question(conn, user["id"], session_row)
    conn.commit()
    return jsonify({"session": dict(session_row), "question": q, "selection_reason": reason})


# ───────────────────────────── SmartLearn AI Assistant (Chatbot) ─────────────────────────────

def _serialize_chat_message(row) -> dict:
    d = dict(row)
    d["attachments"] = safe_json_loads(d.pop("attachments_json", "[]"), [])
    return d


def _serialize_chat_attachment(row) -> dict:
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "original_filename": row["original_filename"],
        "file_ext": row["file_ext"],
        "mime_type": row["mime_type"],
        "file_size": row["file_size"],
        "is_image": bool(row["is_image"]),
        "extraction_status": row["extraction_status"],
        "error_message": row["error_message"] or "",
        "extracted_chars": len(row["extracted_text"] or ""),
        "uploaded_at": row["uploaded_at"],
    }


def _auto_title_from_text(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return "New Chat"
    return (clean[:46] + "…") if len(clean) > 46 else clean


@app.route("/api/chat/providers", methods=["GET"])
@require_auth
def chat_providers(conn, user):
    return jsonify(list_providers_public(conn))


def _is_authorized_for_provider_config() -> bool:
    """
    If SMARTLEARN_ADMIN_TOKEN is set on the server, require matching X-Admin-Token.
    For out-of-the-box local use (no admin token set), allow authenticated requests
    only from loopback addresses (127.0.0.1 / ::1).
    """
    expected_admin = os.environ.get("SMARTLEARN_ADMIN_TOKEN", "").strip()
    if expected_admin:
        supplied = (request.headers.get("X-Admin-Token") or "").strip()
        return supplied == expected_admin
    return (request.remote_addr or "") in {"127.0.0.1", "::1", "localhost"}


@app.route("/api/chat/providers/<provider_id>/config", methods=["PUT"])
@require_auth
def save_chat_provider_config(conn, user, provider_id: str):
    if not _is_authorized_for_provider_config():
        return jsonify({"error": "Authorised admin token required for remote provider configuration."}), 403
    data = request.get_json(silent=True) or {}
    try:
        updated = upsert_provider_config(conn, provider_id, data)
        return jsonify(updated)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/chat/providers/<provider_id>/test", methods=["POST"])
@require_auth
def test_chat_provider(conn, user, provider_id: str):
    if not _is_authorized_for_provider_config():
        return jsonify({"error": "Authorised admin token required to run provider tests."}), 403
    data = request.get_json(silent=True) or {}
    # Optional unsaved key validation (never logged or returned)
    override_key = data.get("api_key")
    override_model = data.get("model")
    override_base = data.get("base_url")
    result = test_provider_connection(
        conn,
        provider_id,
        override_api_key=override_key if isinstance(override_key, str) and override_key.strip() else None,
        override_model=override_model if isinstance(override_model, str) and override_model.strip() else None,
        override_base_url=override_base if isinstance(override_base, str) and override_base.strip() else None,
        persist_status=True,
    )
    return jsonify({"test": result, "providers_state": list_providers_public(conn)})


@app.route("/api/chat/admin/providers/<provider_id>", methods=["PUT"])
@require_auth
def admin_update_provider(conn, user, provider_id: str):
    expected_admin = os.environ.get("SMARTLEARN_ADMIN_TOKEN", "").strip()
    supplied = (request.headers.get("X-Admin-Token") or "").strip()
    if not expected_admin or supplied != expected_admin:
        return jsonify({"error": "Authorised admin token required (set SMARTLEARN_ADMIN_TOKEN on server)."}), 403
    data = request.get_json(silent=True) or {}
    try:
        updated = upsert_provider_config(conn, provider_id, data)
        return jsonify(updated)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/api/chat/conversations", methods=["GET"])
@require_auth
def list_chat_conversations(conn, user):
    rows = conn.execute(
        """
        SELECT c.*,
               (SELECT COUNT(*) FROM chat_messages m WHERE m.conversation_id = c.id) AS message_count
        FROM chat_conversations c
        WHERE c.user_id = ?
        ORDER BY c.updated_at DESC, c.id DESC
        LIMIT 80
        """,
        (user["id"],),
    ).fetchall()
    return jsonify({"conversations": [dict(r) for r in rows]})


@app.route("/api/chat/conversations", methods=["POST"])
@require_auth
def create_chat_conversation(conn, user):
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "New Chat").strip()[:100] or "New Chat"
    prov_info = list_providers_public(conn)
    provider_id = (data.get("provider_id") or prov_info["default_provider_id"] or "").strip()
    model_name = (data.get("model_name") or prov_info["default_model"] or "").strip()
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO chat_conversations (user_id, title, provider_id, model_name, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user["id"], title, provider_id, model_name, now, now),
    )
    conv_id = cur.lastrowid
    conn.commit()
    row = conn.execute("SELECT * FROM chat_conversations WHERE id = ?", (conv_id,)).fetchone()
    d = dict(row)
    d["message_count"] = 0
    return jsonify({"conversation": d, "messages": [], "attachments": []}), 201


@app.route("/api/chat/conversations/<int:conv_id>", methods=["GET"])
@require_auth
def get_chat_conversation(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404
    msgs = conn.execute(
        """
        SELECT * FROM chat_messages
        WHERE conversation_id = ? AND user_id = ?
        ORDER BY id ASC
        """,
        (conv_id, user["id"]),
    ).fetchall()
    atts = conn.execute(
        """
        SELECT * FROM chat_attachments
        WHERE conversation_id = ? AND user_id = ?
        ORDER BY id DESC
        """,
        (conv_id, user["id"]),
    ).fetchall()
    return jsonify(
        {
            "conversation": dict(conv),
            "messages": [_serialize_chat_message(m) for m in msgs],
            "attachments": [_serialize_chat_attachment(a) for a in atts],
        }
    )


@app.route("/api/chat/conversations/<int:conv_id>", methods=["PATCH"])
@require_auth
def update_chat_conversation(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404
    data = request.get_json(silent=True) or {}
    title = (data.get("title") if "title" in data else conv["title"]).strip()[:100] or conv["title"]
    provider_id = (data.get("provider_id") if "provider_id" in data else conv["provider_id"]).strip()
    model_name = (data.get("model_name") if "model_name" in data else conv["model_name"]).strip()
    conn.execute(
        """
        UPDATE chat_conversations
        SET title = ?, provider_id = ?, model_name = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (title, provider_id, model_name, utc_now_iso(), conv_id, user["id"]),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM chat_conversations WHERE id = ?", (conv_id,)).fetchone()
    return jsonify({"conversation": dict(updated)})


@app.route("/api/chat/conversations/<int:conv_id>", methods=["DELETE"])
@require_auth
def delete_chat_conversation(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404

    atts = conn.execute(
        "SELECT stored_filename FROM chat_attachments WHERE conversation_id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchall()
    user_dir = os.path.join(CHAT_UPLOAD_ROOT, f"user_{user['id']}")
    for a in atts:
        try:
            fp = os.path.join(user_dir, a["stored_filename"])
            if os.path.exists(fp):
                os.remove(fp)
        except Exception:
            pass

    conn.execute("DELETE FROM chat_conversations WHERE id = ? AND user_id = ?", (conv_id, user["id"]))
    conn.commit()
    return jsonify({"deleted": True})


@app.route("/api/chat/conversations/<int:conv_id>/clear", methods=["POST"])
@require_auth
def clear_chat_conversation(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404
    conn.execute("DELETE FROM chat_messages WHERE conversation_id = ? AND user_id = ?", (conv_id, user["id"]))
    conn.execute(
        "UPDATE chat_conversations SET title = 'New Chat', updated_at = ? WHERE id = ? AND user_id = ?",
        (utc_now_iso(), conv_id, user["id"]),
    )
    conn.commit()
    return jsonify({"cleared": True})


def _contains_sensitive_info(messages: list) -> bool:
    combined = "\n".join(m.get("content", "") for m in messages)
    patterns = [
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        r"\b(?:\+?\d{1,3}[\s\-]?)?(?:\d{10}|\d{3}[\s\-]\d{3}[\s\-]\d{4})\b",
        r"sk-[A-Za-z0-9_\-]{12,}",
        r"AIza[A-Za-z0-9_\-]{16,}",
    ]
    return any(re.search(p, combined) for p in patterns)


def _sanitize_shared_text(text: str) -> str:
    cleaned = re.sub(r"sk-[A-Za-z0-9_\-]{12,}", "[REDACTED_KEY]", text or "")
    cleaned = re.sub(r"AIza[A-Za-z0-9_\-]{16,}", "[REDACTED_KEY]", cleaned)
    return cleaned


@app.route("/api/chat/conversations/<int:conv_id>/share", methods=["GET", "POST", "DELETE"])
@require_auth
def manage_chat_share(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404

    if request.method == "DELETE":
        conn.execute(
            "UPDATE chat_shares SET revoked = 1 WHERE conversation_id = ? AND user_id = ?",
            (conv_id, user["id"]),
        )
        conn.commit()
        return jsonify({"revoked": True, "share": None})

    if request.method == "GET":
        existing = conn.execute(
            """
            SELECT share_token, title, created_at FROM chat_shares
            WHERE conversation_id = ? AND user_id = ? AND revoked = 0
            ORDER BY id DESC LIMIT 1
            """,
            (conv_id, user["id"]),
        ).fetchone()
        if not existing:
            return jsonify({"share": None})
        return jsonify({"share": dict(existing)})

    # POST: create/refresh a controlled snapshot link (never includes user email, password, tokens, or API keys)
    msgs = conn.execute(
        """
        SELECT role, content, model_name, created_at
        FROM chat_messages
        WHERE conversation_id = ? AND user_id = ? AND status != 'error'
        ORDER BY id ASC
        """,
        (conv_id, user["id"]),
    ).fetchall()
    if not msgs:
        return jsonify({"error": "Cannot share an empty conversation."}), 400

    snapshot = [
        {
            "role": m["role"],
            "content": _sanitize_shared_text(m["content"]),
            "model_name": m["model_name"] or "",
            "created_at": m["created_at"],
        }
        for m in msgs
    ]
    privacy_warning = _contains_sensitive_info(snapshot)
    share_token = uuid.uuid4().hex + uuid.uuid4().hex[:12]
    now = utc_now_iso()

    # Revoke prior active share tokens for clean control
    conn.execute(
        "UPDATE chat_shares SET revoked = 1 WHERE conversation_id = ? AND user_id = ?",
        (conv_id, user["id"]),
    )
    conn.execute(
        """
        INSERT INTO chat_shares (share_token, conversation_id, user_id, title, snapshot_json, revoked, created_at)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (share_token, conv_id, user["id"], conv["title"], json.dumps(snapshot), now),
    )
    conn.commit()
    return jsonify(
        {
            "share": {
                "share_token": share_token,
                "title": conv["title"],
                "created_at": now,
                "message_count": len(snapshot),
                "privacy_warning": privacy_warning,
            }
        }
    ), 201


@app.route("/api/chat/shared/<share_token>", methods=["GET"])
def view_shared_chat(share_token: str):
    token = (share_token or "").strip()
    if not token or len(token) < 16:
        return jsonify({"error": "Invalid share link."}), 404
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT title, snapshot_json, created_at
            FROM chat_shares
            WHERE share_token = ? AND revoked = 0
            """,
            (token,),
        ).fetchone()
        if not row:
            return jsonify({"error": "This shared conversation link is invalid or has been revoked."}), 404
        return jsonify(
            {
                "title": row["title"],
                "created_at": row["created_at"],
                "messages": safe_json_loads(row["snapshot_json"], []),
            }
        )
    finally:
        conn.close()


@app.route("/api/chat/conversations/<int:conv_id>/attachments", methods=["POST"])
@require_auth
def upload_chat_attachments(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404

    files = request.files.getlist("files")
    if not files:
        return jsonify({"error": "No files provided"}), 400

    user_dir = os.path.join(CHAT_UPLOAD_ROOT, f"user_{user['id']}")
    os.makedirs(user_dir, exist_ok=True)
    uploaded = []
    rejected = []

    for f in files:
        if not f or not f.filename:
            continue
        orig_name = f.filename
        ext = os.path.splitext(orig_name)[1].lower()
        if ext not in CHAT_ALLOWED_EXTS:
            rejected.append({"filename": orig_name, "reason": f"Unsupported file type: {ext}"})
            continue

        safe = secure_filename(orig_name) or f"attachment{ext}"
        stored = f"{uuid.uuid4().hex[:10]}_{safe}"
        dest = os.path.join(user_dir, stored)
        f.save(dest)
        size_b = os.path.getsize(dest)
        if size_b > MAX_CHAT_FILE_BYTES:
            try:
                os.remove(dest)
            except Exception:
                pass
            rejected.append({"filename": orig_name, "reason": "File exceeds 15 MB limit"})
            continue

        is_image = 1 if ext in CHAT_ALLOWED_IMAGE_EXTS else 0
        mime = MIME_BY_EXT.get(ext, f.mimetype or "application/octet-stream")
        if is_image:
            extracted_text, ex_status, ex_err = "", "image_ready", ""
        else:
            extracted_text, ex_status, ex_err = extract_chat_file(dest, ext)

        cur = conn.execute(
            """
            INSERT INTO chat_attachments (
                conversation_id, user_id, original_filename, stored_filename, file_ext,
                mime_type, file_size, is_image, extracted_text, extraction_status,
                error_message, uploaded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                conv_id, user["id"], orig_name, stored, ext, mime, size_b, is_image,
                extracted_text, ex_status, ex_err, utc_now_iso(),
            ),
        )
        att_id = cur.lastrowid

        if not is_image and extracted_text:
            chunks = chunk_chat_text(extracted_text)
            for idx, ch in enumerate(chunks):
                conn.execute(
                    """
                    INSERT INTO chat_attachment_chunks (
                        attachment_id, conversation_id, user_id, chunk_index, content, source_label
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (att_id, conv_id, user["id"], idx, ch, orig_name),
                )

        row = conn.execute("SELECT * FROM chat_attachments WHERE id = ?", (att_id,)).fetchone()
        uploaded.append(_serialize_chat_attachment(row))

    conn.execute("UPDATE chat_conversations SET updated_at = ? WHERE id = ?", (utc_now_iso(), conv_id))
    conn.commit()
    return jsonify({"uploaded": uploaded, "rejected": rejected}), 201


@app.route("/api/chat/conversations/<int:conv_id>/attachments/<int:att_id>", methods=["DELETE"])
@require_auth
def delete_chat_attachment(conn, user, conv_id: int, att_id: int):
    row = conn.execute(
        "SELECT * FROM chat_attachments WHERE id = ? AND conversation_id = ? AND user_id = ?",
        (att_id, conv_id, user["id"]),
    ).fetchone()
    if not row:
        return jsonify({"error": "Attachment not found"}), 404
    user_dir = os.path.join(CHAT_UPLOAD_ROOT, f"user_{user['id']}")
    try:
        fp = os.path.join(user_dir, row["stored_filename"])
        if os.path.exists(fp):
            os.remove(fp)
    except Exception:
        pass
    conn.execute("DELETE FROM chat_attachments WHERE id = ? AND user_id = ?", (att_id, user["id"]))
    conn.commit()
    return jsonify({"deleted": True})


@app.route("/api/chat/conversations/<int:conv_id>/stream", methods=["POST"])
@require_auth
def stream_chat_message(conn, user, conv_id: int):
    conv = conn.execute(
        "SELECT * FROM chat_conversations WHERE id = ? AND user_id = ?",
        (conv_id, user["id"]),
    ).fetchone()
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404

    data = request.get_json(silent=True) or {}
    regenerate = bool(data.get("regenerate"))
    user_text = (data.get("message") or "").strip()
    preferred_provider = (data.get("provider_id") or conv["provider_id"] or "").strip()
    preferred_model = (data.get("model_name") or conv["model_name"] or "").strip()
    allow_fallback = bool(data.get("allow_fallback", False))
    attachment_ids = data.get("attachment_ids") or []

    if not regenerate and not user_text:
        return jsonify({"error": "Message cannot be empty"}), 400
    if len(user_text) > 16000:
        return jsonify({"error": "Message is too long (maximum 16,000 characters)."}), 400

    now = utc_now_iso()
    user_id = int(user["id"])

    if regenerate:
        # Remove the last assistant message so we regenerate fresh from prior history
        last_asst = conn.execute(
            """
            SELECT id FROM chat_messages
            WHERE conversation_id = ? AND user_id = ? AND role = 'assistant'
            ORDER BY id DESC LIMIT 1
            """,
            (conv_id, user_id),
        ).fetchone()
        if last_asst:
            conn.execute("DELETE FROM chat_messages WHERE id = ?", (last_asst["id"],))
        last_user = conn.execute(
            """
            SELECT * FROM chat_messages
            WHERE conversation_id = ? AND user_id = ? AND role = 'user'
            ORDER BY id DESC LIMIT 1
            """,
            (conv_id, user_id),
        ).fetchone()
        if not last_user:
            return jsonify({"error": "No user message found to regenerate."}), 400
        effective_query = last_user["content"]
        user_msg_serialized = _serialize_chat_message(last_user)
    else:
        attached_meta = []
        if attachment_ids:
            placeholders = ",".join("?" for _ in attachment_ids)
            att_rows = conn.execute(
                f"""
                SELECT * FROM chat_attachments
                WHERE conversation_id = ? AND user_id = ? AND id IN ({placeholders})
                """,
                [conv_id, user_id] + [int(x) for x in attachment_ids],
            ).fetchall()
            attached_meta = [_serialize_chat_attachment(a) for a in att_rows]

        cur = conn.execute(
            """
            INSERT INTO chat_messages (
                conversation_id, user_id, role, content, provider_id, model_name,
                attachments_json, status, created_at
            ) VALUES (?, ?, 'user', ?, '', '', ?, 'complete', ?)
            """,
            (conv_id, user_id, user_text, json.dumps(attached_meta), now),
        )
        user_msg_id = cur.lastrowid
        # Auto-title new conversations from the first user prompt
        new_title = conv["title"]
        if new_title == "New Chat":
            new_title = _auto_title_from_text(user_text)
        conn.execute(
            """
            UPDATE chat_conversations
            SET title = ?, provider_id = ?, model_name = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (new_title, preferred_provider, preferred_model, now, conv_id, user_id),
        )
        effective_query = user_text
        user_msg_row = conn.execute("SELECT * FROM chat_messages WHERE id = ?", (user_msg_id,)).fetchone()
        user_msg_serialized = _serialize_chat_message(user_msg_row)

    # Load ongoing conversation context (last 18 turns)
    hist_rows = conn.execute(
        """
        SELECT role, content FROM chat_messages
        WHERE conversation_id = ? AND user_id = ? AND status != 'error'
        ORDER BY id ASC
        """,
        (conv_id, user_id),
    ).fetchall()
    history = [{"role": r["role"], "content": r["content"]} for r in hist_rows[-18:]]

    # Retrieve relevant document chunks from this conversation's uploaded files
    doc_chunks = retrieve_chat_context(conn, conv_id, user_id, effective_query, top_k=5)
    if doc_chunks and history and history[-1]["role"] == "user":
        excerpts = "\n\n".join(
            f"[Attached File: {c['source_label']}]\n{c['content']}" for c in doc_chunks
        )
        history[-1] = {
            "role": "user",
            "content": f"{history[-1]['content']}\n\n---\nRelevant excerpts from uploaded documents in this chat:\n{excerpts}",
        }

    # Load recent images attached to this message (for vision-capable models)
    images = []
    img_rows = conn.execute(
        """
        SELECT stored_filename, file_ext FROM chat_attachments
        WHERE conversation_id = ? AND user_id = ? AND is_image = 1
        ORDER BY id DESC LIMIT 3
        """,
        (conv_id, user_id),
    ).fetchall()
    user_dir = os.path.join(CHAT_UPLOAD_ROOT, f"user_{user_id}")
    for ir in img_rows:
        b64_img = _load_image_b64(os.path.join(user_dir, ir["stored_filename"]), ir["file_ext"])
        if b64_img:
            images.append(b64_img)

    system_prompt = build_personalized_system_prompt(conn, user)
    conn.commit()

    def sse_event(event_type: str, payload: dict) -> str:
        return f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"

    def generate():
        stream_conn = get_conn()
        used_provider = preferred_provider
        used_model = preferred_model
        accumulated = []
        errored = False
        err_msg = ""
        client_disconnected = False
        try:
            yield sse_event("user_message", {"message": user_msg_serialized, "title": new_title if not regenerate else conv["title"]})
            for kind, val in stream_chat_with_fallback(
                stream_conn,
                preferred_provider_id=preferred_provider,
                preferred_model=preferred_model,
                system_prompt=system_prompt,
                history=history,
                images=images,
                allow_fallback=allow_fallback,
            ):
                if kind == "meta":
                    used_provider = val["provider_id"]
                    used_model = val["model"]
                    yield sse_event("meta", val)
                elif kind == "token":
                    accumulated.append(val)
                    yield sse_event("token", {"text": val})
                elif kind == "error":
                    errored = True
                    if isinstance(val, dict):
                        err_msg = str(val.get("error") or "Provider request failed.")
                        yield sse_event("error", val)
                    else:
                        err_msg = str(val)
                        yield sse_event("error", {"error": err_msg})
        except GeneratorExit:
            # Client clicked Stop Generating — save whatever streamed so far
            client_disconnected = True
            partial = "".join(accumulated).strip()
            if partial:
                stream_conn.execute(
                    """
                    INSERT INTO chat_messages (
                        conversation_id, user_id, role, content, provider_id, model_name,
                        attachments_json, status, created_at
                    ) VALUES (?, ?, 'assistant', ?, ?, ?, '[]', 'stopped', ?)
                    """,
                    (conv_id, user_id, partial, used_provider, used_model, utc_now_iso()),
                )
                stream_conn.commit()
            raise
        finally:
            if not client_disconnected and not errored:
                final_text = "".join(accumulated).strip()
                if final_text:
                    cur_a = stream_conn.execute(
                        """
                        INSERT INTO chat_messages (
                            conversation_id, user_id, role, content, provider_id, model_name,
                            attachments_json, status, created_at
                        ) VALUES (?, ?, 'assistant', ?, ?, ?, '[]', 'complete', ?)
                        """,
                        (conv_id, user_id, final_text, used_provider, used_model, utc_now_iso()),
                    )
                    asst_id = cur_a.lastrowid
                    stream_conn.execute(
                        "UPDATE chat_conversations SET updated_at = ? WHERE id = ?",
                        (utc_now_iso(), conv_id),
                    )
                    stream_conn.commit()
                    asst_row = stream_conn.execute("SELECT * FROM chat_messages WHERE id = ?", (asst_id,)).fetchone()
                    yield sse_event("done", {"message": _serialize_chat_message(asst_row)})
                else:
                    yield sse_event("done", {"message": None})
            stream_conn.close()

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


# ─────────────────────── Coding Assessment, Solutions & Tutor ───────────────────────

def _serialize_coding_problem(row, solved_ids: set, bookmark_map: dict, include_solution: bool = False) -> dict:
    bm = bookmark_map.get(row["id"], {})
    d = {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "category": row["category"],
        "difficulty": row["difficulty"],
        "description": row["description"],
        "examples": safe_json_loads(row["examples_json"], []),
        "constraints": safe_json_loads(row["constraints_json"], []),
        "starter_code": safe_json_loads(row["starter_code_json"], {}),
        "hints": safe_json_loads(row["hints_json"], []),
        "math_spec": safe_json_loads(row["math_spec_json"], {}),
        "time_complexity": row["time_complexity"],
        "space_complexity": row["space_complexity"],
        "supported_languages": safe_json_loads(row["supported_languages_json"], ["python", "java", "c", "cpp", "javascript"]),
        "is_solved": row["id"] in solved_ids,
        "is_saved": bool(bm.get("is_saved")),
        "is_bookmarked": bool(bm.get("is_bookmarked")),
        "last_viewed_at": bm.get("last_viewed_at", ""),
    }
    if include_solution:
        d["approach"] = row["approach"]
        d["step_by_step"] = safe_json_loads(row["step_by_step_json"], [])
        d["algorithm"] = row["algorithm"]
        d["solution_code"] = safe_json_loads(row["solution_code_json"], {})
        d["common_mistakes"] = safe_json_loads(row["common_mistakes_json"], [])
    return d


@app.route("/api/coding/runtimes", methods=["GET"])
@require_auth
def coding_runtimes(conn, user):
    return jsonify({"runtimes": detect_runtimes(), "languages": CODING_LANGUAGES, "categories": CODING_CATEGORIES})


@app.route("/api/coding/problems", methods=["GET"])
@require_auth
def list_coding_problems(conn, user):
    q = (request.args.get("q") or "").strip().lower()
    category = (request.args.get("category") or "").strip()
    difficulty = (request.args.get("difficulty") or "").strip()
    language = (request.args.get("language") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()

    rows = conn.execute("SELECT * FROM coding_problems ORDER BY id ASC").fetchall()
    solved_rows = conn.execute(
        "SELECT DISTINCT problem_id FROM coding_submissions WHERE user_id = ? AND is_solved = 1",
        (user["id"],),
    ).fetchall()
    solved_ids = {r["problem_id"] for r in solved_rows}

    bm_rows = conn.execute(
        "SELECT problem_id, is_saved, is_bookmarked, last_viewed_at FROM coding_bookmarks WHERE user_id = ?",
        (user["id"],),
    ).fetchall()
    bm_map = {r["problem_id"]: dict(r) for r in bm_rows}

    items = []
    for row in rows:
        item = _serialize_coding_problem(row, solved_ids, bm_map, include_solution=False)
        if q and q not in item["title"].lower() and q not in item["category"].lower() and q not in item["description"].lower():
            continue
        if category and category != "All" and item["category"].lower() != category.lower():
            continue
        if difficulty and difficulty != "All" and item["difficulty"].lower() != difficulty.lower():
            continue
        if language and language != "all" and language not in item["supported_languages"]:
            continue
        if status_filter == "solved" and not item["is_solved"]:
            continue
        if status_filter == "unsolved" and item["is_solved"]:
            continue
        if status_filter == "saved" and not item["is_saved"]:
            continue
        if status_filter == "bookmarked" and not item["is_bookmarked"]:
            continue
        if status_filter == "recent" and not item["last_viewed_at"]:
            continue
        items.append(item)

    if status_filter == "recent":
        items.sort(key=lambda x: x["last_viewed_at"], reverse=True)

    # Compute adaptive next difficulty recommendation from recent submissions
    recent_subs = conn.execute(
        "SELECT execution_status, syntax_error_count, is_solved FROM coding_submissions WHERE user_id = ? AND mode = 'submit' ORDER BY id DESC LIMIT 6",
        (user["id"],),
    ).fetchall()
    syntax_fails = sum(1 for s in recent_subs if s["execution_status"] in ("Syntax Error", "Compilation Error"))
    logic_fails = sum(1 for s in recent_subs if s["execution_status"] in ("Logical Error", "Incorrect Output"))
    solved_recent = sum(1 for s in recent_subs if s["is_solved"])
    if syntax_fails >= 2:
        adaptive_rec = {"level": "Beginner", "reason": "Repeated syntax errors detected — recommending Beginner syntax & debugging exercises."}
    elif logic_fails >= 2:
        adaptive_rec = {"level": "Intermediate", "reason": "Syntax looks solid, but logic edge cases need practice — recommending Logic Building problems."}
    elif solved_recent >= 3:
        adaptive_rec = {"level": "Advanced", "reason": "Strong recent coding accuracy — ready to progress toward Advanced problems."}
    else:
        adaptive_rec = {"level": "Beginner", "reason": "Start with Beginner problems and progress dynamically as your accuracy improves."}

    return jsonify({
        "problems": items,
        "categories": CODING_CATEGORIES,
        "languages": CODING_LANGUAGES,
        "runtimes": detect_runtimes(),
        "adaptive_recommendation": adaptive_rec,
    })


@app.route("/api/coding/problems/<int:problem_id>", methods=["GET"])
@require_auth
def get_coding_problem_detail(conn, user, problem_id: int):
    row = conn.execute("SELECT * FROM coding_problems WHERE id = ?", (problem_id,)).fetchone()
    if not row:
        return jsonify({"error": "Coding problem not found."}), 404
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO coding_bookmarks (user_id, problem_id, is_saved, is_bookmarked, last_viewed_at)
        VALUES (?, ?, 0, 0, ?)
        ON CONFLICT(user_id, problem_id) DO UPDATE SET last_viewed_at = excluded.last_viewed_at
        """,
        (user["id"], problem_id, now),
    )
    conn.commit()
    solved_ids = {r["problem_id"] for r in conn.execute("SELECT DISTINCT problem_id FROM coding_submissions WHERE user_id = ? AND is_solved = 1", (user["id"],)).fetchall()}
    bm_map = {r["problem_id"]: dict(r) for r in conn.execute("SELECT * FROM coding_bookmarks WHERE user_id = ? AND problem_id = ?", (user["id"], problem_id)).fetchall()}
    last_subs = [
        dict(r)
        for r in conn.execute(
            "SELECT id, language, execution_status, passed_count, total_count, execution_time_ms, is_solved, created_at FROM coding_submissions WHERE user_id = ? AND problem_id = ? ORDER BY id DESC LIMIT 5",
            (user["id"], problem_id),
        ).fetchall()
    ]
    return jsonify({"problem": _serialize_coding_problem(row, solved_ids, bm_map, include_solution=False), "recent_submissions": last_subs})


@app.route("/api/coding/problems/<int:problem_id>/solution", methods=["GET"])
@require_auth
def get_coding_problem_solution(conn, user, problem_id: int):
    row = conn.execute("SELECT * FROM coding_problems WHERE id = ?", (problem_id,)).fetchone()
    if not row:
        return jsonify({"error": "Coding problem not found."}), 404
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO coding_bookmarks (user_id, problem_id, is_saved, is_bookmarked, last_viewed_at)
        VALUES (?, ?, 0, 0, ?)
        ON CONFLICT(user_id, problem_id) DO UPDATE SET last_viewed_at = excluded.last_viewed_at
        """,
        (user["id"], problem_id, now),
    )
    conn.commit()
    solved_ids = {r["problem_id"] for r in conn.execute("SELECT DISTINCT problem_id FROM coding_submissions WHERE user_id = ? AND is_solved = 1", (user["id"],)).fetchall()}
    bm_map = {r["problem_id"]: dict(r) for r in conn.execute("SELECT * FROM coding_bookmarks WHERE user_id = ? AND problem_id = ?", (user["id"], problem_id)).fetchall()}
    return jsonify({"solution": _serialize_coding_problem(row, solved_ids, bm_map, include_solution=True)})


@app.route("/api/coding/problems/<int:problem_id>/bookmark", methods=["POST"])
@require_auth
def toggle_coding_bookmark(conn, user, problem_id: int):
    data = request.get_json(silent=True) or {}
    existing = conn.execute(
        "SELECT is_saved, is_bookmarked FROM coding_bookmarks WHERE user_id = ? AND problem_id = ?",
        (user["id"], problem_id),
    ).fetchone()
    cur_saved = int(existing["is_saved"]) if existing else 0
    cur_bm = int(existing["is_bookmarked"]) if existing else 0
    new_saved = int(bool(data["is_saved"])) if "is_saved" in data else cur_saved
    new_bm = int(bool(data["is_bookmarked"])) if "is_bookmarked" in data else cur_bm
    conn.execute(
        """
        INSERT INTO coding_bookmarks (user_id, problem_id, is_saved, is_bookmarked, last_viewed_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, problem_id) DO UPDATE SET
            is_saved = excluded.is_saved,
            is_bookmarked = excluded.is_bookmarked
        """,
        (user["id"], problem_id, new_saved, new_bm, utc_now_iso()),
    )
    conn.commit()
    return jsonify({"is_saved": bool(new_saved), "is_bookmarked": bool(new_bm)})


@app.route("/api/coding/execute", methods=["POST"])
@require_auth
def coding_execute(conn, user):
    data = request.get_json(silent=True) or {}
    problem_id = int(data.get("problem_id") or 0)
    language = (data.get("language") or "python").lower().strip()
    code = data.get("code") or ""
    mode = "submit" if data.get("mode") == "submit" else "run"
    custom_stdin = data.get("custom_stdin")

    row = conn.execute("SELECT * FROM coding_problems WHERE id = ?", (problem_id,)).fetchone()
    if not row:
        return jsonify({"error": "Coding problem not found."}), 404

    prob = {
        "id": row["id"],
        "title": row["title"],
        "time_complexity": row["time_complexity"],
        "space_complexity": row["space_complexity"],
        "hints": safe_json_loads(row["hints_json"], []),
        "test_cases": safe_json_loads(row["test_cases_json"], []),
    }
    res = execute_student_code(code=code, language=language, problem=prob, mode=mode, custom_stdin=custom_stdin)

    # Automatic mathematical verification when the problem includes a math spec
    math_spec = safe_json_loads(row["math_spec_json"], {})
    math_ver = {}
    if math_spec.get("sample_expression"):
        math_ver = verify_calculation(
            expression=math_spec["sample_expression"],
            precision=int(math_spec.get("precision", 2)),
            formula_label=math_spec.get("formula", ""),
        )
    res["math_verification"] = math_ver

    syntax_count = sum(1 for e in res.get("errors", []) if e.get("error_type") in ("Syntax Error", "Compilation Error"))
    cur = conn.execute(
        """
        INSERT INTO coding_submissions (
            user_id, problem_id, language, code, mode, execution_status, error_category,
            passed_count, total_count, syntax_error_count, execution_time_ms,
            stdout, stderr, errors_json, test_results_json, review_json,
            math_verification_json, is_solved, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user["id"],
            problem_id,
            language,
            code,
            mode,
            res.get("execution_status", ""),
            res.get("error_category", ""),
            int(res.get("passed_count", 0)),
            int(res.get("total_count", 0)),
            syntax_count,
            float(res.get("execution_time_ms", 0.0)),
            res.get("stdout", ""),
            res.get("stderr", ""),
            json.dumps(res.get("errors", [])),
            json.dumps(res.get("test_results", [])),
            json.dumps(res.get("review", {})),
            json.dumps(math_ver),
            1 if res.get("is_solved") else 0,
            utc_now_iso(),
        ),
    )
    conn.commit()
    res["submission_id"] = cur.lastrowid
    return jsonify(res)


@app.route("/api/coding/math/verify", methods=["POST"])
@require_auth
def coding_math_verify(conn, user):
    data = request.get_json(silent=True) or {}
    expression = (data.get("expression") or "").strip()
    student_result = data.get("student_result")
    precision = max(0, min(8, int(data.get("precision", 2))))
    formula_label = (data.get("formula") or "").strip()
    return jsonify(verify_calculation(expression, student_result, precision, formula_label))


@app.route("/api/coding/analytics", methods=["GET"])
@require_auth
def coding_analytics(conn, user):
    subs = conn.execute(
        """
        SELECT cs.*, cp.title, cp.category, cp.difficulty
        FROM coding_submissions cs
        JOIN coding_problems cp ON cp.id = cs.problem_id
        WHERE cs.user_id = ?
        ORDER BY cs.id ASC
        """,
        (user["id"],),
    ).fetchall()

    submit_rows = [r for r in subs if r["mode"] == "submit"]
    total_attempted = len({r["problem_id"] for r in subs})
    solved_ids = {r["problem_id"] for r in subs if r["is_solved"]}
    solved_count = len(solved_ids)
    incorrect_subs = sum(1 for r in submit_rows if not r["is_solved"] and r["execution_status"] != "Compiler Unavailable")
    syntax_errors_detected = sum(int(r["syntax_error_count"] or 0) for r in subs)
    avg_exec_ms = round(sum(float(r["execution_time_ms"] or 0) for r in submit_rows) / len(submit_rows), 1) if submit_rows else 0.0
    avg_accuracy = (
        round((sum(1 for r in submit_rows if r["is_solved"]) / len(submit_rows)) * 100, 1)
        if submit_rows else 0.0
    )

    # Graph 1: Coding Performance Trend (per date)
    by_date = {}
    for r in submit_rows:
        day = (r["created_at"] or "")[:10]
        b = by_date.setdefault(day, {"date": day, "label": day[5:], "total": 0, "solved": 0})
        b["total"] += 1
        if r["is_solved"]:
            b["solved"] += 1
    trend = [
        {"date": d["date"], "label": d["label"], "accuracy": round((d["solved"] / d["total"]) * 100, 1), "attempts": d["total"]}
        for d in sorted(by_date.values(), key=lambda x: x["date"])
    ]

    # Graph 2: Programming Language Mastery (always lists Python, Java, C, C++, JavaScript)
    lang_map = {l["id"]: {"language": l["label"], "id": l["id"], "attempts": 0, "solved": 0, "accuracy": 0.0} for l in CODING_LANGUAGES}
    for r in submit_rows:
        entry = lang_map.get(r["language"])
        if entry:
            entry["attempts"] += 1
            if r["is_solved"]:
                entry["solved"] += 1
    for entry in lang_map.values():
        entry["accuracy"] = round((entry["solved"] / entry["attempts"]) * 100, 1) if entry["attempts"] else 0.0

    # Topic/Category-wise performance
    topic_map = {}
    for r in submit_rows:
        c = topic_map.setdefault(r["category"], {"category": r["category"], "attempts": 0, "solved": 0})
        c["attempts"] += 1
        if r["is_solved"]:
            c["solved"] += 1
    topic_perf = [
        {**v, "accuracy": round((v["solved"] / v["attempts"]) * 100, 1)}
        for v in topic_map.values()
    ]

    return jsonify({
        "metrics": {
            "total_attempted": total_attempted,
            "solved": solved_count,
            "incorrect_submissions": incorrect_subs,
            "syntax_errors_detected": syntax_errors_detected,
            "average_accuracy": avg_accuracy,
            "average_execution_time_ms": avg_exec_ms,
        },
        "coding_performance_trend": trend,
        "language_mastery": list(lang_map.values()),
        "topic_performance": sorted(topic_perf, key=lambda x: x["accuracy"]),
    })


@app.route("/api/coding/tutor", methods=["POST"])
@require_auth
def coding_ai_tutor(conn, user):
    """Connects coding workspace directly to the existing multi-provider AI chatbot config (Gemini preserved)."""
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    problem_title = (data.get("problem_title") or "").strip()
    problem_desc = (data.get("problem_description") or "").strip()
    language = (data.get("language") or "python").strip()
    code = (data.get("code") or "").strip()
    error_summary = (data.get("error_summary") or "").strip()
    preferred_provider = (data.get("provider_id") or "").strip()
    preferred_model = (data.get("model_name") or "").strip()

    if not question:
        return jsonify({"error": "Please enter a question for the AI Coding Tutor."}), 400

    system_prompt = (
        "You are SmartLearn AI Coding Tutor embedded inside the SmartLearn AI Coding Assessment workspace. "
        "You have full context of the student's current problem, chosen language, code, and error output. "
        "Guide beginners clearly using step-by-step reasoning and hints FIRST without immediately spoiling the complete final solution "
        "unless the student explicitly asks for the full answer. Use clean Markdown and code blocks."
    )
    user_ctx = (
        f"Problem: {problem_title}\n"
        f"Description: {problem_desc}\n"
        f"Selected Language: {language}\n"
        f"Student Code:\n```{language}\n{code}\n```\n"
        + (f"Latest Execution / Error Output:\n{error_summary}\n" if error_summary else "")
        + f"\nStudent Question: {question}"
    )

    from ai_providers import stream_chat_with_fallback
    chunks = []
    meta_info = {}
    err_info = None
    for kind, val in stream_chat_with_fallback(
        conn,
        preferred_provider_id=preferred_provider,
        preferred_model=preferred_model,
        system_prompt=system_prompt,
        history=[{"role": "user", "content": user_ctx}],
        images=[],
        allow_fallback=False,
    ):
        if kind == "meta":
            meta_info = val
        elif kind == "token":
            chunks.append(val)
        elif kind == "error":
            err_info = val

    if err_info:
        return jsonify({"error": err_info.get("error", "AI Tutor request failed."), "status": err_info.get("status", "Error")}), 502

    return jsonify({
        "reply": "".join(chunks).strip(),
        "provider": meta_info.get("display_name", ""),
        "model": meta_info.get("model", ""),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)
