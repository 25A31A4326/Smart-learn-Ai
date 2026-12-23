"""
Idempotent database seeding for SmartLearn AI.
Seeds the 12 built-in subjects & verified question bank, plus a realistic
starter student profile ('Rahul') whose metrics come directly from DB records.
"""

import json
from datetime import datetime, timedelta, timezone

from db import get_conn, hash_password, utc_now_iso
from question_bank import SUBJECTS_CURRICULUM


def seed_built_in_subjects(conn) -> None:
    existing = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM subjects WHERE is_custom = 0").fetchall()}
    now = utc_now_iso()

    for subj in SUBJECTS_CURRICULUM:
        if subj["slug"] in existing:
            continue
        cur = conn.execute(
            """
            INSERT INTO subjects (
                owner_user_id, slug, name, description, category, is_custom,
                knowledge_level, status, status_message, source_summary, created_at, updated_at
            ) VALUES (NULL, ?, ?, ?, ?, 0, ?, 'Knowledge Ready', ?, ?, ?, ?)
            """,
            (
                subj["slug"],
                subj["name"],
                subj["description"],
                subj.get("category", "Computer Science"),
                subj.get("knowledge_level", "Intermediate"),
                "Verified SmartLearn AI curriculum & diagnostic question bank.",
                f"{len(subj['topics'])} structured topic(s) ready",
                now,
                now,
            ),
        )
        subject_id = cur.lastrowid

        prev_topic_id = None
        for idx, t in enumerate(subj["topics"]):
            t_cur = conn.execute(
                """
                INSERT INTO topics (
                    subject_id, order_index, name, description, explanation,
                    key_concepts_json, examples_json, prerequisite_topic_id, is_custom
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    subject_id,
                    idx + 1,
                    t["name"],
                    t["description"],
                    t["explanation"],
                    json.dumps(t.get("key_concepts", [])),
                    json.dumps(t.get("examples", [])),
                    prev_topic_id,
                ),
            )
            topic_id = t_cur.lastrowid
            prev_topic_id = topic_id

            for q in t.get("questions", []):
                conn.execute(
                    """
                    INSERT INTO questions (
                        subject_id, topic_id, owner_user_id, question_type, difficulty,
                        prompt, code_starter, options_json, correct_answer, rubric_keywords_json,
                        expected_output, explanation, hints_json, source_type, source_ref, created_at
                    ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'verified_bank', ?, ?)
                    """,
                    (
                        subject_id,
                        topic_id,
                        q["question_type"],
                        q["difficulty"],
                        q["prompt"],
                        q.get("code_starter", ""),
                        json.dumps(q.get("options", [])),
                        q["correct_answer"],
                        json.dumps(q.get("rubric_keywords", [])),
                        q.get("expected_output", ""),
                        q["explanation"],
                        json.dumps(q.get("hints", [])),
                        f"SmartLearn Verified Bank ({subj['name']})",
                        now,
                    ),
                )


def _iso_days_ago(days: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def seed_demo_student(conn) -> int:
    row = conn.execute("SELECT id FROM users WHERE email = ?", ("rahul@smartlearn.ai",)).fetchone()
    if row:
        return row["id"]

    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO users (
            full_name, username, email, password_hash, avatar_data, institution, department,
            year_of_study, knowledge_level, preferred_language, preferred_method,
            daily_goal, preferred_difficulty, topics_of_interest, created_at, updated_at
        ) VALUES (?, 'rahul', ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Rahul Sharma",
            "rahul@smartlearn.ai",
            hash_password("smartlearn123"),
            "National Institute of Technology",
            "Computer Science & Engineering",
            "3rd Year",
            "Intermediate",
            "English",
            "Practical Examples",
            5,
            "Adaptive",
            json.dumps(["Python", "Algorithms", "SQL Optimization", "Applied AI"]),
            _iso_days_ago(14),
            now,
        ),
    )
    user_id = cur.lastrowid

    # Enroll Rahul in 4 popular built-in subjects
    subj_map = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM subjects WHERE is_custom = 0").fetchall()}
    for slug in ("python", "data-structures", "dbms", "javascript"):
        if slug in subj_map:
            conn.execute(
                "INSERT OR IGNORE INTO user_subjects (user_id, subject_id, added_at) VALUES (?, ?, ?)",
                (user_id, subj_map[slug], _iso_days_ago(12)),
            )

    py_id = subj_map["python"]
    ds_id = subj_map["data-structures"]
    dbms_id = subj_map["dbms"]

    topics_map = {
        (r["subject_id"], r["name"]): r["id"]
        for r in conn.execute("SELECT id, subject_id, name FROM topics").fetchall()
    }

    def get_q(subject_id, topic_name, offset=0):
        tid = topics_map.get((subject_id, topic_name))
        if not tid:
            return None
        rows = conn.execute(
            "SELECT * FROM questions WHERE topic_id = ? ORDER BY id ASC",
            (tid,),
        ).fetchall()
        return rows[offset] if offset < len(rows) else (rows[0] if rows else None)

    # Create two realistic past completed diagnostic sessions
    sess1_id = conn.execute(
        """
        INSERT INTO assessment_sessions (
            user_id, subject_id, topic_id, session_type, difficulty_mode,
            target_count, current_count, status, current_difficulty, score_percent,
            report_json, started_at, completed_at
        ) VALUES (?, ?, NULL, 'diagnostic', 'Adaptive', 6, 6, 'completed', 'medium', 83.3, '{}', ?, ?)
        """,
        (user_id, py_id, _iso_days_ago(6), _iso_days_ago(6)),
    ).lastrowid

    sess2_id = conn.execute(
        """
        INSERT INTO assessment_sessions (
            user_id, subject_id, topic_id, session_type, difficulty_mode,
            target_count, current_count, status, current_difficulty, score_percent,
            report_json, started_at, completed_at
        ) VALUES (?, ?, NULL, 'diagnostic', 'Adaptive', 6, 6, 'completed', 'easy', 50.0, '{}', ?, ?)
        """,
        (user_id, py_id, _iso_days_ago(2), _iso_days_ago(2)),
    ).lastrowid

    sess3_id = conn.execute(
        """
        INSERT INTO assessment_sessions (
            user_id, subject_id, topic_id, session_type, difficulty_mode,
            target_count, current_count, status, current_difficulty, score_percent,
            report_json, started_at, completed_at
        ) VALUES (?, ?, NULL, 'daily_challenge', 'Adaptive', 3, 3, 'completed', 'medium', 66.7, '{}', ?, ?)
        """,
        (user_id, ds_id, _iso_days_ago(1), _iso_days_ago(1)),
    ).lastrowid

    # Seed realistic attempts (Functions intentionally weak so insight matches prompt naturally)
    seeded_attempts = [
        (sess1_id, py_id, "Python Basics", 0, True, 1.0, 9200, 6.0),
        (sess1_id, py_id, "Python Basics", 1, True, 1.0, 11400, 6.0),
        (sess1_id, py_id, "Variables and Data Types", 0, True, 1.0, 10800, 6.0),
        (sess1_id, py_id, "Variables and Data Types", 1, True, 1.0, 13200, 6.0),
        (sess1_id, py_id, "Conditional Statements", 0, True, 1.0, 14500, 5.5),
        (sess1_id, py_id, "Conditional Statements", 1, False, 0.0, 21000, 5.5),
        (sess2_id, py_id, "Loops", 0, True, 1.0, 13600, 2.5),
        (sess2_id, py_id, "Loops", 1, False, 0.0, 24800, 2.5),
        (sess2_id, py_id, "Functions", 0, True, 1.0, 16500, 2.0),
        (sess2_id, py_id, "Functions", 2, False, 0.0, 29400, 2.0),
        (sess2_id, py_id, "Functions", 3, False, 0.0, 31200, 2.0),
        (sess2_id, py_id, "Lists and Tuples", 0, True, 1.0, 14100, 2.0),
        (sess3_id, ds_id, "Arrays and Big-O Complexity", 0, True, 1.0, 11900, 1.2),
        (sess3_id, ds_id, "Stacks and Queues", 0, True, 1.0, 15200, 1.1),
        (sess3_id, dbms_id, "Relational Model and SQL Basics", 0, False, 0.0, 22400, 1.0),
    ]

    for sess_id, sid, tname, qoff, is_ok, sc, rt, days in seeded_attempts:
        q = get_q(sid, tname, qoff)
        if not q:
            continue
        ans = q["correct_answer"] if is_ok else "Incorrect option"
        conn.execute(
            """
            INSERT INTO question_attempts (
                session_id, user_id, subject_id, topic_id, question_id, user_answer,
                is_correct, score, difficulty, question_type, response_time_ms,
                hint_used_count, selection_reason, ai_feedback_json, attempted_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, '{}', ?)
            """,
            (
                sess_id, user_id, sid, q["topic_id"], q["id"], ans,
                1 if is_ok else 0, sc, q["difficulty"], q["question_type"], rt,
                "Calibrating topic mastery from diagnostic history", _iso_days_ago(days),
            ),
        )

    # Seed corresponding topic_mastery rows directly reflecting Rahul's attempts
    mastery_seed = [
        (py_id, "Python Basics", 88.0, 2, 2, 0, 0, 10300, "medium", 0, 6.0),
        (py_id, "Variables and Data Types", 84.0, 2, 2, 0, 0, 12000, "medium", 0, 6.0),
        (py_id, "Conditional Statements", 72.0, 2, 1, 1, 1, 17750, "medium", 0, 5.5),
        (py_id, "Loops", 62.0, 2, 1, 1, 1, 19200, "easy", 0, 2.5),
        (py_id, "Functions", 38.0, 3, 1, 2, 2, 25700, "easy", 1, 2.0),
        (py_id, "Lists and Tuples", 64.0, 1, 1, 0, 0, 14100, "medium", 0, 2.0),
        (ds_id, "Arrays and Big-O Complexity", 74.0, 1, 1, 0, 0, 11900, "medium", 0, 1.2),
        (ds_id, "Stacks and Queues", 70.0, 1, 1, 0, 0, 15200, "medium", 0, 1.1),
        (dbms_id, "Relational Model and SQL Basics", 42.0, 1, 0, 1, 1, 22400, "easy", 0, 1.0),
    ]
    for sid, tname, score, att, cor, inc, cm, avg_rt, diff, gap, days in mastery_seed:
        tid = topics_map.get((sid, tname))
        if not tid:
            continue
        conn.execute(
            """
            INSERT OR REPLACE INTO topic_mastery (
                user_id, subject_id, topic_id, mastery_score, attempts_count,
                correct_count, incorrect_count, consecutive_misses, avg_response_time_ms,
                current_difficulty, is_gap_flagged, last_practiced_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, sid, tid, score, att, cor, inc, cm, avg_rt, diff, gap, _iso_days_ago(days), now),
        )

    # Save reports for seeded diagnostic sessions
    from adaptive_engine import build_session_report
    for sid in (sess1_id, sess2_id, sess3_id):
        rep = build_session_report(conn, user_id, sid)
        conn.execute("UPDATE assessment_sessions SET report_json = ? WHERE id = ?", (json.dumps(rep), sid))

    # Notifications derived from actual weak areas & retention
    fn_tid = topics_map.get((py_id, "Functions"))
    conn.execute(
        """
        INSERT INTO recommendations (user_id, subject_id, topic_id, title, message, priority, reason_type, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, 'high', 'knowledge_gap', 0, ?)
        """,
        (
            user_id, py_id, fn_tid,
            "Reinforce Python Functions",
            "Your Functions topic needs improvement (38% mastery). Practise 5 targeted questions before moving to Object-Oriented Programming.",
            _iso_days_ago(0.5),
        ),
    )

    conn.execute(
        """
        INSERT INTO notifications (user_id, title, message, notif_type, is_read, created_at)
        VALUES
            (?, 'Knowledge Gap Detected', 'Functions dropped to 38% mastery after 2 consecutive misses. A foundational review is queued.', 'gap', 0, ?),
            (?, 'Daily Smart Challenge Ready', '5 personalised questions selected from your weak and due-for-revision topics.', 'challenge', 0, ?),
            (?, 'Retention Reminder', 'Python Basics has not been reviewed for 6 days. A quick check will lock in mastery.', 'retention', 1, ?)
        """,
        (user_id, _iso_days_ago(0.3), user_id, _iso_days_ago(0.1), user_id, _iso_days_ago(1.0)),
    )

    return user_id


def ensure_seeded() -> None:
    conn = get_conn()
    try:
        seed_built_in_subjects(conn)
        seed_demo_student(conn)
        conn.commit()
    finally:
        conn.close()
