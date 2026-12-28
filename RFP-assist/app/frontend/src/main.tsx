import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { request, type Answer, type Citation, type Demo, type Workspace } from './api'
import './styles.css'
import { GuidedDraft } from './GuidedDraft'
import { AGENTS, AGENT_ORDER, IntakeChat, type Agent } from './IntakeChat'
import { ReviewPage } from './ReviewPage'

type Exchange = { question: string; answer: Answer }
type Page = 'workspace' | Agent
const SHOW_WORKSPACE_DOCUMENTS = false

function App() {
  const [demo, setDemo] = useState<Demo>()
  const [persona, setPersona] = useState('')
  const [page, setPage] = useState<Page>('workspace')
  const [error, setError] = useState('')
  const content = useRef<HTMLDivElement>(null)
  const handoff = useRef(false)

  useEffect(() => {
    if (!handoff.current) return
    handoff.current = false
    const heading = content.current?.querySelector<HTMLElement>(':scope > div:not([hidden]) h1')
    heading?.setAttribute('tabindex', '-1')
    heading?.focus()
  }, [page])

  useEffect(() => {
    const controller = new AbortController()
    request<Demo>('/api/rfp/demo', undefined, { signal: controller.signal })
      .then(data => { setPersona(data.personas[0].id); setDemo(data) })
      .catch((error: Error) => { if (!controller.signal.aborted) setError(error.message) })
    return () => controller.abort()
  }, [])

  return <>
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand"><span className="brand-mark" aria-hidden="true">R</span>RFP Assistant</div>
        {demo && (page === 'workspace' || page === 'research') && <label className="role">Demo persona
          <select value={persona} onChange={event => setPersona(event.target.value)}>
            {demo.personas.map(entry => <option key={entry.id} value={entry.id}>{entry.label}</option>)}
          </select>
        </label>}
      </div>
    </header>
    <div className="app-layout">
      <nav className="sidebar" aria-label="Workspace navigation">
        <button className="workspace-link" aria-current={page === 'workspace' ? 'page' : undefined}
          onClick={() => setPage('workspace')}>Procurement Workspace</button>
        <ul>{AGENT_ORDER.map(agent => <li key={agent}>
          <button aria-current={page === agent ? 'page' : undefined} onClick={() => setPage(agent)}>{AGENTS[agent].name}</button>
        </li>)}</ul>
      </nav>
      <div className="app-content" ref={content}>
        <div hidden={page !== 'workspace' && page !== 'research'}>
          {/* Reset source and chat state when switching persona. */}
          {demo ? <ProjectWorkspace key={persona} path={demo.path} persona={persona} research={page === 'research'}
            onOpenAgent={agent => { handoff.current = true; setPage(agent) }} />
            : <main className="shell"><p role={error ? 'alert' : 'status'}>{error || 'Loading workspace…'}</p></main>}
        </div>
        <div hidden={page !== 'draft'}><GuidedDraft /></div>
        <div hidden={page !== 'review'}><ReviewPage /></div>
      </div>
    </div>
  </>
}

function ProjectWorkspace({ path, persona, research, onOpenAgent }: {
  path: string; persona: string; research: boolean; onOpenAgent: (agent: Agent) => void
}) {
  const [workspace, setWorkspace] = useState<Workspace>()
  const [change, setChange] = useState('')
  const [workspaceError, setWorkspaceError] = useState('')
  const [chatError, setChatError] = useState('')
  const [question, setQuestion] = useState('')
  const [pendingQuestion, setPendingQuestion] = useState('')
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const [source, setSource] = useState<Citation>()
  const dialog = useRef<HTMLDialogElement>(null)
  const sourceRequest = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    request<Workspace>(path, persona, { signal: controller.signal }).then(setWorkspace)
      .catch((error: Error) => { if (!controller.signal.aborted) setWorkspaceError(error.message) })
    return () => {
      controller.abort()
      sourceRequest.current?.abort()
    }
  }, [path, persona])

  useEffect(() => {
    if (source && !dialog.current?.open) dialog.current?.showModal()
  }, [source])

  async function saveRequirement(requirementId?: string) {
    setChange(requirementId ?? 'import')
    setWorkspaceError('')
    try {
      const updated = requirementId
        ? await request<Workspace>(path + '/requirements/' + requirementId + '/review', persona, { method: 'PUT' })
        : await request<Workspace>(path + '/sample', persona, { method: 'POST' })
      setWorkspace(updated)
    } catch (error) {
      setWorkspaceError(error instanceof Error ? error.message : 'Could not update the solicitation.')
    } finally {
      setChange('')
    }
  }

  async function ask(text: string) {
    const trimmed = text.trim()
    if (!trimmed || pendingQuestion) return
    setPendingQuestion(trimmed)
    setChatError('')
    try {
      const answer = await request<Answer>(path + '/questions', persona, {
        method: 'POST', body: JSON.stringify({ text: trimmed }),
      })
      setExchanges(previous => [...previous, { question: trimmed, answer }])
      setQuestion('')
    } catch (error) {
      setChatError(error instanceof Error ? error.message : 'Could not get an answer.')
    } finally {
      setPendingQuestion('')
    }
  }

  async function openSource(citation: Citation, fromChat = false) {
    // Ask the API for the source so it can check access again.
    sourceRequest.current?.abort()
    const controller = new AbortController()
    sourceRequest.current = controller
    const setError = fromChat ? setChatError : setWorkspaceError
    setError('')
    try {
      setSource(await request<Citation>(path + '/sources/' + citation.id, persona, { signal: controller.signal }))
    } catch (error) {
      if (!controller.signal.aborted) setError(error instanceof Error ? error.message : 'Could not open the source.')
    }
  }

  if (!workspace) return <main className="shell"><p role={workspaceError ? 'alert' : 'status'}>
    {workspaceError || 'Loading workspace…'}
  </p></main>

  return <main className="shell">
    <div className="context">
      {research ? <>
        <div>
          <p className="reference">{workspace.procurement_reference} <span>·</span> Fictional project</p>
          <h1>Research Agent</h1>
          <p className="lot">{workspace.project.title} · {workspace.lot.title}</p>
        </div>
        <span className="stage">{workspace.stage}</span>
      </> : <h1>Welcome to the Procurement Workspace</h1>}
    </div>

    <div hidden={research}><IntakeChat onOpenAgent={onOpenAgent} /></div>
    {!research && SHOW_WORKSPACE_DOCUMENTS && <div className="layout">
      <section className="panel workspace" aria-label="Requirements">
        {workspaceError && <p className="alert" role="alert">{workspaceError}</p>}
          <div className="section-head">
            <div><h2>Solicitation</h2><p>{workspace.source_title}</p></div>
            {workspace.can_review && !workspace.imported &&
              <button className="primary" disabled={!!change} onClick={() => void saveRequirement()}>
                {change === 'import' ? 'Importing…' : 'Import sample'}
              </button>}
          </div>
          <ul className="rows">
            {workspace.requirements.map(row => <li key={row.id}>
              <div className="row-meta">{row.id.toUpperCase()} <span>·</span> {row.category}
                <span className={row.status === 'Reviewed' ? 'status done' : 'status'}>{row.status}</span>
              </div>
              <h3>{row.title}</h3>
              <p className="excerpt">{row.citation.excerpt}</p>
              <div className="row-actions">
                <button className="source" onClick={() => void openSource(row.citation)}>View {row.citation.section}</button>
                {workspace.can_review && row.status === 'Pending review' &&
                  <button className="secondary" disabled={!!change}
                    onClick={() => void saveRequirement(row.id)}>
                    {change === row.id ? 'Saving…' : 'Mark reviewed'}
                  </button>}
              </div>
            </li>)}
          </ul>
          {!workspace.requirements.length && <p className="empty">
            {workspace.can_review ? 'Import the sample to review its source requirements.' : 'Reviewed solicitation requirements will appear here.'}
          </p>}
      </section>
      <section className="panel workspace" aria-label="Bid responses">
          <div className="section-head"><div><h2>Bid responses</h2><p>Responses available to your current persona</p></div></div>
          <ul className="rows">
            {workspace.responses.map(row => <li key={row.id}>
              <div className="row-meta">{row.envelope} envelope</div>
              <h3>{row.vendor}</h3>
              <p className="excerpt">{row.citation.excerpt}</p>
              {!!row.requirement_ids.length && <p className="row-meta">
                Related requirements · {row.requirement_ids.map(id => id.toUpperCase()).join(', ')}
              </p>}
              <div className="row-actions"><button className="source" onClick={() => void openSource(row.citation)}>
                View {row.citation.section}
              </button></div>
            </li>)}
          </ul>
          {!workspace.responses.length && <p className="empty">No bid responses are available to this persona at this stage.</p>}
      </section>
    </div>}
    {research && <section className="panel assistant" aria-label="Procurement research chat">
        <div className="section-head">
          <div><h2>Ask about this procurement</h2><p>Answers from workspace sources available to your persona</p></div>
        </div>
        {!SHOW_WORKSPACE_DOCUMENTS && workspace.can_review && (!workspace.imported || workspace.requirements.some(row => row.status === 'Pending review')) &&
          <details>
            <summary>Prepare sample research sources</summary>
            {workspaceError && <p className="alert" role="alert">{workspaceError}</p>}
            {!workspace.imported ? <button className="secondary" disabled={!!change} onClick={() => void saveRequirement()}>
              {change === 'import' ? 'Importing…' : 'Import sample'}
            </button> : <ul>
              {workspace.requirements.filter(row => row.status === 'Pending review').map(row => <li key={row.id}>
                <button className="source" onClick={() => void openSource(row.citation)}>{row.title}</button>{' '}
                <button className="secondary" disabled={!!change} onClick={() => void saveRequirement(row.id)}>
                  {change === row.id ? 'Saving…' : 'Mark reviewed'}
                </button>
              </li>)}
            </ul>}
          </details>}
        <div className="conversation" aria-live="polite">
          {!exchanges.length && !pendingQuestion && <p className="chat-empty">
            {workspace.suggested_questions.length ? 'Ask a question or use a suggestion below.' : 'No suggested questions yet. Ask a question or have the procurement lead prepare the sample sources.'}
          </p>}
          {exchanges.map((item, i) => <div className="exchange" key={i}>
            <p className="user-message">{item.question}</p>
            <div className="reply">
              <p>{item.answer.text}</p>
              {item.answer.citation && <button className="source"
                onClick={() => { if (item.answer.citation) void openSource(item.answer.citation, true) }}>
                {item.answer.citation.document} · {item.answer.citation.section}
              </button>}
            </div>
          </div>)}
          {pendingQuestion && <p className="user-message">{pendingQuestion}</p>}
        </div>
        {!!workspace.suggested_questions.length && <div className="suggestions" aria-label="Suggested questions">
          {workspace.suggested_questions.map(prompt => <button key={prompt} className="secondary"
            disabled={!!pendingQuestion} onClick={() => void ask(prompt)}>{prompt}</button>)}
        </div>}
        {chatError && <p className="alert" role="alert">{chatError}</p>}
        <form className="composer" onSubmit={event => { event.preventDefault(); void ask(question) }}>
          <label htmlFor="question" className="visually-hidden">Question</label>
          <input id="question" value={question} maxLength={400} disabled={!!pendingQuestion}
            onChange={event => setQuestion(event.target.value)} placeholder="Ask about this lot…" />
          <button className="primary" type="submit" disabled={!question.trim() || !!pendingQuestion}>
            {pendingQuestion ? 'Checking…' : 'Ask'}
          </button>
        </form>
      </section>}

    <dialog ref={dialog} aria-labelledby="source-title">
      {source && <>
        <div className="dialog-head">
          <div><p className="reference">{source.section} · Version {source.version}</p><h2 id="source-title">{source.document}</h2></div>
          <form method="dialog"><button className="secondary">Close</button></form>
        </div>
        <blockquote>{source.excerpt}</blockquote>
      </>}
    </dialog>
  </main>
}

createRoot(document.getElementById('root')!).render(<App />)
