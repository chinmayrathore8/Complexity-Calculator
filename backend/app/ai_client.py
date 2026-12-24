import json
import os
import re
import time

import httpx

from app.schemas import SUPPORTED_LANGUAGES, AIReviewResponse

SYSTEM_PROMPT = """You are a senior algorithms engineer and code reviewer.
Analyze the user's code and return ONLY valid JSON with this exact schema:
{
  "time_complexity": "Big-O notation, e.g. O(n log n)",
  "space_complexity": "Big-O notation, e.g. O(n)",
  "summary": "1-2 sentence overall assessment",
  "complexity_reasoning": "Concise explanation of why the time and space complexities hold",
  "quality_notes": ["note 1", "note 2"],
  "suggestions": ["actionable improvement 1", "actionable improvement 2"],
  "potential_issues": ["bug or edge case 1"],
  "security_performance_notes": ["note 1"]
}
Be concise, constructive, and accurate. Do not wrap JSON in markdown fences."""


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if match:
            return json.loads(match.group(0))
        raise ValueError("AI provider returned an unreadable response format.")


class AIConfigError(Exception):
    pass


class AIUpstreamError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.status_code = status_code


async def analyze_with_ai(code: str, language: str) -> AIReviewResponse:
    started_at = time.perf_counter()
    provider = os.getenv("AI_PROVIDER", "groq").strip().lower()
    timeout = float(os.getenv("AI_TIMEOUT_SECONDS", "25"))
    label = SUPPORTED_LANGUAGES.get(language, language.title())
    user_prompt = f"Language: {label}\n\nCode:\n```{language}\n{code}\n```"

    raw_text = ""
    model = ""

    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            if provider == "groq":
                api_key = os.getenv("GROQ_API_KEY", "").strip()
                if not api_key:
                    raise AIConfigError(
                        "GROQ_API_KEY is not configured on the backend. Add it to backend/.env to enable AI Review."
                    )
                base_url = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
                model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
                resp = await client.post( 
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": model,
                        "temperature": 0.2,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 429:
                    raise AIUpstreamError("AI rate limit reached. Please wait a moment and try again.", 429)
                resp.raise_for_status()
                raw_text = resp.json()["choices"][0]["message"]["content"]

            elif provider == "anthropic":
                api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
                if not api_key:
                    raise AIConfigError(
                        "ANTHROPIC_API_KEY is not configured on the backend. Add it to backend/.env to enable AI Review."
                    )
                model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest").strip()
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": model,
                        "max_tokens": 1024,
                        "system": SYSTEM_PROMPT,
                        "messages": [{"role": "user", "content": user_prompt}],
                    },
                )
                if resp.status_code == 429:
                    raise AIUpstreamError("AI rate limit reached. Please wait a moment and try again.", 429)
                resp.raise_for_status()
                raw_text = resp.json()["content"][0]["text"]

            elif provider == "gemini":
                api_key = os.getenv("GEMINI_API_KEY", "").strip()
                if not api_key:
                    raise AIConfigError(
                        "GEMINI_API_KEY is not configured on the backend. Add it to backend/.env to enable AI Review."
                    )
                model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    params={"key": api_key},
                    json={
                        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                        "contents": [{"parts": [{"text": user_prompt}]}],
                        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                    },
                )
                if resp.status_code == 429:
                    raise AIUpstreamError("AI rate limit reached. Please wait a moment and try again.", 429)
                resp.raise_for_status()
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]

            else:
                raise AIConfigError(
                    f"Unsupported AI_PROVIDER '{provider}'. Use 'groq', 'anthropic', or 'gemini'."
                )
        except httpx.TimeoutException as exc:
            raise AIUpstreamError(
                f"AI service timed out after {int(timeout)}s. Please try again.", 504
            ) from exc
        except httpx.HTTPStatusError as exc:
            detail = ""
            try:
                body = exc.response.json()
                err_obj = body.get("error")
                if isinstance(err_obj, dict):
                    detail = str(err_obj.get("message", "")).strip()
                elif isinstance(err_obj, str):
                    detail = err_obj.strip()
            except Exception:
                pass
            suffix = f" ({detail})" if detail else ""
            raise AIUpstreamError(
                f"AI service returned HTTP {exc.response.status_code}{suffix}. Please check your API key, base URL, and model in backend/.env.",
                502,
            ) from exc
        except httpx.RequestError as exc:
            raise AIUpstreamError(
                "Unable to reach the AI service. Check network connectivity and try again.", 502
            ) from exc

    parsed = _extract_json(raw_text)
    elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)

    return AIReviewResponse(
        language=language,
        language_label=label,
        provider=provider,
        model=model,
        time_complexity=str(parsed.get("time_complexity", "Unknown")),
        space_complexity=str(parsed.get("space_complexity", "Unknown")),
        summary=str(parsed.get("summary", "")),
        complexity_reasoning=str(parsed.get("complexity_reasoning", "")),
        quality_notes=[str(x) for x in parsed.get("quality_notes", [])],
        suggestions=[str(x) for x in parsed.get("suggestions", [])],
        potential_issues=[str(x) for x in parsed.get("potential_issues", [])],
        security_performance_notes=[str(x) for x in parsed.get("security_performance_notes", [])],
        analysis_time_ms=elapsed_ms,
    )
