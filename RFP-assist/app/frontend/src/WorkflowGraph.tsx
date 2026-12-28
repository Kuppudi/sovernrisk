import type { ReviewStage, StageStatus } from './api'

const SYMBOL: Record<StageStatus, string> = {
  pending: '', running: '', complete: '✓', skipped: '↷', failed: '✕', waiting: '…',
}
const STATUS_TEXT: Record<StageStatus, string> = {
  pending: 'Not started', running: 'Working now', complete: 'Done', skipped: 'Skipped', failed: 'Failed', waiting: 'Waiting for you',
}
const ACTOR_TEXT = { code: 'Code', azure_openai: 'Azure OpenAI', reviewer: 'You' }

export function WorkflowGraph({ stages, current }: { stages: ReviewStage[]; current: string }) {
  const active = stages.find(stage => stage.key === current)
  return <section className="panel flow-panel" aria-label="Agent workflow">
    <div className="section-head">
      <div><h2>Agent workflow</h2><p>Where the review is now, and who does each step</p></div>
      <ul className="flow-legend" aria-label="Who performs each step">
        <li><span className="actor code" />Code</li>
        <li><span className="actor azure_openai" />Azure OpenAI</li>
        <li><span className="actor reviewer" />You</li>
      </ul>
    </div>
    <ol className="flow">
      {stages.map((stage, index) => <li key={stage.key} className={`flow-node ${stage.status}`}
        aria-current={stage.key === current && stage.status !== 'complete' ? 'step' : undefined}>
        <span className="flow-dot" aria-hidden="true">{SYMBOL[stage.status] || index + 1}</span>
        <span className="flow-label">{stage.label}</span>
        <span className={`actor-tag ${stage.actor}`}>{ACTOR_TEXT[stage.actor]}</span>
        <span className="flow-status">{STATUS_TEXT[stage.status]}</span>
      </li>)}
    </ol>
    <p className="flow-detail" role="status" aria-live="polite">
      {active ? `${active.label}: ${STATUS_TEXT[active.status]}${active.detail ? ` — ${active.detail}` : ''}` : ''}
    </p>
    <details className="flow-all">
      <summary>Details for every step</summary>
      <ul>{stages.map(stage => <li key={stage.key}>
        <strong>{stage.label}</strong> · {STATUS_TEXT[stage.status]}{stage.detail ? ` — ${stage.detail}` : ''}
      </li>)}</ul>
    </details>
  </section>
}
