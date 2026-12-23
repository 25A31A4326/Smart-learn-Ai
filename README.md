# SmartLearn AI — Intelligent Diagnostic Question Selection for Personalised Learning

A complete, dark-themed AI-powered personalised learning platform built with **React + Vite + Tailwind CSS + Lucide React + Recharts** on the frontend and **Python Flask + SQLite + TF-IDF RAG** on the backend.

## Architecture Overview

```
AI_Personalised_Learning/
├── backend/
│   ├── app.py              # Flask REST API (auth, dashboard, diagnostics, learning path, daily challenge, profile, custom RAG)
│   ├── db.py               # SQLite schema, password hashing, signed bearer tokens
│   ├── seed.py             # 12 built-in subjects, structured topics, Rahul Sharma demo seed
│   ├── question_bank.py    # Curated MCQ, Conceptual & Coding diagnostic question bank
│   ├── adaptive_engine.py  # Hybrid rule-based knowledge model, difficulty adaptation, reports & heuristic predictions
│   ├── rag_engine.py       # PDF/DOC/DOCX/PPT/PPTX extraction, chunking, TF-IDF cosine retrieval & Gemini API integration
│   ├── test_backend.py     # End-to-end backend API verification script
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── api.js
    │   ├── components/     # Layout, QuestionCard, ReportView, SubjectPickerModal, AuthModal, Badge
    │   └── pages/          # DashboardPage, DiagnosePage, LearningPathPage, DailyChallengePage, ProfilePage
    ├── package.json
    ├── tailwind.config.js
    └── vite.config.js
```

## Key Features Implemented

1. **Minimal Three-Card Dashboard** — Fixed collapsible dark-navy sidebar with **exactly five** primary navigation options (`Dashboard`, `Diagnose My Knowledge`, `My Learning Path`, `Daily Smart Challenge`, `My Profile`), welcome message, notification bell & profile shortcut, Today's AI Learning Insight, and compact live Learning Progress.
2. **Diagnose My Knowledge** — Adaptive assessment engine supporting **Multiple Choice**, **Conceptual**, and **Coding** questions; raises/lowers difficulty dynamically, detects repeated-mistake gaps, and outputs a full Knowledge Assessment Report with topic chart, strong/weak topics, and recommended next topics.
3. **My Learning Path** — Subject switcher, prerequisite-aware topic statuses (`Completed`, `In Progress`, `Recommended`, `Locked`), AI Recommended Topics, and dedicated Topic Details pages (explanation, concepts, examples, practice questions, AI hints, topic assessment).
4. **Daily Smart Challenge** — Individualized daily questions based on the student's live knowledge gaps and difficulty level, instant explanations, daily score, and persisted challenge history.
5. **My Profile (5 Sections)** — Personal Details (editable + avatar upload), Learning Information (12 built-in subjects + **Other** custom subject onboarding & multi-document upload/replace/remove), Learning Preferences, Knowledge Profile (actual mastery, assessment history, labeled heuristic predictions & retention), and Learning Analytics (DB-computed metrics + trend charts).
6. **Custom Subject Onboarding & RAG** — Supports `.pdf`, `.doc`, `.docx`, `.ppt`, `.pptx` uploads with real text extraction, chunking, and TF-IDF retrieval. Shows `Processing`, `Knowledge Ready`, or `Additional Information Required` and refuses to fabricate questions when verified content is insufficient.
7. **Honest AI Mode & Predictions** — Set `GEMINI_API_KEY` in `backend/.env` for live Gemini explanations and RAG question generation (keys stay strictly server-side). Without an API key, the app transparently runs in **Offline Grounded Mode** (local TF-IDF RAG + hybrid adaptive rule engine), and predictions are clearly labeled as heuristic estimates rather than a trained ML model.

## Running Locally

### 1. Start the Backend (port 5000)
```powershell
cd backend
python -m pip install -r requirements.txt
# Optional: copy .env.example to .env and add GEMINI_API_KEY
python app.py
```

Demo account seeded automatically:
- **Email**: `rahul@smartlearn.ai`
- **Password**: `smartlearn123`

### 2. Start the Frontend (port 5173)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api` requests directly to `http://127.0.0.1:5000`.
