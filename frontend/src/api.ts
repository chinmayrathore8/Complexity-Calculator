import type {
  AIReviewResponse,
  DeterministicAnalysisResponse,
  LanguageId,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

async function postJson<T>(
  path: string,
  code: string,
  language: LanguageId,
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      code,
      language: language === 'auto' ? null : language,
    }),
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') {
        message = data.detail
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message)
  }

  return (await response.json()) as T
}

export function analyzeDeterministic(
  code: string,
  language: LanguageId,
): Promise<DeterministicAnalysisResponse> {
  return postJson<DeterministicAnalysisResponse>('/analyze', code, language)
}

export function analyzeWithAI(
  code: string,
  language: LanguageId,
): Promise<AIReviewResponse> {
  return postJson<AIReviewResponse>('/analyze-ai', code, language)
}
