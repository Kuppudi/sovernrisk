import { useEffect, useRef, useState } from 'react'

export const AGENTS = {
  research: { name: 'Research Agent', goal: 'Understand the RFP', description: 'Ask about the procurement and find answers in your workspace sources.' },
  draft: { name: 'Drafting Agent', goal: 'Write a draft', description: 'Talk through what to write and confirm proposed wording for your draft.' },
  review: { name: 'Review Agent', goal: 'Check an existing draft', description: 'Compare an existing response with its RFP and flag gaps or unsupported claims.' },
} as const

export type Agent = keyof typeof AGENTS
export const AGENT_ORDER: Agent[] = ['research', 'draft', 'review']

const INTENT_SIGNALS: Record<Agent, RegExp> = {
  research: /\b(research|understand|explain|interpret|look up|find|summari[sz]e|eligibility|deadline)\b|\bwhat (?:does|do|is|are)\b/,
  draft: /\b(write|draft|create|start|prepare|compose|build|fill (?:in|out)|revise|rewrite|edit) (?:[\w-]+ ){0,3}(?:draft|rfp|response|proposal|bid|template|wording)\b|\b(writing|drafting|from scratch)\b/,
  review: /\b(check|review|verify|validate|assess|compare|proofread|audit)\b|\b(compliance|missing fields|unsupported claims)\b/,
}

export function inferAgents(message: string): Agent[] {
  const text = message.toLowerCase().replace(/\s+/g, ' ')
  const named = AGENT_ORDER.filter(agent => text.includes(AGENTS[agent].name.toLowerCase()))
  if (/^(?:draft|write|create)[.!]?$/.test(text)) return ['draft']
  return named.length ? named : AGENT_ORDER.filter(agent => INTENT_SIGNALS[agent].test(text))
}

type Turn = { message: string; agents: Agent[] }

export function IntakeChat({ onOpenAgent }: { onOpenAgent: (agent: Agent) => void }) {
  const [message, setMessage] = useState('')
  const [turns, setTurns] = useState<Turn[]>([])
  const [showAll, setShowAll] = useState(false)
  const log = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight
  }, [turns])

  const latest = turns.at(-1)
  const choices = !showAll && latest?.agents.length ? latest.agents : AGENT_ORDER

  return <section className="panel intake-panel" aria-labelledby="intake-heading">
    <div className="section-head"><div><h2 id="intake-heading">What would you like to do?</h2>
      <p>Describe your goal and I’ll help you choose the right agent.</p></div></div>
    <div className="conversation" role="log" aria-label="Workspace guidance conversation" ref={log}>
      <div className="exchange reply"><p>Are you trying to understand an RFP, write a response, or check a draft you already have?</p></div>
      {turns.map((turn, index) => {
        const recommendation = turn.agents.length === 1 ? AGENTS[turn.agents[0]] : undefined
        return <div className="exchange" key={index}>
          <p className="user-message">{turn.message}</p>
          <div className="reply"><p>{recommendation
            ? `I’d suggest ${recommendation.name}. ${recommendation.description}`
            : turn.agents.length > 1
              ? 'That sounds like more than one task. Which would you like to start with?'
              : 'I’m not sure which task you want yet. Do you need to understand the RFP, write a response, or check wording you already have?'}</p></div>
        </div>
      })}
    </div>
    <div className="suggestions" aria-label="Suggested next steps">
      {choices.map(agent => <button key={agent} type="button" className={choices.length === 1 ? 'primary' : 'secondary'}
        onClick={() => onOpenAgent(agent)}>{choices.length === 1 ? `Open ${AGENTS[agent].name}` : AGENTS[agent].goal}</button>)}
      {choices.length < AGENT_ORDER.length && <button type="button" className="secondary" onClick={() => setShowAll(true)}>See all options</button>}
    </div>
    <form className="composer" onSubmit={event => {
      event.preventDefault()
      const text = message.trim()
      if (!text) return
      setTurns(previous => [...previous, { message: text, agents: inferAgents(text) }])
      setShowAll(false)
      setMessage('')
    }}>
      <label htmlFor="intake-message" className="visually-hidden">Describe your goal</label>
      <input id="intake-message" value={message} maxLength={500} onChange={event => setMessage(event.target.value)}
        placeholder="e.g. I have a draft and want to check it" />
      <button className="primary" type="submit" disabled={!message.trim()}>Send</button>
    </form>
  </section>
}