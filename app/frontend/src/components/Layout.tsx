import { Link, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { request } from '../services/api'
import { Icon } from './UI'
import type { RiskBundle } from '../types/vega'

export function Layout() {
  const assessment = useQuery({ queryKey: ['vega-risk'],
    queryFn: () => request<RiskBundle>('/vega/risk.json') })
  const connectionLabel = assessment.isSuccess ? 'World Bank snapshot ready'
    : assessment.isError ? 'World Bank snapshot unavailable' : 'Loading the World Bank snapshot'

  return (
    <div className="app-shell">
      <header className="site-header print-hide">
        <Link
          to="/"
          className="simple-brand"
          aria-label="SovereignRisk AI dashboard"
        >
          <span className="simple-brand-icon">
            <Icon name="globe" size={24} />
          </span>
          <span>SovereignRisk AI</span>
        </Link>
        <Link to="/invoices" className="site-invoice-link">Invoice Assistant</Link>
        <span
          title={connectionLabel}
          aria-label={connectionLabel}
          className={
            assessment.isSuccess ? 'data-connection connected' : 'data-connection'
          }
        >
          <i />
        </span>
      </header>
      <main className="content">
        <Outlet />
      </main>
      <footer className="main-footer print-hide">
        <span>SovereignRisk AI</span>
        <a href="https://data.worldbank.org/" target="_blank" rel="noreferrer">
          World Bank ↗
        </a>
      </footer>
    </div>
  )
}
