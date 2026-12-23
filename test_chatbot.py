import io
import os
import sys
import tempfile
from pathlib import Path
from reportlab.pdfgen import canvas

tmp_db = Path(tempfile.gettempdir()) / "smartlearn_multiprov_verify.db"
if tmp_db.exists():
    tmp_db.unlink()
os.environ["SMARTLEARN_DB_PATH"] = str(tmp_db)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import app as backend_app
import ai_providers


def make_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(60, 760, "Neural Networks Overview")
    c.drawString(60, 730, "Backpropagation computes gradients via the chain rule efficiently.")
    c.drawString(60, 700, "Gradient descent updates model weights to minimize the loss function.")
    c.save()
    return buf.getvalue()


def main():
    client = backend_app.app.test_client()
    tok = client.post("/api/auth/demo").get_json()["token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    # 1. Verify official SDKs installed & detected
    assert ai_providers.HAS_GEMINI_SDK, "google-genai SDK not detected"
    assert ai_providers.HAS_OPENAI_SDK, "openai SDK not detected"
    assert ai_providers.HAS_ANTHROPIC_SDK, "anthropic SDK not detected"
    print("[PASS] All 3 official SDKs detected: google-genai, openai, anthropic")

    # 2. Providers endpoint lists safe metadata, zero secrets, never claims Connected
    r = client.get("/api/chat/providers", headers=hdr)
    assert r.status_code == 200, r.data
    pdata = r.get_json()
    ids = [p["provider_id"] for p in pdata["providers"]]
    assert ids[:3] == ["gemini", "openai", "anthropic"], ids
    for p in pdata["providers"]:
        assert "api_key" not in p and "api_key_secret" not in p
        assert p["connection_status"] == "Not Configured"
        assert p["docs_url"].startswith("https://")
    print("[PASS] /api/chat/providers lists Gemini, OpenAI, Anthropic, Custom with safe metadata")

    # 3. Test Connection when Not Configured
    r_test_nc = client.post("/api/chat/providers/gemini/test", json={}, headers=hdr)
    assert r_test_nc.status_code == 200, r_test_nc.data
    assert r_test_nc.get_json()["test"]["status"] == "Not Configured"
    print("[PASS] Test Connection returns 'Not Configured' when no key is set")

    # 4. Save key encrypted at rest (never returned plaintext!)
    fake_secret = "sk-test-secret-do-not-expose-1234567890"
    r_save = client.put(
        "/api/chat/providers/openai/config",
        json={"api_key": fake_secret, "default_model": "gpt-4o-mini", "is_default": True},
        headers=hdr,
    )
    assert r_save.status_code == 200, r_save.data
    saved_json = r_save.get_json()
    assert fake_secret not in str(saved_json), "SECRET LEAKED IN RESPONSE!"
    oai = next(p for p in saved_json["providers"] if p["provider_id"] == "openai")
    assert oai["has_key"] is True and oai["source"] == "saved"
    assert oai["connection_status"] == "Not Tested"

    # Verify encrypted at rest in SQLite
    conn = backend_app.get_conn()
    raw_row = conn.execute("SELECT api_key_secret FROM ai_provider_configs WHERE provider_id = 'openai'").fetchone()
    conn.close()
    assert raw_row["api_key_secret"].startswith("enc::")
    assert fake_secret not in raw_row["api_key_secret"]
    print("[PASS] API key encrypted at rest (Fernet) & never exposed in API responses")

    # 5. Error classification & secret redaction helper check
    st, msg = ai_providers._classify_provider_error(f"401 Incorrect API key provided: {fake_secret}", fake_secret)
    assert st == "Invalid API Key" and fake_secret not in msg and "[REDACTED]" in msg
    st2, _ = ai_providers._classify_provider_error("429 insufficient_quota exceeded billing limit", "")
    assert st2 == "Quota Exceeded"
    st3, _ = ai_providers._classify_provider_error("Connection timed out", "")
    assert st3 == "Connection Failed"
    print("[PASS] Error classifier detects Invalid API Key, Quota Exceeded, Connection Failed & redacts secrets")

    # 6. Clear saved key cleanly
    r_clr = client.put("/api/chat/providers/openai/config", json={"clear_api_key": True}, headers=hdr)
    assert r_clr.status_code == 200
    oai_after = next(p for p in r_clr.get_json()["providers"] if p["provider_id"] == "openai")
    assert oai_after["has_key"] is False and oai_after["connection_status"] == "Not Configured"
    print("[PASS] Remove saved API key resets status to 'Not Configured'")

    # 7. Admin endpoint still protected by SMARTLEARN_ADMIN_TOKEN
    assert client.put("/api/chat/admin/providers/openai", json={"enabled": True}, headers=hdr).status_code == 403
    print("[PASS] /api/chat/admin/providers remains strictly 403 without SMARTLEARN_ADMIN_TOKEN")

    # 8. Conversation lifecycle, upload, honest SSE error & isolation
    cid = client.post("/api/chat/conversations", json={"title": "New Chat"}, headers=hdr).get_json()["conversation"]["id"]
    r_up = client.post(
        f"/api/chat/conversations/{cid}/attachments",
        data={"files": [(io.BytesIO(make_pdf()), "nn_notes.pdf"), (io.BytesIO(b"bad"), "bad.exe")]},
        content_type="multipart/form-data",
        headers=hdr,
    )
    assert r_up.status_code == 201 and len(r_up.get_json()["uploaded"]) == 1 and len(r_up.get_json()["rejected"]) == 1
    r_st = client.post(f"/api/chat/conversations/{cid}/stream", json={"message": "Summarize my notes"}, headers=hdr)
    sse = r_st.data.decode("utf-8")
    assert "event: error" in sse and "No AI provider is configured" in sse

    r_reg = client.post("/api/auth/register", json={"full_name": "Priya Nair", "email": "priya_mp@smartlearn.ai", "password": "password123"})
    priya_hdr = {"Authorization": f"Bearer {r_reg.get_json()['token']}"}
    assert client.get(f"/api/chat/conversations/{cid}", headers=priya_hdr).status_code == 404
    client.delete(f"/api/chat/conversations/{cid}", headers=hdr)
    print("[PASS] Conversation upload, honest unconfigured error, & account isolation verified")

    if tmp_db.exists():
        try:
            tmp_db.unlink()
        except PermissionError:
            pass
    print("\nALL 8 MULTI-PROVIDER & SECURITY TESTS PASSED!")


if __name__ == "__main__":
    main()
