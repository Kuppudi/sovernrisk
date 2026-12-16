import internationalGoodsUrl from '../../../../../docs/sample-invoices/pdf/03_international_goods.pdf?url&no-inline'
import goodsImage from './evidence/goods.png'
import freightImage from './evidence/freight.png'
import goodsRegions from './evidence/goods.json'
import freightRegions from './evidence/freight.json'

export type HighlightCategory = 'company' | 'item' | 'amount' | 'detail'
export type DocumentEvidence = {
  image?: string | null
  text?: string
  // Positions are fractions of the source page, measured from its top left.
  regions: Array<{
    category: string; label: string; value: string; x?: number; y?: number; width?: number; height?: number
    confidence?: number
  }>
}

export type Source = {
  id: string
  fileName: string
  invoiceNumber: string
  currency: string
  total?: number
  balance?: number
  page: number
  pageCount?: number
  url?: string
  format: 'pdf' | 'image' | 'word' | 'spreadsheet' | 'text'
  evidence?: DocumentEvidence
  reviewed: boolean
  terms?: RegExp
}

export const sampleSources: Source[] = [
  {
    id: 'goods', fileName: '03_international_goods.pdf', invoiceNumber: 'BPC-EXP-2026-209',
    currency: 'EUR', total: 342020, balance: 242020, page: 1, url: internationalGoodsUrl,
    format: 'pdf', evidence: { image: goodsImage, regions: goodsRegions },
    reviewed: true, terms: /international|goods|bpc-exp/i,
  },
  {
    id: 'freight', fileName: 'freight_scan.png', invoiceNumber: 'RFL-2026-8041',
    currency: 'USD', total: 114660, balance: 114660, page: 1, url: freightImage,
    format: 'image', evidence: { image: freightImage, regions: freightRegions },
    reviewed: false, terms: /freight|rfl-/i,
  },
]

export function formatMoney(cents: number, currency = 'USD') {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(cents / 100)
}

export function displayDate(value: string) {
  return new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' })
    .format(new Date(value + 'T00:00:00Z'))
}

export type LineItem = { description: string; quantity: string; unitPrice: string }
export type InvoiceTemplate = { id: string; company: string; layout: 'standard' | 'project' | 'purchase-order' }
export type Draft = {
  seller: string; buyer: string; due: string; items: LineItem[]
  template: InvoiceTemplate; billingReference: string
}

export const standardTemplate: InvoiceTemplate = { id: 'standard', company: '', layout: 'standard' }
export const sampleTemplates: InvoiceTemplate[] = [
  standardTemplate,
  { id: 'harbor', company: 'Harbor Studio', layout: 'project' },
  { id: 'northstar', company: 'Northstar Supply', layout: 'purchase-order' },
]
const templateStorageKey = 'invoice-assistant.company-templates'

export function readCompanyTemplates(): InvoiceTemplate[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(templateStorageKey) ?? '[]')
    if (!Array.isArray(saved)) return []
    return saved.filter((value): value is InvoiceTemplate =>
      typeof value?.id === 'string' && value.id.startsWith('company-') &&
      typeof value.company === 'string' && !!value.company.trim() &&
      ['standard', 'project', 'purchase-order'].includes(value.layout))
  } catch {
    return []
  }
}

export function storeCompanyTemplates(templates: InvoiceTemplate[]) {
  try {
    localStorage.setItem(templateStorageKey, JSON.stringify(templates))
    return true
  } catch {
    return false
  }
}

export function templateLabel(template: InvoiceTemplate) {
  return template.company || 'Standard · Any company'
}

export function referenceLabel(template: InvoiceTemplate) {
  if (template.layout === 'project') return 'Project code'
  if (template.layout === 'purchase-order') return 'Purchase order number'
  return null
}

export const emptyItem: LineItem = { description: '', quantity: '1', unitPrice: '' }
export function newDraft(template: InvoiceTemplate, buyer = template.company): Draft {
  return { seller: '', buyer, due: '', items: [emptyItem], template, billingReference: '' }
}

export function applyTemplate(draft: Draft, template: InvoiceTemplate): Draft {
  if (draft.template.id === template.id) return draft
  return { ...draft, template, buyer: template.company || draft.buyer, billingReference: '' }
}

function templateForBuyer(buyer: string, templates: InvoiceTemplate[]) {
  return templates.find(template =>
    template.company && template.company.toLowerCase() === buyer.toLowerCase()) ?? standardTemplate
}

const validQuantity = (value: string) => /^\d{1,4}$/.test(value) && Number(value) > 0
const validPrice = (value: string) => /^\d{1,7}(?:\.\d{1,2})?$/.test(value)

export function lineTotal(item: LineItem) {
  if (!validQuantity(item.quantity) || !validPrice(item.unitPrice)) return null
  const [units, fraction = ''] = item.unitPrice.split('.')
  return Number(item.quantity) * (Number(units) * 100 + Number(fraction.padEnd(2, '0')))
}

export function draftTotal(draft: Draft) {
  const amounts = draft.items.map(lineTotal)
  return amounts.every((cents): cents is number => cents !== null)
    ? amounts.reduce((total, cents) => total + cents, 0)
    : null
}

function validDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const date = new Date(value + 'T00:00:00Z')
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value
}

export function missingDraftFields(draft: Draft) {
  const missing: string[] = []
  if (!draft.seller.trim()) missing.push('seller')
  if (!draft.buyer.trim()) missing.push('buyer')
  if (!validDate(draft.due)) missing.push('due date')
  const reference = referenceLabel(draft.template)
  if (reference && !draft.billingReference.trim()) missing.push(reference.toLowerCase())
  if (!draft.items.length || draft.items.some(item => !item.description.trim() || lineTotal(item) === null)) {
    missing.push('complete line items')
  }
  return missing
}

export const draftExample = 'Bill Harbor Studio for 2 design workshops at $600 each'

export function draftFromMessage(message: string, current: Draft | null, selectedTemplate: InvoiceTemplate, templates: InvoiceTemplate[]) {
  const bill = /^(?:please\s+)?(?:bill|(?:create|draft|make|generate)\s+(?:an?\s+)?invoice\s+for)\s+(.+?)\s+(?:for|with)\s+(\d{1,4})\s+(.+?)\s+at\s+(?:USD\s+)?\$?(\d{1,7}(?:\.\d{1,2})?)\s+each[.!]?$/i.exec(message)
  if (bill) {
    const [, buyer, quantity, description, unitPrice] = bill
    if (!validQuantity(quantity)) return null
    const recipient = buyer.trim()
    return {
      ...newDraft(templateForBuyer(recipient, templates), recipient),
      items: [{ quantity, description: description.trim(), unitPrice }],
    }
  }

  const request = /^(?:please\s+)?(?:create|draft|make|generate)\s+(?:(?:an?|the)\s+)?invoice(?:\s+for\s+(.+?))?[.!?]?$/i.exec(message)
  if (request) {
    const recipient = request[1]?.trim()
    return recipient ? newDraft(templateForBuyer(recipient, templates), recipient) : newDraft(selectedTemplate)
  }

  const field = /^(seller|buyer|due(?: date)?|project code|purchase order(?: number)?|po)\s*:\s*(.+)$/i.exec(message)
  if (!field || !current) return null
  const [, name, value] = field
  const input = value.trim()
  switch (name.toLowerCase()) {
    case 'seller': return { ...current, seller: input }
    case 'buyer': return { ...applyTemplate(current, templateForBuyer(input, templates)), buyer: input }
    case 'due':
    case 'due date': return validDate(input) ? { ...current, due: input } : null
    case 'project code': return current.template.layout === 'project' ? { ...current, billingReference: input } : null
    default: return current.template.layout === 'purchase-order' ? { ...current, billingReference: input } : null
  }
}

export function answerFromSources(question: string, sources: readonly Source[], scope: string[] | null) {
  const matches = sources.filter(source => source.terms?.test(question))
  const accessible = matches.filter(source => source.reviewed && (scope === null || scope.includes(source.id)))
  if (accessible.length > 1) return { text: 'Which invoice should I look up? Ask about the international goods or freight invoice.' }
  const source = accessible[0]
  if (!source) {
    if (matches.some(match => !match.reviewed)) return { text: 'Review the sample OCR fields before asking about that invoice.' }
    if (matches.length) return { text: 'That invoice is outside this collection. Add it in RAG setup to ask about it.' }
    return { text: 'Try a sample question about the balance or total on the international goods or freight invoice.' }
  }
  if (source.balance === undefined || source.total === undefined) {
    return { text: 'This invoice does not have sample amount data.' }
  }
  return {
    text: `Invoice ${source.invoiceNumber} has ${formatMoney(source.balance, source.currency)} due. Its total is ${formatMoney(source.total, source.currency)}.`,
    sourceId: source.id,
  }
}
