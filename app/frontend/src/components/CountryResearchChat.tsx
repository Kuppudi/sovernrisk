import { useEffect, useRef, useState } from 'react'
import { request } from '../services/api'
import { citationLinkCheck, findChatSource, structuredEvidenceChecks } from '../services/vegaChatEvidence'
import type { ChatAnswer } from '../services/vegaChatEvidence'
import type { RiskBundle } from '../types/vega'

type Turn = { question: string; answer?: ChatAnswer; error?: string }

export function ChatAnswerChecks({ answer, iso3, bundle }: { answer: ChatAnswer; iso3: string; bundle: RiskBundle }) {
  const checks = structuredEvidenceChecks(answer, iso3, bundle)
  const passed = checks.filter(check => check.passed).length
  const links = citationLinkCheck(answer)
  const failed = passed < checks.length || links.resolved < links.total
  const scope = answer.structured_evidence?.kind === 'snapshot_facts' ? 'Snapshot' : 'Project'
  return <div className={`vega-chat-quality${failed ? ' vega-chat-quality-review' : ''}`}>
    <strong>{checks.length ? `${scope} evidence checks · ${passed}/${checks.length} passed` : 'Structured evidence checks unavailable'}</strong>
    <p>{links.total ? `Citation links · ${links.resolved}/${links.total} resolved` : 'No inline citations'} · Answer confidence uncalibrated</p>
    {checks.length > 0 && <details open={failed}>
      <summary>Evidence check details</summary>
      <ul>{checks.map(check => <li key={check.label}>{check.passed ? 'Passed' : 'Needs review'} · {check.label}</li>)}</ul>
    </details>}
  </div>
}

export function CountryResearchChat({ iso3, country, available, bundle }: {
  iso3: string; country: string; available: boolean; bundle: RiskBundle
}) {
  const [draft, setDraft] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [pending, setPending] = useState(false)
  const log = useRef<HTMLDivElement>(null)
  const suggestions = [
    `How is ${country}’s debt-to-GDP expected to change?`,
    `What is putting the most pressure on ${country}’s public finances?`,
    `What support options for ${country} are described in the available sources?`,
  ]

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight
  }, [turns, pending])

  return <section className="vega-card vega-chat" aria-labelledby="country-research-title">
    <h2 id="country-research-title">Country research chat</h2>
    <p className="vega-note">{available ? `Ask about ${country}’s debt outlook, risk score, or what the sources say.`
      : `This release has no saved profile for ${country}. Select another country to ask a question.`}</p>
    {turns.length > 0 && <div className="vega-chat-log" ref={log} role="log" aria-label={`${country} research conversation`}>
      {turns.map((turn, index) => <div className="vega-chat-turn" key={index}>
        <p className="vega-chat-question">{turn.question}</p>
        {turn.answer && <div className="vega-chat-answer">
          <p>{turn.answer.answer.split(/(\[R\d+\])/i).map((part, i) => {
            const citation = /^\[(R\d+)\]$/i.exec(part)?.[1]
            const source = citation && findChatSource(turn.answer?.sources ?? [], citation)
            return source ? <a key={i} href={source.url} target="_blank" rel="noreferrer" title={source.title}>{part}</a> : part
          })}</p>
          <ChatAnswerChecks answer={turn.answer} iso3={iso3} bundle={bundle} />
          {turn.answer.sources.length > 0 && <details>
            <summary>{turn.answer.mode === 'sources' ? 'Source-backed summary · ' : ''}Sources ({turn.answer.sources.length})</summary>
            <ul>{turn.answer.sources.map(source => <li key={source.id}>
              <a href={source.url} target="_blank" rel="noreferrer">[{source.id}] {source.title}
                {source.page ? ` · PDF page ${source.page}` : ''} ↗</a>
              {source.date && <span> · {source.date}</span>}
            </li>)}</ul>
          </details>}
        </div>}
        {turn.error && <p role="alert" className="vega-chat-error">{turn.error}</p>}
        {pending && index === turns.length - 1 && !turn.answer && !turn.error && <p role="status" className="vega-note">Checking sources…</p>}
      </div>)}
    </div>}
    <div className="vega-chat-suggestions" aria-label={`${country} question suggestions`}>
      {suggestions.map(prompt => <button key={prompt} type="button" className="vega-chat-suggestion"
        disabled={!available || pending} onClick={() => setDraft(prompt)}>{prompt}</button>)}
    </div>
    <form className="vega-chat-form" onSubmit={async event => {
      event.preventDefault()
      const question = draft.trim()
      if (!available || pending || question.length < 5) return
      const next = [...turns, { question }]
      setTurns(next)
      setDraft('')
      setPending(true)
      try {
        const answer = await request<ChatAnswer>(`/api/vega/countries/${encodeURIComponent(iso3)}/chat`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question, previous_question: turns.at(-1)?.question ?? '' }),
        })
        setTurns([...turns, { question, answer }])
      } catch (error) {
        setTurns([...turns, { question, error: error instanceof Error ? error.message : 'The chat is unavailable. Try again.' }])
      } finally {
        setPending(false)
      }
    }}>
      <label htmlFor="vega-research-question" className="sr-only">Ask a question about {country}</label>
      <input id="vega-research-question" value={draft} maxLength={1000} disabled={!available}
        onChange={event => setDraft(event.target.value)}
        onKeyDown={event => {
          if (event.key !== 'Enter' || event.nativeEvent.isComposing) return
          event.preventDefault()
          if (!event.shiftKey) event.currentTarget.form?.requestSubmit()
        }}
        enterKeyHint="send" placeholder={`Ask about ${country}’s finances`} />
      <button className="button" type="submit" disabled={!available || pending || draft.trim().length < 5}>Send</button>
    </form>
  </section>
}
