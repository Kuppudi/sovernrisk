import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { WorldMap } from '../components/WorldMap'
import { ScenarioPanel } from '../components/ScenarioPanel'
import { useWorldShapes } from '../hooks/useData'
import { request } from '../services/api'
import type { MapData } from '../types/api'
import type { ScenarioCountries, ScenarioStatus } from '../types/scenarios'

export function Simulator() {
  const [params, setParams] = useSearchParams()
  const country = (params.get('country') || 'IND').toUpperCase()
  const [metric, setMetric] = useState('default-risk')
  const status = useQuery({ queryKey: ['scenario-status'],
    queryFn: () => request<ScenarioStatus>('/api/scenarios/status') })
  const countries = useQuery({ queryKey: ['scenario-countries'], enabled: status.data?.ready === true,
    queryFn: () => request<ScenarioCountries>('/api/scenarios/countries') })
  const map = useQuery({ queryKey: ['scenario-map', metric], enabled: status.data?.ready === true,
    queryFn: () => request<MapData>(`/api/scenarios/map?indicator=${encodeURIComponent(metric)}`) })
  const shapes = useWorldShapes()
  function select(iso3: string) { const next = new URLSearchParams(params); next.set('country', iso3); setParams(next) }

  return <div className="simulator-page">
    <div className="scenario-heading"><h1>Sovereign risk simulator</h1>
      <span className="scenario-caption">{status.data?.feature_year ? `${status.data.feature_year} inputs · ${status.data.outcome_year} outcome` : 'Research estimates'}</span></div>
    {status.isPending ? <p role="status">Checking the local research model…</p> : !status.data?.ready ?
      <p role="alert">{status.error?.message || status.data?.message || 'Scenario model unavailable'}</p> : <>
      <section className="map-surface scenario-map" aria-label="Country selection map">
        <div className="scenario-map-toolbar">
          <div className="scenario-country-shortcuts" aria-label="Demo countries">
            {['IND', 'KEN', 'PAK'].map(iso3 => <button key={iso3} aria-pressed={country === iso3}
              onClick={() => select(iso3)}>{countries.data?.find(item => item.iso3 === iso3)?.name || iso3}</button>)}
          </div>
          <div className="map-mode-switch" role="group" aria-label="Map metric">
            <button aria-pressed={metric === 'default-risk'} onClick={() => setMetric('default-risk')}>Default estimate</button>
            <button aria-pressed={metric !== 'default-risk'} onClick={() => setMetric('NY.GDP.MKTP.KD.ZG')}>GDP growth</button>
          </div>
        </div>
        {map.error || shapes.error ? <p role="alert">{(map.error || shapes.error)?.message}</p> : map.data && shapes.data ?
          <WorldMap shapes={shapes.data} countries={map.data.countries} indicator={metric}
            unit={map.data.indicator.unit} year={map.data.year} selectedCountry={country}
            mapLabel="Baseline research map" missingLabel="Insufficient data"
            onSelectCountry={place => select(place.iso3)} /> : <p role="status">Loading map…</p>}
        <div className="scenario-map-source">Frozen World Bank inputs · Baseline estimates</div>
      </section>
      <ScenarioPanel key={country} iso3={country} />
    </>}
  </div>
}
