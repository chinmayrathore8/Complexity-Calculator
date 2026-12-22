export type LanguageId =
  | 'auto'
  | 'python'
  | 'javascript'
  | 'typescript'
  | 'cpp'
  | 'c'
  | 'go'
  | 'rust'

export interface LanguageOption {
  id: LanguageId
  label: string
  monacoId: string
}

export const LANGUAGE_OPTIONS: LanguageOption[] = [
  { id: 'auto', label: 'Auto-detect', monacoId: 'python' },
  { id: 'python', label: 'Python', monacoId: 'python' },
  { id: 'javascript', label: 'JavaScript', monacoId: 'javascript' },
  { id: 'typescript', label: 'TypeScript', monacoId: 'typescript' },
  { id: 'cpp', label: 'C++', monacoId: 'cpp' },
  { id: 'c', label: 'C', monacoId: 'c' },
  { id: 'go', label: 'Go', monacoId: 'go' },
  { id: 'rust', label: 'Rust', monacoId: 'rust' },
]

export interface DetectedPattern {
  name: string
  detail: string
  impact: string
}

export interface DeterministicAnalysisResponse {
  language: string
  language_label: string
  auto_detected: boolean
  time_complexity: string
  space_complexity: string
  confidence: 'high' | 'medium' | 'low'
  explanation: string
  detected_patterns: DetectedPattern[]
  warnings: string[]
  analysis_time_ms: number
}

export interface AIReviewResponse {
  language: string
  language_label: string
  provider: string
  model: string
  time_complexity: string
  space_complexity: string
  summary: string
  complexity_reasoning: string
  quality_notes: string[]
  suggestions: string[]
  potential_issues: string[]
  security_performance_notes: string[]
  analysis_time_ms: number
}
