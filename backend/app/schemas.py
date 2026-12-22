from typing import Literal

from pydantic import BaseModel, Field

SupportedLanguage = Literal[
    "python",
    "javascript",
    "typescript",
    "cpp",
    "c",
    "go",
    "rust",
]

SUPPORTED_LANGUAGES: dict[str, str] = {
    "python": "Python",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "cpp": "C++",
    "c": "C",
    "go": "Go",
    "rust": "Rust",
}


class AnalyzeRequest(BaseModel):
    code: str = Field(..., description="Source code to analyze")
    language: str | None = Field(
        default=None,
        description="Optional language override. Auto-detected if omitted or 'auto'.",
    )


class DetectedPattern(BaseModel):
    name: str
    detail: str
    impact: str


class DeterministicAnalysisResponse(BaseModel):
    language: str
    language_label: str
    auto_detected: bool
    time_complexity: str
    space_complexity: str
    confidence: Literal["high", "medium", "low"]
    explanation: str
    detected_patterns: list[DetectedPattern] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    analysis_time_ms: float


class AIReviewResponse(BaseModel):
    language: str
    language_label: str
    provider: str
    model: str
    time_complexity: str
    space_complexity: str
    summary: str
    complexity_reasoning: str
    quality_notes: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    potential_issues: list[str] = Field(default_factory=list)
    security_performance_notes: list[str] = Field(default_factory=list)
    analysis_time_ms: float
