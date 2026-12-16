import type { RiskBundle, RiskCountry } from '../types/vega'

type SnapshotField = 'prior_debt' | 'government_debt_pct_gdp' | 'starting_debt' | 'baseline' | 'risk_score'
type SnapshotFact = {
  field: SnapshotField
  year: number
  value: number
  unit: string
  period_type: string
}
type SnapshotEvidence = {
  kind: 'snapshot_facts'
  iso3: string
  edition: string
  citation: string
  facts: SnapshotFact[]
}
type Operation = {
  iso3: string | null
  funders: string[] | null
  title: string
  source_id: string
  record_type: string
  status: string
  url: string | null
  citation: string | null
  city_evidence: string | null
}
type OperationEvidence = {
  kind: 'operation_list'
  iso3: string
  release_id: string
  filters: { funder: string; active_only: boolean; city: string | null }
  limit: number
  has_more: boolean
  operations: Operation[]
}
type ChatSource = { id: string; title: string; url: string; text?: string; page?: number; date?: string }
export type ChatAnswer = {
  answer: string
  sources: ChatSource[]
  mode: 'generated' | 'sources'
  structured_evidence?: SnapshotEvidence | OperationEvidence
}
type EvidenceCheck = { label: string; passed: boolean }

const MPO_URL = 'https://data360.worldbank.org/en/dataset/WB_MPO'

export function findChatSource(sources: ChatSource[], citation: string) {
  const id = citation.toUpperCase()
  const matches = sources.filter(source => source?.id?.toUpperCase() === id)
  if (matches.length === 1) {
    const url = URL.canParse(matches[0].url) ? new URL(matches[0].url) : null
    if (url?.protocol === 'https:' || url?.protocol === 'http:') return matches[0]
  }
}

export function citationLinkCheck(answer: ChatAnswer) {
  const references = [...answer.answer.matchAll(/\[(R\d+)\]/gi)].map(match => match[1])
  return {
    total: references.length,
    resolved: references.filter(reference => findChatSource(answer.sources, reference)).length,
  }
}

function snapshotFactsMatch(facts: SnapshotFact[], bundle: RiskBundle, country?: RiskCountry) {
  const periods = {
    prior_debt: [bundle.profile_year - 1, 'historical'],
    government_debt_pct_gdp: [bundle.profile_year, 'historical'],
    starting_debt: [bundle.outlook_year - 1, 'World Bank estimate'],
    baseline: [bundle.outlook_year, 'World Bank projection'],
    risk_score: [bundle.profile_year, 'relative debt pressure'],
  }
  return Boolean(country) && new Set(facts.map(fact => fact.field)).size === facts.length && facts.every(fact => {
    const period = periods[fact.field]
    const unit = fact.field === 'risk_score' ? 'out_of_100' : 'percent_of_gdp'
    return period && Number.isFinite(fact.value) && fact.value === country?.[fact.field]
      && fact.year === period[0] && fact.period_type === period[1] && fact.unit === unit
  })
}

function displayedFactMatches(text: string, fact: SnapshotFact) {
  const score = fact.field === 'risk_score'
  const pattern = score ? /The VEGA score is (-?\d+)\/100/g : /(\d{4}): (-?\d+\.\d)% of GDP \(([^)]+)\)/g
  const tolerance = score ? 0.5 : 0.05
  return [...text.matchAll(pattern)].some(match => {
    const value = Number(match[score ? 1 : 2])
    return (score || (Number(match[1]) === fact.year && match[3] === fact.period_type))
      && Math.abs(value - fact.value) <= tolerance + Number.EPSILON * Math.max(1, Math.abs(fact.value))
  })
}

function snapshotChecks(answer: ChatAnswer, evidence: SnapshotEvidence, iso3: string, bundle: RiskBundle) {
  const country = bundle.countries.find(profile => profile.iso3 === iso3)
  const source = findChatSource(answer.sources, evidence.citation)
  const sourceText = source?.text ?? ''
  const opening = answer.answer.split('\n\n', 1)[0]
  const citesMpo = source?.url === MPO_URL && source.title === `World Bank MPO · ${bundle.edition_name}`
    && [...opening.matchAll(/\[(R\d+)\]/gi)].some(match => match[1].toUpperCase() === evidence.citation.toUpperCase())
  return [
    { label: 'Country and World Bank edition match the snapshot', passed: evidence.iso3 === iso3 && evidence.edition === bundle.edition },
    { label: 'Values, years and units match the snapshot', passed: snapshotFactsMatch(evidence.facts, bundle, country) },
    { label: 'Displayed figures match the cited snapshot excerpt',
      passed: Boolean(citesMpo && evidence.facts.every(fact => displayedFactMatches(opening, fact)
        && displayedFactMatches(sourceText, fact))) },
  ]
}

function operationChecks(answer: ChatAnswer, evidence: OperationEvidence, iso3: string) {
  const { operations, filters, limit, has_more: hasMore } = evidence
  const [lead, ...lines] = answer.answer.split('\n')
  const scopeMatches = evidence.iso3 === iso3 && Boolean(evidence.release_id) && operations.every(row =>
    row.iso3 === iso3 && row.funders?.includes(filters.funder)
    && (!filters.active_only || row.status === 'Active')
    && (!filters.city || row.city_evidence?.toLowerCase().includes(filters.city.toLowerCase())))
  const countMatches = hasMore
    ? operations.length === limit && lead.startsWith(`Showing the first ${limit} `) && lead.includes('More matches are available.')
    : operations.length <= limit && lead.startsWith(`Found ${operations.length} `) && !lead.includes('More matches are available.')
  const linksMatch = lines.length === operations.length && new Set(operations.map(row => row.citation)).size === operations.length
    && operations.every((row, index) => {
      const source = row.citation && findChatSource(answer.sources, row.citation)
      const expected = `- ${row.title} (${row.record_type.toUpperCase()} ${row.source_id}, status: ${row.status}) [${row.citation}]`
      return source && source.url === row.url && lines[index] === expected
    })
  return [
    { label: 'Returned records match the country and listed filters', passed: scopeMatches },
    { label: 'Displayed count and result limit agree', passed: countMatches },
    { label: 'Each displayed record links to its source', passed: linksMatch },
  ]
}

export function structuredEvidenceChecks(answer: ChatAnswer, iso3: string, bundle: RiskBundle): EvidenceCheck[] {
  const evidence = answer.structured_evidence
  if (evidence?.kind === 'snapshot_facts' && evidence.facts.length) return snapshotChecks(answer, evidence, iso3, bundle)
  if (evidence?.kind === 'operation_list' && evidence.operations.length) return operationChecks(answer, evidence, iso3)
  return []
}
