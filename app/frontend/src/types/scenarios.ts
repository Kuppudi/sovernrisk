import type { Country } from './api'

export type PresetId = 'growth_slowdown' | 'inflation_increase' | 'debt_service_pressure'
export interface ShockPreset {
  id: PresetId
  label: string
  indicator_code: string
  delta_percentage_points: number
}
export interface ScenarioFeature {
  indicator_code: string
  unit: string
  source_year: number | null
  baseline: number | null
  stressed: number | null
  delta_percentage_points: number | null
  historical_minimum: number | null
  historical_maximum: number | null
  historical_observations: number
}
export interface CountryScenarioProfile {
  country_iso3: string
  country_name: string
  region: string
  income_group: string
  as_of_date: string
  feature_year: number
  outcome_year: number
  model_version: string
  dataset_version: string
  baseline_probability: number | null
  availability: string
  observed_feature_count: number
  in_training_coverage: boolean
  history_start_year: number
  history_end_year: number
  features: ScenarioFeature[]
  unmodeled_factors: string[]
}
export interface ScenarioStatus {
  ready: boolean
  message: string
  research_only: true
  model_version: string | null
  as_of_date: string | null
  feature_year: number | null
  outcome_year: number | null
  fit_rows: number | null
  fit_issuers: number | null
  run_label: string
}
export interface ScenarioEvidence {
  country_iso3: string
  title: string
  document_date: string
  page: number
  text: string
  url: string
}
export interface TextEnhancedResult {
  status: 'available' | 'unavailable'
  message: string
  baseline_probability: number | null
  stressed_probability: number | null
  delta_percentage_points: number | null
  model_version?: string
  document_count?: number
  training_rows?: number
  report_date?: string
  report_url?: string
  caveats?: string[]
}
export interface ScenarioResult {
  country_iso3: string
  feature_year: number
  outcome_year: number
  model_version: string
  baseline_probability: number
  stressed_probability: number
  delta_percentage_points: number
  features: ScenarioFeature[]
  presets: ShockPreset[]
  country_profile: CountryScenarioProfile
  caveats: string[]
  summary: string
  evidence: ScenarioEvidence[]
  evidence_status: string
  run_id: string
  generated_at: string
  text_enhanced?: TextEnhancedResult
}
export type ScenarioCountries = Country[]
