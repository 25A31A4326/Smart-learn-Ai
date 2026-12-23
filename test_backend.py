import io
import os
import sys
import tempfile
from pathlib import Path
from reportlab.pdfgen import canvas

tmp_db = Path(tempfile.gettempdir()) / "smartlearn_e2e_verify.db"
if tmp_db.exists():
    tmp_db.unlink()
os.environ["DATABASE_PATH"] = str(tmp_db)
os.environ["SMARTLEARN_DB_PATH"] = str(tmp_db)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import app as backend_app


def make_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    lines = [
        "Quantum Computing Lecture Notes",
        "A qubit is the basic unit of quantum information that can exist in superposition.",
        "Superposition lets a qubit represent a linear combination of basis zero and one states.",
        "Quantum entanglement creates strong non-classical correlations between multiple qubits.",
        "The Hadamard gate maps a computational basis state into an equal superposition state.",
        "Measurement collapses a quantum superposition into a classical bit zero or one.",
        "Shor algorithm factors large integers exponentially faster than known classical methods.",
        "Grover algorithm accelerates unstructured search with a quadratic speedup factor.",
        "Decoherence happens when environmental noise disrupts quantum phase stability.",
        "Quantum error correction encodes logical qubits across redundant physical qubits.",
    ]
    y = 780
    for line in lines:
        c.drawString(60, y, line)
        y -= 28
    c.save()
    return buf.getvalue()


def main():
    client = backend_app.app.test_client()

    # 1. Health check
    r = client.get("/api/health")
    assert r.status_code == 200, r.data
    print("[PASS] /api/health ->", r.get_json()["ai"]["mode_label"])

    # 2. Demo login
    r = client.post("/api/auth/demo")
    assert r.status_code == 200, r.data
    tok = r.get_json()["token"]
    hdr = {"Authorization": f"Bearer {tok}"}
    assert r.get_json()["user"]["full_name"] == "Rahul Sharma"
    print("[PASS] /api/auth/demo -> Rahul Sharma")

    # 3. Dashboard
    r = client.get("/api/dashboard", headers=hdr)
    assert r.status_code == 200, r.data
    dash = r.get_json()
    assert dash["progress"]["questions_completed"] > 0
    assert "Functions" in dash["insight"]["message"]
    print("[PASS] /api/dashboard ->", dash["progress"])

    # 4. Notifications
    r = client.get("/api/notifications", headers=hdr)
    assert r.status_code == 200, r.data
    print("[PASS] /api/notifications ->", len(r.get_json().get("notifications", [])), "items")

    # 5. All 12 built-in subjects
    r = client.get("/api/subjects", headers=hdr)
    assert r.status_code == 200, r.data
    subjs = r.get_json()
    assert len(subjs["built_in"]) == 12, f"Expected 12 built-in subjects, got {len(subjs['built_in'])}"
    py_id = next(s["id"] for s in subjs["built_in"] if s["name"] == "Python")
    print("[PASS] /api/subjects -> 12 built-in subjects present")

    # 6. Learning path + topic details
    r = client.get(f"/api/learning-path?subject_id={py_id}", headers=hdr)
    assert r.status_code == 200, r.data
    lp = r.get_json()
    topics = lp["active_path"]["topics"]
    assert len(topics) == 7, f"Expected 7 Python topics, got {len(topics)}"
    fn_topic = next(t for t in topics if t["name"] == "Functions")
    r2 = client.get(f"/api/topics/{fn_topic['id']}", headers=hdr)
    assert r2.status_code == 200, r2.data
    td = r2.get_json()
    print("[PASS] /api/learning-path -> 7 Python topics; Functions detail has", len(td.get("practice_questions", [])), "practice Qs")

    # 7. Adaptive diagnostic assessment
    r = client.post("/api/assessments/start", json={"subject_id": py_id, "mode": "overall", "target_count": 5}, headers=hdr)
    assert r.status_code == 200, r.data
    a = r.get_json()
    sid = a["session"]["id"]
    q = a["question"]
    completed_report = None
    for _ in range(7):
        ans = q["options"][0] if q.get("options") else "def example(a, b=0): return a + b runtime interpreter value identity"
        r = client.post(
            f"/api/assessments/{sid}/answer",
            json={"question_id": q["id"], "answer": ans, "response_time_ms": 14000, "hint_used_count": 0},
            headers=hdr,
        )
        assert r.status_code == 200, r.data
        res = r.get_json()
        if res["session"]["status"] == "completed" or not res.get("next_question"):
            completed_report = res["report"]
            break
        q = res["next_question"]
    assert completed_report is not None
    print("[PASS] Adaptive diagnostic -> completed! score:", completed_report["overall_score"])

    # 8. Daily Smart Challenge
    r = client.get("/api/daily-challenge", headers=hdr)
    assert r.status_code == 200, r.data
    dc = r.get_json()
    if dc["today_session"] is None:
        r_st = client.post("/api/daily-challenge/start", json={"difficulty_mode": "Adaptive"}, headers=hdr)
        assert r_st.status_code == 200, r_st.data
        print("[PASS] Daily Smart Challenge -> started session", r_st.get_json()["session"]["id"])
    else:
        print("[PASS] Daily Smart Challenge -> existing session", dc["today_session"]["status"])

    # 9. Profile & analytics
    r = client.get("/api/profile", headers=hdr)
    assert r.status_code == 200, r.data
    prof = r.get_json()
    actual = prof["analytics"]["actual_metrics"]
    assert actual["total_questions_attempted"] >= 15
    print("[PASS] /api/profile -> attempted:", actual["total_questions_attempted"], "accuracy:", actual["overall_accuracy"])

    # 10. Custom subject WITHOUT documents -> Additional Information Required
    r = client.post(
        "/api/subjects/custom",
        json={"name": "Astrophysics Test", "description": "Intro to stars.", "topics": "Nebulae", "knowledge_level": "Beginner"},
        headers=hdr,
    )
    assert r.status_code in (200, 201), r.data
    astro_id = r.get_json()["subject"]["id"]
    astro_status = r.get_json()["subject"]["status"]
    assert astro_status == "Additional Information Required", astro_status
    r_refuse = client.post("/api/assessments/start", json={"subject_id": astro_id, "mode": "overall"}, headers=hdr)
    assert r_refuse.status_code in (400, 422), f"Expected refusal, got {r_refuse.status_code}"
    print("[PASS] Custom subject (no docs) -> status 'Additional Information Required' & refused fabrication")

    # 11. Custom subject WITH PDF -> Knowledge Ready -> RAG diagnostic works!
    r = client.post(
        "/api/subjects/custom",
        json={"name": "Quantum RAG Test", "description": "Qubits, superposition, gates, entanglement.", "topics": "Qubits\nQuantum Gates", "knowledge_level": "Intermediate"},
        headers=hdr,
    )
    assert r.status_code in (200, 201), r.data
    qc_id = r.get_json()["subject"]["id"]
    r_up = client.post(
        f"/api/subjects/custom/{qc_id}/documents",
        data={"files": (io.BytesIO(make_pdf()), "quantum_notes.pdf")},
        content_type="multipart/form-data",
        headers=hdr,
    )
    assert r_up.status_code == 200, r_up.data
    qc_status = r_up.get_json()["processing"]["status"]
    assert qc_status == "Knowledge Ready", r_up.get_json()
    r_diag_qc = client.post("/api/assessments/start", json={"subject_id": qc_id, "mode": "overall", "max_questions": 3}, headers=hdr)
    assert r_diag_qc.status_code == 200, r_diag_qc.data
    print("[PASS] Custom subject (with PDF) -> 'Knowledge Ready' & RAG diagnostic started!")

    # Cleanup custom test subjects
    client.delete(f"/api/subjects/custom/{astro_id}", headers=hdr)
    client.delete(f"/api/subjects/custom/{qc_id}", headers=hdr)

    # 12. Multi-student isolation check
    r_reg = client.post(
        "/api/auth/register",
        json={"full_name": "Priya Nair", "email": "priya_verify@smartlearn.ai", "password": "password123"},
    )
    assert r_reg.status_code in (200, 201), r_reg.data
    priya_hdr = {"Authorization": f"Bearer {r_reg.get_json()['token']}"}
    r_pp = client.get("/api/profile", headers=priya_hdr)
    assert r_pp.status_code == 200
    assert r_pp.get_json()["analytics"]["actual_metrics"]["total_questions_attempted"] == 0
    print("[PASS] Multi-student data isolation verified")

    if tmp_db.exists():
        try:
            tmp_db.unlink()
        except PermissionError:
            pass
    print("\nALL 12 END-TO-END BACKEND TESTS PASSED!")


if __name__ == "__main__":
    main()
