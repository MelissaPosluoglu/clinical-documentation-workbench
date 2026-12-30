import { useEffect, useState } from 'react'
import {
  Activity, ArrowDownToLine, CalendarDays, ChevronDown,
  FileText, HeartPulse, Layers, Play, Settings2, UserRound,
} from 'lucide-react'
import {
  api, defaultValidationConfig,
} from './api'
import type {
  ClinicalDocument, Encounter, EvidenceSpan, ExtractedEntity,
  Patient, Provider, StoredAnalysis, ValidationConfig,
} from './api'
import ReviewPanel from './ReviewPanel'
import { isDemoMode } from './demo-api'
import './App.css'

type EncounterGroup = {
  encounter: Encounter
  documents: ClinicalDocument[]
}

function formatDate(value: string) {
  return new Date(value.slice(0, 10) + 'T12:00:00').toLocaleDateString('en-GB', {
    day: 'numeric', month: 'short', year: 'numeric',
  })
}

function formatRun(value: string) {
  return new Date(value).toLocaleString('en-GB', {
    dateStyle: 'medium', timeStyle: 'short',
  })
}

function label(value: string) {
  return value.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())
}


function SourceDocument({
  document, evidence, entities, onClear, isSnapshot,
}: {
  document: ClinicalDocument
  evidence: EvidenceSpan[]
  entities: ExtractedEntity[]
  onClear: () => void
  isSnapshot: boolean
}) {
  const chars = Array.from(document.source_text)

  const matches = (span: EvidenceSpan) =>
    chars.slice(span.start, span.end).join('') === span.quote

  const references = entities.map((entity, index) => ({
    ...entity.evidence,
    label: `E${index + 1}`,
  })).filter(matches)

  const selected = evidence.filter(matches)

  const headings: { start: number; end: number }[] = []
  let offset = 0

  for (const line of document.source_text.split('\n')) {
    const length = Array.from(line).length
    const text = line.trim()

    if (offset === 0 || text.endsWith(':') || /progress note$/i.test(text)) {
      headings.push({ start: offset, end: offset + length })
    }

    offset += length + 1
  }

  const boundaries = [...new Set([
    0,
    chars.length,
    ...references.flatMap(span => [span.start, span.end]),
    ...selected.flatMap(span => [span.start, span.end]),
    ...headings.flatMap(span => [span.start, span.end]),
  ])].sort((a, b) => a - b)

  return (
    <section className="source-panel panel">
      <div className="panel-heading source-heading-bar">
        <FileText size={22} />
        <div>
          <h2>Clinical note</h2>
          <span>
            {document.id} | {formatDate(document.document_date)} | {label(document.document_type)}
          </span>
        </div>
      </div>

      <div className="paper">
        <pre className="document-content">
          {boundaries.slice(0, -1).map((start, index) => {
            const end = boundaries[index + 1]
            const tagged = references.filter(span => span.start === start)
            const linked = references.some(
              span => span.start < end && span.end > start,
            )
            const active = selected.some(
              span => span.start < end && span.end > start,
            )
            const heading = headings.some(
              span => span.start <= start && span.end >= end,
            )

            return (
              <span key={start}>
                {tagged.map(span => (
                  <span key={span.label}
                    className={`source-reference ${active ? 'focused' : ''}`}
                    aria-hidden="true">
                    {span.label}
                  </span>
                ))}
                <span className={[
                  linked ? 'source-linked' : '',
                  active ? 'source-active' : '',
                  heading ? 'source-heading-text' : '',
                ].join(' ')}>
                  {chars.slice(start, end).join('')}
                </span>
              </span>
            )
          })}
        </pre>
      </div>

      <div className="source-footer">
        <span>
          {isSnapshot ? 'Stored source snapshot' : 'Original document'}
          {evidence.length ? ' | Evidence selected' : ''}
        </span>
        {!!evidence.length && (
          <button className="text-button" onClick={onClear}>Clear highlight</button>
        )}
      </div>
    </section>
  )
}

const validationRules: { key: keyof ValidationConfig; name: string }[] = [
  { key: 'check_missing_dosage', name: 'Missing medication dosage' },
  { key: 'check_missing_frequency', name: 'Missing administration frequency' },
  { key: 'check_uncertain_assertions', name: 'Uncertain statements' },
  { key: 'check_conflicting_assertions', name: 'Potentially conflicting statements' },
  { key: 'check_empty_extraction', name: 'Empty extraction' },
]

function DocumentWorkspace({ document }: { document: ClinicalDocument }) {
  const [runs, setRuns] = useState<StoredAnalysis[]>([])
  const [runId, setRunId] = useState('')
  const [provider, setProvider] = useState<Provider>('rule-based')
  const [config, setConfig] = useState({ ...defaultValidationConfig })
  const [evidence, setEvidence] = useState<EvidenceSpan[]>([])
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [exporting, setExporting] = useState<'report' | 'fhir' | null>(null)
  const [error, setError] = useState('')

  const analysis = runs.find(run => run.run_id === runId)

  useEffect(() => {
    let active = true

    api.analyses(document.id)
      .then(values => {
        if (active) {
          setRuns(values)
          setRunId(values[0]?.run_id ?? '')
          setLoading(false)
        }
      })
      .catch(reason => {
        if (active) {
          setError(String(reason.message ?? reason))
          setLoading(false)
        }
      })

    return () => { active = false }
  }, [document.id])

  async function analyze() {
    setRunning(true)
    setError('')
    setEvidence([])

    try {
      const result = await api.analyze(document.id, provider, config)
      setRuns(values => [result, ...values])
      setRunId(result.run_id)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    } finally {
      setRunning(false)
    }
  }

  async function exportReport(format: 'report' | 'fhir') {
    if (!analysis || exporting) return

    setExporting(format)
    setError('')

    try {
      let payload: unknown

      if (format === 'fhir') {
        payload = await api.fhir(analysis.run_id)
      } else {
        const [reviewState, reviews] = await Promise.all([
          api.reviewState(analysis.run_id),
          api.reviews(analysis.run_id),
        ])

        payload = {
          synthetic_data_only: true,
          analysis,
          review_state: reviewState,
          audit_history: reviews,
        }
      }

      const mimeType = format === 'fhir'
        ? 'application/fhir+json'
        : 'application/json'

      const suffix = format === 'fhir'
        ? 'fhir-r4-bundle'
        : 'review-report'

      const url = URL.createObjectURL(new Blob(
        [JSON.stringify(payload, null, 2)],
        { type: mimeType },
      ))

      const anchor = window.document.createElement('a')
      anchor.href = url
      anchor.download = `${document.id}-${suffix}.json`
      anchor.click()

      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    } finally {
      setExporting(null)
    }
  }

  return (
    <>

      <div className="workspace-heading">
        <h1>Document review</h1>

        {analysis && (
          <div className="analysis-summary">
            <div><FileText size={17} />
              <span><strong>{analysis.extraction.entities.length}</strong> extracted items</span>
            </div>
            <div><Activity size={17} />
              <span><strong>{analysis.validation.issues.length}</strong> findings</span>
            </div>
            <div>
              <span>{analysis.extraction.extractor}</span>
            </div>
            <span className="summary-status">
              {label(analysis.validation.status)}
            </span>
          </div>
        )}

        <div className="export-actions">
          <button className="button secondary"
            disabled={!analysis || exporting !== null}
            onClick={() => void exportReport('report')}>
            <ArrowDownToLine size={17} />
            {exporting === 'report' ? 'Exporting...' : 'Export report'}
          </button>

          <button className="button primary"
            disabled={isDemoMode || !analysis || exporting !== null}
            title={isDemoMode ? 'Available in the full local application' : undefined}
            onClick={() => void exportReport('fhir')}>
            <ArrowDownToLine size={17} />
            {isDemoMode ? 'FHIR (local only)' : exporting === 'fhir' ? 'Exporting...' : 'Export FHIR'}
          </button>
        </div>
      </div>

      <section className="analysis-toolbar">
        <div className="toolbar-fields">
          <label>Analysis provider
            <select disabled={running} value={provider}
              onChange={e => setProvider(e.target.value as Provider)}>
              <option value="rule-based">{isDemoMode ? "Recorded rule-based results" : "Rule-based baseline"}</option>
              <option value="ollama" disabled={isDemoMode}>Local LLM - Ollama{isDemoMode ? " (local only)" : ""}</option>
            </select>
          </label>
          <label>Saved analysis
            <select disabled={running || loading || !runs.length}
              value={runId}
              onChange={e => {
                setRunId(e.target.value)
                setEvidence([])
              }}>
              {!runs.length && <option value="">No saved analyses</option>}
              {runs.map(run => (
                <option key={run.run_id} value={run.run_id}>
                  {run.extraction.extractor} | {formatRun(run.created_at)}
                </option>
              ))}
            </select>
          </label>
          <button className="button primary" disabled={running || loading}
            onClick={analyze}>
            <Play size={16} />
            {running ? 'Processing...' : isDemoMode ? 'Load example' : 'Run analysis'}
          </button>
        </div>

        <details className="rules">
          <summary><Settings2 size={16} /> Configure validation rules <ChevronDown size={16} /></summary>
          <div className="rules-grid">
            {validationRules.map(rule => (
              <label key={rule.key} className="check-label">
                <input type="checkbox" checked={config[rule.key]}
                  disabled={running}
                  onChange={e => setConfig(previous => ({
                    ...previous,
                    [rule.key]: e.target.checked,
                  }))} />
                {rule.name}
              </label>
            ))}
          </div>
        </details>

        {running && (
          <p className="small muted" role="status">
            {isDemoMode ? 'Loading recorded analysis results.' : 'Processing the document. Local LLM analysis can take several minutes.'}
          </p>
        )}
      </section>

      {error && <div className="error-banner" role="alert">{error}</div>}


      <div className="review-grid">
        <SourceDocument
          document={analysis?.document ?? document}
          entities={analysis?.extraction.entities ?? []}
          evidence={evidence}
          onClear={() => setEvidence([])}
          isSnapshot={!!analysis}
        />

        {analysis ? (
          <ReviewPanel
            key={analysis.run_id}
            analysis={analysis}
            onEvidence={setEvidence}
          />
        ) : (
          <section className="panel empty-review">
            <Layers size={38} />
            <h2>{loading ? 'Loading saved analyses' : 'Ready for review'}</h2>
            <p>{loading
              ? 'Retrieving the document history.'
              : 'Run an analysis to extract documented information and identify documentation findings.'}</p>
          </section>
        )}
      </div>
    </>
  )
}

function PatientWorkspace({ patient }: { patient: Patient }) {
  const [groups, setGroups] = useState<EncounterGroup[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    api.encounters(patient.id)
      .then(encounters => Promise.all(
        encounters.map(async encounter => ({
          encounter,
          documents: await api.documents(encounter.id),
        })),
      ))
      .then(values => {
        if (!active) return

        const ordered = values.sort(
          (a, b) => b.encounter.encounter_date.localeCompare(
            a.encounter.encounter_date,
          ),
        )

        setGroups(ordered)

        const documents = ordered.flatMap(group => group.documents)
          .sort((a, b) => b.document_date.localeCompare(a.document_date))

        setSelectedId(documents[0]?.id ?? '')
        setLoading(false)
      })
      .catch(reason => {
        if (active) {
          setError(String(reason.message ?? reason))
          setLoading(false)
        }
      })

    return () => { active = false }
  }, [patient.id])

  const selected = groups.flatMap(group => group.documents)
    .find(document => document.id === selectedId)

  return (
    <div className="workspace-layout">
      <aside className="record-sidebar">

        <div className="patient-profile">
          <div className="patient-avatar"><UserRound size={25} /></div>

          <div className="patient-identity">
            <h2>{patient.display_name}</h2>
            <span className="record-id">{patient.id}</span>
            <div className="patient-context">
              <span>{loading ? '-' : groups.length} encounters</span>
              <span>DOB {formatDate(patient.birth_date)}</span>
            </div>
          </div>
        </div>

        <div className="timeline">
          <div className="timeline-heading">
            <CalendarDays size={17} />
            <h3>Patient timeline</h3>
          </div>
          {loading && <p className="muted small">Loading records...</p>}
          {!loading && !groups.length && <p className="muted small">No encounters found.</p>}
          {groups.map(group => (
            <div className="timeline-group" key={group.encounter.id}>
              <span className="timeline-dot" />
              <div className="encounter-date">{formatDate(group.encounter.encounter_date)}</div>
              <span className="small muted">{label(group.encounter.encounter_type)}</span>
              {group.documents.map(document => (
                <button key={document.id}
                  className={`document-button ${selectedId === document.id ? 'selected' : ''}`}
                  onClick={() => setSelectedId(document.id)}>
                  <FileText size={17} />
                  <span>
                    <strong>{label(document.document_type)}</strong>
                    <small>{document.id}</small>
                  </span>
                </button>
              ))}
            </div>
          ))}
        </div>
      </aside>

      <main className="workspace-main">
        {error && <div className="error-banner" role="alert">{error}</div>}
        {selected ? (
          <DocumentWorkspace key={selected.id} document={selected} />
        ) : (
          <div className="global-empty">
            <FileText size={40} />
            <h2>{loading ? 'Loading patient records' : 'No document selected'}</h2>
          </div>
        )}
      </main>
    </div>
  )
}

export default function App() {
  const [patients, setPatients] = useState<Patient[]>([])
  const [patientId, setPatientId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    api.patients().then(values => {
      if (active) {
        setPatients(values)
        setPatientId(values[0]?.id ?? '')
        setLoading(false)
      }
    }).catch(reason => {
      if (active) {
        setError(String(reason.message ?? reason))
        setLoading(false)
      }
    })

    return () => { active = false }
  }, [])

  const patient = patients.find(value => value.id === patientId)

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon"><HeartPulse size={26} /></div>
          <div>
            <strong>Clinical Documentation Workbench</strong>
          </div>
        </div>

        <div className="topbar-actions">
          <label className="patient-select">
            Patient
            <select value={patientId} disabled={!patients.length}
              onChange={e => setPatientId(e.target.value)}>
              {!patients.length && <option value="">No patients</option>}
              {patients.map(value => (
                <option key={value.id} value={value.id}>{value.display_name}</option>
              ))}
            </select>
          </label>
          <span className="demo-badge"><Activity size={14} /> Synthetic data only</span>
        </div>
      </header>

      {isDemoMode && (
        <aside className="public-demo-notice">
          <div>
            <strong>Interactive public demo</strong>
            <span>Recorded backend results. Reviews reset on reload. Live LLM and FHIR export require the local application.</span>
          </div>
          <a href="https://github.com/MelissaPosluoglu/clinical-documentation-workbench"
             target="_blank" rel="noreferrer">View full project</a>
        </aside>
      )}

      {error && (
        <div className="global-error">
          <div className="error-banner" role="alert">{error}</div>
          <button className="button secondary" onClick={() => location.reload()}>
            Retry connection
          </button>
        </div>
      )}

      {patient ? (
        <PatientWorkspace key={patient.id} patient={patient} />
      ) : !error && (
        <div className="global-empty">
          <HeartPulse size={40} />
          <h2>{loading ? 'Loading workspace' : 'No patient records available'}</h2>
        </div>
      )}

      <footer className="app-footer">
        <span>Clinical Documentation Workbench</span>
        <span>Research and portfolio demonstrator. Not for clinical use.</span>
      </footer>
    </div>
  )
}
