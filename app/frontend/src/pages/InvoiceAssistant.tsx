import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  answerFromSources, applyTemplate, displayDate, draftExample, draftFromMessage, draftTotal, emptyItem,
  formatMoney, lineTotal, missingDraftFields, newDraft, readCompanyTemplates, referenceLabel,
  sampleSources, sampleTemplates, standardTemplate, storeCompanyTemplates, templateLabel,
} from '../features/invoices/demo'
import type { Draft, InvoiceTemplate, LineItem, Source } from '../features/invoices/demo'
import { AzureSourceEvidence, SourceEvidence } from '../features/invoices/SourceEvidence'
import { invoiceMode, loadInvoiceSources, reviewInvoice, sendInvoiceMessage, uploadInvoice } from '../features/invoices/azure'
import type { InvoiceMode } from '../features/invoices/azure'
import './invoice-assistant.css'

type Space = 'knowledge' | 'generation'
type Message = { role: 'user' | 'assistant'; text: string; sourceIds?: string[] }
type Collection = { name: string; sourceIds: string[] }
const starterQuestions: Record<Space, string[]> = {
  knowledge: [
    'What’s the balance on the international goods invoice?',
    'What’s the total on the freight invoice?',
  ],
  generation: [draftExample, 'Create an invoice for Northstar Supply'],
}

type Overlay =
  | { type: 'source'; sourceId: string }
  | { type: 'edit'; forApproval?: boolean }
  | { type: 'collection' | 'approval' | 'template' }

function Dialog({ title, close, children, wide = false }: { title: string; close: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])

  return (
    <dialog ref={ref} className={wide ? 'invoice-dialog invoice-dialog-wide' : 'invoice-dialog'} aria-labelledby="invoice-dialog-title"
      onCancel={event => { event.preventDefault(); close() }}>
      <header className="invoice-row invoice-between">
        <h2 id="invoice-dialog-title">{title}</h2>
        <button type="button" className="invoice-link" onClick={close}>Close</button>
      </header>
      {children}
    </dialog>
  )
}

function CollectionForm({ sources, collection, save }: {
  sources: Source[]; collection: Collection | null; save: (collection: Collection | null) => void
}) {
  const [name, setName] = useState(collection?.name ?? 'Sample invoices')
  const [selected, setSelected] = useState(collection?.sourceIds ?? sources.filter(source => source.reviewed).map(source => source.id))
  return (
    <form className="invoice-form" onSubmit={event => {
      event.preventDefault()
      const sourceIds = sources.filter(source => source.reviewed && selected.includes(source.id)).map(source => source.id)
      if (name.trim() && sourceIds.length) save({ name: name.trim(), sourceIds })
    }}>
      <label>Collection name<input value={name} onChange={event => setName(event.target.value)} required maxLength={60} /></label>
      <fieldset>
        <legend>Source invoices</legend>
        {sources.map(source => (
          <label key={source.id} className="invoice-choice">
            <input type="checkbox" disabled={!source.reviewed} checked={selected.includes(source.id)}
              onChange={event => setSelected(previous => event.target.checked
                ? [...previous, source.id] : previous.filter(id => id !== source.id))} />
            <span>{source.fileName}{!source.reviewed && <small>Review OCR first</small>}</span>
          </label>
        ))}
      </fieldset>
      <p className="invoice-muted">Knowledge and Generation both use the reviewed invoices in this collection.</p>
      <div className="invoice-row">
        <button type="submit" className="invoice-primary" disabled={!name.trim() || !selected.length}>Use collection</button>
        {collection && <button type="button" className="invoice-link" onClick={() => save(null)}>Use all reviewed sources</button>}
      </div>
    </form>
  )
}

function CompanyTemplateForm({ templates, save }: {
  templates: InvoiceTemplate[]
  save: (company: string, layout: InvoiceTemplate['layout']) => void
}) {
  const [company, setCompany] = useState('')
  const [layout, setLayout] = useState<InvoiceTemplate['layout']>('standard')
  const duplicate = templates.some(template => template.company &&
    template.company.toLowerCase() === company.trim().toLowerCase())

  return (
    <form className="invoice-form" onSubmit={event => {
      event.preventDefault()
      if (company.trim() && !duplicate) save(company.trim(), layout)
    }}>
      <label>Company name<input value={company} onChange={event => setCompany(event.target.value)} required maxLength={100} /></label>
      <label>Invoice format
        <select value={layout} onChange={event => setLayout(event.target.value as InvoiceTemplate['layout'])}>
          <option value="standard">Standard</option>
          <option value="project">Requires a project code</option>
          <option value="purchase-order">Requires a purchase order number</option>
        </select>
      </label>
      {duplicate && <p role="status">This company already has a template. Select it from the list.</p>}
      <div className="invoice-row">
        <button type="submit" className="invoice-template-button" disabled={!company.trim() || duplicate}>Save company template</button>
      </div>
    </form>
  )
}

function DraftEditor({ draft, forApproval, save }: { draft: Draft; forApproval?: boolean; save: (draft: Draft) => void }) {
  const [fields, setFields] = useState(draft)
  const [itemKeys, setItemKeys] = useState(() => draft.items.map((_, index) => index))
  const nextKey = useRef(itemKeys.length)
  const total = draftTotal(fields)
  const billingLabel = referenceLabel(fields.template)

  function updateItem(index: number, field: keyof LineItem, value: string) {
    setFields(previous => ({ ...previous, items: previous.items.map((item, position) => position === index
      ? { ...item, [field]: value } : item) }))
  }

  return (
    <form className="invoice-form" onSubmit={event => { event.preventDefault(); save(fields) }}>
      {forApproval && <p>Fill in the missing fields to continue to approval.</p>}
      <div className="invoice-field-grid">
        <label>Seller<input value={fields.seller} maxLength={100} onChange={event => setFields({ ...fields, seller: event.target.value })} /></label>
        <label>Bill to<input value={fields.buyer} maxLength={100} readOnly={Boolean(fields.template.company)}
          onChange={event => setFields({ ...fields, buyer: event.target.value })} /></label>
        <label>Due date<input type="date" min="0001-01-01" max="9999-12-31" value={fields.due}
          onChange={event => setFields({ ...fields, due: event.target.value })} /></label>
        {billingLabel && <label>{billingLabel}<input value={fields.billingReference} maxLength={100}
          onChange={event => setFields({ ...fields, billingReference: event.target.value })} /></label>}
      </div>
      {fields.items.map((item, index) => (
        <fieldset key={itemKeys[index]} className="invoice-line-fields">
          <legend>Line item {index + 1}</legend>
          <label>Description<input value={item.description} maxLength={120} onChange={event => updateItem(index, 'description', event.target.value)} /></label>
          <label>Quantity<input inputMode="numeric" pattern="[0-9]{1,4}" value={item.quantity}
            onChange={event => updateItem(index, 'quantity', event.target.value)} /></label>
          <label>Unit price (USD)<input inputMode="decimal" pattern="[0-9]{1,7}([.][0-9]{1,2})?" value={item.unitPrice}
            onChange={event => updateItem(index, 'unitPrice', event.target.value)} /></label>
          {fields.items.length > 1 && <button type="button" className="invoice-link" onClick={() => {
            setFields(previous => ({ ...previous, items: previous.items.filter((_, position) => position !== index) }))
            setItemKeys(previous => previous.filter((_, position) => position !== index))
          }}>Remove item {index + 1}</button>}
        </fieldset>
      ))}
      <div className="invoice-row invoice-between">
        <button type="button" className="invoice-link" disabled={fields.items.length >= 10} onClick={() => {
          const key = nextKey.current++
          setItemKeys(previous => [...previous, key])
          setFields(previous => ({ ...previous, items: [...previous.items, emptyItem] }))
        }}>Add line item</button>
        <strong aria-live="polite">{total === null ? 'Total pending' : formatMoney(total)}</strong>
      </div>
      <div className="invoice-row">
        <button type="submit" className="invoice-primary">Save draft</button>
      </div>
    </form>
  )
}

function DraftDetails({ draft, showSeller = false }: { draft: Draft; showSeller?: boolean }) {
  const total = draftTotal(draft)
  const billingLabel = referenceLabel(draft.template)
  return (
    <>
      <dl className="invoice-details">
        {showSeller && <div><dt>Seller</dt><dd>{draft.seller || 'Needs confirmation'}</dd></div>}
        <div><dt>Bill to</dt><dd>{draft.buyer || 'Needs confirmation'}</dd></div>
        <div><dt>Due date</dt><dd>{draft.due ? displayDate(draft.due) : 'Needs confirmation'}</dd></div>
        {billingLabel && <div><dt>{billingLabel}</dt><dd>{draft.billingReference || 'Needs confirmation'}</dd></div>}
      </dl>
      <ul className="invoice-items">
        {draft.items.map((item, index) => {
          const cents = lineTotal(item)
          return <li className="invoice-row invoice-between" key={index}>
            <span>{item.description || 'Item description pending'}{item.quantity && ` × ${item.quantity}`}</span>
            {showSeller && cents !== null && <span>{formatMoney(cents)}</span>}
          </li>
        })}
      </ul>
      <div className="invoice-row invoice-between invoice-total">
        <strong>Total · USD</strong><strong>{total === null ? 'Pending' : formatMoney(total)}</strong>
      </div>
    </>
  )
}

export function InvoiceAssistant() {
  const [space, setSpace] = useState<Space>('knowledge')
  const [connection, setConnection] = useState<InvoiceMode | null>(null)
  const [connectionError, setConnectionError] = useState('')
  const [sources, setSources] = useState<Source[]>([])
  const [collection, setCollection] = useState<Collection | null>(null)
  const [attachments, setAttachments] = useState<{ id: number; name: string; result: string; processing?: boolean }[]>([])
  const [reference, setReference] = useState<Source | null>(null)
  const [companyTemplates, setCompanyTemplates] = useState(readCompanyTemplates)
  const [selectedTemplate, setSelectedTemplate] = useState(standardTemplate)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [approved, setApproved] = useState(false)
  const [overlay, setOverlay] = useState<Overlay | null>(null)
  const [status, setStatus] = useState('')
  const [templateStatus, setTemplateStatus] = useState('')
  const [attachmentsStatus, setAttachmentsStatus] = useState('')
  const [reviewing, setReviewing] = useState(false)
  const [reviewError, setReviewError] = useState('')
  const [pending, setPending] = useState<Record<Space, boolean>>({ knowledge: false, generation: false })
  const [chats, setChats] = useState<Record<Space, Message[]>>({ knowledge: [], generation: [] })
  const inputs = useRef<Partial<Record<Space, HTMLTextAreaElement>>>({})
  const transcripts = useRef<Partial<Record<Space, HTMLDivElement>>>({})
  const fileInput = useRef<HTMLInputElement>(null)
  const attachmentSequence = useRef(0)
  const source = overlay?.type === 'source' ? sources.find(item => item.id === overlay.sourceId) : undefined
  const templates = [...sampleTemplates, ...companyTemplates]
  const azure = connection?.mode === 'azure'
  const enabled = connection?.mode === 'sample' || (connection?.mode === 'azure' && connection.ready)

  useEffect(() => {
    const controller = new AbortController()
    invoiceMode(controller.signal).then(async mode => {
      if (controller.signal.aborted) return
      setConnection(mode)
      if (mode.mode === 'sample') setSources(sampleSources)
      if (mode.mode === 'azure' && mode.ready) {
        const loaded = await loadInvoiceSources(controller.signal)
        if (!controller.signal.aborted) {
          setSources(previous => [...previous, ...loaded.filter(item => !previous.some(current => current.id === item.id))])
        }
      }
    }).catch(error => {
      if (!controller.signal.aborted) setConnectionError(error.message)
    })
    return () => controller.abort()
  }, [])

  const close = () => { setOverlay(null); setReviewError('') }
  function handoff(item: Source) {
    if (!item.reviewed) return
    setReference(item)
    setSpace('generation')
    close()
    window.requestAnimationFrame(() => inputs.current.generation?.focus())
  }

  function chooseTemplate(template: InvoiceTemplate) {
    setSelectedTemplate(template)
    if (draft && draft.template.id !== template.id) {
      setDraft(applyTemplate(draft, template))
      setApproved(false)
      setStatus('Draft template updated')
    }
  }

  async function sendMessage(mode: Space, text: string) {
    const message = text.trim()
    if (!message || !enabled || pending[mode]) return
    const input = inputs.current[mode]
    if (input) input.value = ''
    setChats(previous => ({ ...previous, [mode]: [...previous[mode], { role: 'user', text: message }] }))
    setPending(previous => ({ ...previous, [mode]: true }))
    let response: Omit<Message, 'role'>
    try {
      if (azure) {
        const live = await sendInvoiceMessage(mode, {
          message, sourceIds: collection?.sourceIds,
          ...(mode === 'generation' ? {
            referenceId: reference?.id, recipient: selectedTemplate.company,
            requiredReference: referenceLabel(selectedTemplate) ?? undefined,
            currentDraft: draft ? {
              seller: draft.seller, buyer: draft.buyer, due: draft.due,
              items: draft.items, billingReference: draft.billingReference,
            } : undefined,
          } : {}),
        })
        response = { text: live.text, sourceIds: live.sourceIds }
        if (mode === 'generation' && live.draft) {
          const template = selectedTemplate.company ? selectedTemplate
            : templates.find(item => item.company && item.company.toLowerCase() === live.draft?.buyer.toLowerCase()) ?? standardTemplate
          const next = {
            ...live.draft, template, buyer: template.company || live.draft.buyer,
            items: live.draft.items.length ? live.draft.items : [emptyItem],
          }
          setDraft(next)
          setSelectedTemplate(template)
          setApproved(false)
          setStatus('Draft updated')
        }
      } else if (mode === 'knowledge') {
        const local = answerFromSources(message, sources, collection?.sourceIds ?? null)
        response = { text: local.text, sourceIds: local.sourceId ? [local.sourceId] : [] }
      } else {
        const next = draftFromMessage(message, draft, selectedTemplate, templates)
        if (next) {
          setDraft(next)
          setSelectedTemplate(next.template)
          setApproved(false)
          setStatus('Draft updated')
          const missing = missingDraftFields(next)
          response = { text: missing.length ? `I updated the draft. Confirm the following fields: ${missing.join(', ')}.` : 'I updated the draft. You can review it now.' }
        } else {
          response = { text: draft
            ? 'Try “Due date: 2027-01-15” or select Edit fields to update the draft.'
            : 'Try “Create an invoice for [company]” or select New draft.' }
        }
      }
    } catch (error) {
      response = { text: error instanceof Error ? error.message : 'The invoice assistant could not respond.' }
    } finally {
      setPending(previous => ({ ...previous, [mode]: false }))
    }
    setChats(previous => ({ ...previous, [mode]: [...previous[mode],
      { role: 'assistant', ...response },
    ] }))
    window.requestAnimationFrame(() => {
      const transcript = transcripts.current[mode]
      if (transcript) transcript.scrollTop = transcript.scrollHeight
    })
  }

  function conversation(mode: Space) {
    if (!chats[mode].length) {
      const reviewed = sources.find(item => item.reviewed)
      const questions = azure
        ? mode === 'knowledge'
          ? reviewed ? [`What are the invoice total and balance due for ${reviewed.invoiceNumber || reviewed.fileName}?`] : []
          : ['Create a new invoice', ...(reference ? ['Create a new invoice using the line items from the selected source'] : [])]
        : starterQuestions[mode]
      if (!questions.length) return null
      return <div className="invoice-starters" role="group" aria-label={mode === 'knowledge' ? 'Sample questions' : 'Sample invoice requests'}>
        <p className="invoice-muted">{mode === 'knowledge' ? 'Sample questions' : 'Sample invoice requests'}</p>
        <div className="invoice-row">
          {questions.map(question => <button key={question} type="button" disabled={!enabled} onClick={() => {
            void sendMessage(mode, question)
            inputs.current[mode]?.focus()
          }}>{question}</button>)}
        </div>
      </div>
    }
    return <div className="invoice-chat" role="log" aria-label={`${mode === 'knowledge' ? 'Knowledge' : 'Generation'} conversation`}
      ref={element => { if (element) transcripts.current[mode] = element }}>
      {chats[mode].map((message, index) => {
        const citations = sources.filter(item => message.sourceIds?.includes(item.id))
        return <div className={`invoice-message invoice-message-${message.role}`} key={index}>
          <p>{message.text}</p>
          {citations.map(citation => <div className="invoice-row" key={citation.id}>
            <button type="button" className="invoice-link" onClick={() => setOverlay({ type: 'source', sourceId: citation.id })}>
              View source · {azure ? citation.invoiceNumber || citation.fileName : `p. ${citation.page}`}
            </button>
            {mode === 'knowledge' && <button type="button" className="invoice-link" onClick={() => handoff(citation)}>Use in generation <span aria-hidden="true">→</span></button>}
          </div>)}
        </div>
      })}
      {pending[mode] && <p className="invoice-muted">Working…</p>}
    </div>
  }

  function composer(mode: Space, placeholder: string) {
    function submit(event: FormEvent<HTMLFormElement>) {
      event.preventDefault()
      void sendMessage(mode, inputs.current[mode]?.value ?? '')
    }
    return <form className="invoice-composer" onSubmit={submit}>
      <textarea rows={1} maxLength={1000} required aria-label={placeholder} placeholder={placeholder}
        ref={input => { if (input) inputs.current[mode] = input }} />
      <button type="submit" className="invoice-primary" disabled={!enabled || pending[mode]} aria-label={`Send ${mode} message`}>Send</button>
    </form>
  }

  async function addFiles(files: File[]) {
    if (!enabled) return
    for (const file of files) {
      const id = attachmentSequence.current++
      if (!azure) {
        setAttachments(previous => [...previous, { id, name: file.name, result: 'Selected locally' }])
        setAttachmentsStatus('Selected locally. File processing requires the invoice backend.')
        continue
      }
      setAttachments(previous => [...previous, { id, name: file.name, result: 'Processing…', processing: true }])
      try {
        const uploaded = await uploadInvoice(file)
        setSources(previous => [uploaded, ...previous.filter(item => item.id !== uploaded.id)])
        setAttachments(previous => previous.filter(item => item.id !== id))
        setAttachmentsStatus(`Processed ${uploaded.fileName}`)
      } catch (error) {
        setAttachments(previous => previous.map(item => item.id === id ? {
          ...item, processing: false, result: error instanceof Error ? error.message : 'Upload failed.',
        } : item))
      }
    }
  }

  async function confirmSource(item: Source) {
    setReviewing(true)
    setReviewError('')
    try {
      const reviewed = azure ? await reviewInvoice(item.id) : { ...item, reviewed: true }
      setSources(previous => previous.map(source => source.id === item.id ? reviewed : source))
      setAttachmentsStatus(`Reviewed ${item.fileName}`)
      close()
    } catch (error) {
      setReviewError(error instanceof Error ? error.message : 'Review could not be saved.')
    } finally {
      setReviewing(false)
    }
  }

  return (
    <main className="invoice-page">
      <div className="invoice-shell print-hide">
        <header className="invoice-heading">
          {!azure && <Link to="/" className="invoice-back">← SovereignRisk AI</Link>}
          <div className="invoice-row invoice-between">
            <h1>Invoice Assistant</h1><span className="invoice-muted">{azure ? 'Azure workspace' : connection ? 'Sample workspace' : 'Connecting…'}</span>
          </div>
        </header>
        {connection?.mode === 'sample' && <p className="invoice-demo-note">Sample invoices and simulated chat. Files you select stay in your browser.</p>}
        {connection?.mode === 'azure' && !connection.ready && <p className="invoice-demo-note" role="alert">
          Set the missing or invalid Azure settings in the repo's .env file and restart. {connection.issues.join(' ')}
        </p>}
        {connectionError && <p className="invoice-demo-note" role="alert">{connectionError}</p>}
        <nav className="invoice-row invoice-space-switch" aria-label="Invoice chat spaces">
          {(['knowledge', 'generation'] as const).map(mode =>
            <button key={mode} type="button" aria-controls={`invoice-${mode}`} aria-pressed={space === mode} onClick={() => setSpace(mode)}>
              {mode === 'knowledge' ? 'Knowledge' : 'Generation'}
            </button>)}
        </nav>
        <div className="invoice-columns">
          <section className="invoice-pane" id="invoice-knowledge" data-active={space === 'knowledge'} aria-labelledby="invoice-knowledge-title">
            <header className="invoice-row invoice-between invoice-pane-heading">
              <h2 id="invoice-knowledge-title">Invoice Knowledge</h2>
              <button type="button" disabled={!enabled} onClick={() => setOverlay({ type: 'collection' })}>RAG setup</button>
            </header>
            {conversation('knowledge')}
            <section className="invoice-section" aria-labelledby="invoice-files-title">
              <div className="invoice-row invoice-between">
                <h3 id="invoice-files-title">Source files</h3>
                <button type="button" className="invoice-primary" disabled={!enabled} onClick={() => fileInput.current?.click()}>Attach files</button>
              </div>
              <input type="file" multiple hidden ref={fileInput} aria-label="Choose invoice files" onChange={event => {
                const selected = Array.from(event.currentTarget.files ?? [])
                event.currentTarget.value = ''
                void addFiles(selected)
              }} />
              <ul className="invoice-files">
                {sources.map(item => <li key={item.id} className="invoice-row invoice-between">
                  {item.reviewed
                    ? <button type="button" className="invoice-link invoice-source" onClick={() =>
                      setOverlay({ type: 'source', sourceId: item.id })}>{item.fileName}</button>
                    : <span>{item.fileName}</span>}
                  {item.reviewed ? <span className="invoice-muted">Reviewed</span>
                    : <button type="button" onClick={() => setOverlay({ type: 'source', sourceId: item.id })}>
                      {['pdf', 'image'].includes(item.format) ? 'Review OCR' : 'Review source'}
                    </button>}
                </li>)}
                {attachments.map(file => <li key={file.id} className="invoice-row invoice-between">
                  <span>{file.name}<small className="invoice-muted" role="status">{file.result}</small></span>
                  {!file.processing && <button type="button" className="invoice-link" aria-label={`Remove ${file.name}`} onClick={() => {
                    setAttachments(previous => previous.filter(item => item.id !== file.id))
                    setAttachmentsStatus(`Removed ${file.name}`)
                  }}>Remove</button>}
                </li>)}
              </ul>
              <p className="invoice-muted invoice-status" role="status">{attachmentsStatus}</p>
              {collection && <p className="invoice-muted" role="status">{collection.name} · {collection.sourceIds.length} reviewed {collection.sourceIds.length === 1 ? 'source' : 'sources'}</p>}
            </section>
            {composer('knowledge', 'Ask about invoices…')}
          </section>
          <section className="invoice-pane" id="invoice-generation" data-active={space === 'generation'} aria-labelledby="invoice-generation-title">
            <header className="invoice-row invoice-between invoice-pane-heading">
              <h2 id="invoice-generation-title">Invoice Generation</h2>
              <button type="button" className="invoice-document-button" disabled={pending.generation} onClick={() => {
                setDraft(newDraft(selectedTemplate))
                setApproved(false)
                setChats(previous => ({ ...previous, generation: [
                  { role: 'assistant', text: 'Describe who you’re billing and what they bought, or fill in the draft fields.' },
                ] }))
                setStatus('New draft')
                setOverlay({ type: 'edit' })
              }}>New draft</button>
            </header>
            <div className="invoice-template-bar">
              <label className="invoice-template-picker">Invoice template
                <select value={selectedTemplate.id} disabled={pending.generation} onChange={event => {
                  const template = templates.find(item => item.id === event.target.value)
                  if (template) chooseTemplate(template)
                }}>
                  {templates.map(template => <option key={template.id} value={template.id}>{templateLabel(template)}</option>)}
                </select>
              </label>
              <button type="button" className="invoice-template-button" disabled={pending.generation} onClick={() => setOverlay({ type: 'template' })}>Add company template</button>
            </div>
            <p className="invoice-muted invoice-status" role="status">{templateStatus}</p>
            {azure && <div className="invoice-row invoice-between">
              <p className="invoice-muted">Knowledge: {collection?.name ?? 'All reviewed invoices'}</p>
              <button type="button" className="invoice-link" disabled={!enabled || pending.generation}
                onClick={() => setOverlay({ type: 'collection' })}>Choose sources</button>
            </div>}
            {reference && <div className="invoice-row invoice-between">
              <p className="invoice-muted">Reference · {reference.invoiceNumber || reference.fileName}</p>
              <button type="button" className="invoice-link" onClick={() => setReference(null)}>Remove reference</button>
            </div>}
            {conversation('generation')}
            {draft && <section className="invoice-section invoice-preview" aria-labelledby="invoice-draft-title">
              <header className="invoice-row invoice-between">
                <div className="invoice-row">
                  <h3 id="invoice-draft-title">Invoice preview</h3>
                  <span className="invoice-muted">{approved ? 'Approved' : 'Draft'}</span>
                </div>
                <button type="button" className="invoice-document-button" disabled={pending.generation} onClick={() => setOverlay({ type: 'edit' })}>Edit fields</button>
              </header>
              <DraftDetails draft={draft} />
              <div className="invoice-row invoice-between">
                <p className="invoice-muted invoice-status" role="status">{status}</p>
                {approved
                  ? <button type="button" className="invoice-document-button" onClick={() => window.print()}>Print / Save PDF</button>
                  : <button type="button" className="invoice-document-button" disabled={pending.generation} onClick={() =>
                    setOverlay(missingDraftFields(draft).length ? { type: 'edit', forApproval: true } : { type: 'approval' })}>Review &amp; approve</button>}
              </div>
            </section>}
            {composer('generation', 'Describe or revise an invoice…')}
          </section>
        </div>
      </div>
      {overlay?.type === 'collection' && <Dialog title="RAG setup" close={close}>
        <CollectionForm sources={sources} collection={collection} save={value => { setCollection(value); close() }} />
      </Dialog>}
      {overlay?.type === 'template' && <Dialog title="Add a company template" close={close}>
        <CompanyTemplateForm templates={templates} save={(company, layout) => {
          const template = { id: `company-${company.toLowerCase()}`, company, layout }
          const next = [...companyTemplates, template]
          setCompanyTemplates(next)
          const stored = storeCompanyTemplates(next)
          setTemplateStatus(stored ? 'Company template saved in this browser' : 'Company template available for this session')
          chooseTemplate(template)
          close()
        }} />
      </Dialog>}
      {source && <Dialog title={source.reviewed ? 'Source evidence' : azure ? 'Review extracted fields' : 'Review sample OCR'} close={close} wide>
        <div className="invoice-form">
          <div className="invoice-row invoice-between">
            <p>{source.fileName} · Page {source.page}</p>
            <div className="invoice-row">
              {source.url && <a className="invoice-button" href={!azure && source.format === 'pdf' ? `${source.url}#page=${source.page}` : source.url}
                target="_blank" rel="noreferrer">{azure ? 'Download original' : 'Open original ↗'}</a>}
              {source.reviewed ? <button type="button" className="invoice-primary" onClick={() => handoff(source)}>Use in generation</button>
                : <button type="button" className="invoice-primary" disabled={reviewing} onClick={() => { void confirmSource(source) }}>
                  {reviewing ? 'Saving review…' : 'Confirm extracted fields'}
                </button>}
            </div>
          </div>
          {reviewError && <p role="alert">{reviewError}</p>}
          {azure ? <AzureSourceEvidence key={source.id} source={source} /> : <SourceEvidence key={source.id} source={source} />}
        </div>
      </Dialog>}
      {draft && overlay?.type === 'edit' && <Dialog title="Edit invoice" close={close}>
        <DraftEditor draft={draft} forApproval={overlay.forApproval} save={value => {
          const changed = JSON.stringify(draft) !== JSON.stringify(value)
          setDraft(value)
          if (changed) setApproved(false)
          setStatus(changed || !approved ? 'Draft saved' : 'Approved')
          if (overlay.forApproval && !missingDraftFields(value).length) setOverlay({ type: 'approval' })
          else close()
        }} />
      </Dialog>}
      {draft && overlay?.type === 'approval' && <Dialog title={azure ? 'Review invoice' : 'Review sample invoice'} close={close}>
        <div className="invoice-form">
          <DraftDetails draft={draft} showSeller />
          <div className="invoice-row">
            <button type="button" className="invoice-document-button" onClick={() => {
              if (missingDraftFields(draft).length) return
              setApproved(true)
              setStatus(azure ? 'Invoice approved for this session' : 'Sample invoice approved')
              close()
            }}>{azure ? 'Approve invoice' : 'Approve sample invoice'}</button>
          </div>
        </div>
      </Dialog>}
      {draft && approved && <article className="invoice-print">
        <h1>{azure ? 'Invoice' : 'Sample invoice'}</h1>
        <DraftDetails draft={draft} showSeller />
      </article>}
    </main>
  )
}
