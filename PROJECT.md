**Product Requirements Document (PRD)**  
**Project:** Code Complexity Analyzer Website  

---

### 1. Overview / Executive Summary

A web-based tool that allows users to paste source code (C++, C, Python, JavaScript, TypeScript, Go, or Rust) and receive:

- **Deterministic time-complexity analysis** (via a dedicated “Analyze” button) that does **not** use AI/LLM inference.
- **AI-powered code review** (via a separate “Analyze with AI” button).

The application is a single-page experience with a React frontend and FastAPI backend. All session data lives only in the browser’s local storage / in-memory state; refreshing the page clears everything. No user accounts, persistent storage, or multi-user features are required in the initial release.

---

### 2. Goals & Success Metrics

**Primary Goals**
- Provide fast, reliable Big-O time-complexity estimates for common algorithmic patterns without relying on AI.
- Offer an optional, higher-quality AI review of the same code.
- Deliver a clean, responsive UI that works well on desktop and modern browsers.
- Keep the system simple: no authentication, no database, no persistent user data.

**Success Metrics (initial)**
- Analysis (non-AI) returns a result in < 2 seconds for typical student-sized snippets.
- AI review returns within a reasonable timeout (e.g., 15–30 s) with clear loading/error states.
- Zero data retained after page refresh.
- Support for the seven specified languages with graceful degradation for unsupported ones.

---

### 3. Target Users

- Students learning algorithms and data structures.
- Developers who want a quick complexity check or second opinion on a code snippet.
- Educators / interview-prep users who need both a rule-based estimate and an AI explanation.

---

### 4. Functional Requirements

#### 4.1 Core User Flows

1. User opens the website → sees a clean code editor + language selector + two analysis buttons.
2. User pastes or types code and (optionally) selects language.
3. User clicks **Analyze** → backend performs non-AI static analysis → frontend displays time complexity (and optionally space complexity, brief explanation, detected patterns).
4. User clicks **Analyze with AI** → backend calls an AI service → frontend displays a structured code review (complexity confirmation, quality notes, suggestions, potential issues).
5. User refreshes the page → all code, results, and history disappear.

#### 4.2 Supported Languages
- C++
- C
- Python
- JavaScript
- TypeScript
- Go
- Rust

Language can be auto-detected (preferred) or manually selected. Unsupported languages should show a clear message.

#### 4.3 Non-AI Analysis (“Analyze” button)
- Must **not** use any LLM or generative AI.
- Expected output (minimum):
  - Time complexity (Big-O notation, e.g., O(n), O(n log n), O(n²), etc.).
  - Optional: Space complexity.
  - Short human-readable explanation or list of detected constructs (loops, recursion, sorting, nested loops, etc.).
- Implementation approaches (to be decided in technical design):
  - AST parsing + pattern matching / heuristic rules per language.
  - Lightweight static analysis (loop depth, recursive calls, common library calls).
  - Fallback to “Unable to determine precisely – appears O(…)” when confidence is low.
- Must handle common edge cases: empty code, syntax errors (report them cleanly), very large snippets (impose a reasonable size limit).

#### 4.4 AI Analysis (“Analyze with AI” button)
- Uses an external AI/LLM service (to be specified later – e.g., OpenAI, Anthropic, or self-hosted model).
- Expected output (structured, not free-form dump):
  - Confirmed or refined time & space complexity.
  - Code quality review (readability, style, potential bugs).
  - Suggestions for improvement.
  - Security / performance notes if relevant.
- Clear loading state, timeout handling, and error messages (rate limits, network issues, etc.).
- Prompt engineering should instruct the model to focus on complexity and constructive review.

#### 4.5 Frontend Requirements
- Single-page React application.
- Code editor with syntax highlighting (recommend Monaco Editor or CodeMirror).
- Language selector (dropdown or auto-detect + override).
- Two prominent buttons: **Analyze** and **Analyze with AI**.
- Results panel that updates based on which analysis was run.
- Responsive layout (desktop-first, usable on tablet).
- Local-only state: React state + browser localStorage only if needed for temporary draft; all data must vanish on full page refresh.
- Basic error handling and user feedback (toasts or inline messages).

#### 4.6 Backend Requirements
- FastAPI (Python).
- Endpoints (suggested):
  - `POST /analyze` – non-AI complexity analysis.
  - `POST /analyze-ai` – AI review.
  - Optional health / language-support endpoints.
- Request body: `{ "code": string, "language": string | null }`.
- CORS configured for the React frontend.
- No authentication, no database, no file storage.
- Reasonable rate limiting / payload size limits to protect the service.
- Environment-based configuration for AI API keys (never expose keys to frontend).

#### 4.7 Data Persistence & Privacy
- No server-side storage of user code.
- No user accounts or sessions beyond the current browser tab/session.
- On page refresh / close, all data is gone (by design).
- Privacy note in UI: “Your code is analyzed in real time and is never stored.”

---

### 5. Non-Functional Requirements

- **Performance**: Non-AI analysis < 2 s for typical inputs; AI analysis should show progressive feedback.
- **Reliability**: Graceful handling of malformed code, network failures, AI service outages.
- **Security**: Sanitize inputs, limit code size (e.g., 50–100 KB), protect AI API keys, basic rate limiting.
- **Scalability**: Stateless design so horizontal scaling is straightforward.
- **Usability**: Clean, modern UI; clear visual distinction between the two analysis modes.
- **Browser Support**: Latest Chrome, Firefox, Edge, Safari.

---

### 6. Out of Scope (v1)

- User accounts / login.
- Persistent history or saved snippets.
- Code execution / sandboxing.
- Multi-file projects or file upload (paste only).
- Space-complexity deep analysis beyond basic estimates.
- Mobile-native app.
- Advanced static analysis tools (full Clang/LLVM integration, etc.) unless required for accuracy.
- Collaboration / sharing features.

---

### 7. Technical Architecture (High-Level)

```
┌─────────────────────┐         ┌──────────────────────┐
│  React Frontend     │  HTTP   │  FastAPI Backend     │
│  - Monaco/CodeMirror│◄───────►│  - /analyze          │
│  - Local state only │         │  - /analyze-ai       │
│  - Results display  │         │  - Language parsers  │
└─────────────────────┘         │  - AI client         │
                                └──────────────────────┘
                                           │
                                           ▼
                                  External AI Provider
```

- Frontend: React + Vite (recommended), TypeScript preferred.
- Backend: FastAPI + Uvicorn, Python 3.11+.
- Deployment: Any modern hosting (Vercel/Netlify for frontend, Railway/Render/Fly.io/AWS for backend) – details deferred.

---

### 8. UI / UX Guidelines

- Clean, dark or light theme (or both with toggle).
- Code editor takes primary visual space.
- Results area clearly labeled “Deterministic Analysis” vs “AI Review”.
- Loading spinners / skeleton states for both buttons.
- Error messages are actionable (“Syntax error on line 12”, “AI service unavailable – try again later”).
- Optional: copy-to-clipboard for results, “Clear” button.

---

### 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Non-AI analysis accuracy is low for complex/idiomatic code | Users lose trust | Document limitations; fall back to “Unable to determine”; improve heuristics iteratively |
| AI API costs / rate limits | Unexpected expense or downtime | Strict payload limits, caching (optional), rate limiting, clear error messages |
| Language parsing complexity | Slow delivery | Start with solid support for Python + JS/TS, then expand |
| Security (code injection / large payloads) | Service abuse | Size limits, input validation, no `eval`/execution |

---

### 10. Future Considerations (Post-v1)

- History within the same session (still cleared on refresh).
- Export results as Markdown / PDF.
- More languages.
- Improved non-AI engine (deeper AST analysis, recursion detection, etc.).
- Optional local AI models for privacy-sensitive users.
- Code execution sandbox for runtime complexity measurement (advanced).

---

### 11. Open Questions / Decisions Needed

1. Preferred AI provider and model for the “Analyze with AI” feature?
2. Exact output schema for both analysis endpoints (JSON structure)?
3. Maximum accepted code size?
4. Preferred code editor library (Monaco vs CodeMirror)?
5. Hosting / deployment target and domain?
6. Any branding, name, or visual identity requirements?

---

