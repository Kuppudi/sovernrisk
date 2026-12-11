import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { RiskCountry } from '../types/vega'

export function CountryDebtPanel({ country, name, peerGroup, alternateGroup, year, assessed }: {
  country?: RiskCountry
  name: string
  peerGroup?: string
  alternateGroup?: string
  year: number
  assessed: number
}) {
  const score = country?.risk_score ?? null
  const scoreNote = score !== null ? `Higher scores mean more debt pressure relative to ${assessed} economies in ${year - 1}.`
    : country ? `The World Bank release has ${country.risk_inputs} of the 4 indicators needed for a score.`
      : 'This country is outside the coverage of this World Bank Macro Poverty Outlook release.'
  const points = [
    { year: year - 2, historical: country?.prior_debt ?? null, outlook: null, status: 'Historical' },
    { year: year - 1, historical: country?.government_debt_pct_gdp ?? null,
      outlook: country?.government_debt_pct_gdp ?? null, status: 'Historical' },
    { year, historical: null, outlook: country?.starting_debt ?? null, status: 'Estimate' },
    { year: year + 1, historical: null, outlook: country?.baseline ?? null, status: 'Projection' },
  ]
  const hasDebt = points.some(point => point.historical !== null || point.outlook !== null)

  return <aside className="vega-sidebar" id="fundamentals" aria-label={`Assessment for ${name}`}>
    <section className="vega-card" aria-live="polite">
      <h2>{name}</h2>
      <div className="vega-score">
        <h3>Country risk score</h3>
        {score === null ? <strong className="vega-unavailable">Unavailable</strong>
          : <p><strong>{Math.round(score)}</strong> <span>/ 100</span></p>}
      </div>
      <p className="vega-note">{scoreNote}</p>
      {peerGroup && <p className="vega-note vega-peer"><strong>Peer group</strong> {peerGroup}</p>}
      {peerGroup && alternateGroup &&
        <p className="vega-note vega-peer-alternate"><strong>Also similar to</strong> {alternateGroup}</p>}
      {score !== null && <details className="vega-method">
        <summary>How the score works</summary>
        <p className="vega-note">Four measures count equally: debt, interest relative to revenue, the budget balance before interest, and real growth. The score compares these measures with the other economies in this release. It shows relative pressure.</p>
      </details>}
    </section>
    <section className="vega-card" aria-label="Government debt outlook">
      <div className="vega-chart-heading">
        <div><h3>Government debt</h3><p className="vega-note">% of GDP</p></div>
        {country?.baseline != null && <div className="vega-projection"><span>{year + 1} projection</span><strong>{country.baseline.toFixed(1)}%</strong></div>}
      </div>
      {hasDebt ? <>
        <div className="vega-chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={points} margin={{ top: 12, right: 11, left: 0, bottom: 2 }}>
              <CartesianGrid vertical={false} stroke="#e5ebf0" />
              <XAxis dataKey="year" tickLine={false} axisLine={false} fontSize={11} tickMargin={8} />
              <YAxis domain={['auto', 'auto']} allowDecimals={false} tickCount={4} tickLine={false} axisLine={false}
                fontSize={11} width={43} tickFormatter={(value: number) => `${value}%`} />
              <Tooltip labelFormatter={label => `${label} · ${points.find(point => point.year === Number(label))?.status ?? ''}`}
                formatter={value => [`${Number(value).toFixed(1)}%`, 'Debt / GDP']} payloadUniqBy={entry => entry.value} />
              <Line dataKey="outlook" stroke="#23618b" strokeWidth={2.5} strokeDasharray="5 4"
                dot={{ r: 3.5, fill: '#fff', strokeWidth: 2 }} connectNulls={false} isAnimationActive={false} />
              <Line dataKey="historical" stroke="#23618b" strokeWidth={2.5}
                dot={{ r: 3.5, fill: '#23618b', strokeWidth: 0 }} connectNulls={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <p className="vega-legend"><span><i /> Historical</span><span><i /> World Bank estimate / projection</span></p>
        {country?.baseline == null && <p className="vega-note">The World Bank projection is unavailable for {year + 1}.</p>}
        <ul className="sr-only">{points.map(point => <li key={point.year}>
          {point.year} {point.status}: {(point.historical ?? point.outlook)?.toFixed(1) ?? 'unavailable'}
        </li>)}</ul>
      </> : <p className="vega-note">No debt figures in this release for this country.</p>}
    </section>
  </aside>
}
