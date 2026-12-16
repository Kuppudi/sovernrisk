import { useEffect, useRef, useState } from 'react'
import { request } from '../services/api'

type Source = { id: string; title: string; url: string; page?: number; date?: string }
type Quality = { confidence: number | null; confidence_status: 'not_calibrated'; citation_reference_score: number | null; citation_references: number; resolved_citation_references: number }
type Answer = { answer: string; sources: Source[]; mode: 'generated' | 'sources'; quality?: Quality }
type Turn = { question: string; answer?: Answer; error?: string }

export function CountryResearchChat({ iso3, country, available }: { iso3: string; country: string; available: boolean }) {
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
          <p>{turn.answer.answer.split(/(\[R\d+\])/).map((part, i) => {
            const source = turn.answer?.sources.find(item => `[${item.id}]` === part)
            return source ? <a key={i} href={source.url} target="_blank" rel="noreferrer" title={source.title}>{part}</a> : part
          })}</p>
          <div className="vega-chat-quality">
            <strong>Answer confidence: not calibrated</strong>
            {turn.answer.quality?.citation_reference_score != null && <span> · Citation reference check: {turn.answer.quality.citation_reference_score}% ({turn.answer.quality.resolved_citation_references}/{turn.answer.quality.citation_references})</span>}
              {turn.answer.quality && turn.answer.quality.citation_reference_score == null && <span> · Citation reference check: unavailable (no inline citations)</span>}
              {!turn.answer.quality && <span> · Citation reference check: unavailable</span>}
            <p>This checks citation IDs only, not whether sources support the answer or whether it is correct. Review the sources.</p>
          </div>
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
        const answer = await request<Answer>(`/api/vega/countries/${encodeURIComponent(iso3)}/chat`, {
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
