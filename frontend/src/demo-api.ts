import rawData from './demo-data.json'

import type {
  Patient, Encounter, ClinicalDocument,
  ExtractionResult, ValidationConfig, ValidationReport,
  StoredAnalysis, Provider, ReviewRequest, ReviewEvent,
  ReviewState, ReviewedEntity, ExtractedEntity,
} from './api'

type DemoData = {
  dataset: {
    patients: Patient[]
    encounters: Encounter[]
    documents: ClinicalDocument[]
  }
  flags: (keyof ValidationConfig)[]
  default_config: ValidationConfig
  records: Record<string, {
    extraction: ExtractionResult
    reports: Record<string, ValidationReport>
  }>
}

export const isDemoMode = import.meta.env.MODE === 'demo'

const data = rawData as DemoData
const runs: StoredAnalysis[] = []
const events: ReviewEvent[] = []

let runSequence = 0

function requireItem<T>(item: T | undefined, message: string): T {
  if (!item) throw new Error(message)
  return item
}

function getDocument(documentId: string): ClinicalDocument {
  return requireItem(
    data.dataset.documents.find(document => document.id === documentId),
    'Document not found.',
  )
}

function getAnalysis(runId: string): StoredAnalysis {
  return requireItem(
    runs.find(run => run.run_id === runId),
    'Analysis not found.',
  )
}

function getEvents(runId: string): ReviewEvent[] {
  return events.filter(event => event.run_id === runId)
}

function createAnalysis(
  documentId: string,
  config: ValidationConfig,
): StoredAnalysis {
  const document = getDocument(documentId)
  const record = requireItem(data.records[documentId], 'No demo results available.')

  const key = data.flags
    .map(flag => config[flag] ? '1' : '0')
    .join('')

  const validation = requireItem(
    record.reports[key],
    'Unsupported validation configuration.',
  )

  const analysis: StoredAnalysis = {
    run_id: `demo-${++runSequence}`,
    created_at: new Date().toISOString(),
    document: structuredClone(document),
    config: { ...config },
    extraction: structuredClone(record.extraction),
    validation: structuredClone(validation),
  }

  runs.unshift(analysis)
  return analysis
}

if (isDemoMode) {
  for (const document of data.dataset.documents) {
    createAnalysis(document.id, data.default_config)
  }
}

function validateCorrection(
  original: ExtractedEntity,
  corrected: ExtractedEntity,
  source: string,
) {
  if (corrected.id !== original.id || !corrected.name.trim()) {
    throw new Error('Invalid corrected entity.')
  }

  const evidence = corrected.evidence
  const quote = Array.from(source)
    .slice(evidence.start, evidence.end)
    .join('')

  if (!quote || quote !== evidence.quote) {
    throw new Error('Evidence does not match the source text.')
  }

  for (const value of [
    corrected.name, corrected.dosage, corrected.frequency,
  ]) {
    if (value && !quote.toLowerCase().includes(value.toLowerCase())) {
      throw new Error('Corrected values must appear in the evidence.')
    }
  }

  if (
    corrected.category !== 'medication' &&
    (corrected.dosage || corrected.frequency)
  ) {
    throw new Error('Medication details require a medication entity.')
  }
}

export const demoApi = {
  health: async () => ({ status: 'ok' }),

  patients: async () => data.dataset.patients,

  patient: async (patientId: string) => requireItem(
    data.dataset.patients.find(patient => patient.id === patientId),
    'Patient not found.',
  ),

  encounters: async (patientId: string) =>
    data.dataset.encounters.filter(encounter =>
      encounter.patient_id === patientId,
    ),

  documents: async (encounterId: string) =>
    data.dataset.documents.filter(document =>
      document.encounter_id === encounterId,
    ),

  document: async (documentId: string) => getDocument(documentId),

  analyses: async (documentId: string) =>
    runs.filter(run => run.document.id === documentId),

  analysis: async (runId: string) => getAnalysis(runId),

  analyze: async (
    documentId: string,
    provider: Provider,
    config: ValidationConfig,
  ) => {
    if (provider !== 'rule-based') {
      throw new Error('Live LLM inference requires the local backend.')
    }

    return createAnalysis(documentId, config)
  },

  reviews: async (runId: string) => getEvents(runId),

  reviewState: async (runId: string): Promise<ReviewState> => {
    const analysis = getAnalysis(runId)
    const latest = new Map(
      getEvents(runId).map(event => [event.entity_id, event]),
    )

    const items: ReviewedEntity[] = analysis.extraction.entities.map(entity => {
      const event = latest.get(entity.id)

      return {
        original_entity: entity,
        effective_entity: event?.effective_entity ?? null,
        status: event?.decision ?? 'pending',
        latest_review_id: event?.id ?? null,
      }
    })

    const reviewed = items.filter(item => item.status !== 'pending').length

    return {
      run_id: runId,
      total_entities: items.length,
      reviewed_count: reviewed,
      status: items.length === 0 ? 'no_entities'
        : reviewed === 0 ? 'pending'
        : reviewed === items.length ? 'completed'
        : 'in_progress',
      items,
    }
  },

  submitReview: async (
    runId: string,
    review: ReviewRequest,
  ): Promise<ReviewEvent> => {
    const analysis = getAnalysis(runId)
    const original = requireItem(
      analysis.extraction.entities.find(entity => entity.id === review.entity_id),
      'Entity not found.',
    )

    if (!review.reviewer.trim()) {
      throw new Error('Enter a reviewer name.')
    }

    if (review.decision !== 'confirmed' && !review.comment?.trim()) {
      throw new Error('A review comment is required.')
    }

    let effective: ExtractedEntity | null = null

    if (review.decision === 'confirmed') {
      effective = original
    } else if (review.decision === 'corrected') {
      const corrected = requireItem(
        review.corrected_entity ?? undefined,
        'A corrected entity is required.',
      )

      validateCorrection(original, corrected, analysis.document.source_text)
      effective = corrected
    }

    const event: ReviewEvent = {
      id: events.length + 1,
      run_id: runId,
      entity_id: review.entity_id,
      reviewer: review.reviewer.trim(),
      decision: review.decision,
      comment: review.comment?.trim() || null,
      effective_entity: effective,
      created_at: new Date().toISOString(),
    }

    events.push(event)
    return event
  },

  fhir: async (): Promise<Record<string, unknown>> => {
    throw new Error('FHIR export requires the local backend.')
  },
}
