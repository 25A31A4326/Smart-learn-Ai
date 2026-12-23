"""
Document processing, local TF-IDF RAG retrieval, grounded question generation,
and optional Gemini API integration for SmartLearn AI.

API keys are read strictly from environment variables on the backend.
If a subject lacks sufficient verified material, SmartLearn AI refuses to
fabricate questions and returns 'Additional Information Required'.
"""

import os
import re
import json
import zipfile
import xml.etree.ElementTree as ET
from typing import List, Dict, Tuple, Optional

import requests
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from db import utc_now_iso, safe_json_loads

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".ppt", ".pptx"}
MIN_SUFFICIENT_CHARS = 140
MIN_SUFFICIENT_WORDS = 24

STOP_WORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "into", "about", "which",
    "their", "there", "these", "those", "such", "also", "more", "than", "when",
    "where", "what", "who", "how", "why", "its", "it's", "your", "our", "used",
    "using", "use", "one", "two", "three", "may", "might", "should", "would",
    "could", "been", "being", "each", "other", "some", "many", "most", "only",
    "very", "then", "them", "they", "over", "under", "between", "within", "both",
    "all", "any", "because", "while", "during", "after", "before", "does", "did",
}


def _get_gemini_credentials(conn=None) -> Tuple[str, str]:
    """
    Resolve Gemini API key & model from environment first, then fall back to the
    encrypted server-side config saved via the API Settings modal.
    Never logs or exposes secret values.
    """
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    env_model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    if env_key:
        return env_key, env_model

    own_conn = False
    try:
        if conn is None:
            from db import get_conn
            conn = get_conn()
            own_conn = True
        row = conn.execute(
            "SELECT api_key_secret, default_model, enabled, last_status FROM ai_provider_configs WHERE provider_id = 'gemini'"
        ).fetchone()
        if not row or not row["enabled"] or not row["api_key_secret"]:
            return "", env_model
        from ai_providers import _decrypt_secret
        raw_key = _decrypt_secret(row["api_key_secret"]).strip()
        model = (row["default_model"] or env_model).strip()
        return raw_key, model
    except Exception:
        return "", env_model
    finally:
        if own_conn and conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def get_ai_status(conn=None) -> Dict:
    api_key, model = _get_gemini_credentials(conn)
    return {
        "llm_configured": bool(api_key),
        "provider": "Google Gemini API" if api_key else "Local Grounded RAG + Hybrid Rule Engine",
        "model": model if api_key else "tfidf-cosine-rag-v1",
        "mode_label": "Live LLM + RAG" if api_key else "Offline Grounded Mode",
        "note": (
            "Google Gemini API is connected on the server for live grounded explanations and question generation."
            if api_key
            else "No GEMINI_API_KEY configured. Running with deterministic local TF-IDF RAG retrieval and adaptive rule engine (no API calls or fabricated ML claims)."
        ),
    }


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_pdf(filepath: str) -> str:
    reader = PdfReader(filepath)
    parts = []
    for i, page in enumerate(reader.pages):
        txt = page.extract_text() or ""
        if txt.strip():
            parts.append(f"[Page {i + 1}] {txt.strip()}")
    return _clean_text("\n\n".join(parts))


def _extract_docx(filepath: str) -> str:
    parts = []
    with zipfile.ZipFile(filepath, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        for p in root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            line = "".join(texts).strip()
            if line:
                parts.append(line)
    return _clean_text("\n".join(parts))


def _extract_pptx(filepath: str) -> str:
    parts = []
    with zipfile.ZipFile(filepath, "r") as zf:
        slide_names = sorted(
            [n for n in zf.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)],
            key=lambda x: int(re.findall(r"\d+", x)[0]),
        )
        for sname in slide_names:
            idx = re.findall(r"\d+", sname)[0]
            root = ET.fromstring(zf.read(sname))
            texts = [el.text.strip() for el in root.iter() if el.tag.endswith("}t") and el.text and el.text.strip()]
            if texts:
                parts.append(f"[Slide {idx}] " + " ".join(texts))
    return _clean_text("\n\n".join(parts))


def _extract_legacy_binary_office(filepath: str) -> str:
    """
    Best-effort readable text extraction for legacy binary .doc / .ppt files.
    If the extracted text is too noisy or short, caller marks it as needing DOCX/PDF.
    """
    with open(filepath, "rb") as f:
        data = f.read(2_000_000)

    candidates = []
    # UTF-16LE runs (common in OLE Word/PPT docs)
    for m in re.finditer(rb"(?:[A-Za-z0-9 ,.;:()\-_/]{4,}\x00){4,}", data):
        try:
            decoded = m.group(0).decode("utf-16le", errors="ignore")
            decoded = re.sub(r"\s+", " ", decoded).strip()
            if len(decoded.split()) >= 5:
                candidates.append(decoded)
        except Exception:
            continue

    # ASCII fallback runs
    if len(" ".join(candidates)) < 120:
        for m in re.finditer(rb"[A-Za-z][A-Za-z0-9 ,.;:()\-_/]{25,}", data):
            s = m.group(0).decode("ascii", errors="ignore").strip()
            alpha_ratio = sum(ch.isalpha() for ch in s) / max(len(s), 1)
            if alpha_ratio > 0.65 and "Microsoft" not in s and "Times New Roman" not in s:
                candidates.append(s)

    seen = set()
    unique = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            unique.append(c)
    return _clean_text("\n".join(unique[:120]))


def extract_text_from_file(filepath: str, ext: str) -> Tuple[str, str, str]:
    """
    Returns (text, extraction_status, error_message).
    extraction_status in {'extracted', 'insufficient', 'failed'}
    """
    ext = ext.lower()
    try:
        if ext == ".pdf":
            text = _extract_pdf(filepath)
        elif ext == ".docx":
            text = _extract_docx(filepath)
        elif ext == ".pptx":
            text = _extract_pptx(filepath)
        elif ext in (".doc", ".ppt"):
            text = _extract_legacy_binary_office(filepath)
            if len(text) < 80:
                return (
                    text,
                    "insufficient",
                    f"Legacy {ext.upper()} binary file yielded limited readable text. Please upload a PDF, DOCX, or PPTX version (or add detailed topic notes).",
                )
        else:
            return "", "failed", f"Unsupported file extension: {ext}"

        if len(text.strip()) < 40:
            return (
                text,
                "insufficient",
                "Very little readable text was found in this document (it may be scanned or image-only).",
            )
        return text, "extracted", ""
    except Exception as exc:
        return "", "failed", f"Failed to parse {ext.upper()} file: {exc}"


def extract_keywords(text: str, top_k: int = 8) -> List[str]:
    words = re.findall(r"\b[A-Za-z][A-Za-z0-9\-_]{2,}\b", text.lower())
    freq: Dict[str, int] = {}
    for w in words:
        if w in STOP_WORDS or w.isdigit():
            continue
        freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
    return [k for k, _ in ranked[:top_k]]


def chunk_text(text: str, source_label: str, chunk_size: int = 600, overlap: int = 100) -> List[Dict]:
    cleaned = _clean_text(text)
    if not cleaned:
        return []
    words = cleaned.split()
    if len(words) <= 95:
        return [{"content": cleaned, "source_label": source_label, "keywords": extract_keywords(cleaned, 6)}]

    chunks = []
    step_words = max(40, int(chunk_size / 6))
    overlap_words = max(12, int(overlap / 6))
    start = 0
    while start < len(words):
        end = min(len(words), start + step_words)
        piece = " ".join(words[start:end]).strip()
        if len(piece) >= 40:
            chunks.append(
                {
                    "content": piece,
                    "source_label": source_label,
                    "keywords": extract_keywords(piece, 6),
                }
            )
        if end >= len(words):
            break
        start = max(start + 1, end - overlap_words)
    return chunks


def retrieve_relevant_chunks(conn, subject_id: int, user_id: int, query: str, top_k: int = 3) -> List[Dict]:
    rows = conn.execute(
        """
        SELECT id, content, source_label, keywords_json
        FROM document_chunks
        WHERE subject_id = ? AND user_id = ?
        ORDER BY chunk_index ASC
        """,
        (subject_id, user_id),
    ).fetchall()

    if not rows:
        return []

    docs = [r["content"] for r in rows]
    try:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=2500)
        matrix = vectorizer.fit_transform(docs + [query])
        sims = cosine_similarity(matrix[-1:], matrix[:-1]).flatten()
        ranked_indices = sims.argsort()[::-1][:top_k]
        results = []
        for idx in ranked_indices:
            score = float(sims[idx])
            if score <= 0.0 and results:
                continue
            r = rows[int(idx)]
            results.append(
                {
                    "id": r["id"],
                    "content": r["content"],
                    "source_label": r["source_label"],
                    "keywords": safe_json_loads(r["keywords_json"], []),
                    "similarity": round(score, 3),
                }
            )
        return results or [{"id": rows[0]["id"], "content": rows[0]["content"], "source_label": rows[0]["source_label"], "keywords": safe_json_loads(rows[0]["keywords_json"], []), "similarity": 0.0}]
    except Exception:
        return [{"id": rows[0]["id"], "content": rows[0]["content"], "source_label": rows[0]["source_label"], "keywords": safe_json_loads(rows[0]["keywords_json"], []), "similarity": 0.0}]


def call_gemini_json(prompt: str, timeout: int = 25, conn=None) -> Optional[dict]:
    api_key, model = _get_gemini_credentials(conn)
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
    }
    try:
        resp = requests.post(url, json=payload, timeout=timeout)
        if resp.status_code != 200:
            return None
        data = resp.json()
        txt = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(txt)
    except Exception:
        return None


def _split_informative_sentences(text: str) -> List[str]:
    raw_sents = re.split(r"(?<=[.!?])\s+|\n+", text)
    out = []
    for s in raw_sents:
        s = re.sub(r"^\[(?:Page|Slide)\s+\d+\]\s*", "", s).strip()
        words = s.split()
        if 8 <= len(words) <= 45 and re.search(r"[A-Za-z]{4,}", s):
            out.append(s)
    return out


def _pick_key_term(sentence: str, preferred_terms: List[str]) -> Optional[str]:
    low = sentence.lower()
    for term in preferred_terms:
        if len(term) >= 4 and term.lower() in low and term.lower() not in STOP_WORDS:
            return term
    tokens = re.findall(r"\b[A-Za-z][A-Za-z\-]{4,}\b", sentence)
    candidates = [t for t in tokens if t.lower() not in STOP_WORDS]
    if not candidates:
        return None
    candidates.sort(key=len, reverse=True)
    return candidates[0]


def generate_grounded_questions_local(
    subject_name: str,
    topic_name: str,
    chunks: List[Dict],
    all_subject_terms: List[str],
    max_questions: int = 3,
) -> List[Dict]:
    """
    Deterministic, zero-hallucination question generator grounded strictly in
    retrieved document/note chunks.
    """
    generated = []
    used_terms = set()

    for ch in chunks:
        sents = _split_informative_sentences(ch["content"])
        for sent in sents:
            if len(generated) >= max_questions:
                break
            term = _pick_key_term(sent, ch.get("keywords", []) + all_subject_terms)
            if not term or term.lower() in used_terms:
                continue
            used_terms.add(term.lower())

            # Construct fill-in / concept MCQ using ONLY real terms from the same subject
            blanked = re.sub(rf"\b{re.escape(term)}\b", "______", sent, count=1, flags=re.IGNORECASE)
            if blanked == sent:
                continue

            distractors = []
            for cand in all_subject_terms:
                if cand.lower() != term.lower() and cand.lower() not in {d.lower() for d in distractors}:
                    distractors.append(cand.title() if term[0].isupper() else cand)
                if len(distractors) == 3:
                    break

            if len(distractors) == 3:
                options = distractors + [term]
                # Deterministic rotation so correct answer isn't always last
                shift = len(generated) % 4
                options = options[shift:] + options[:shift]
                difficulty = "easy" if len(generated) == 0 else ("medium" if len(generated) == 1 else "hard")
                generated.append(
                    {
                        "question_type": "mcq",
                        "difficulty": difficulty,
                        "prompt": f"Based on your study material ({ch['source_label']}), complete the statement:\n\"{blanked}\"",
                        "code_starter": "",
                        "options": options,
                        "correct_answer": term,
                        "rubric_keywords": [],
                        "expected_output": "",
                        "explanation": f"Directly from {ch['source_label']}: \"{sent}\"",
                        "hints": [
                            f"Review the concept of {term[:2]}... in your notes for {topic_name}.",
                            f"Source excerpt location: {ch['source_label']}.",
                        ],
                        "source_type": "rag_local",
                        "source_ref": ch["source_label"],
                    }
                )
            else:
                generated.append(
                    {
                        "question_type": "conceptual",
                        "difficulty": "medium",
                        "prompt": f"In the context of {topic_name} ({subject_name}), explain the key idea described in your material regarding **{term}**.",
                        "code_starter": "",
                        "options": [],
                        "correct_answer": sent,
                        "rubric_keywords": list({term.lower()} | set(ch.get("keywords", [])[:4])),
                        "expected_output": "",
                        "explanation": f"Reference excerpt from {ch['source_label']}: \"{sent}\"",
                        "hints": [f"Connect '{term}' to how it operates in {topic_name}."],
                        "source_type": "rag_local",
                        "source_ref": ch["source_label"],
                    }
                )
        if len(generated) >= max_questions:
            break

    # Add one grounded conceptual question if we have text and fewer than 2 questions
    if len(generated) < 2 and chunks:
        ch = chunks[0]
        kws = ch.get("keywords", [])[:5]
        excerpt = ch["content"][:320].strip()
        if len(excerpt) >= 60:
            generated.append(
                {
                    "question_type": "conceptual",
                    "difficulty": "medium",
                    "prompt": f"Summarize the core idea of **{topic_name}** using your uploaded material for {subject_name}.",
                    "code_starter": "",
                    "options": [],
                    "correct_answer": excerpt,
                    "rubric_keywords": kws if kws else [topic_name.lower()],
                    "expected_output": "",
                    "explanation": f"Grounded reference ({ch['source_label']}): {excerpt}",
                    "hints": [f"Try covering key terms: {', '.join(kws[:3])}" if kws else "State the definition in your own words."],
                    "source_type": "rag_local",
                    "source_ref": ch["source_label"],
                }
            )

    return generated


def generate_grounded_questions_gemini(
    subject_name: str,
    topic_name: str,
    chunks: List[Dict],
    difficulty_level: str,
    max_questions: int = 3,
    conn=None,
) -> Optional[List[Dict]]:
    api_key, _ = _get_gemini_credentials(conn)
    if not api_key or not chunks:
        return None
    context_block = "\n\n".join([f"[Source: {c['source_label']}]\n{c['content']}" for c in chunks[:3]])
    prompt = f"""You are SmartLearn AI's diagnostic question generator.
Using ONLY the verified study excerpts below for subject "{subject_name}" and topic "{topic_name}", create {max_questions} diagnostic questions suited for a {difficulty_level} student.
Do NOT invent facts outside the excerpts. Return strict JSON in this format:
{{
  "questions": [
    {{
      "question_type": "mcq",
      "difficulty": "easy|medium|hard",
      "prompt": "...",
      "options": ["opt1", "opt2", "opt3", "opt4"],
      "correct_answer": "exact matching option",
      "rubric_keywords": [],
      "explanation": "Cite source excerpt",
      "hints": ["hint 1"],
      "source_ref": "exact source label"
    }}
  ]
}}

Verified Excerpts:
{context_block}
"""
    res = call_gemini_json(prompt, conn=conn)
    if not res or not isinstance(res.get("questions"), list):
        return None
    cleaned = []
    for q in res["questions"][:max_questions]:
        if not q.get("prompt") or not q.get("correct_answer"):
            continue
        cleaned.append(
            {
                "question_type": q.get("question_type", "mcq"),
                "difficulty": q.get("difficulty", "medium") if q.get("difficulty") in ("easy", "medium", "hard") else "medium",
                "prompt": str(q["prompt"]).strip(),
                "code_starter": "",
                "options": q.get("options", []) if isinstance(q.get("options"), list) else [],
                "correct_answer": str(q["correct_answer"]).strip(),
                "rubric_keywords": q.get("rubric_keywords", []) if isinstance(q.get("rubric_keywords"), list) else [],
                "expected_output": "",
                "explanation": str(q.get("explanation", "Grounded in uploaded study material.")).strip(),
                "hints": q.get("hints", ["Review the cited excerpt."]) if isinstance(q.get("hints"), list) else [],
                "source_type": "gemini_rag",
                "source_ref": str(q.get("source_ref", chunks[0]["source_label"])),
            }
        )
    return cleaned or None


def rebuild_custom_subject_knowledge(conn, subject_id: int, user_id: int) -> Dict:
    """
    Rebuilds chunks, topics, RAG index metadata, and grounded questions for a custom subject.
    Never fabricates questions when source content is insufficient.
    """
    subject = conn.execute(
        "SELECT * FROM subjects WHERE id = ? AND owner_user_id = ? AND is_custom = 1",
        (subject_id, user_id),
    ).fetchone()
    if not subject:
        return {"error": "Custom subject not found"}

    docs = conn.execute(
        "SELECT * FROM subject_documents WHERE subject_id = ? AND user_id = ? ORDER BY id ASC",
        (subject_id, user_id),
    ).fetchall()

    # Clear old derived chunks and unattempted generated questions
    conn.execute("DELETE FROM document_chunks WHERE subject_id = ? AND user_id = ?", (subject_id, user_id))

    all_chunks = []
    total_chars = 0
    extracted_doc_count = 0
    chunk_idx = 0

    # Add user-provided subject description as a structured note chunk if substantive
    desc_text = (subject["description"] or "").strip()
    if len(desc_text) >= 40:
        for c in chunk_text(desc_text, "Subject Description Notes"):
            conn.execute(
                """
                INSERT INTO document_chunks (subject_id, document_id, user_id, chunk_index, content, source_label, keywords_json)
                VALUES (?, NULL, ?, ?, ?, ?, ?)
                """,
                (subject_id, user_id, chunk_idx, c["content"], c["source_label"], json.dumps(c["keywords"])),
            )
            all_chunks.append(c)
            chunk_idx += 1
        total_chars += len(desc_text)

    # Extract chunks from uploaded documents
    from db import UPLOAD_ROOT
    subject_dir = os.path.join(UPLOAD_ROOT, str(user_id), str(subject_id))
    for doc in docs:
        fpath = os.path.join(subject_dir, doc["stored_filename"])
        if not os.path.exists(fpath):
            conn.execute(
                "UPDATE subject_documents SET extraction_status = 'failed', error_message = 'File missing on disk' WHERE id = ?",
                (doc["id"],),
            )
            continue
        text, status, err = extract_text_from_file(fpath, doc["file_ext"])
        doc_chunks = chunk_text(text, doc["original_filename"]) if text else []
        for c in doc_chunks:
            conn.execute(
                """
                INSERT INTO document_chunks (subject_id, document_id, user_id, chunk_index, content, source_label, keywords_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (subject_id, doc["id"], user_id, chunk_idx, c["content"], c["source_label"], json.dumps(c["keywords"])),
            )
            all_chunks.append(c)
            chunk_idx += 1
        conn.execute(
            """
            UPDATE subject_documents
            SET extraction_status = ?, extracted_chars = ?, chunk_count = ?, error_message = ?
            WHERE id = ?
            """,
            (status, len(text), len(doc_chunks), err, doc["id"]),
        )
        total_chars += len(text)
        if status == "extracted":
            extracted_doc_count += 1

    # Gather existing topics (user-entered) and enrich explanations with retrieved chunks
    topics = conn.execute(
        "SELECT * FROM topics WHERE subject_id = ? ORDER BY order_index ASC",
        (subject_id,),
    ).fetchall()

    combined_text = " ".join(c["content"] for c in all_chunks)
    word_count = len(combined_text.split())
    all_terms = extract_keywords(combined_text, top_k=30)

    # Also keep topic names as meaningful subject terms
    for t in topics:
        for kw in extract_keywords(t["name"], 4):
            if kw not in all_terms:
                all_terms.append(kw)

    # Check sufficiency rule — refuse to fabricate questions when insufficient!
    if total_chars < MIN_SUFFICIENT_CHARS or word_count < MIN_SUFFICIENT_WORDS or not all_chunks:
        status = "Additional Information Required"
        status_message = (
            "Insufficient verified study material was found to build a reliable knowledge base. "
            "Please upload readable PDF, DOCX, or PPTX study notes (or expand your subject description and topic notes) so SmartLearn AI can generate grounded questions without fabricating content."
        )
        conn.execute(
            """
            UPDATE subjects
            SET status = ?, status_message = ?, source_summary = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                status,
                status_message,
                f"{extracted_doc_count} readable document(s), {len(all_chunks)} chunk(s), {word_count} words",
                utc_now_iso(),
                subject_id,
            ),
        )
        # Remove only unattempted auto-generated questions for this subject
        conn.execute(
            """
            DELETE FROM questions
            WHERE subject_id = ? AND owner_user_id = ?
              AND id NOT IN (SELECT question_id FROM question_attempts WHERE user_id = ?)
            """,
            (subject_id, user_id, user_id),
        )
        conn.commit()
        return {
            "status": status,
            "status_message": status_message,
            "chunks_indexed": len(all_chunks),
            "questions_generated": 0,
            "extracted_docs": extracted_doc_count,
            "word_count": word_count,
        }

    # If user gave no explicit topics, derive up to 4 clean topics from TF-IDF keywords
    if not topics and all_terms:
        prev_id = None
        for idx, term in enumerate(all_terms[:4]):
            cur = conn.execute(
                """
                INSERT INTO topics (subject_id, order_index, name, description, explanation, key_concepts_json, examples_json, prerequisite_topic_id, is_custom)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    subject_id,
                    idx + 1,
                    term.title(),
                    f"Extracted focus area from uploaded {subject['name']} materials.",
                    "",
                    json.dumps([term]),
                    json.dumps([]),
                    prev_id,
                ),
            )
            prev_id = cur.lastrowid
        topics = conn.execute(
            "SELECT * FROM topics WHERE subject_id = ? ORDER BY order_index ASC",
            (subject_id,),
        ).fetchall()

    # Clear old unattempted generated questions so we refresh cleanly from latest material
    conn.execute(
        """
        DELETE FROM questions
        WHERE subject_id = ? AND owner_user_id = ?
          AND id NOT IN (SELECT question_id FROM question_attempts WHERE user_id = ?)
        """,
        (subject_id, user_id, user_id),
    )

    total_generated = 0
    for topic in topics:
        rel_chunks = retrieve_relevant_chunks(conn, subject_id, user_id, f"{topic['name']} {topic['description']}", top_k=3)
        if rel_chunks:
            best_excerpt = rel_chunks[0]["content"][:650].strip()
            sources = list({c["source_label"] for c in rel_chunks})
            concepts = []
            for c in rel_chunks:
                for kw in c.get("keywords", []):
                    if kw not in concepts:
                        concepts.append(kw)
            examples = [
                {
                    "title": f"Excerpt from {rel_chunks[0]['source_label']}",
                    "code": best_excerpt[:360] + ("..." if len(best_excerpt) > 360 else ""),
                }
            ]
            explanation = f"Grounded in {', '.join(sources)}: {best_excerpt}"
            conn.execute(
                """
                UPDATE topics
                SET explanation = ?, key_concepts_json = ?, examples_json = ?
                WHERE id = ?
                """,
                (explanation, json.dumps(concepts[:6]), json.dumps(examples), topic["id"]),
            )

        # Try Gemini + RAG first if configured, else grounded local RAG generator
        generated = generate_grounded_questions_gemini(
            subject["name"], topic["name"], rel_chunks, subject["knowledge_level"], max_questions=3, conn=conn
        )
        if not generated:
            generated = generate_grounded_questions_local(
                subject["name"], topic["name"], rel_chunks, all_terms, max_questions=3
            )

        for q in generated:
            conn.execute(
                """
                INSERT INTO questions (
                    subject_id, topic_id, owner_user_id, question_type, difficulty,
                    prompt, code_starter, options_json, correct_answer, rubric_keywords_json,
                    expected_output, explanation, hints_json, source_type, source_ref, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    subject_id,
                    topic["id"],
                    user_id,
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
                    q["source_type"],
                    q.get("source_ref", ""),
                    utc_now_iso(),
                ),
            )
            total_generated += 1

    status = "Knowledge Ready" if total_generated > 0 else "Additional Information Required"
    status_message = (
        f"Knowledge base built from {len(all_chunks)} indexed passage(s) across {extracted_doc_count} document(s) and notes. Generated {total_generated} grounded question(s)."
        if total_generated > 0
        else "Text was indexed, but not enough clear factual statements were found to form reliable questions. Please upload more detailed study materials."
    )
    conn.execute(
        """
        UPDATE subjects
        SET status = ?, status_message = ?, source_summary = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            status,
            status_message,
            f"{extracted_doc_count} document(s), {len(all_chunks)} chunk(s), {word_count} words, {total_generated} grounded questions",
            utc_now_iso(),
            subject_id,
        ),
    )
    conn.commit()
    return {
        "status": status,
        "status_message": status_message,
        "chunks_indexed": len(all_chunks),
        "questions_generated": total_generated,
        "extracted_docs": extracted_doc_count,
        "word_count": word_count,
    }


def generate_answer_feedback(
    conn,
    user_id: int,
    subject_row,
    topic_row,
    question_row,
    user_answer: str,
    is_correct: bool,
    score: float,
    consecutive_misses: int,
) -> Dict:
    """
    Produces explanation, correct reasoning, hint, source citation, and related practice topics.
    Uses retrieved RAG chunks for custom subjects and Gemini API if configured.
    """
    hints = safe_json_loads(question_row["hints_json"], [])
    base_explanation = question_row["explanation"]
    source_label = question_row["source_ref"] or question_row["source_type"]
    rag_excerpt = None

    if subject_row["is_custom"]:
        chunks = retrieve_relevant_chunks(conn, subject_row["id"], user_id, question_row["prompt"], top_k=1)
        if chunks:
            rag_excerpt = {
                "source_label": chunks[0]["source_label"],
                "snippet": chunks[0]["content"][:320],
                "similarity": chunks[0]["similarity"],
            }

    # Related weak/prereq topic suggestion
    related = conn.execute(
        """
        SELECT id, name FROM topics
        WHERE subject_id = ? AND id != ?
        ORDER BY order_index ASC
        LIMIT 2
        """,
        (subject_row["id"], topic_row["id"]),
    ).fetchall()
    related_topics = [{"id": r["id"], "name": r["name"]} for r in related]

    gap_alert = ""
    if consecutive_misses >= 2:
        gap_alert = f"Knowledge gap detected in {topic_row['name']}: {consecutive_misses} consecutive missed attempts. Stepping down to foundational concepts before retrying harder items."

    # Optional Gemini enhanced explanation for wrong answers
    llm_used = False
    why_wrong = ""
    if not is_correct:
        api_key, _ = _get_gemini_credentials(conn)
        if api_key:
            context_text = rag_excerpt["snippet"] if rag_excerpt else base_explanation
            prompt = f"""You are a helpful SmartLearn AI tutor. A student answered a diagnostic question incorrectly.
Subject: {subject_row['name']}
Topic: {topic_row['name']}
Question: {question_row['prompt']}
Student Answer: {user_answer}
Expected Answer: {question_row['correct_answer']}
Verified Reference: {context_text}

Respond in strict JSON:
{{"why_incorrect": "1-2 concise sentences", "correct_reasoning": "2 concise sentences grounded in reference", "study_hint": "1 practical hint"}}"""
            ai_res = call_gemini_json(prompt, timeout=15, conn=conn)
            if ai_res and ai_res.get("why_incorrect"):
                why_wrong = str(ai_res["why_incorrect"])
                base_explanation = str(ai_res.get("correct_reasoning", base_explanation))
                if ai_res.get("study_hint"):
                    hints = [str(ai_res["study_hint"])] + hints
                llm_used = True

        if not why_wrong:
            if question_row["question_type"] == "mcq":
                why_wrong = f"Your selection \"{user_answer}\" does not match the core rule tested for {topic_row['name']}."
            elif question_row["question_type"] == "conceptual":
                why_wrong = f"Your response covered only {int(round(score * 100))}% of the essential concepts expected for {topic_row['name']}."
            else:
                why_wrong = f"Your solution appears missing key constructs required for {topic_row['name']} (rubric match: {int(round(score * 100))}%)."

    return {
        "is_correct": is_correct,
        "score": round(score, 2),
        "why_incorrect": why_wrong,
        "correct_answer": question_row["correct_answer"],
        "correct_reasoning": base_explanation,
        "hint": hints[0] if hints else f"Revisit the core examples in {topic_row['name']}.",
        "gap_alert": gap_alert,
        "source_type": "gemini_rag" if llm_used else question_row["source_type"],
        "source_label": source_label,
        "rag_excerpt": rag_excerpt,
        "related_topics": related_topics,
    }
