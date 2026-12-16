import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { WorldMap } from '../components/WorldMap'
import { CountryDebtPanel } from '../components/CountryDebtPanel'
import { CountryResearchChat } from '../components/CountryResearchChat'
import { useWorldShapes } from '../hooks/useData'
import { request } from '../services/api'
import type { RiskBundle } from '../types/vega'

export function Simulator() {
  const [params, setParams] = useSearchParams()
  const assessment = useQuery({
    queryKey: ['vega-risk'],
    queryFn: () => request<RiskBundle>('/vega/risk.json'),
  })
  const shapes = useWorldShapes()
  const bundle = assessment.data
  const countryCode = (params.get('country') || 'BRA').toUpperCase()
  const country = bundle?.countries.find(item => item.iso3 === countryCode)
  const peerGroup = country?.peer_group == null ? undefined : bundle?.group_names?.[country.peer_group]
  const alternateGroup = country?.alternate_peer_group == null
    ? undefined : bundle?.group_names?.[country.alternate_peer_group]
  const countryName = country?.country ?? shapes.data?.features.find(item => item.properties.iso3 === countryCode)?.properties.name ?? countryCode

  return <div className="vega-page">
    <header className="vega-heading">
      <h1>Country risk assessment</h1>
      {bundle && <a href="https://www.worldbank.org/en/publication/macro-poverty-outlook" className="vega-note">
        World Bank MPO · {bundle.edition_name} ↗
      </a>}
    </header>
    {assessment.isPending && <p role="status">Loading the World Bank data…</p>}
    {assessment.isError && <p role="alert">Country assessments are unavailable.</p>}
    {bundle && <div className="vega-overview">
      <section className="map-surface vega-map" aria-label="Country selection">
        <div className="vega-map-heading"><h2>Debt pressure by country</h2><p className="vega-note">Select a country on the map.</p></div>
        {shapes.error ? <p role="alert">{shapes.error.message}</p> : shapes.data ?
          <WorldMap shapes={shapes.data} countries={bundle.countries.map(item => ({
            iso3: item.iso3, value: item.risk_score == null ? null : Math.round(item.risk_score),
          }))} indicator="vega-risk-score" unit="points" year={bundle.profile_year} selectedCountry={countryCode}
            valueDomain={{ minimum: 0, maximum: 100 }} mapLabel="Country risk scores" missingLabel="No assessment"
            onSelectCountry={place => {
              const next = new URLSearchParams(params)
              next.set('country', place.iso3)
              setParams(next)
            }} /> : <p role="status">Loading the map…</p>}
      </section>
      <CountryDebtPanel country={country} name={countryName} peerGroup={peerGroup} alternateGroup={alternateGroup}
        year={bundle.outlook_year - 1} assessed={bundle.assessed} />
    </div>}
    {bundle && <CountryResearchChat key={countryCode} iso3={countryCode} country={countryName} available={Boolean(country)} bundle={bundle} />}
  </div>
}
