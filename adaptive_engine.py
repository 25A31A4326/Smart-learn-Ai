"""
Intelligent Student Knowledge Model & Adaptive Question Selection Engine.

Implements a transparent, extensible hybrid rule-based + Bayesian-inspired
mastery estimator (no fake ML training claims). Designed so an ML/BKT/DKT model
can replace `update_mastery_state` without changing API contracts.
"""

import re
import json
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from db import utc_now_iso, safe_json_loads

DIFFICULTY_ORDER = ["easy", "medium", "hard"]
DIFFICULTY_WEIGHT = {"easy": 0.85, "medium": 1.0, "hard": 1.25}


def _next_diff_up(diff: str) -> str:
    idx = DIFFICULTY_ORDER.index(diff) if diff in DIFFICULTY_ORDER else 0
    return DIFFICULTY_ORDER[min(len(DIFFICULTY_ORDER) - 1, idx + 1)]


def _next_diff_down(diff: str) -> str:
    idx = DIFFICULTY_ORDER.index(diff) if diff in DIFFICULTY_ORDER else 1
    return DIFFICULTY_ORDER[max(0, idx - 1)]


def evaluate_answer(question_row, user_answer: str) -> Tuple[bool, float]:
    """
    Evaluates MCQ, conceptual, and coding responses safely (no arbitrary exec).
    Returns (is_correct, score_0_to_1).
    """
    qtype = question_row["question_type"]
    correct = (question_row["correct_answer"] or "").strip()
    ans = (user_answer or "").strip()

    if not ans:
        return False, 0.0

    if qtype == "mcq":
        is_ok = ans.lower() == correct.lower()
        return is_ok, (1.0 if is_ok else 0.0)

    # Conceptual or coding rubric matching
    rubric = safe_json_loads(question_row["rubric_keywords_json"], [])
    ans_low = ans.lower()
    if rubric:
        hits = 0
        for kw in rubric:
            kw_low = str(kw).lower().strip()
            if kw_low and kw_low in ans_low:
                hits += 1
        ratio = hits / max(len(rubric), 1)
        # Boost slightly if very close to exact expected output or normalized answer
        norm_ans = re.sub(r"\s+", " ", ans_low)
        norm_cor = re.sub(r"\s+", " ", correct.lower())
        if norm_ans == norm_cor or (len(norm_cor) >= 8 and norm_cor in norm_ans):
            return True, 1.0
        if qtype == "coding":
            is_ok = ratio >= 0.55
            return is_ok, round(min(1.0, ratio), 2)
        else:
            is_ok = ratio >= 0.45 and len(ans.split()) >= 5
            return is_ok, round(min(1.0, ratio), 2)

    # Fallback token overlap
    ans_tokens = set(re.findall(r"[a-z0-9]+", ans_low))
    cor_tokens = set(re.findall(r"[a-z0-9]+", correct.lower()))
    if not cor_tokens:
        return False, 0.0
    overlap = len(ans_tokens & cor_tokens) / len(cor_tokens)
    return overlap >= 0.5, round(overlap, 2)


def update_mastery_state(
    conn,
    user_id: int,
    subject_id: int,
    topic_id: int,
    is_correct: bool,
    score: float,
    difficulty: str,
    response_time_ms: int,
) -> Dict:
    """
    Hybrid mastery update rule (Bayesian-inspired exponential smoothing weighted
    by difficulty & response consistency). Extensible for future BKT/DKT integration.
    """
    row = conn.execute(
        "SELECT * FROM topic_mastery WHERE user_id = ? AND topic_id = ?",
        (user_id, topic_id),
    ).fetchone()

    now_iso = utc_now_iso()
    weight = DIFFICULTY_WEIGHT.get(difficulty, 1.0)

    if not row:
        attempts = 1
        correct_cnt = 1 if is_correct else 0
        incorrect_cnt = 0 if is_correct else 1
        consec_misses = 0 if is_correct else 1
        base = 42.0 if is_correct else 18.0
        new_mastery = max(5.0, min(98.0, base * (0.9 + 0.1 * weight)))
        avg_rt = float(max(0, response_time_ms))
        next_diff = _next_diff_up("easy") if is_correct else "easy"
        gap_flagged = 0
        conn.execute(
            """
            INSERT INTO topic_mastery (
                user_id, subject_id, topic_id, mastery_score, attempts_count,
                correct_count, incorrect_count, consecutive_misses, avg_response_time_ms,
                current_difficulty, is_gap_flagged, last_practiced_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, subject_id, topic_id, round(new_mastery, 1), attempts,
                correct_cnt, incorrect_cnt, consec_misses, round(avg_rt, 1),
                next_diff, gap_flagged, now_iso, now_iso,
            ),
        )
    else:
        attempts = row["attempts_count"] + 1
        correct_cnt = row["correct_count"] + (1 if is_correct else 0)
        incorrect_cnt = row["incorrect_count"] + (0 if is_correct else 1)
        consec_misses = 0 if is_correct else (row["consecutive_misses"] + 1)

        prev_mastery = float(row["mastery_score"])
        target = 100.0 * score * (0.85 + 0.15 * weight) if is_correct else max(5.0, 22.0 * score)
        # Adaptive learning rate: faster earlier, smoother with more evidence
        alpha = max(0.18, min(0.38, 1.0 / (1.0 + 0.25 * row["attempts_count"])))
        new_mastery = (1.0 - alpha) * prev_mastery + alpha * min(100.0, target)
        if not is_correct:
            new_mastery = min(new_mastery, max(8.0, prev_mastery - 4.0))
        new_mastery = round(max(0.0, min(100.0, new_mastery)), 1)

        prev_rt = float(row["avg_response_time_ms"])
        avg_rt = ((prev_rt * row["attempts_count"]) + max(0, response_time_ms)) / attempts

        cur_diff = row["current_difficulty"] or "easy"
        if is_correct:
            next_diff = _next_diff_up(cur_diff)
        else:
            next_diff = _next_diff_down(cur_diff)

        gap_flagged = 1 if (consec_misses >= 2 or (attempts >= 3 and new_mastery < 55.0)) else 0

        conn.execute(
            """
            UPDATE topic_mastery
            SET mastery_score = ?, attempts_count = ?, correct_count = ?, incorrect_count = ?,
                consecutive_misses = ?, avg_response_time_ms = ?, current_difficulty = ?,
                is_gap_flagged = ?, last_practiced_at = ?, updated_at = ?
            WHERE user_id = ? AND topic_id = ?
            """,
            (
                new_mastery, attempts, correct_cnt, incorrect_cnt,
                consec_misses, round(avg_rt, 1), next_diff,
                gap_flagged, now_iso, now_iso, user_id, topic_id,
            ),
        )

    return {
        "mastery_score": round(new_mastery, 1),
        "attempts_count": attempts,
        "correct_count": correct_cnt,
        "incorrect_count": incorrect_cnt,
        "consecutive_misses": consec_misses,
        "current_difficulty": next_diff,
        "is_gap_flagged": bool(gap_flagged),
    }


def _days_since(iso_str: Optional[str]) -> Optional[float]:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0)
    except Exception:
        return None


def select_next_adaptive_question(
    conn,
    user_id: int,
    session_row,
) -> Tuple[Optional[dict], str]:
    """
    Selects the best next question for a diagnostic, topic practice, or daily challenge session.
    Returns (question_dict_or_none, human_readable_selection_reason).
    """
    subject_id = session_row["subject_id"]
    topic_id = session_row["topic_id"]
    desired_diff = session_row["current_difficulty"] or "easy"
    session_type = session_row["session_type"]

    # Questions already answered in THIS session
    answered_this_session = {
        r["question_id"]
        for r in conn.execute(
            "SELECT question_id FROM question_attempts WHERE session_id = ?",
            (session_row["id"],),
        ).fetchall()
    }

    # Mastered questions (correctly answered previously at least once) to avoid repetition
    previously_correct = {
        r["question_id"]
        for r in conn.execute(
            "SELECT DISTINCT question_id FROM question_attempts WHERE user_id = ? AND is_correct = 1",
            (user_id,),
        ).fetchall()
    }

    # Topic mastery map
    mastery_rows = conn.execute(
        "SELECT * FROM topic_mastery WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    mastery_map = {r["topic_id"]: dict(r) for r in mastery_rows}

    # Last attempt in this session (to react immediately to incorrect/repeated misses)
    last_attempt = conn.execute(
        """
        SELECT topic_id, is_correct, difficulty
        FROM question_attempts
        WHERE session_id = ?
        ORDER BY id DESC LIMIT 1
        """,
        (session_row["id"],),
    ).fetchone()

    # Build candidate pool
    if session_type == "daily_challenge":
        # Pool from all enrolled subjects that are Knowledge Ready
        rows = conn.execute(
            """
            SELECT q.*, t.name AS topic_name, t.prerequisite_topic_id, s.name AS subject_name
            FROM questions q
            JOIN topics t ON t.id = q.topic_id
            JOIN subjects s ON s.id = q.subject_id
            JOIN user_subjects us ON us.subject_id = s.id AND us.user_id = ?
            WHERE s.status = 'Knowledge Ready'
              AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)
            """,
            (user_id, user_id),
        ).fetchall()
    elif topic_id:
        rows = conn.execute(
            """
            SELECT q.*, t.name AS topic_name, t.prerequisite_topic_id, s.name AS subject_name
            FROM questions q
            JOIN topics t ON t.id = q.topic_id
            JOIN subjects s ON s.id = q.subject_id
            WHERE q.subject_id = ? AND q.topic_id = ?
              AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)
            """,
            (subject_id, topic_id, user_id),
        ).fetchall()
        # If single-topic pool ran dry and last answer was wrong, allow pulling prerequisite foundational question
        if not [r for r in rows if r["id"] not in answered_this_session]:
            topic_meta = conn.execute("SELECT prerequisite_topic_id FROM topics WHERE id = ?", (topic_id,)).fetchone()
            if topic_meta and topic_meta["prerequisite_topic_id"]:
                prereq_rows = conn.execute(
                    """
                    SELECT q.*, t.name AS topic_name, t.prerequisite_topic_id, s.name AS subject_name
                    FROM questions q
                    JOIN topics t ON t.id = q.topic_id
                    JOIN subjects s ON s.id = q.subject_id
                    WHERE q.topic_id = ? AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)
                    """,
                    (topic_meta["prerequisite_topic_id"], user_id),
                ).fetchall()
                rows = list(rows) + list(prereq_rows)
    else:
        rows = conn.execute(
            """
            SELECT q.*, t.name AS topic_name, t.prerequisite_topic_id, s.name AS subject_name
            FROM questions q
            JOIN topics t ON t.id = q.topic_id
            JOIN subjects s ON s.id = q.subject_id
            WHERE q.subject_id = ?
              AND (q.owner_user_id IS NULL OR q.owner_user_id = ?)
            """,
            (subject_id, user_id),
        ).fetchall()

    candidates = [dict(r) for r in rows if r["id"] not in answered_this_session]
    if not candidates:
        return None, "No more unanswered questions available."

    # Score every candidate question by adaptive priority
    best_q = None
    best_score = -9999.0
    best_reason = ""

    diff_idx_target = DIFFICULTY_ORDER.index(desired_diff) if desired_diff in DIFFICULTY_ORDER else 0

    for q in candidates:
        score = 0.0
        reasons = []
        m = mastery_map.get(q["topic_id"])
        q_diff_idx = DIFFICULTY_ORDER.index(q["difficulty"]) if q["difficulty"] in DIFFICULTY_ORDER else 0

        # Difficulty alignment
        diff_dist = abs(q_diff_idx - diff_idx_target)
        score += (2.5 - diff_dist) * 20.0

        # Topic need / mastery
        if m is None:
            score += 32.0
            reasons.append("Untested topic — assessing baseline knowledge")
        else:
            m_val = float(m["mastery_score"])
            if m["is_gap_flagged"] or m["consecutive_misses"] >= 2:
                score += 48.0
                reasons.append(f"Priority knowledge gap ({int(round(m_val))}% mastery)")
            elif m_val < 55:
                score += 38.0
                reasons.append(f"Needs reinforcement ({int(round(m_val))}% mastery)")
            elif m_val < 80:
                score += 20.0
                reasons.append(f"Building mastery ({int(round(m_val))}% mastery)")
            else:
                # Mastered topics lower priority unless due for retention check
                days = _days_since(m.get("last_practiced_at"))
                if days is not None and days >= 4:
                    score += 24.0
                    reasons.append(f"Retention check ({int(days)} days since last review)")
                else:
                    score -= 18.0
                    reasons.append("Mastered topic check")

        # Reaction to immediately preceding answer
        if last_attempt:
            if not last_attempt["is_correct"]:
                if q["topic_id"] == last_attempt["topic_id"] and q_diff_idx <= DIFFICULTY_ORDER.index(last_attempt["difficulty"]):
                    score += 26.0
                    reasons.insert(0, "Stepped down after missed question to verify foundation")
                elif q["difficulty"] == "easy":
                    score += 12.0
            else:
                if q_diff_idx > DIFFICULTY_ORDER.index(last_attempt["difficulty"]):
                    score += 18.0
                    reasons.insert(0, "Increased difficulty after your correct answer")

        # Avoid repeating already-mastered exact questions
        if q["id"] in previously_correct:
            score -= 30.0
        else:
            score += 12.0

        if session_type == "diagnostic" and desired_diff == q["difficulty"]:
            if not reasons:
                reasons.append(f"Matched {desired_diff} diagnostic level")

        if score > best_score:
            best_score = score
            best_q = q
            best_reason = reasons[0] if reasons else f"Selected at {q['difficulty']} difficulty"

    if not best_q:
        return None, ""

    # Never leak correct_answer / rubric before submission
    formatted = {
        "id": best_q["id"],
        "subject_id": best_q["subject_id"],
        "subject_name": best_q["subject_name"],
        "topic_id": best_q["topic_id"],
        "topic_name": best_q["topic_name"],
        "question_type": best_q["question_type"],
        "difficulty": best_q["difficulty"],
        "prompt": best_q["prompt"],
        "code_starter": best_q["code_starter"] or "",
        "options": safe_json_loads(best_q["options_json"], []),
        "hints": safe_json_loads(best_q["hints_json"], []),
        "source_type": best_q["source_type"],
        "source_ref": best_q["source_ref"] or "",
        "selection_reason": best_reason,
    }
    return formatted, best_reason


def build_session_report(conn, user_id: int, session_id: int) -> Dict:
    session = conn.execute(
        "SELECT * FROM assessment_sessions WHERE id = ? AND user_id = ?",
        (session_id, user_id),
    ).fetchone()
    if not session:
        return {}

    attempts = conn.execute(
        """
        SELECT qa.*, t.name AS topic_name, s.name AS subject_name
        FROM question_attempts qa
        JOIN topics t ON t.id = qa.topic_id
        JOIN subjects s ON s.id = qa.subject_id
        WHERE qa.session_id = ? AND qa.user_id = ?
        ORDER BY qa.id ASC
        """,
        (session_id, user_id),
    ).fetchall()

    total = len(attempts)
    correct = sum(1 for a in attempts if a["is_correct"])
    score_percent = round((correct / total) * 100.0, 1) if total > 0 else 0.0
    avg_time_sec = round(sum(a["response_time_ms"] for a in attempts) / (total * 1000.0), 1) if total > 0 else 0.0

    by_topic: Dict[int, Dict] = {}
    for a in attempts:
        tid = a["topic_id"]
        if tid not in by_topic:
            by_topic[tid] = {
                "topic_id": tid,
                "topic_name": a["topic_name"],
                "subject_name": a["subject_name"],
                "attempted": 0,
                "correct": 0,
                "avg_time_ms": 0,
                "difficulties": [],
            }
        by_topic[tid]["attempted"] += 1
        by_topic[tid]["correct"] += 1 if a["is_correct"] else 0
        by_topic[tid]["avg_time_ms"] += a["response_time_ms"]
        by_topic[tid]["difficulties"].append(a["difficulty"])

    topic_breakdown = []
    strong_topics = []
    weak_topics = []
    for tid, info in by_topic.items():
        acc = round((info["correct"] / info["attempted"]) * 100.0, 1)
        m_row = conn.execute(
            "SELECT mastery_score, is_gap_flagged FROM topic_mastery WHERE user_id = ? AND topic_id = ?",
            (user_id, tid),
        ).fetchone()
        mastery = round(float(m_row["mastery_score"]), 1) if m_row else acc
        gap = bool(m_row["is_gap_flagged"]) if m_row else False
        entry = {
            "topic_id": tid,
            "topic_name": info["topic_name"],
            "subject_name": info["subject_name"],
            "attempted": info["attempted"],
            "correct": info["correct"],
            "accuracy": acc,
            "mastery_score": mastery,
            "is_gap_flagged": gap,
            "avg_time_sec": round(info["avg_time_ms"] / (info["attempted"] * 1000.0), 1),
        }
        topic_breakdown.append(entry)
        if acc >= 75.0:
            strong_topics.append(entry)
        elif acc < 60.0 or gap:
            weak_topics.append(entry)

    topic_breakdown.sort(key=lambda x: x["mastery_score"])

    # Recommended next topics
    recommended_next = []
    for wt in weak_topics:
        recommended_next.append(
            {
                "topic_id": wt["topic_id"],
                "topic_name": wt["topic_name"],
                "reason": f"Scored {wt['accuracy']}% in this assessment. Review core concepts and practise 3 foundational questions before moving ahead.",
                "priority": "high",
            }
        )
    if not recommended_next and session["subject_id"]:
        untested = conn.execute(
            """
            SELECT t.id, t.name FROM topics t
            LEFT JOIN topic_mastery tm ON tm.topic_id = t.id AND tm.user_id = ?
            WHERE t.subject_id = ? AND (tm.topic_id IS NULL OR tm.mastery_score < 80)
            ORDER BY COALESCE(tm.mastery_score, 0) ASC, t.order_index ASC
            LIMIT 2
            """,
            (user_id, session["subject_id"]),
        ).fetchall()
        for ut in untested:
            recommended_next.append(
                {
                    "topic_id": ut["id"],
                    "topic_name": ut["name"],
                    "reason": "Next logical step to expand mastery across your subject.",
                    "priority": "medium",
                }
            )

    areas_to_improve = [
        f"{w['topic_name']} ({w['accuracy']}% accuracy — {'repeated mistake gap flagged' if w['is_gap_flagged'] else 'needs reinforcement'})"
        for w in weak_topics
    ]

    report = {
        "session_id": session_id,
        "overall_score": score_percent,
        "total_questions": total,
        "correct_answers": correct,
        "incorrect_answers": total - correct,
        "avg_response_time_sec": avg_time_sec,
        "topic_breakdown": topic_breakdown,
        "strong_topics": strong_topics,
        "weak_topics": weak_topics,
        "areas_requiring_improvement": areas_to_improve,
        "recommended_next_topics": recommended_next,
        "completed_at": utc_now_iso(),
    }
    return report


def compute_learning_path_for_subject(conn, user_id: int, subject_id: int) -> Dict:
    subject = conn.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,)).fetchone()
    if not subject:
        return {}

    topics = conn.execute(
        "SELECT * FROM topics WHERE subject_id = ? ORDER BY order_index ASC",
        (subject_id,),
    ).fetchall()

    mastery_rows = conn.execute(
        "SELECT * FROM topic_mastery WHERE user_id = ? AND subject_id = ?",
        (user_id, subject_id),
    ).fetchall()
    m_map = {r["topic_id"]: dict(r) for r in mastery_rows}

    # Find weakest practiced topic for dynamic recommendation highlight
    weak_candidates = [
        (t["id"], float(m_map[t["id"]]["mastery_score"]), t["name"])
        for t in topics
        if t["id"] in m_map and float(m_map[t["id"]]["mastery_score"]) < 65.0
    ]
    weak_candidates.sort(key=lambda x: x[1])
    top_weak_id = weak_candidates[0][0] if weak_candidates else None

    items = []
    completed_count = 0
    for idx, t in enumerate(topics):
        m = m_map.get(t["id"])
        mastery_score = round(float(m["mastery_score"]), 1) if m else 0.0
        attempts = int(m["attempts_count"]) if m else 0
        prereq_id = t["prerequisite_topic_id"]

        # Prerequisite unlock check: only lock advanced topics if prerequisite exists AND student has low mastery
        is_locked = False
        lock_reason = ""
        if prereq_id and idx >= 2 and prereq_id in m_map:
            pm = float(m_map[prereq_id]["mastery_score"])
            if pm < 40.0 and mastery_score == 0.0:
                prereq_name_row = conn.execute("SELECT name FROM topics WHERE id = ?", (prereq_id,)).fetchone()
                is_locked = True
                lock_reason = f"Reach at least 40% mastery in {prereq_name_row['name'] if prereq_name_row else 'prerequisite topic'} first."
        elif prereq_id and idx >= 5 and prereq_id not in m_map and mastery_score == 0.0:
            prereq_name_row = conn.execute("SELECT name FROM topics WHERE id = ?", (prereq_id,)).fetchone()
            is_locked = True
            lock_reason = f"Complete {prereq_name_row['name'] if prereq_name_row else 'earlier foundational topics'} to unlock."

        if is_locked:
            status = "Locked"
        elif mastery_score >= 78.0 and attempts >= 2:
            status = "Completed"
            completed_count += 1
        elif t["id"] == top_weak_id or (attempts > 0 and mastery_score < 65.0):
            status = "Recommended"
        elif attempts > 0:
            status = "In Progress"
        elif not any(x["status"] == "Recommended" for x in items) and idx == 0:
            status = "Recommended"
        else:
            status = "Recommended" if (top_weak_id is None and len([x for x in items if x["status"] == "Recommended"]) == 0 and mastery_score < 78.0) else "In Progress" if attempts > 0 else "Recommended" if (m is None and prereq_id in m_map and float(m_map[prereq_id]["mastery_score"]) >= 65.0) else "Not Started"

        # Normalize display status to strictly the 4 requested states:
        # Completed, In Progress, Recommended, Locked
        if status == "Not Started":
            status = "In Progress" if attempts > 0 else ("Recommended" if idx < 2 else "Locked" if is_locked else "In Progress")

        days_ago = _days_since(m["last_practiced_at"]) if m else None
        needs_revision = bool(days_ago is not None and ((mastery_score >= 70 and days_ago >= 5) or (mastery_score < 70 and days_ago >= 2)))

        q_count = conn.execute(
            "SELECT COUNT(*) AS c FROM questions WHERE topic_id = ? AND (owner_user_id IS NULL OR owner_user_id = ?)",
            (t["id"], user_id),
        ).fetchone()["c"]

        items.append(
            {
                "id": t["id"],
                "order_index": t["order_index"],
                "name": t["name"],
                "description": t["description"],
                "status": status,
                "mastery_score": mastery_score,
                "attempts_count": attempts,
                "correct_count": int(m["correct_count"]) if m else 0,
                "is_gap_flagged": bool(m["is_gap_flagged"]) if m else False,
                "needs_revision": needs_revision,
                "days_since_practice": round(days_ago, 1) if days_ago is not None else None,
                "lock_reason": lock_reason,
                "question_count": q_count,
                "prerequisite_topic_id": prereq_id,
            }
        )

    # Dynamic AI Recommended Topics list
    ai_recs = []
    for item in sorted(items, key=lambda x: (0 if x["is_gap_flagged"] else 1, x["mastery_score"] if x["attempts_count"] > 0 else 50)):
        if item["attempts_count"] > 0 and item["mastery_score"] < 65.0:
            ai_recs.append(
                {
                    "topic_id": item["id"],
                    "topic_name": item["name"],
                    "priority": "high",
                    "message": f"Your {item['name']} topic needs improvement ({item['mastery_score']}% mastery). We recommend practising {item['name']} before moving to advanced topics.",
                }
            )
        elif item["needs_revision"]:
            ai_recs.append(
                {
                    "topic_id": item["id"],
                    "topic_name": item["name"],
                    "priority": "medium",
                    "message": f"Retention check suggested for {item['name']} — it has been {int(item['days_since_practice'])} days since your last practice.",
                }
            )
        if len(ai_recs) >= 3:
            break

    if not ai_recs and items:
        first_pending = next((x for x in items if x["status"] != "Completed" and x["status"] != "Locked"), items[0])
        ai_recs.append(
            {
                "topic_id": first_pending["id"],
                "topic_name": first_pending["name"],
                "priority": "medium",
                "message": f"Start or continue with {first_pending['name']} to calibrate your knowledge level in {subject['name']}.",
            }
        )

    strong = [x for x in items if x["attempts_count"] > 0 and x["mastery_score"] >= 75.0]
    weak = [x for x in items if x["attempts_count"] > 0 and x["mastery_score"] < 60.0]

    return {
        "subject": {
            "id": subject["id"],
            "name": subject["name"],
            "slug": subject["slug"],
            "description": subject["description"],
            "is_custom": bool(subject["is_custom"]),
            "status": subject["status"],
            "status_message": subject["status_message"],
            "source_summary": subject["source_summary"],
            "knowledge_level": subject["knowledge_level"],
        },
        "topics": items,
        "ai_recommendations": ai_recs,
        "progress": {
            "completed_topics": completed_count,
            "pending_topics": max(0, len(items) - completed_count),
            "total_topics": len(items),
            "overall_mastery": round(sum(x["mastery_score"] for x in items) / max(len(items), 1), 1) if items else 0.0,
            "strong_topics": strong,
            "weak_topics": weak,
        },
    }


def compute_predictions_and_analytics(conn, user_id: int) -> Dict:
    """
    Computes ACTUAL metrics directly from DB attempts and SEPARATELY computes
    ESTIMATED predictions only when sufficient data exists.
    """
    attempts = conn.execute(
        """
        SELECT qa.*, t.name AS topic_name, s.name AS subject_name
        FROM question_attempts qa
        JOIN topics t ON t.id = qa.topic_id
        JOIN subjects s ON s.id = qa.subject_id
        WHERE qa.user_id = ?
        ORDER BY qa.attempted_at ASC
        """,
        (user_id,),
    ).fetchall()

    total_attempted = len(attempts)
    correct_count = sum(1 for a in attempts if a["is_correct"])
    incorrect_count = total_attempted - correct_count
    accuracy = round((correct_count / total_attempted) * 100.0, 1) if total_attempted else 0.0
    avg_rt_sec = round(sum(a["response_time_ms"] for a in attempts) / (total_attempted * 1000.0), 1) if total_attempted else 0.0

    # Performance trends grouped by date (actual data)
    by_date: Dict[str, Dict] = {}
    for a in attempts:
        day = (a["attempted_at"] or "")[:10]
        if day not in by_date:
            by_date[day] = {"date": day, "attempted": 0, "correct": 0}
        by_date[day]["attempted"] += 1
        by_date[day]["correct"] += 1 if a["is_correct"] else 0

    trend_series = [
        {
            "date": d,
            "attempted": v["attempted"],
            "correct": v["correct"],
            "accuracy": round((v["correct"] / v["attempted"]) * 100.0, 1),
        }
        for d, v in sorted(by_date.items())
    ]

    # Topic mastery list (actual)
    mastery_rows = conn.execute(
        """
        SELECT tm.*, t.name AS topic_name, s.name AS subject_name
        FROM topic_mastery tm
        JOIN topics t ON t.id = tm.topic_id
        JOIN subjects s ON s.id = tm.subject_id
        WHERE tm.user_id = ?
        ORDER BY tm.mastery_score ASC
        """,
        (user_id,),
    ).fetchall()

    topic_profiles = []
    strong_topics = []
    weak_topics = []
    retention_alerts = []
    for r in mastery_rows:
        acc = round((r["correct_count"] / max(r["attempts_count"], 1)) * 100.0, 1)
        days_ago = _days_since(r["last_practiced_at"])
        tp = {
            "topic_id": r["topic_id"],
            "topic_name": r["topic_name"],
            "subject_id": r["subject_id"],
            "subject_name": r["subject_name"],
            "mastery_score": round(float(r["mastery_score"]), 1),
            "accuracy": acc,
            "attempts_count": r["attempts_count"],
            "correct_count": r["correct_count"],
            "incorrect_count": r["incorrect_count"],
            "is_gap_flagged": bool(r["is_gap_flagged"]),
            "current_difficulty": r["current_difficulty"],
            "days_since_practice": round(days_ago, 1) if days_ago is not None else None,
        }
        topic_profiles.append(tp)
        if tp["mastery_score"] >= 75.0:
            strong_topics.append(tp)
        elif tp["mastery_score"] < 60.0 or tp["is_gap_flagged"]:
            weak_topics.append(tp)
        if days_ago is not None and ((tp["mastery_score"] >= 70 and days_ago >= 5) or (tp["mastery_score"] < 70 and days_ago >= 2)):
            retention_alerts.append(
                {
                    "topic_id": tp["topic_id"],
                    "topic_name": tp["topic_name"],
                    "subject_name": tp["subject_name"],
                    "days_since_practice": round(days_ago, 1),
                    "reason": f"Not practised for {int(days_ago)} days — spaced revision recommended.",
                }
            )

    overall_progress = (
        round(sum(tp["mastery_score"] for tp in topic_profiles) / len(topic_profiles), 1)
        if topic_profiles
        else 0.0
    )

    # Estimated Predictions — strictly gated by minimum evidence!
    has_sufficient_data = total_attempted >= 5
    estimated_predictions = {
        "available": has_sufficient_data,
        "disclaimer": (
            "Estimated using SmartLearn AI's heuristic trend & knowledge-state engine from your historical attempts. These are guidance estimates, not guaranteed outcomes."
            if has_sufficient_data
            else "Complete at least 5 diagnostic questions to unlock estimated knowledge and trend predictions."
        ),
        "risk_topics": [],
        "projected_next_accuracy": None,
        "trend_direction": "insufficient_data",
    }

    if has_sufficient_data:
        for tp in weak_topics[:3]:
            risk_label = "High Attention Needed" if tp["mastery_score"] < 48 or tp["is_gap_flagged"] else "Moderate Review Needed"
            estimated_predictions["risk_topics"].append(
                {
                    "topic_name": tp["topic_name"],
                    "subject_name": tp["subject_name"],
                    "current_mastery": tp["mastery_score"],
                    "estimate_label": risk_label,
                    "suggested_questions": 5 if tp["mastery_score"] < 50 else 3,
                }
            )
        # Compare earlier half vs recent half of attempts
        mid = total_attempted // 2
        early_acc = (sum(1 for a in attempts[:mid] if a["is_correct"]) / max(mid, 1)) * 100.0
        late_acc = (sum(1 for a in attempts[mid:] if a["is_correct"]) / max(total_attempted - mid, 1)) * 100.0
        delta = late_acc - early_acc
        projected = max(15.0, min(98.0, late_acc + delta * 0.25))
        estimated_predictions["projected_next_accuracy"] = round(projected, 1)
        estimated_predictions["trend_direction"] = (
            "improving" if delta >= 5.0 else ("declining" if delta <= -5.0 else "steady")
        )

    return {
        "actual_metrics": {
            "total_questions_attempted": total_attempted,
            "correct_answers": correct_count,
            "incorrect_answers": incorrect_count,
            "overall_accuracy": accuracy,
            "average_response_time_sec": avg_rt_sec,
            "overall_learning_progress": overall_progress,
        },
        "performance_trends": trend_series,
        "topic_profiles": topic_profiles,
        "strong_topics": strong_topics,
        "weak_topics": weak_topics,
        "retention_alerts": retention_alerts,
        "estimated_predictions": estimated_predictions,
    }


def generate_daily_insight(conn, user_id: int) -> Dict:
    weak_row = conn.execute(
        """
        SELECT tm.mastery_score, tm.is_gap_flagged, tm.topic_id, tm.subject_id,
               t.name AS topic_name, s.name AS subject_name
        FROM topic_mastery tm
        JOIN topics t ON t.id = tm.topic_id
        JOIN subjects s ON s.id = tm.subject_id
        WHERE tm.user_id = ?
        ORDER BY tm.is_gap_flagged DESC, tm.mastery_score ASC
        LIMIT 1
        """,
        (user_id,),
    ).fetchone()

    user = conn.execute("SELECT daily_goal FROM users WHERE id = ?", (user_id,)).fetchone()
    goal = int(user["daily_goal"]) if user and user["daily_goal"] else 5

    if weak_row and float(weak_row["mastery_score"]) < 70.0:
        return {
            "message": f"Your {weak_row['topic_name']} topic needs more attention. Based on your recent performance ({int(round(weak_row['mastery_score']))}% mastery), we recommend practising {goal} personalised questions today.",
            "topic_id": weak_row["topic_id"],
            "topic_name": weak_row["topic_name"],
            "subject_id": weak_row["subject_id"],
            "subject_name": weak_row["subject_name"],
            "recommended_count": goal,
            "basis": "Based on actual recorded performance",
        }
    return {
        "message": f"Start a quick adaptive diagnostic assessment to calibrate your knowledge map and unlock tailored daily recommendations ({goal} questions/day goal).",
        "topic_id": None,
        "topic_name": None,
        "subject_id": None,
        "subject_name": None,
        "recommended_count": goal,
        "basis": "Baseline calibration prompt",
    }
