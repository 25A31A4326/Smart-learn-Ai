import os
import sys
import tempfile
from pathlib import Path

tmp_db = Path(tempfile.gettempdir()) / "smartlearn_coding_verify.db"
if tmp_db.exists():
    tmp_db.unlink()
os.environ["SMARTLEARN_DB_PATH"] = str(tmp_db)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import app as backend_app


def main():
    client = backend_app.app.test_client()
    tok = client.post("/api/auth/login", json={"identifier": "rahul", "password": "smartlearn123"}).get_json()["token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # 1. Runtimes + all 12 categories seeded
    rt = client.get("/api/coding/runtimes", headers=hdr).get_json()
    assert len(rt["categories"]) == 12
    assert rt["runtimes"]["python"]["available"] is True
    assert rt["runtimes"]["javascript"]["available"] is True
    print("[PASS] 12 coding categories seeded; Python & Node live runtimes detected")

    probs = client.get("/api/coding/problems", headers=hdr).get_json()["problems"]
    assert len(probs) >= 12
    sum_p = next(p for p in probs if p["slug"] == "sum-and-average")
    dbg_p = next(p for p in probs if p["slug"] == "debug-missing-colon-if")
    leap_p = next(p for p in probs if p["slug"] == "leap-year-checker")

    # 2. Python syntax error detection (missing colon on line 1)
    syn = client.post("/api/coding/execute", json={
        "problem_id": dbg_p["id"],
        "language": "python",
        "mode": "run",
        "code": "if x > 10\n    print(\"Greater\")\n",
    }, headers=hdr).get_json()
    assert syn["execution_status"] == "Syntax Error"
    e0 = syn["errors"][0]
    assert e0["line_number"] == 1 and "colon" in e0["error_message"].lower() and ":" in e0["corrected_code"]
    print("[PASS] Python missing-colon detection:", e0["error_message"], "| line", e0["line_number"], "| fix:", e0["corrected_code"])

    # 3. Python accepted solution (all test cases)
    sol_py = client.get(f"/api/coding/problems/{sum_p['id']}/solution", headers=hdr).get_json()["solution"]["solution_code"]["python"]
    ok_py = client.post("/api/coding/execute", json={
        "problem_id": sum_p["id"], "language": "python", "mode": "submit", "code": sol_py,
    }, headers=hdr).get_json()
    assert ok_py["execution_status"] == "Accepted" and ok_py["is_solved"] is True
    assert ok_py["passed_count"] == ok_py["total_count"]
    print("[PASS] Python Submit -> Accepted", f"({ok_py['passed_count']}/{ok_py['total_count']})", ok_py["execution_time_ms"], "ms")

    # 4. Python Runtime Error (ZeroDivisionError)
    rt_err = client.post("/api/coding/execute", json={
        "problem_id": sum_p["id"], "language": "python", "mode": "run", "code": "print(10 / 0)\n",
    }, headers=hdr).get_json()
    assert rt_err["execution_status"] == "Runtime Error" and "ZeroDivisionError" in rt_err["errors"][0]["error_message"]
    print("[PASS] Python Runtime Error (ZeroDivisionError) classified clearly")

    # 5. Python Logical Error (passes 2024 & 2023, fails century rule 1900/2000!)
    log_err = client.post("/api/coding/execute", json={
        "problem_id": leap_p["id"], "language": "python", "mode": "submit",
        "code": "y = int(input())\nprint('YES' if y % 4 == 0 else 'NO')\n",
    }, headers=hdr).get_json()
    assert log_err["execution_status"] == "Logical Error" and 0 < log_err["passed_count"] < log_err["total_count"]
    print("[PASS] Python Logical Error detected via edge test cases", f"({log_err['passed_count']}/{log_err['total_count']})")

    # 6. Sandbox Security block (import os)
    sec = client.post("/api/coding/execute", json={
        "problem_id": sum_p["id"], "language": "python", "mode": "run", "code": "import os\nprint(os.listdir('.'))\n",
    }, headers=hdr).get_json()
    assert "Security restriction" in sec["stderr"]
    print("[PASS] Sandbox blocked unsafe module `import os`")

    # 7. Real JavaScript execution (Node.js)
    sol_js = client.get(f"/api/coding/problems/{sum_p['id']}/solution", headers=hdr).get_json()["solution"]["solution_code"]["javascript"]
    ok_js = client.post("/api/coding/execute", json={
        "problem_id": sum_p["id"], "language": "javascript", "mode": "submit", "code": sol_js,
    }, headers=hdr).get_json()
    assert ok_js["execution_status"] == "Accepted" and ok_js["is_solved"] is True
    print("[PASS] JavaScript (Node.js) Submit -> Accepted")

    # 8. Honest C/Java missing-compiler check + static syntax analysis
    c_chk = client.post("/api/coding/execute", json={
        "problem_id": dbg_p["id"], "language": "c", "mode": "run",
        "code": "#include <stdio.h>\nint main() {\n    int x = 5\n    return 0;\n}\n",
    }, headers=hdr).get_json()
    assert c_chk["compiler_available"] is False and len(c_chk["errors"]) >= 1
    assert "semicolon" in c_chk["errors"][0]["error_message"].lower()
    print("[PASS] C static check caught missing semicolon & honestly reported compiler unavailable")

    # 9. Mathematical Calculation Verification
    mv_ok = client.post("/api/coding/math/verify", json={
        "expression": "1000 * (1 - 10/100) * (1 + 18/100)", "student_result": "1062", "precision": 2,
    }, headers=hdr).get_json()
    assert mv_ok["ok"] is True and mv_ok["is_correct"] is True and mv_ok["rounded_value"] == "1062.00"

    mv_bad = client.post("/api/coding/math/verify", json={
        "expression": "1000 * (1 - 10/100) * (1 + 18/100)", "student_result": "1080", "precision": 2,
    }, headers=hdr).get_json()
    assert mv_bad["ok"] is True and mv_bad["is_correct"] is False
    print("[PASS] Math verifier accurate (1062.00 verified; 1080 mismatch caught)")

    # 10. Bookmark / Save / Filter / Analytics persistence
    client.post(f"/api/coding/problems/{sum_p['id']}/bookmark", json={"is_saved": True, "is_bookmarked": True}, headers=hdr)
    saved_list = client.get("/api/coding/problems?status=saved", headers=hdr).get_json()["problems"]
    assert any(p["id"] == sum_p["id"] for p in saved_list)

    an = client.get("/api/coding/analytics", headers=hdr).get_json()
    assert an["metrics"]["solved"] == 1
    assert an["metrics"]["syntax_errors_detected"] >= 1
    assert len(an["language_mastery"]) == 5
    print("[PASS] Solution Explorer filters & Coding Analytics DB persistence verified")

    if tmp_db.exists():
        try:
            tmp_db.unlink()
        except PermissionError:
            pass
    print("\nALL 10 CODING ASSESSMENT & ERROR DETECTION TESTS PASSED!")


if __name__ == "__main__":
    main()
