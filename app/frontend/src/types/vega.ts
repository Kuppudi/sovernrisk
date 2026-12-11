export type RiskIndicator = 'government_debt_pct_gdp' | 'primary_balance_pct_gdp' | 'interest_pct_revenue' | 'gdp_growth_pct'

export interface RiskCountry extends Record<RiskIndicator, number | null> {
  iso3: string
  country: string
  risk_inputs: number
  risk_score: number | null
  prior_debt: number | null
  debt_change: number | null
  peer_group: number | null
  alternate_peer_group?: number | null
  peers: string[]
  baseline: number | null
  experimental_forecast: number | null
  starting_debt: number | null
  projected_growth: number | null
  projected_deflator: number | null
  projected_primary_balance: number | null
}

export interface RiskBundle {
  schema_version: 1
  edition: string
  edition_name: string
  profile_year: number
  outlook_year: number
  training_rows: number
  training_start: number
  training_end: number
  assessed: number
  group_names?: Record<number, string>
  group_medians: Record<string, Record<RiskIndicator, number>>
  forecast_test: { rows: number; first_year: number; last_year: number; mae: Record<string, number> }
  countries: RiskCountry[]
}
