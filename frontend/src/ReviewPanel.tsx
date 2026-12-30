import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  AlertCircle, Check, ChevronRight, ClipboardList,
  History, Pencil, Quote, X, Stethoscope, Pill, FlaskConical,
} from 'lucide-react'
import { api } from './api'
import type {
  Assertion, Category, EvidenceSpan, ExtractedEntity,
  ReviewDecision, ReviewEvent, ReviewRequest,
  ReviewState, StoredAnalysis,
} from './api'

type Props = {
  analysis: StoredAnalysis
  onEvidence: (evidence: EvidenceSpan[]) => void
}

type Editing = {
  entity: ExtractedEntity
  decision: ReviewDecision
}

function formatTime(value: string) {
  return new Date(value).toLocaleString('en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

function ReviewEditor({
  editing, reviewer, source, busy, onCancel, onSave,
}: {
  editing: Editing
  reviewer: string
  source: string
  busy: boolean
  onCancel: () => void
  onSave: (request: ReviewRequest) => Promise<void>
}) {
  const { entity, decision } = editing
  const [name, setName] = useState(entity.name)
  const [category, setCategory] = useState<Category>(entity.category)
  const [assertion, setAssertion] = useState<Assertion>(entity.assertion)
  const [dosage, setDosage] = useState(entity.dosage ?? '')
  const [frequency, setFrequency] = useState(entity.frequency ?? '')
  const [quote, setQuote] = useState(entity.evidence.quote)
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')

    try {
      if (!reviewer.trim()) throw new Error('Enter a reviewer name.')

      let corrected: ExtractedEntity | null = null

      if (decision === 'corrected') {
        const chars = Array.from(source)
        let start = entity.evidence.start

        if (
          chars.slice(start, start + Array.from(quote).length).join('')
          !== quote
        ) {
          const index = source.indexOf(quote)

          if (
            !quote.trim() ||
            index < 0 ||
            source.indexOf(quote, index + 1) !== -1
          ) {
            throw new Error(
              'Provide an exact, uniquely identifiable source quote.',
            )
          }

          start = Array.from(source.slice(0, index)).length
        }

        corrected = {
          id: entity.id,
          name: name.trim(),
          category,
          assertion,
          dosage: category === 'medication'
            ? dosage.trim() || null : null,
          frequency: category === 'medication'
            ? frequency.trim() || null : null,
          evidence: {
            start,
            end: start + Array.from(quote).length,
            quote,
          },
        }
      }

      await onSave({
        entity_id: entity.id,
        reviewer: reviewer.trim(),
        decision,
        comment: comment.trim() || null,
        corrected_entity: corrected,
      })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    }
  }

  return (
    <form className="review-editor" onSubmit={submit}>
      <strong>
        {decision === 'confirmed' ? 'Confirm original extraction'
          : decision === 'corrected' ? 'Correct extraction'
          : 'Reject extraction'}
      </strong>

      {decision === 'corrected' && (
        <>
          <label>Documented information
            <input required value={name}
              onChange={e => setName(e.target.value)} />
          </label>
          <div className="form-grid">
            <label>Category
              <select value={category}
                onChange={e => setCategory(e.target.value as Category)}>
                <option value="diagnosis">Diagnosis</option>
                <option value="medication">Medication</option>
                <option value="investigation">Investigation</option>
              </select>
            </label>
            <label>Assertion
              <select value={assertion}
                onChange={e => setAssertion(e.target.value as Assertion)}>
                {['affirmed', 'negated', 'uncertain', 'historical'].map(value =>
                  <option key={value} value={value}>{value}</option>
                )}
              </select>
            </label>
          </div>
          {category === 'medication' && (
            <div className="form-grid">
              <label>Documented dosage
                <input value={dosage}
                  onChange={e => setDosage(e.target.value)} />
              </label>
              <label>Documented frequency
                <input value={frequency}
                  onChange={e => setFrequency(e.target.value)} />
              </label>
            </div>
          )}
          <label>Exact source evidence
            <textarea required rows={3} value={quote}
              onChange={e => setQuote(e.target.value)} />
          </label>
        </>
      )}

      <label>Review comment
        <textarea rows={2} maxLength={2000}
          required={decision !== 'confirmed'}
          value={comment}
          placeholder="Reason for your decision"
          onChange={e => setComment(e.target.value)} />
      </label>

      {error && <div className="error-banner" role="alert">{error}</div>}

      <div className="actions">
        <button type="button" className="button secondary"
          onClick={onCancel} disabled={busy}>Cancel</button>
        <button className="button primary" disabled={busy}>
          {busy ? 'Saving...' : 'Save review'}
        </button>
      </div>
    </form>
  )
}

export default function ReviewPanel({ analysis, onEvidence }: Props) {
  const [tab, setTab] = useState<'entities' | 'findings' | 'history'>('entities')
  const [reviewState, setReviewState] = useState<ReviewState | null>(null)
  const [history, setHistory] = useState<ReviewEvent[]>([])
  const [reviewer, setReviewer] = useState('Demo Reviewer')
  const [editing, setEditing] = useState<Editing | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let active = true

    Promise.all([
      api.reviewState(analysis.run_id),
      api.reviews(analysis.run_id),
    ]).then(([state, events]) => {
      if (active) {
        setReviewState(state)
        setHistory(events)
        setError('')
      }
    }).catch(reason => {
      if (active) setError(String(reason.message ?? reason))
    })

    return () => { active = false }
  }, [analysis.run_id, refresh])

  async function saveReview(request: ReviewRequest) {
    setBusy(true)

    try {
      await api.submitReview(analysis.run_id, request)
      setEditing(null)
      setRefresh(value => value + 1)
    } finally {
      setBusy(false)
    }
  }

  const entities = analysis.extraction.entities
  const findings = analysis.validation.issues
  const reviewed = reviewState?.reviewed_count ?? 0

  return (
    <section className="review-panel panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">Clinical extraction</span>
          <h2>Review results</h2>
        </div>
        <span className="pill neutral">
          {analysis.extraction.extractor}
        </span>
      </div>

      <div className="review-progress">
        <span>{reviewState ? `${reviewed} of ${entities.length} reviewed` : 'Loading review state...'}</span>
        <progress value={reviewed} max={entities.length || 1} />
      </div>

      <div className="tabs">
        <button className={tab === 'entities' ? 'active' : ''}
          onClick={() => setTab('entities')}>
          <ClipboardList size={16} /> Extracted <span>{entities.length}</span>
        </button>
        <button className={tab === 'findings' ? 'active' : ''}
          onClick={() => setTab('findings')}>
          <AlertCircle size={16} /> Findings <span>{findings.length}</span>
        </button>
        <button className={tab === 'history' ? 'active' : ''}
          onClick={() => setTab('history')}>
          <History size={16} /> Audit
        </button>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
          <button onClick={() => setRefresh(value => value + 1)}>Retry</button>
        </div>
      )}

      {tab === 'entities' && (
        <div className="panel-body">
          <label className="reviewer-label">
            Reviewer (demo identity)
            <input maxLength={100} value={reviewer}
              onChange={e => setReviewer(e.target.value)} />
          </label>

          {!entities.length && (
            <p className="empty">No supported entities were extracted. Manual documentation review may still be necessary.</p>
          )}

          {entities.map((entity, index) => {
            const item = reviewState?.items.find(
              value => value.original_entity.id === entity.id,
            )
            const status = item?.status ?? 'pending'
            const effective = item?.effective_entity ?? entity
            const EntityIcon = effective.category === 'diagnosis'
              ? Stethoscope
              : effective.category === 'medication'
                ? Pill
                : FlaskConical

            return (
              <article className="entity-card" data-category={effective.category} key={entity.id}>
                <div className="entity-heading">
                  <span className="evidence-index">E{index + 1}</span>

                  <div className="entity-category">
                    <EntityIcon size={20} />
                    <strong>{effective.category}</strong>
                  </div>

                  <div className="entity-description">
                    <h3>{effective.name}</h3>
                    <span className="entity-meta">{effective.assertion}</span>
                  </div>

                  <span className={`pill ${status}`}>{status}</span>
                </div>

                {effective.category === 'medication' && (
                  <div className="medication-details">
                    <div className={!effective.dosage ? 'missing-value' : ''}>
                      <small>Dosage</small>
                      <strong>{effective.dosage ?? 'Not documented'}</strong>
                    </div>
                    <div className={!effective.frequency ? 'missing-value' : ''}>
                      <small>Frequency</small>
                      <strong>{effective.frequency ?? 'Not documented'}</strong>
                    </div>
                  </div>
                )}

                {status === 'corrected' && (
                  <p className="muted small">Original extraction: {entity.name}</p>
                )}

                {status === 'rejected' && (
                  <p className="muted small">Rejected original extraction.</p>
                )}

                <button className="evidence-link"
                  onClick={() => onEvidence([effective.evidence])}>
                  <Quote size={14} />
                  <span>{effective.evidence.quote}</span>
                  <ChevronRight size={14} />
                </button>

                <div className="entity-actions">
                  <button disabled={!reviewState || busy}
                    onClick={() => setEditing({ entity, decision: 'confirmed' })}>
                    <Check size={15} /> Confirm original
                  </button>
                  <button disabled={!reviewState || busy}
                    onClick={() => setEditing({ entity: effective, decision: 'corrected' })}>
                    <Pencil size={14} /> Correct
                  </button>
                  <button disabled={!reviewState || busy}
                    onClick={() => setEditing({ entity, decision: 'rejected' })}>
                    <X size={15} /> Reject
                  </button>
                </div>

                {editing?.entity.id === entity.id && (
                  <ReviewEditor
                    key={`${entity.id}:${editing.decision}`}
                    editing={editing}
                    reviewer={reviewer}
                    source={analysis.document.source_text}
                    busy={busy}
                    onCancel={() => setEditing(null)}
                    onSave={saveReview}
                  />
                )}
              </article>
            )
          })}
        </div>
      )}

      {tab === 'findings' && (
        <div className="panel-body">
          <p className="muted small">
            Original analysis findings. Reviews do not modify this report.
          </p>
          {!findings.length && (
            <p className="empty">No configured checks raised a finding. This is not a clinical approval.</p>
          )}
          {findings.map(issue => (
            <article key={issue.id} className="finding">
              <AlertCircle size={19} />
              <div>
                <span className="eyebrow">{issue.code.replaceAll('_', ' ')}</span>
                <h3>{issue.message}</h3>
                <span className={`pill ${issue.severity === 'warning' ? 'pending' : 'neutral'}`}>
                  {issue.severity}
                </span>
                {!!issue.evidence.length && (
                  <button className="text-button"
                    onClick={() => onEvidence(issue.evidence)}>Locate evidence</button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {tab === 'history' && (
        <div className="panel-body">
          {!history.length && <p className="empty">No review decisions recorded yet.</p>}
          {[...history].reverse().map(event => (
            <article className="audit-event" key={event.id}>
              <span className="audit-dot" />
              <div>
                <div className="entity-header">
                  <strong>{event.reviewer}</strong>
                  <span className={`pill ${event.decision}`}>{event.decision}</span>
                </div>
                <p>
                  {entities.find(entity => entity.id === event.entity_id)?.name ?? event.entity_id}
                </p>
                {event.comment && <p className="muted">{event.comment}</p>}
                <small>{formatTime(event.created_at)}</small>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
