import { demoApi, isDemoMode } from './demo-api'

export interface Patient {
  id: string
  display_name: string
  birth_date: string
}

export interface Encounter {
  id: string
  patient_id: string
  encounter_date: string
  encounter_type: 'outpatient' | 'inpatient' | 'emergency'
}

export interface ClinicalDocument {
  id: string
  encounter_id: string
  document_date: string
  document_type: 'progress_note' | 'lab_report' | 'discharge_summary'
  source_text: string
}

export interface EvidenceSpan {
  start: number
  end: number
  quote: string
}

export type Category =
  | 'diagnosis'
  | 'medication'
  | 'investigation'

export type Assertion =
  | 'affirmed'
  | 'negated'
  | 'uncertain'
  | 'historical'

export type Provider = 'rule-based' | 'ollama'

export interface ExtractedEntity {
  id: string
  category: Category
  name: string
  assertion: Assertion
  dosage: string | null
  frequency: string | null
  evidence: EvidenceSpan
}

export interface ExtractionResult {
  document_id: string
  extractor: string
  entities: ExtractedEntity[]
}

export interface ValidationConfig {
  check_missing_dosage: boolean
  check_missing_frequency: boolean
  check_uncertain_assertions: boolean
  check_conflicting_assertions: boolean
  check_empty_extraction: boolean
}

export const defaultValidationConfig: ValidationConfig = {
  check_missing_dosage: true,
  check_missing_frequency: true,
  check_uncertain_assertions: true,
  check_conflicting_assertions: true,
  check_empty_extraction: true,
}

export interface ValidationIssue {
  id: string
  code: string
  severity: 'info' | 'warning'
  message: string
  related_entity_ids: string[]
  evidence: EvidenceSpan[]
}

export interface ValidationReport {
  document_id: string
  extractor: string
  issues: ValidationIssue[]
  status: 'no_issues' | 'review_required'
}

export interface StoredAnalysis {
  run_id: string
  created_at: string
  document: ClinicalDocument
  config: ValidationConfig
  extraction: ExtractionResult
  validation: ValidationReport
}

export type ReviewDecision =
  | 'confirmed'
  | 'corrected'
  | 'rejected'

export interface ReviewRequest {
  entity_id: string
  reviewer: string
  decision: ReviewDecision
  comment?: string | null
  corrected_entity?: ExtractedEntity | null
}

export interface ReviewEvent {
  id: number
  run_id: string
  entity_id: string
  reviewer: string
  decision: ReviewDecision
  comment: string | null
  effective_entity: ExtractedEntity | null
  created_at: string
}

export interface ReviewedEntity {
  original_entity: ExtractedEntity
  effective_entity: ExtractedEntity | null
  status: 'pending' | ReviewDecision
  latest_review_id: number | null
}

export interface ReviewState {
  run_id: string
  total_entities: number
  reviewed_count: number
  status: 'no_entities' | 'pending' | 'in_progress' | 'completed'
  items: ReviewedEntity[]
}

async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const headers = new Headers(options?.headers)

  if (options?.body) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(path, {
    ...options,
    headers,
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)

    const message = typeof body?.detail === 'string'
      ? body.detail
      : `Request failed (${response.status})`

    throw new Error(message)
  }

  return response.json() as Promise<T>
}

const id = encodeURIComponent

const serverApi = {
  health: () =>
    request<{ status: string }>('/health'),

  patients: () =>
    request<Patient[]>('/api/patients'),

  patient: (patientId: string) =>
    request<Patient>(
      `/api/patients/${id(patientId)}`,
    ),

  encounters: (patientId: string) =>
    request<Encounter[]>(
      `/api/patients/${id(patientId)}/encounters`,
    ),

  documents: (encounterId: string) =>
    request<ClinicalDocument[]>(
      `/api/encounters/${id(encounterId)}/documents`,
    ),

  document: (documentId: string) =>
    request<ClinicalDocument>(
      `/api/documents/${id(documentId)}`,
    ),

  analyses: (documentId: string) =>
    request<StoredAnalysis[]>(
      `/api/documents/${id(documentId)}/analyses`,
    ),

  analysis: (runId: string) =>
    request<StoredAnalysis>(
      `/api/analyses/${id(runId)}`,
    ),

  analyze: (
    documentId: string,
    provider: Provider,
    config: ValidationConfig,
  ) =>
    request<StoredAnalysis>(
      `/api/documents/${id(documentId)}/analyze?provider=${provider}`,
      {
        method: 'POST',
        body: JSON.stringify(config),
      },
    ),

  reviews: (runId: string) =>
    request<ReviewEvent[]>(
      `/api/analyses/${id(runId)}/reviews`,
    ),

  reviewState: (runId: string) =>
    request<ReviewState>(
      `/api/analyses/${id(runId)}/review-state`,
    ),

  fhir: (runId: string) =>
    request<Record<string, unknown>>(
      `/api/analyses/${id(runId)}/fhir`,
    ),

  submitReview: (
    runId: string,
    review: ReviewRequest,
  ) =>
    request<ReviewEvent>(
      `/api/analyses/${id(runId)}/reviews`,
      {
        method: 'POST',
        body: JSON.stringify(review),
      },
    ),
}

export const api: typeof serverApi = isDemoMode ? demoApi : serverApi
