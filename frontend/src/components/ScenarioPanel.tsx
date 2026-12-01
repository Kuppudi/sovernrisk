import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { request } from '../services/api'
import { formatIndicatorValue, getIndicatorLabel } from '../services/indicatorLabels'
import { formatDate, formatNumber } from './UI'
import type { CountryScenarioProfile, PresetId, ScenarioResult, ShockPreset } from '../types/scenarios'

const percent = (value: number | null) => value === null ? 'Unavailable' : `${(value * 100).toFixed(2)}%`
const points = (value: number) => `${value > 0 ? '+' : ''}${value.toFixed(2)} pp`

export function ScenarioPanel({ iso3 }: { iso3: string }) {
  const [selected, setSelected] = useState<PresetId[]>(['growth_slowdown'])
  const profile = useQuery({ queryKey: ['scenario-profile', iso3],
    queryFn: () => request<CountryScenarioProfile>(`/api/scenarios/countries/${encodeURIComponent(iso3)}`) })
  const presets = useQuery({ queryKey: ['scenario-presets'],
    queryFn: () => request<ShockPreset[]>('/api/scenarios/presets') })
  const simulation = useMutation({ mutationFn: (ids: PresetId[]) => request<ScenarioResult>('/api/scenarios', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ country_iso3: iso3, presets: ids }),
  }) })
  const result = simulation.data
  const country = profile.data
  const displayed = result?.features || country?.features || []
  const formChanged = result && [...result.presets.map(item => item.id)].sort().join() !== [...selected].sort().join()

  function download() {
    if (!result) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${iso3}-scenario-${result.run_id}.json`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  if (profile.isPending || presets.isPending) return <p role="status">Loading country inputs…</p>
  if (profile.error || presets.error) return <p role="alert">{(profile.error || presets.error)?.message}</p>

  return <section className="scenario-panel" aria-label="Country simulator">
    <div className="scenario-heading">
      <div><h2>{country?.country_name} simulator</h2>
        <p className="scenario-caption">{country?.feature_year} inputs · {country?.outcome_year} outcome · Conditional research</p></div>
      {result && <button className="button secondary" onClick={download}>Download JSON</button>}
    </div>
    <form onSubmit={event => { event.preventDefault(); simulation.mutate([...selected]) }}>
      <fieldset className="scenario-shocks" disabled={simulation.isPending}>
        <legend className="sr-only">Choose one or more hypothetical shocks</legend>
        {presets.data?.map(preset => {
          const input = country?.features.find(feature => feature.indicator_code === preset.indicator_code)
          const missing = input?.baseline == null
          return <label key={preset.id} className={`scenario-shock ${selected.includes(preset.id) ? 'selected' : ''}`}>
            <input type="checkbox" checked={selected.includes(preset.id)} disabled={missing}
              onChange={() => setSelected(current => current.includes(preset.id)
                ? current.filter(id => id !== preset.id) : [...current, preset.id])} />
            <span><strong>{preset.label}</strong><small>{points(preset.delta_percentage_points)}
              {missing ? ' · Input unavailable' : ` · ${formatNumber(input!.baseline)} → ${formatNumber(input!.baseline! + preset.delta_percentage_points)}`}</small></span>
          </label>
        })}
        <button className="button" type="submit"
          disabled={!selected.length || country?.availability !== 'available' || selected.some(id => {
            const preset = presets.data?.find(item => item.id === id)
            return !preset || country?.features.find(feature => feature.indicator_code === preset.indicator_code)?.baseline == null
          })}>{simulation.isPending ? 'Running…' : 'Run scenario'}</button>
      </fieldset>
    </form>
    {country?.availability !== 'available' && <p role="status">There are too few recent inputs to calculate a scenario.</p>}
    {simulation.error && <p className="scenario-error" role="alert">{simulation.error.message}</p>}
    {formChanged && <p className="scenario-caption">Selection changed. Run again to update the result.</p>}
    <div className="scenario-comparison" aria-live="polite">
      <div><span>Baseline</span><strong>{percent(result?.baseline_probability ?? country?.baseline_probability ?? null)}</strong></div>
      <div><span>Stressed</span><strong>{result ? percent(result.stressed_probability) : '—'}</strong></div>
      <div><span>Change</span><strong>{result ? points(result.delta_percentage_points) : '—'}</strong></div>
    </div>
    <details className="scenario-details">
      <summary>Indicators and country profile <span>{country?.observed_feature_count}/9 inputs</span></summary>
      <p className="scenario-caption">{country?.region} · {country?.income_group}. Reported ranges cover {country?.history_start_year}–{country?.history_end_year}; they are context, not validated shock limits.</p>
      <div className="table-wrap"><table><thead><tr><th>Indicator</th><th>Baseline</th><th>Stressed</th><th>Source year</th><th>Country range</th></tr></thead>
        <tbody>{displayed.map(feature => <tr key={feature.indicator_code}>
          <td><a href={`https://data.worldbank.org/indicator/${encodeURIComponent(feature.indicator_code)}`} target="_blank" rel="noreferrer">{getIndicatorLabel(feature.indicator_code).name} ↗</a></td>
          <td>{formatIndicatorValue(feature.baseline, feature.indicator_code, feature.unit)}</td>
          <td>{result ? formatIndicatorValue(feature.stressed, feature.indicator_code, feature.unit) : '—'}</td>
          <td>{feature.source_year ?? 'Missing'}</td>
          <td>{feature.historical_minimum === null ? 'Unavailable' : `${formatNumber(feature.historical_minimum)}–${formatNumber(feature.historical_maximum)}`}</td>
        </tr>)}</tbody></table></div>
      <p className="scenario-caption">{country?.in_training_coverage ? 'Country appears in labeled training coverage.' : 'Country is outside labeled training coverage.'}</p>
      <p>Not modeled yet: {country?.unmodeled_factors.join('; ')}.</p>
    </details>
    <section className="scenario-summary" aria-label="Scenario summary">
      <h2>Summary</h2>
      {result ? <>
        <p>{result.summary}</p>
        <div className="scenario-text-model"><h3>Text-enhanced prediction</h3>
          {result.text_enhanced?.status === 'available' ? <>
            <p className="scenario-caption">{result.text_enhanced.message}</p>
            <p>Structured inputs + historical report text: {percent(result.text_enhanced.baseline_probability)} baseline → {percent(result.text_enhanced.stressed_probability)} stressed ({points(result.text_enhanced.delta_percentage_points!)}).</p>
            <small>Fit on {result.text_enhanced.training_rows} country-years · Uses {result.text_enhanced.document_count} dated country report</small>
            {result.text_enhanced.report_url && <p className="scenario-caption"><a href={result.text_enhanced.report_url} target="_blank" rel="noreferrer">Report text · {formatDate(result.text_enhanced.report_date)} ↗</a></p>}
          </> : <p>{result.text_enhanced?.message || 'A trained text-enhanced default model is not available yet. Report context below does not change the numerical estimate.'}</p>}
        </div>
        {result.evidence.length ? <div className="scenario-evidence"><h3>Country report context</h3>
          <p className="scenario-caption">Retrieved passages provide context; they do not establish model drivers or causal effects.</p>
          {result.evidence.map(item => <blockquote key={`${item.url}-${item.page}`}>
            <p>“{item.text}”</p><a href={item.url} target="_blank" rel="noreferrer">{item.title} · {formatDate(item.document_date)} · PDF page {item.page} ↗</a>
          </blockquote>)}</div> : <p className="scenario-caption">No indexed country passage is available for this run.</p>}
        <details className="scenario-details"><summary>Assumptions and provenance</summary>
          <ul>{result.caveats.map(item => <li key={item}>{item}</li>)}</ul>
          {result.text_enhanced?.caveats?.map(item => <p key={item}>{item}</p>)}
          <p className="scenario-caption">Model: {result.model_version} · As of {country?.as_of_date} · Run {result.run_id}</p>
        </details>
      </> : <p className="scenario-caption">Run a scenario to compare estimates and read the country context. Other inputs stay fixed; the shocks are illustrative assumptions.</p>}
    </section>
  </section>
}
