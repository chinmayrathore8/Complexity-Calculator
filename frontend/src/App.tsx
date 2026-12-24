import { useEffect, useState } from 'react'
import Editor from '@monaco-editor/react'
import {
  AlertCircle,
  AlertTriangle,
  Check,
  Code2,
  Copy,
  Loader2,
  Moon,
  Play,
  ShieldCheck,
  Sparkles,
  Sun,
  Trash2,
} from 'lucide-react'
import { analyzeDeterministic, analyzeWithAI } from './api'
import { SAMPLE_SNIPPETS } from './samples'
import {
  LANGUAGE_OPTIONS,
  type AIReviewResponse,
  type DeterministicAnalysisResponse,
  type LanguageId,
} from './types'

type ResultTab = 'deterministic' | 'ai'

function formatDeterministicText(res: DeterministicAnalysisResponse): string {
  const lines = [
    `Deterministic Analysis (${res.language_label})`,
    `Time Complexity: ${res.time_complexity}`,
    `Space Complexity: ${res.space_complexity}`,
    `Confidence: ${res.confidence}`,
    `Explanation: ${res.explanation}`,
  ]
  if (res.detected_patterns.length > 0) {
    lines.push('Detected Patterns:')
    for (const p of res.detected_patterns) {
      lines.push(`- ${p.name} (${p.impact}): ${p.detail}`)
    }
  }
  return lines.join('\n')
}

function formatAIText(res: AIReviewResponse): string {
  const lines = [
    `AI Review (${res.language_label} · ${res.provider}/${res.model})`,
    `Time Complexity: ${res.time_complexity}`,
    `Space Complexity: ${res.space_complexity}`,
    `Summary: ${res.summary}`,
    `Reasoning: ${res.complexity_reasoning}`,
  ]
  const addList = (title: string, items: string[]) => {
    if (items.length > 0) {
      lines.push(`${title}:`)
      for (const item of items) lines.push(`- ${item}`)
    }
  }
  addList('Code Quality Notes', res.quality_notes)
  addList('Suggestions', res.suggestions)
  addList('Potential Issues', res.potential_issues)
  addList('Security & Performance Notes', res.security_performance_notes)
  return lines.join('\n')
}

function isComplexityGreaterThanN2(complexity: string): boolean {
  const normalized = complexity.toLowerCase().replace(/\s+/g, '')
  if (!normalized || normalized.includes('unable') || normalized.includes('unknown')) {
    return false
  }
  if (normalized.includes('n!') || normalized.includes('2ⁿ') || normalized.includes('2^n') || normalized.includes('k^n') || normalized.includes('n^n')) {
    return true
  }
  if (/[²³⁴⁵⁶⁷⁸⁹]/.test(normalized) || normalized.includes('n2')) {
    return true
  }
  const polyMatch = normalized.match(/n\^(\d+(?:\.\d+)?)/)
  if (polyMatch && parseFloat(polyMatch[1]) >= 2) {
    return true
  }
  return false
}

function isComplexityO1(complexity: string): boolean {
  const normalized = complexity.toLowerCase().replace(/\s+/g, '')
  return normalized === 'o(1)'
}

const CONFETTI_COLORS = ['#ff14c8', '#ffa200', '#1ad1c7', '#4d47ff', '#33ff77', '#ffeb3b']

export default function App() {
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')
  const [code, setCode] = useState<string>(SAMPLE_SNIPPETS.python)
  const [language, setLanguage] = useState<LanguageId>('auto')
  const [activeTab, setActiveTab] = useState<ResultTab>('deterministic')

  const [detResult, setDetResult] = useState<DeterministicAnalysisResponse | null>(null)
  const [aiResult, setAiResult] = useState<AIReviewResponse | null>(null)

  const [loadingDet, setLoadingDet] = useState(false)
  const [loadingAi, setLoadingAi] = useState(false)
  const [errorDet, setErrorDet] = useState<string | null>(null)
  const [errorAi, setErrorAi] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [warningModal, setWarningModal] = useState<string | null>(null)
  const [warningMinimized, setWarningMinimized] = useState(false)
  const [celebrationOpen, setCelebrationOpen] = useState(false)
  const [celebrationMinimized, setCelebrationMinimized] = useState(false)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  const monacoLanguage = (() => {
    if (language !== 'auto') {
      return LANGUAGE_OPTIONS.find((opt) => opt.id === language)?.monacoId ?? 'plaintext'
    }
    if (detResult?.language) {
      return LANGUAGE_OPTIONS.find((opt) => opt.id === detResult.language)?.monacoId ?? 'python'
    }
    return 'python'
  })()

  async function handleAnalyze() {
    setActiveTab('deterministic')
    setErrorDet(null)
    setLoadingDet(true)
    try {
      const result = await analyzeDeterministic(code, language)
      setDetResult(result)
      if (isComplexityGreaterThanN2(result.time_complexity)) {
        setWarningModal(result.time_complexity)
        setWarningMinimized(false)
      } else if (isComplexityO1(result.time_complexity)) {
        setCelebrationOpen(true)
        setCelebrationMinimized(false)
      }
    } catch (err) {
      setErrorDet(err instanceof Error ? err.message : 'Analysis failed.')
    } finally {
      setLoadingDet(false)
    }
  }

  async function handleAnalyzeAI() {
    setActiveTab('ai')
    setErrorAi(null)
    setLoadingAi(true)
    try {
      const result = await analyzeWithAI(code, language)
      setAiResult(result)
      if (isComplexityGreaterThanN2(result.time_complexity)) {
        setWarningModal(result.time_complexity)
        setWarningMinimized(false)
      } else if (isComplexityO1(result.time_complexity)) {
        setCelebrationOpen(true)
        setCelebrationMinimized(false)
      }
    } catch (err) {
      setErrorAi(err instanceof Error ? err.message : 'AI review failed.')
    } finally {
      setLoadingAi(false)
    }
  }

  function handleLanguageChange(next: LanguageId) {
    setLanguage(next)
  }

  function handleLoadSample() {
    const target = language === 'auto' ? 'python' : language
    setCode(SAMPLE_SNIPPETS[target])
    setErrorDet(null)
    setErrorAi(null)
  }

  function handleClear() {
    setCode('')
    setDetResult(null)
    setAiResult(null)
    setErrorDet(null)
    setErrorAi(null)
  }

  async function handleCopy() {
    const text =
      activeTab === 'deterministic' && detResult
        ? formatDeterministicText(detResult)
        : activeTab === 'ai' && aiResult
          ? formatAIText(aiResult)
          : ''
    if (!text) return
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      // ignore clipboard errors
    }
  }

  const canCopy =
    (activeTab === 'deterministic' && detResult !== null) ||
    (activeTab === 'ai' && aiResult !== null)

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <span className="brand-icon">
            <Code2 size={20} />
          </span>
          <div>
            <h1>Code Complexity Analyzer</h1>
            <p>Deterministic Big-O static analysis &amp; optional AI code review</p>
          </div>
        </div>
        <div className="header-right">
          <span className="privacy-pill">
            <ShieldCheck size={14} />
            Your code is analyzed in real time and is never stored.
          </span>
          <button
            className="icon-btn"
            onClick={() => setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))}
            aria-label="Toggle theme"
            title="Toggle theme"
          >
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
        </div>
      </header>

      <div className="toolbar">
        <div className="toolbar-group">
          <label className="select-wrap">
            <span>Language</span>
            <select
              value={language}
              onChange={(e) => handleLanguageChange(e.target.value as LanguageId)}
            >
              {LANGUAGE_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>
          <button className="btn btn-secondary" onClick={handleLoadSample}>
            Load Sample
          </button>
          <button className="btn btn-secondary" onClick={handleClear}>
            <Trash2 size={15} />
            Clear
          </button>
        </div>

        <div className="toolbar-group">
          <button
            className="btn btn-primary"
            onClick={handleAnalyze}
            disabled={loadingDet || !code.trim()}
          >
            {loadingDet ? <Loader2 size={16} className="spin" /> : <Play size={16} />}
            Analyze
          </button>
          <button
            className="btn btn-ai"
            onClick={handleAnalyzeAI}
            disabled={loadingAi || !code.trim()}
          >
            {loadingAi ? <Loader2 size={16} className="spin" /> : <Sparkles size={16} />}
            Analyze with AI
          </button>
        </div>
      </div>

      <main className="workspace">
        <section className="panel">
          <div className="panel-header titlebar-blue">
            <span>Code Editor</span>
            <span className="win-controls" aria-hidden="true">
              <span className="win-dot">_</span>
              <span className="win-dot">□</span>
              <span className="win-dot close">×</span>
            </span>
          </div>
          <div className="panel-subbar">
            <span>source.{monacoLanguage}</span>
            <span>{code.length.toLocaleString()} chars</span>
          </div>
          <div className="editor-container">
            <Editor
              height="100%"
              language={monacoLanguage}
              value={code}
              onChange={(value) => setCode(value ?? '')}
              theme={theme === 'dark' ? 'vs-dark' : 'light'}
              options={{
                fontSize: 14,
                minimap: { enabled: false },
                scrollBeyondLastLine: false,
                automaticLayout: true,
                tabSize: 2,
                wordWrap: 'on',
                padding: { top: 12 },
              }}
            />
          </div>
        </section>

        <section className="panel">
          <div
            className={`panel-header ${
              activeTab === 'ai' ? 'titlebar-pink' : 'titlebar-teal'
            }`}
          >
            <span>
              {activeTab === 'ai' ? 'AI Review' : 'Deterministic Analysis'}
            </span>
            <span className="win-controls" aria-hidden="true">
              <span className="win-dot">_</span>
              <span className="win-dot">□</span>
              <span className="win-dot close">×</span>
            </span>
          </div>
          <div className="panel-subbar">
            <div className="mode-tabs">
              <button
                className={`tab-btn ${activeTab === 'deterministic' ? 'active' : ''}`}
                onClick={() => setActiveTab('deterministic')}
              >
                Deterministic Analysis
              </button>
              <button
                className={`tab-btn ${activeTab === 'ai' ? 'active' : ''}`}
                onClick={() => setActiveTab('ai')}
              >
                AI Review
              </button>
            </div>
            {canCopy && (
              <button className="copy-btn" onClick={handleCopy}>
                {copied ? <Check size={13} /> : <Copy size={13} />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            )}
          </div>

          <div className="results-body">
            {activeTab === 'deterministic' ? (
              loadingDet ? (
                <div className="xp-progress-wrap">
                  <span>ANALYZING CODE...</span>
                  <div className="xp-progress">
                    <div className="xp-progress-bar" />
                  </div>
                </div>
              ) : errorDet ? (
                <div className="error-banner">
                  <AlertCircle size={18} />
                  <div>{errorDet}</div>
                </div>
              ) : detResult ? (
                <>
                  <div className="metrics-grid">
                    <div className="metric-card">
                      <div className="metric-label">Time Complexity</div>
                      <div className="metric-value">{detResult.time_complexity}</div>
                    </div>
                    <div className="metric-card">
                      <div className="metric-label">Space Complexity</div>
                      <div className="metric-value">{detResult.space_complexity}</div>
                    </div>
                  </div>

                  <div className="meta-row">
                    <span className="badge">
                      {detResult.language_label}
                      {detResult.auto_detected ? ' (auto-detected)' : ''}
                    </span>
                    <span className={`badge badge-${detResult.confidence}`}>
                      Confidence: {detResult.confidence}
                    </span>
                    <span className="badge">{detResult.analysis_time_ms} ms</span>
                  </div>

                  <div className="section-card">
                    <h4>Explanation</h4>
                    <p>{detResult.explanation}</p>
                  </div>

                  {detResult.detected_patterns.length > 0 && (
                    <div className="section-card">
                      <h4>Detected Patterns</h4>
                      <div className="pattern-list">
                        {detResult.detected_patterns.map((pattern, idx) => (
                          <div key={`${pattern.name}-${idx}`} className="pattern-item">
                            <div>
                              <strong>{pattern.name}</strong>
                              <span>{pattern.detail}</span>
                            </div>
                            <span className="pattern-impact">{pattern.impact}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {detResult.warnings.map((warning, idx) => (
                    <div key={idx} className="warning-banner">
                      <AlertTriangle size={16} />
                      <span>{warning}</span>
                    </div>
                  ))}
                </>
              ) : (
                <div className="empty-state">
                  <Play size={30} />
                  <h3>Ready for Deterministic Analysis</h3>
                  <p>
                    Click <strong>Analyze</strong> to run fast, non-AI static complexity
                    analysis on your code.
                  </p>
                </div>
              )
            ) : loadingAi ? (
              <div className="xp-progress-wrap">
                <span>RUNNING AI REVIEW...</span>
                <div className="xp-progress">
                  <div className="xp-progress-bar" />
                </div>
              </div>
            ) : errorAi ? (
              <div className="error-banner">
                <AlertCircle size={18} />
                <div>{errorAi}</div>
              </div>
            ) : aiResult ? (
              <>
                <div className="metrics-grid">
                  <div className="metric-card">
                    <div className="metric-label">Time Complexity</div>
                    <div className="metric-value">{aiResult.time_complexity}</div>
                  </div>
                  <div className="metric-card">
                    <div className="metric-label">Space Complexity</div>
                    <div className="metric-value">{aiResult.space_complexity}</div>
                  </div>
                </div>

                <div className="meta-row">
                  <span className="badge badge-ai">
                    <Sparkles size={12} />
                    {aiResult.provider} · {aiResult.model}
                  </span>
                  <span className="badge">{aiResult.language_label}</span>
                  <span className="badge">{aiResult.analysis_time_ms} ms</span>
                </div>

                {aiResult.summary && (
                  <div className="section-card">
                    <h4>Summary</h4>
                    <p>{aiResult.summary}</p>
                  </div>
                )}

                {aiResult.complexity_reasoning && (
                  <div className="section-card">
                    <h4>Complexity Reasoning</h4>
                    <p>{aiResult.complexity_reasoning}</p>
                  </div>
                )}

                {aiResult.quality_notes.length > 0 && (
                  <div className="section-card">
                    <h4>Code Quality Notes</h4>
                    <ul>
                      {aiResult.quality_notes.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {aiResult.suggestions.length > 0 && (
                  <div className="section-card">
                    <h4>Suggestions</h4>
                    <ul>
                      {aiResult.suggestions.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {aiResult.potential_issues.length > 0 && (
                  <div className="section-card">
                    <h4>Potential Issues</h4>
                    <ul>
                      {aiResult.potential_issues.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {aiResult.security_performance_notes.length > 0 && (
                  <div className="section-card">
                    <h4>Security &amp; Performance Notes</h4>
                    <ul>
                      {aiResult.security_performance_notes.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            ) : (
              <div className="empty-state">
                <Sparkles size={30} />
                <h3>Ready for AI Review</h3>
                <p>
                  Click <strong>Analyze with AI</strong> for a structured review with
                  complexity confirmation, quality notes, and improvement suggestions.
                </p>
              </div>
            )}
          </div>
        </section>
      </main>

      {warningModal && !warningMinimized && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="optimize-dialog-title"
          onClick={() => {
            setWarningModal(null)
            setWarningMinimized(false)
          }}
        >
          <div className="modal-window" onClick={(e) => e.stopPropagation()}>
            <div className="panel-header titlebar-pink">
              <span id="optimize-dialog-title">Warning</span>
              <span className="win-controls">
                <button
                  type="button"
                  className="win-dot"
                  onClick={() => setWarningMinimized(true)}
                  aria-label="Minimize warning dialog"
                  title="Minimize"
                >
                  _
                </button>
                <button
                  type="button"
                  className="win-dot close"
                  onClick={() => {
                    setWarningModal(null)
                    setWarningMinimized(false)
                  }}
                  aria-label="Close warning dialog"
                  title="Close"
                >
                  ×
                </button>
              </span>
            </div>
            <div className="modal-body">
              <div className="modal-icon">
                <AlertTriangle size={28} />
              </div>
              <div className="modal-content">
                <p className="modal-message">TOO SLOW B****</p>
                <p className="modal-sub">
                  Detected time complexity: <strong>{warningModal}</strong>
                </p>
              </div>
            </div>
            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  setWarningModal(null)
                  setWarningMinimized(false)
                }}
              >
                OK
              </button>
            </div>
          </div>
        </div>
      )}

      {warningModal && warningMinimized && (
        <div className="modal-minimized">
          <button
            type="button"
            className="modal-minimized-restore"
            onClick={() => setWarningMinimized(false)}
            title="Restore warning dialog"
          >
            <AlertTriangle size={15} />
            <span>Warning ({warningModal})</span>
          </button>
          <button
            type="button"
            className="win-dot close"
            onClick={() => {
              setWarningModal(null)
              setWarningMinimized(false)
            }}
            aria-label="Close warning dialog"
            title="Close"
          >
            ×
          </button>
        </div>
      )}
      {celebrationOpen && !celebrationMinimized && (
        <>
          <div className="confetti-layer" aria-hidden="true">
            <span className="popper popper-left">🎉</span>
            <span className="popper popper-right">🎉</span>
            {Array.from({ length: 28 }).map((_, i) => {
              const fromLeft = i % 2 === 0
              const color = CONFETTI_COLORS[i % CONFETTI_COLORS.length]
              const delay = ((i * 0.08) % 0.9).toFixed(2)
              const drift = fromLeft ? 180 + (i % 7) * 55 : -(180 + (i % 7) * 55)
              const drop = 160 + (i % 6) * 70
              const rot = (i % 2 === 0 ? 1 : -1) * (240 + (i % 5) * 90)
              return (
                <span
                  key={i}
                  className={`confetti-piece ${fromLeft ? 'from-left' : 'from-right'}`}
                  style={
                    {
                      backgroundColor: color,
                      animationDelay: `${delay}s`,
                      '--tx': `${drift}px`,
                      '--ty': `${drop}px`,
                      '--rot': `${rot}deg`,
                    } as React.CSSProperties
                  }
                />
              )
            })}
          </div>

          <div
            className="modal-backdrop celebration-backdrop"
            role="dialog"
            aria-modal="true"
            aria-labelledby="celebration-dialog-title"
            onClick={() => {
              setCelebrationOpen(false)
              setCelebrationMinimized(false)
            }}
          >
            <div className="modal-window celebration-window" onClick={(e) => e.stopPropagation()}>
              <div className="panel-header titlebar-teal">
                <span id="celebration-dialog-title">🎉 O(1) Celebration!</span>
                <span className="win-controls">
                  <button
                    type="button"
                    className="win-dot"
                    onClick={() => setCelebrationMinimized(true)}
                    aria-label="Minimize celebration dialog"
                    title="Minimize"
                  >
                    _
                  </button>
                  <button
                    type="button"
                    className="win-dot close"
                    onClick={() => {
                      setCelebrationOpen(false)
                      setCelebrationMinimized(false)
                    }}
                    aria-label="Close celebration dialog"
                    title="Close"
                  >
                    ×
                  </button>
                </span>
              </div>
              <div className="celebration-body">
                <img
                  src="/o1-celebration.png"
                  alt="O(1) celebration"
                  className="celebration-image"
                />
                <p className="modal-message">O(1) Constant Time! Awesome!</p>
              </div>
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    setCelebrationOpen(false)
                    setCelebrationMinimized(false)
                  }}
                >
                  Nice!
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {celebrationOpen && celebrationMinimized && (
        <div className="modal-minimized">
          <button
            type="button"
            className="modal-minimized-restore"
            onClick={() => setCelebrationMinimized(false)}
            title="Restore celebration dialog"
          >
            <span>🎉 O(1) Celebration</span>
          </button>
          <button
            type="button"
            className="win-dot close"
            onClick={() => {
              setCelebrationOpen(false)
              setCelebrationMinimized(false)
            }}
            aria-label="Close celebration dialog"
            title="Close"
          >
            ×
          </button>
        </div>
      )}
    </div>
  )
}
