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
