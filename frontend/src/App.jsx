import { useState, useEffect, useRef } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import './App.css'

const MODULES = [
  { key: 'outline', label: 'Proposal Outline', endpoint: '/generate/outline', field: 'outline', num: '01' },
  { key: 'gaps', label: 'Research Gaps', endpoint: '/generate/gaps', field: 'gaps', num: '02' },
  { key: 'methodology', label: 'Methodology', endpoint: '/generate/methodology', field: 'methodology', num: '03' },
  { key: 'questionnaire', label: 'Questionnaire', endpoint: '/generate/questionnaire', field: 'questionnaire', num: '04' },
  { key: 'reference', label: 'Format Reference', endpoint: '/generate/reference', field: 'reference', num: '05' },
  { key: 'evidence_table', label: 'Evidence Table', endpoint: '/generate/evidence-table', field: 'table', num: '06' },
]

const STYLES = ['apa', 'ieee', 'mla']

const PROGRESS_STEPS = [
  { label: 'Searching your local research index', at: 0 },
  { label: 'Checking arXiv and OpenAlex for additional sources', at: 4 },
  { label: 'Reviewing evidence and drafting a response', at: 10 },
  { label: 'Finalizing — almost there', at: 45 },
]

const API_BASE = '/api'

function App() {
  const [topic, setTopic] = useState('')
  const [doi, setDoi] = useState('')
  const [style, setStyle] = useState('apa')
  const [activeModule, setActiveModule] = useState('outline')
  const [result, setResult] = useState(null)
  const [consensus, setConsensus] = useState(null)
  const [counts, setCounts] = useState(null)
  const [wasCached, setWasCached] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const timerRef = useRef(null)

  const current = MODULES.find(m => m.key === activeModule)
  const isReference = activeModule === 'reference'
  const isEvidenceTable = activeModule === 'evidence_table'

  useEffect(() => {
    if (loading) {
      setElapsed(0)
      timerRef.current = setInterval(() => setElapsed(e => e + 1), 1000)
    } else {
      clearInterval(timerRef.current)
    }
    return () => clearInterval(timerRef.current)
  }, [loading])

  const activeStep = [...PROGRESS_STEPS].reverse().find(s => elapsed >= s.at) || PROGRESS_STEPS[0]

  const handleGenerate = async () => {
    if (loading) return
    if (isReference && !doi.trim()) return
    if (!isReference && !topic.trim()) return

    setLoading(true)
    setError('')
    setResult(null)
    setConsensus(null)
    setCounts(null)
    setWasCached(false)
    setCopied(false)

    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), 260000)

    try {
      const body = isReference
        ? { doi: doi.trim(), style }
        : { topic }

      const res = await fetch(API_BASE + current.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: controller.signal,
      })
      clearTimeout(timeoutId)

      if (!res.ok) {
        const errBody = await res.json().catch(() => null)
        throw new Error(errBody?.detail || `Server returned ${res.status}`)
      }
      const data = await res.json()

      if (isEvidenceTable) {
        setResult(data.table)
        setConsensus(data.consensus || null)
        setCounts(data.counts || null)
      } else {
        setResult(data[current.field])
      }
      setWasCached(Boolean(data.cached))
    } catch (err) {
      if (err.name === 'AbortError') {
        setError('Request timed out. The model may be overloaded — try again.')
      } else {
        setError(err.message || 'Something went wrong. Is the backend running?')
      }
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') handleGenerate()
  }

  const handleCopy = () => {
    const text = Array.isArray(result) ? JSON.stringify(result, null, 2) : result
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const formatElapsed = (s) => {
    const m = Math.floor(s / 60)
    const sec = s % 60
    return m > 0 ? `${m}m ${sec}s` : `${sec}s`
  }

  const canGenerate = isReference ? doi.trim().length > 0 : topic.trim().length > 0
  const hasResult = result !== null && result !== undefined

  const stanceClass = (stance) => {
    if (stance === 'Supports') return 'stance-supports'
    if (stance === 'Contradicts') return 'stance-contradicts'
    return 'stance-neutral'
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-eyebrow">Local AI Research Toolkit</span>
          <h1 className="brand-title">Research<br />Proposal<br />Assistant</h1>
        </div>

        <nav className="module-index">
          {MODULES.map((m) => (
            <button
              key={m.key}
              className={`module-tab ${activeModule === m.key ? 'active' : ''}`}
              onClick={() => { setActiveModule(m.key); setResult(null); setConsensus(null); setCounts(null); setError(''); setWasCached(false) }}
            >
              <span className="module-num">{m.num}</span>
              <span className="module-label">{m.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          Runs entirely on your machine via Ollama — no data leaves this computer.
        </div>
      </aside>

      <main className="workspace">
        {!isReference && (
          <div className="input-row">
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Enter a research topic — e.g. machine learning for early disease detection"
              className="topic-input"
              disabled={loading}
            />
            <button
              onClick={handleGenerate}
              disabled={loading || !canGenerate}
              className="generate-btn"
            >
              {loading ? 'Working…' : 'Generate'}
            </button>
          </div>
        )}

        {isReference && (
          <div className="input-row reference-row">
            <input
              type="text"
              value={doi}
              onChange={(e) => setDoi(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Enter a DOI — e.g. 10.1038/s41586-021-03819-2"
              className="topic-input"
              disabled={loading}
            />
            <select
              value={style}
              onChange={(e) => setStyle(e.target.value)}
              className="style-select"
              disabled={loading}
            >
              {STYLES.map(s => (
                <option key={s} value={s}>{s.toUpperCase()}</option>
              ))}
            </select>
            <button
              onClick={handleGenerate}
              disabled={loading || !canGenerate}
              className="generate-btn"
            >
              {loading ? 'Working…' : 'Format'}
            </button>
          </div>
        )}

        <div className="output-area">
          {loading && !isReference && (
            <div className="loading-card">
              <div className="loading-top">
                <span className="loading-timer">{formatElapsed(elapsed)}</span>
                <span className="loading-hint">Local CPU inference — typically 30–90 seconds</span>
              </div>
              <ul className="progress-steps">
                {PROGRESS_STEPS.map((step, i) => {
                  const done = elapsed > step.at && step !== activeStep
                  const active = step === activeStep
                  return (
                    <li key={i} className={`progress-step ${active ? 'active' : ''} ${done ? 'done' : ''}`}>
                      <span className="step-dot">{done ? '✓' : ''}</span>
                      <span className="step-label">{step.label}</span>
                    </li>
                  )
                })}
              </ul>
              <div className="loading-bar-track">
                <div className="loading-bar-fill" />
              </div>
            </div>
          )}

          {loading && isReference && (
            <div className="loading-card">
              <div className="loading-top">
                <span className="loading-timer">{formatElapsed(elapsed)}</span>
                <span className="loading-hint">Fetching metadata from Crossref…</span>
              </div>
              <div className="loading-bar-track">
                <div className="loading-bar-fill" />
              </div>
            </div>
          )}

          {!loading && error && (
            <div className="error-card">
              <span className="error-tag">Could not complete request</span>
              <p>{error}</p>
            </div>
          )}

          {!loading && !error && !hasResult && (
            <div className="empty-card">
              <span className="empty-num">{current.num}</span>
              <h2>{current.label}</h2>
              <p>
                {isReference
                  ? 'Enter a DOI and choose a citation style to get a clean, deterministic reference — never AI-invented.'
                  : isEvidenceTable
                  ? 'Enter a topic to extract a structured comparison table — method, dataset, sample size, key finding, stance, and a link to each source.'
                  : `Enter a topic above and click Generate to produce a grounded, citation-backed ${current.label.toLowerCase()}.`}
              </p>
            </div>
          )}

          {!loading && hasResult && (
            <div className="result-card">
              <div className="result-header">
                <div className="result-header-left">
                  <span className="result-tag">{current.label}</span>
                  {wasCached && <span className="cache-badge">From cache — instant</span>}
                </div>
                <button onClick={handleCopy} className="copy-btn">
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </div>

              {isEvidenceTable && consensus && (
                <div className="consensus-banner">
                  <span className="consensus-label">Consensus</span>
                  <p>{consensus}</p>
                  {counts && (
                    <div className="consensus-counts">
                      <span className="count-chip stance-supports">{counts.supports} Support</span>
                      <span className="count-chip stance-contradicts">{counts.contradicts} Contradict</span>
                      <span className="count-chip stance-neutral">{counts.neutral} Neutral</span>
                    </div>
                  )}
                </div>
              )}

              {Array.isArray(result) ? (
                result.length === 0 ? (
                  <p className="empty-table-note">No evidence found for this topic — try a broader or different phrasing.</p>
                ) : (
                  <div className="table-wrap">
                    <table className="evidence-table">
                      <thead>
                        <tr>
                          <th>Title</th>
                          <th>Year</th>
                          <th>Method</th>
                          <th>Dataset / Population</th>
                          <th>Sample Size</th>
                          <th>Key Finding</th>
                          {isEvidenceTable && <th>Stance</th>}
                          <th>Source</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.map((row, i) => (
                          <tr key={i}>
                            <td className="title-cell">{row.title}</td>
                            <td>{row.year}</td>
                            <td>{row.method_or_approach}</td>
                            <td>{row.dataset_or_population}</td>
                            <td>{row.sample_size}</td>
                            <td>{row.key_finding}</td>
                            {isEvidenceTable && (
                              <td>
                                <span className={`stance-badge ${stanceClass(row.stance)}`}>
                                  {row.stance}
                                </span>
                              </td>
                            )}
                            <td>
                              {row.link ? (
                                <a href={row.link} target="_blank" rel="noopener noreferrer" className="table-link">
                                  View ↗
                                </a>
                              ) : (
                                <span className="no-link">—</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              ) : (
                <div className="markdown-body">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{result}</ReactMarkdown>
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  )
}

export default App