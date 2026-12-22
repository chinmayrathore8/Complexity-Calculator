import os
import time
from collections import defaultdict, deque

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.ai_client import AIConfigError, AIUpstreamError, analyze_with_ai
from app.analyzer import analyze_code
from app.detector import detect_language, is_supported_language, normalize_language
from app.schemas import (
    SUPPORTED_LANGUAGES,
    AIReviewResponse,
    AnalyzeRequest,
    DeterministicAnalysisResponse,
)

load_dotenv()

MAX_CODE_SIZE_BYTES = int(os.getenv("MAX_CODE_SIZE_BYTES", "102400"))  # 100 KB
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "60"))
RATE_LIMIT_WINDOW_SECONDS = 60

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app = FastAPI(
    title="Code Complexity Analyzer API",
    description="Deterministic static time-complexity analysis and optional AI code review.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# Simple in-memory sliding-window rate limiter per client IP
_request_log: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    window = _request_log[client_ip]
    while window and now - window[0] > RATE_LIMIT_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= RATE_LIMIT_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a minute before trying again.",
        )
    window.append(now)


def _validate_and_resolve(req: AnalyzeRequest) -> tuple[str, bool]:
    code = req.code
    if not code or not code.strip():
        raise HTTPException(status_code=400, detail="Please paste some source code to analyze.")

    if len(code.encode("utf-8")) > MAX_CODE_SIZE_BYTES:
        max_kb = MAX_CODE_SIZE_BYTES // 1024
        raise HTTPException(
            status_code=413,
            detail=f"Code snippet exceeds the {max_kb} KB size limit.",
        )

    requested = normalize_language(req.language)
    if requested is not None:
        if not is_supported_language(requested):
            supported_list = ", ".join(SUPPORTED_LANGUAGES.values())
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported language '{req.language}'. Supported languages: {supported_list}.",
            )
        return requested, False

    detected, _confident = detect_language(code)
    return detected, True


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/languages")
def list_languages() -> dict[str, object]:
    return {
        "languages": [
            {"id": lang_id, "label": label}
            for lang_id, label in SUPPORTED_LANGUAGES.items()
        ]
    }


@app.post("/analyze", response_model=DeterministicAnalysisResponse)
def analyze_endpoint(req: AnalyzeRequest, request: Request) -> DeterministicAnalysisResponse:
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)
    language, auto_detected = _validate_and_resolve(req)
    return analyze_code(req.code, language, auto_detected)


@app.post("/analyze-ai", response_model=AIReviewResponse)
async def analyze_ai_endpoint(req: AnalyzeRequest, request: Request) -> AIReviewResponse:
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)
    language, _auto_detected = _validate_and_resolve(req)
    try:
        return await analyze_with_ai(req.code, language)
    except AIConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AIUpstreamError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
