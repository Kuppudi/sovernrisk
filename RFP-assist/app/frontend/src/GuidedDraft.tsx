import { useEffect, useRef, useState } from 'react'
import { request, type DraftSession, type FoundryStatus, type LibraryProject, type ReviewRun } from './api'
import { WorkflowGraph } from './WorkflowGraph'

export function GuidedDraft() {
  const [library, setLibrary] = useState<LibraryProject[]>([])
  const [project, setProject] = useState('')
  const [session, setSession] = useState<DraftSession>()
  const [review, setReview] = useState<ReviewRun>()
  const [modelStatus, setModelStatus] = useState<FoundryStatus>()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const conversation = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      request<LibraryProject[]>('/api/rfp/review/library', undefined, { signal: controller.signal }),
      request<FoundryStatus>('/api/rfp/review/status', undefined, { signal: controller.signal }),
    ]).then(([projects, status]) => {
      setLibrary(projects); setProject(projects[0]?.project_id ?? ''); setModelStatus(status)
    }).catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    conversation.current?.scrollTo({ top: conversation.current.scrollHeight, behavior: 'smooth' })
  }, [session?.messages.length, session?.pending_proposal])

  useEffect(() => {
    if (!review || review.status !== 'running' || !session) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      Promise.all([
        request<ReviewRun>(`/api/rfp/review/runs/${review.id}`, undefined, { signal: controller.signal }),
        request<DraftSession>(`/api/rfp/review/drafts/${session.id}`, undefined, { signal: controller.signal }),
      ]).then(([updatedReview, updatedSession]) => { setReview(updatedReview); setSession(updatedSession) })
        .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    }, 500)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [review, session?.id])

  async function begin() {
    if (!project || busy) return
    setBusy(true); setError(''); setReview(undefined)
    try {
      setSession(await request<DraftSession>('/api/rfp/review/drafts', undefined, {
        method: 'POST', body: JSON.stringify({ project_id: project }),
      }))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not start the conversation.')
    } finally { setBusy(false) }
  }

  async function send(message: string) {
    if (!session || !message.trim() || busy || session.status === 'saved' || review?.status === 'running') return
    const sent = message.trim()
    setText(''); setBusy(true); setError('')
    setSession(previous => previous ? { ...previous, status: 'thinking', stages: previous.stages.map(stage =>
      stage.key === 'conversation' ? { ...stage, status: 'running', detail: 'The agent is responding.' } : stage) } : previous)
    try {
      const updated = await request<DraftSession>(`/api/rfp/review/drafts/${session.id}/messages`, undefined, {
        method: 'POST', body: JSON.stringify({ text: sent }),
      })
      setSession(updated)
      if (!updated.check_id) setReview(undefined)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not send your message.')
      setSession(session)
      setText(sent)
    } finally { setBusy(false) }
  }

  async function save() {
    if (!session) return
    setBusy(true); setError('')
    try {
      setSession(await request<DraftSession>(`/api/rfp/review/drafts/${session.id}/save`, undefined, { method: 'POST' }))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not save this draft.')
    } finally { setBusy(false) }
  }

  async function check() {
    if (!session) return
    setBusy(true); setError('')
    try {
      const response = await request<{ draft: DraftSession; review: ReviewRun }>(`/api/rfp/review/drafts/${session.id}/check`, undefined, {
        method: 'POST', body: JSON.stringify({ use_model: true }),
      })
      setSession(response.draft); setReview(response.review)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not check the draft.')
    } finally { setBusy(false) }
  }

  const allFields = session?.fields.length ?? 0
  const confirmed = session?.fields.filter(field => field.state === 'confirmed').length ?? 0
  const activeStage = session?.stages.find(stage => stage.key === 'checker' && stage.status === 'running')
    ?? [...(session?.stages ?? [])].reverse().find(stage => stage.status === 'waiting' || stage.status === 'running')
  const canCheck = session && session.status !== 'thinking' && !session.check_id
  const canSave = session && session.status !== 'thinking' && session.status !== 'saved' && review?.status !== 'running'

  return <main className="shell guided-shell">
    <div className="context">
      <div>
        <p className="reference">Local workspace <span>·</span> Draft by conversation</p>
        <h1>Drafting Agent</h1>
        <p className="lot">Tell the agent what you know. It asks about one section at a time, proposes wording, and waits for your confirmation before adding it.</p>
      </div>
      {session && <span className="stage">{confirmed} / {allFields} confirmed</span>}
    </div>

    {!session && <section className="panel review-form" aria-label="Start a guided draft">
      <label className="project-choice">Buyer RFP
        <select value={project} onChange={event => setProject(event.target.value)} disabled={busy}>
          {library.map(entry => <option key={entry.project_id} value={entry.project_id}>
            {entry.country_code} · {entry.package} ({entry.project_id})
          </option>)}
        </select>
        {library.find(item => item.project_id === project) && <span className="hint">{library.find(item => item.project_id === project)?.title}</span>}
      </label>
      {modelStatus && <p className={`model-status ${modelStatus.configured ? 'available' : 'unavailable'}`} role="status">
        <span className="model-light" />
        {modelStatus.configured
          ? `Azure OpenAI available · ${modelStatus.deployment ?? 'configured'}`
          : 'Azure OpenAI is not configured. The chat needs the backend endpoint, deployment, and key in the ignored .env; restart the server after changing them.'}
      </p>}
      {error && <p className="alert flush" role="alert">{error}</p>}
      <p className="hint">The chat sends your messages and the demo template text to Azure OpenAI. Use fictional data for this demo.</p>
      <button className="primary" disabled={!project || busy || !modelStatus?.configured} onClick={() => void begin()}>
        {busy ? 'Starting…' : 'Start guided draft'}
      </button>
    </section>}

    {session && <>
      <WorkflowGraph stages={session.stages} current={activeStage?.key ?? 'conversation'} />
      {error && <p className="alert flush" role="alert">{error}</p>}
      <div className="layout chat-draft-layout">
        <section className="panel chat-panel" aria-label="Drafting conversation">
          <div className="section-head"><div><h2>Drafting assistant</h2>
            <p>Chat naturally. No field-by-field form. Nothing is inserted until you confirm the proposed wording.</p></div></div>
          <div className="conversation draft-conversation" ref={conversation} aria-live="polite">
            {session.messages.map((message, index) => <div className="exchange" key={`${index}-${message.role}`}>
              {message.role === 'user' ? <p className="user-message">{message.text}</p> : <div className="reply"><p>{message.text}</p></div>}
            </div>)}
            {session.status === 'thinking' && <p className="reply thinking">Thinking through your response…</p>}
          </div>
          {session.pending_proposal && <div className="proposal">
            <div className="row-meta">Proposed wording · {session.pending_proposal.field_id} <span className="status">Not added yet</span></div>
            <p>{session.pending_proposal.text}</p>
            <div className="row-actions">
              <button className="primary" disabled={busy || session.status === 'thinking'}
                onClick={() => void send('Yes, use this wording.')}>Add this to the draft</button>
              <button className="secondary" disabled={busy || session.status === 'thinking'}
                onClick={() => { document.getElementById('draft-message')?.focus(); setText('Please revise that wording: ') }}>Revise in chat</button>
              <button className="secondary" disabled={busy || session.status === 'thinking'}
                onClick={() => void send('Skip this field and leave it blank.')}>Leave blank</button>
            </div>
            <p className="hint">Only confirm wording that matches information you can support. The checker cannot independently verify bidder claims.</p>
          </div>}
          <form className="composer" onSubmit={event => { event.preventDefault(); void send(text) }}>
            <label htmlFor="draft-message" className="visually-hidden">Message the drafting assistant</label>
            <input id="draft-message" value={text} maxLength={4000} disabled={busy || review?.status === 'running' || session.status === 'saved'}
              onChange={event => setText(event.target.value)} placeholder="Share facts, ask a question, or request a revision…" />
            <button className="primary" type="submit" disabled={!text.trim() || busy || review?.status === 'running' || session.status === 'saved'}>
              {session.status === 'thinking' ? 'Thinking…' : 'Send'}
            </button>
          </form>
        </section>

        <section className="panel draft-progress" aria-label="Draft progress">
          <div className="section-head"><div><h2>Draft progress</h2>
            <p>{confirmed} confirmed · {session.missing_count} open or skipped</p></div></div>
          <ul className="field-progress">{session.fields.map(field => <li key={field.id}>
            <span className={`field-dot ${field.state}`} aria-hidden="true">{field.state === 'confirmed' ? '✓' : field.state === 'skipped' ? '–' : '·'}</span>
            <span><strong>{field.id}</strong><small>{field.label}</small></span>
            <span className={`field-state ${field.state}`}>{field.state === 'confirmed' ? 'Added' : field.state === 'skipped' ? 'Left blank' : 'To discuss'}</span>
          </li>)}</ul>
          <div className="draft-actions">
            <button className="primary" disabled={!canCheck || busy} onClick={() => void check()}>
              {review?.status === 'running' ? 'Checking…' : 'Run automated checker'}
            </button>
            <button className="secondary" disabled={!canSave || busy} onClick={() => void save()}>
              {session.status === 'saved' ? 'Draft saved' : 'Save new draft'}
            </button>
            {session.status === 'saved' && <a className="secondary link-button" href={`/api/rfp/review/drafts/${session.id}/files/draft`} download>Download DOCX</a>}
            {session.status === 'saved' && <a className="source" href={`/api/rfp/review/drafts/${session.id}/files/conversation`} download>Download conversation record</a>}
            {session.status === 'saved' && <p className="hint">Saved draft includes the open-field list. It is not marked ready for submission.</p>}
          </div>
        </section>
      </div>

      {review && <section className="panel checker-result" aria-label="Automated checker results">
        <div className="section-head"><div><h2>Automated checker</h2>
          <p>{review.status === 'running' ? 'Checking the generated draft…' : review.status === 'failed' ? 'The checker could not read this draft.' : `${review.findings.length} finding(s) · ${review.missing_fields.length} unfilled field(s)`}</p>
        </div></div>
        {review.error && <p className="alert flush" role="alert">{review.error}</p>}
        <WorkflowGraph stages={review.stages} current={review.current_stage} />
        {review.stages.filter(stage => stage.key === 'model' && ['skipped', 'failed'].includes(stage.status)).map(stage =>
          <p key={stage.key} className="banner warn" role="status">Azure OpenAI {stage.status}: {stage.detail}</p>)}
        {review.status !== 'running' && <ul className="rows">
          {review.findings.map(finding => <li key={finding.id}>
            <div className="row-meta">{finding.id}{finding.requirement_id && <> <span>·</span> {finding.requirement_id}</>}
              <span className="status">{finding.status.replaceAll('_', ' ')}</span></div>
            <p className="excerpt">{finding.reason}</p>
            {finding.quote && <blockquote>{finding.quote}</blockquote>}
          </li>)}
        </ul>}
        {review.status !== 'running' && review.findings.length === 0 && <p className="empty">No findings returned. Review the draft and evidence yourself.</p>}
        {review.status !== 'running' && review.missing_fields.length > 0 && <div className="checker-missing">
          <h3>Unfilled fields</h3><ul>{review.missing_fields.map((field, index) => <li key={index}>{field}</li>)}</ul>
        </div>}
      </section>}

      <section className="draft-footer">
        <button className="source" disabled={busy} onClick={() => { setSession(undefined); setReview(undefined); setError('') }}>Start another draft</button>
        <p>Draft content is based on what you provide. Confirm facts and evidence before using it. Local files only; original templates are unchanged.</p>
      </section>
    </>}
  </main>
}
