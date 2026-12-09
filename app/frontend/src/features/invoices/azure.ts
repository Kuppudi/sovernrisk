import { request } from '../../services/api'
import type { DocumentEvidence, Draft, Source } from './demo'

const base = '/api/invoices'

export type InvoiceMode = { mode: 'sample' } | { mode: 'azure'; ready: boolean; issues: string[] }
export type AzureReply = {
  text: string
  sourceIds: string[]
  draft?: Omit<Draft, 'template'>
}

export async function invoiceMode(signal: AbortSignal): Promise<InvoiceMode> {
  const response = await fetch(base + '/status', { signal })
  if (response.status === 404 || response.headers.get('content-type')?.includes('text/html')) return { mode: 'sample' }
  if (!response.ok) throw new Error('Could not read invoice server status.')
  const data: InvoiceMode = await response.json()
  if (data.mode !== 'azure') throw new Error('Invalid invoice server status.')
  return data
}

export const loadInvoiceSources = (signal?: AbortSignal) => request<Source[]>(base + '/documents', { signal })
export const loadInvoiceEvidence = (id: string, page: number, signal: AbortSignal) =>
  request<DocumentEvidence>(`${base}/documents/${encodeURIComponent(id)}/evidence?page=${page}`, { signal })

export function uploadInvoice(file: File) {
  return request<Source>(`${base}/documents?filename=${encodeURIComponent(file.name)}`, {
    method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' },
  })
}

export function reviewInvoice(id: string) {
  return request<Source>(`${base}/documents/${encodeURIComponent(id)}/review`, { method: 'POST' })
}

export function sendInvoiceMessage(space: 'knowledge' | 'generation', payload: {
  message: string; sourceIds?: string[]; referenceId?: string; currentDraft?: Omit<Draft, 'template'>;
  recipient?: string; requiredReference?: string;
}) {
  return request<AzureReply>(`${base}/${space}/messages`, {
    method: 'POST', body: JSON.stringify(payload), headers: { 'Content-Type': 'application/json' },
  })
}
