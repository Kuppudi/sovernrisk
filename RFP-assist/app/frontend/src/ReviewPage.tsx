import { useEffect, useState } from 'react'
import { request, type FoundryStatus, type LibraryProject, type ReviewExample, type ReviewFinding, type ReviewRun } from './api'
import { WorkflowGraph } from './WorkflowGraph'

const READINESS: Record<ReviewRun['readiness'], { tone: string; text: string }> = {
  pending: { tone: 'info', text: 'Review in progress.' },
  incomplete: { tone: 'warn', text: 'Not ready: some fields or requirements are still unfilled. A draft can still be saved with the list of open items.' },
  flags_open: { tone: 'warn', text: 'Not ready: findings are still open. Accept each one with a reason, or revise the document and run the review again.' },
  reviewed: { tone: 'ok', text: 'All findings are resolved by you. You still need to read the final document yourself before submitting.' },
}
const FINDING_TEXT: Record<string, string> = {
  missing: 'Missing', mismatch: 'Mismatch', not_assessed: 'Not assessed', partially_addressed: 'Partly addressed',
  not_addressed: 'Not addressed', unsupported_claim: 'Unsupported claim', contradicted: 'Contradicted',
}
const RESPONSE_TEXT = { answered: 'Answered', incomplete: 'Unfilled field remains', missing: 'Blank', not_in_response: 'No row in response' }
const MAX_BYTES = 5_000_000

async function toBase64(file: File) {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(binary)
}

export function ReviewPage() {
  const [library, setLibrary] = useState<LibraryProject[]>([])
  const [examples, setExamples] = useState<ReviewExample[]>([])
  const [modelStatus, setModelStatus] = useState<FoundryStatus>()
  const [project, setProject] = useState('')
  const [vendorSource, setVendorSource] = useState<'upload' | 'example' | 'template'>('upload')
  const [exampleId, setExampleId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [useModel, setUseModel] = useState(true)
  const [run, setRun] = useState<ReviewRun>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      request<LibraryProject[]>('/api/rfp/review/library', undefined, { signal: controller.signal }),
      request<ReviewExample[]>('/api/rfp/review/examples', undefined, { signal: controller.signal }),
      request<FoundryStatus>('/api/rfp/review/status', undefined, { signal: controller.signal }),
    ]).then(([data, availableExamples, status]) => {
      setLibrary(data); setProject(data[0]?.project_id ?? ''); setExamples(availableExamples)
      setExampleId(availableExamples[0]?.id ?? ''); setModelStatus(status)
    })
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [])

  // Follow the agent: poll the run until it stops working.
  useEffect(() => {
    if (!run || run.status !== 'running') return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      request<ReviewRun>(`/api/rfp/review/runs/${run.id}`, undefined, { signal: controller.signal })
        .then(setRun).catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    }, 450)
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [run])

  async function start() {
    setError('')
    if (vendorSource === 'upload' && !file) { setError('Choose the edited vendor-response .docx file.'); return }
    if (file && vendorSource === 'upload' && file.size > MAX_BYTES) { setError('The file is larger than 5 MB.'); return }
    setBusy(true)
    try {
      const body = {
        buyer_project_id: project, use_model: useModel,
        ...(vendorSource === 'template' ? { vendor_project_id: project }
          : vendorSource === 'example' ? { vendor_example_id: exampleId }
          : file ? { vendor_docx_base64: await toBase64(file), vendor_filename: file.name } : {}),
      }
      setRun(await request<ReviewRun>('/api/rfp/review/runs', undefined, { method: 'POST', body: JSON.stringify(body) }))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not start the review.')
    } finally {
      setBusy(false)
    }
  }

  async function act(path: string, options: RequestInit) {
    if (!run) return
    setError('')
    setBusy(true)
    try {
      setRun(await request<ReviewRun>(`/api/rfp/review/runs/${run.id}${path}`, undefined, options))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The request failed.')
    } finally {
      setBusy(false)
    }
  }

  const selected = library.find(entry => entry.project_id === project)
  const working = run?.status === 'running' || run?.status === 'saving'
  const modelStage = run?.stages.find(stage => stage.key === 'model')

  return <main className="shell">
    <div className="context">
      <div>
        <p className="reference">Local review <span>·</span> Fictional demo documents</p>
        <h1>Review Agent</h1>
        <p className="lot">Compare an edited response with its buyer RFP, decide every finding yourself, and save a new draft.</p>
      </div>
    </div>

    <section className="panel review-form" aria-label="Choose documents">
      <div className="form-grid">
        <label>Buyer RFP
          <select value={project} onChange={event => setProject(event.target.value)} disabled={busy || working || vendorSource === 'example'}>
            {library.map(entry => <option key={entry.project_id} value={entry.project_id}>
              {entry.country_code} · {entry.package} ({entry.project_id})
            </option>)}
          </select>
          {selected && <span className="hint">{selected.title}</span>}
        </label>
        <div>
          <label>Response source
            <select value={vendorSource} disabled={busy || working}
              onChange={event => {
                const source = event.target.value as typeof vendorSource
                setVendorSource(source)
                const example = examples.find(item => item.id === exampleId)
                if (source === 'example' && example) setProject(example.project_id)
              }}>
              <option value="upload">Upload an edited DOCX</option>
              <option value="example" disabled={!examples.length}>Try a synthetic checker example</option>
              <option value="template">Use the blank demo template</option>
            </select>
          </label>
          {vendorSource === 'upload' && <label>Edited vendor response (.docx)
            <input type="file" accept=".docx,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              disabled={busy || working} onChange={event => setFile(event.target.files?.[0] ?? null)} />
          </label>}
          {vendorSource === 'example' && <>
            <label>Synthetic example
              <select value={exampleId} disabled={busy || working} onChange={event => {
                const selectedExample = examples.find(item => item.id === event.target.value)
                setExampleId(event.target.value)
                if (selectedExample) setProject(selectedExample.project_id)
              }}>
                {examples.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
              </select>
            </label>
            <p className="hint">{examples.find(item => item.id === exampleId)?.description}</p>
            {exampleId && <a className="source" href={`/api/rfp/review/examples/${exampleId}/file`} download>Download example DOCX</a>}
          </>}
          {vendorSource === 'template' && <p className="hint">The blank template has no answers, so the model review will be skipped.</p>}
        </div>
      </div>
      {modelStatus && <p className={`model-status ${modelStatus.configured ? 'available' : 'unavailable'}`} role="status">
        <span className="model-light" />{modelStatus.configured
          ? `Azure OpenAI configured · ${modelStatus.deployment ?? 'deployment available'}`
          : 'Azure OpenAI is not configured in the backend process. Check the ignored .env and restart the server.'}
      </p>}
      <label className="check"><input type="checkbox" checked={useModel} disabled={busy || working}
        onChange={event => setUseModel(event.target.checked)} />
        Send the two documents to Azure OpenAI for an advisory requirement check (otherwise only local checks run)</label>
      {error && <p className="alert flush" role="alert">{error}</p>}
      <div className="row-actions">
        <button className="primary" disabled={busy || working || !project} onClick={() => void start()}>
          {working ? 'Reviewing…' : run ? 'Run a new review' : 'Start review'}
        </button>
      </div>
    </section>

    {run && <>
      <WorkflowGraph stages={run.stages} current={run.current_stage} />
      {(modelStage?.status === 'skipped' || modelStage?.status === 'failed') &&
        <p className="banner warn" role="status">Azure OpenAI {modelStage.status}: {modelStage.detail}</p>}
      {run.error && <p className="alert flush" role="alert">{run.error}</p>}

      {run.status !== 'running' && run.status !== 'failed' && <>
        <section className={`banner ${READINESS[run.readiness].tone}`} role="status">
          <strong>{READINESS[run.readiness].text}</strong>
          <span>{run.limits}</span>
        </section>

        <div className="layout review-layout">
          <section className="panel" aria-label="Findings">
            <div className="section-head"><div><h2>Findings</h2>
              <p>{run.findings.length ? 'Only you can resolve these. Your reason is kept with the original finding.' : 'No findings.'}</p></div></div>
            <ul className="rows">
              {run.findings.map(finding => <FindingCard key={finding.id} finding={finding}
                locked={run.status !== 'awaiting_reviewer' || busy}
                onDecide={(decision, reason) => act(`/findings/${finding.id}/decision`, {
                  method: 'PUT', body: JSON.stringify({ decision, reason }),
                })} />)}
            </ul>
          </section>

          <div className="stack">
            <section className="panel" aria-label="Unfilled fields">
              <div className="section-head"><div><h2>Unfilled fields</h2>
                <p>{run.missing_fields.length} in the vendor response</p></div></div>
              {run.missing_fields.length
                ? <ul className="plain-list">{run.missing_fields.map((field, i) => <li key={i}>{field}</li>)}</ul>
                : <p className="empty">None found.</p>}
            </section>
            <section className="panel" aria-label="Local checks">
              <div className="section-head"><div><h2>Local checks</h2></div></div>
              <ul className="plain-list">{run.checks.map(check => <li key={check.id}>
                <span className={`check-state ${check.status}`}>{check.status === 'passed' ? 'Pass' : check.status === 'failed' ? 'Fail' : 'N/A'}</span>
                {check.label}{check.detail && <span className="hint"> {check.detail}</span>}
              </li>)}</ul>
            </section>
          </div>
        </div>

        <section className="panel" aria-label="Requirements">
          <div className="section-head"><div><h2>Requirements</h2>
            <p>Model assessments are advisory and are limited to what the supplied documents say.</p></div></div>
          <ul className="rows">{run.requirements.map(row => <li key={row.id}>
            <div className="row-meta">{row.id} <span>·</span> {RESPONSE_TEXT[row.response_state]}
              {row.assessment && <span className="status">{FINDING_TEXT[row.assessment.status] ?? 'Addressed'}</span>}</div>
            <h3>{row.requirement}</h3>
            {row.response && <p className="excerpt">{row.response}</p>}
            {row.assessment?.quote && <blockquote>{row.assessment.quote}</blockquote>}
          </li>)}</ul>
        </section>

        <section className="panel save-panel" aria-label="Save outputs">
          {run.status === 'completed' ? <>
            <div><h2>Saved locally</h2>
              <p className="hint">New files only; the original documents were not changed. A draft with open items is not ready to submit.</p></div>
            <div className="row-actions">
              {run.outputs.map(output => <a key={output.kind} className="secondary link-button"
                href={`/api/rfp/review/runs/${run.id}/files/${output.kind}`} download>
                {output.kind === 'record' ? 'Review record (JSON)' : 'Reviewed draft (DOCX)'}
              </a>)}
            </div>
          </> : <>
            <div><h2>Save a new draft</h2>
              <p className="hint">Creates an editable DOCX with the open items listed, plus a review record. Missing fields do not block this.</p></div>
            <button className="primary" disabled={run.status !== 'awaiting_reviewer' || busy} onClick={() => void act('/save', { method: 'POST' })}>
              {run.status === 'saving' ? 'Saving…' : 'Save local outputs'}
            </button>
          </>}
        </section>
      </>}
    </>}
  </main>
}

function FindingCard({ finding, locked, onDecide }: {
  finding: ReviewFinding; locked: boolean; onDecide: (decision: 'accepted' | 'needs_revision', reason: string) => Promise<void>
}) {
  const [reason, setReason] = useState('')
  const valid = reason.trim().length >= 3
  async function decide(decision: 'accepted' | 'needs_revision') {
    await onDecide(decision, reason.trim())
    setReason('')
  }
  return <li>
    <div className="row-meta">{finding.id}{finding.requirement_id && <> <span>·</span> {finding.requirement_id}</>}
      <span> · {finding.source === 'azure_openai' ? 'Azure OpenAI (advisory)' : 'Automatic check'}</span>
      <span className={finding.resolution === 'accepted' ? 'status done' : 'status'}>
        {finding.resolution === 'accepted' ? 'Accepted by you' : finding.resolution === 'needs_revision' ? 'Needs revision' : FINDING_TEXT[finding.status] ?? finding.status}
      </span>
    </div>
    <p className="excerpt">{finding.reason}</p>
    {finding.quote && <blockquote>{finding.quote}</blockquote>}
    {!!finding.decisions.length && <ul className="plain-list history" aria-label="Your decisions">
      {finding.decisions.map((entry, i) => <li key={i}>{new Date(entry.at).toLocaleString()} · {entry.decision === 'accepted' ? 'Accepted' : 'Needs revision'} — {entry.reason}</li>)}
    </ul>}
    {!locked && <div className="decision">
      <label className="visually-hidden" htmlFor={`reason-${finding.id}`}>Reason for finding {finding.id}</label>
      <input id={`reason-${finding.id}`} value={reason} maxLength={1000} placeholder="Your reason (required)"
        onChange={event => setReason(event.target.value)} />
      <button className="secondary" disabled={!valid || !finding.can_accept} onClick={() => void decide('accepted')}>Accept</button>
      <button className="secondary" disabled={!valid} onClick={() => void decide('needs_revision')}>Needs revision</button>
      {!finding.can_accept && <p className="hint">Fill this in the document and run the review again; it cannot be accepted as is.</p>}
    </div>}
  </li>
}
