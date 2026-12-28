export type Persona = { id: string; label: string }
export type Demo = { path: string; personas: Persona[] }
export type Citation = {
  id: string; document_id: string; version: number; document: string; section: string; excerpt: string
}
export type Requirement = {
  id: string; title: string; category: string; citation: Citation; status: 'Pending review' | 'Reviewed'
}
export type Response = {
  id: string; vendor: string; envelope: 'Technical' | 'Financial'; requirement_ids: string[]; citation: Citation
}
export type Workspace = {
  project: { id: string; title: string }
  procurement_reference: string
  stage: string
  lot: { id: string; title: string }
  source_title: string
  imported: boolean
  can_review: boolean
  requirements: Requirement[]
  responses: Response[]
  suggested_questions: string[]
}
export type Answer = { text: string; citation: Citation | null }

export type StageStatus = 'pending' | 'running' | 'complete' | 'skipped' | 'failed' | 'waiting'
export type ReviewStage = {
  key: string; label: string; actor: 'code' | 'azure_openai' | 'reviewer'; status: StageStatus; detail: string
}
export type LibraryProject = { project_id: string; country_code: string; title: string; package: string }
export type ReviewDecision = { decision: 'accepted' | 'needs_revision'; reason: string; reviewer: string; at: string }
export type ReviewFinding = {
  id: string; kind: string; requirement_id: string | null; status: string; reason: string; quote: string
  source: 'code' | 'azure_openai'; can_accept: boolean; decisions: ReviewDecision[]; resolution: ReviewDecision['decision'] | null
}
export type ReviewRequirement = {
  id: string; requirement: string; response: string
  response_state: 'answered' | 'incomplete' | 'missing' | 'not_in_response'
  assessment: { status: string; quote: string; reason: string } | null
}
export type ReviewRun = {
  id: string; status: 'running' | 'awaiting_reviewer' | 'saving' | 'completed' | 'failed'; current_stage: string
  stages: ReviewStage[]; use_model: boolean; deployment: string | null
  documents: { role: string; name: string; sha256: string }[]
  checks: { id: string; label: string; status: 'passed' | 'failed' | 'not_applicable'; detail: string }[]
  requirements: ReviewRequirement[]; findings: ReviewFinding[]; missing_fields: string[]
  readiness: 'pending' | 'incomplete' | 'flags_open' | 'reviewed'
  outputs: { kind: string; filename: string }[]; error: string | null; limits: string
}
export type DraftField = { id: string; label: string; kind: 'requirement' | 'project_input'; value: string; state: 'open' | 'confirmed' | 'skipped' }
export type DraftMessage = { role: 'assistant' | 'user'; text: string }
export type DraftSession = {
  id: string; project_id: string; status: 'in_progress' | 'thinking' | 'ready_to_check' | 'saved'
  stages: ReviewStage[]; fields: DraftField[]; messages: DraftMessage[]
  pending_proposal: { field_id: string; text: string } | null; missing_count: number
  outputs: Record<string, string>; check_id: string | null; error: string | null
}
export type ReviewExample = {
  id: string; project_id: string; label: string; description: string; expected_behavior: string
}
export type FoundryStatus = {
  enabled: boolean; configured: boolean; deployment: string | null
  endpoint_configured: boolean; api_key_present: boolean
}

export async function request<T>(path: string, persona?: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (persona) headers.set('X-RFP-Demo-Persona', persona)
  if (options.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(path, { ...options, headers })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Request failed (HTTP ${response.status}).`)
  }
  return response.json()
}
