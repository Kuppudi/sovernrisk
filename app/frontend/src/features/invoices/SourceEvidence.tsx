import { useEffect, useState } from 'react'
import type { HighlightCategory, Source } from './demo'
import { loadInvoiceEvidence } from './azure'
import type { DocumentEvidence } from './demo'

const categories = [
  { id: 'company', label: 'Companies' },
  { id: 'item', label: 'Goods and services' },
  { id: 'amount', label: 'Amounts' },
  { id: 'detail', label: 'Invoice details' },
] satisfies Array<{ id: HighlightCategory; label: string }>

function confidenceLabel(confidence: number | undefined): string | null {
  return typeof confidence === 'number' && Number.isFinite(confidence) && confidence >= 0 && confidence <= 1
    ? `${(confidence * 100).toFixed(1)}%`
    : null
}

export function SourceEvidence({ source }: { source: Source }) {
  const [visible, setVisible] = useState<HighlightCategory[]>(categories.map(category => category.id))
  const page = source.evidence
  if (!page) return null

  return (
    <section className="invoice-evidence" aria-label="Highlighted source comparison">
      {page.image && page.regions.some(region => region.x !== undefined) && <div className="invoice-row invoice-evidence-legend" role="group" aria-label="Highlight categories">
        {categories.map(category => (
          <button key={category.id} type="button" className="invoice-highlight-toggle" data-category={category.id}
            aria-pressed={visible.includes(category.id)} onClick={() => setVisible(previous =>
              previous.includes(category.id) ? previous.filter(value => value !== category.id) : [...previous, category.id])}>
            <span className="invoice-swatch" aria-hidden="true" />{category.label}
          </button>
        ))}
      </div>}
      <div className={page.image ? 'invoice-evidence-comparison' : undefined}>
        {page.image && <figure className="invoice-source-image">
          <div className="invoice-source-sheet">
            <img src={page.image} alt={`${source.fileName}, page ${source.page}. Highlighted values are listed next to the page.`} />
            {page.regions.map((region, index) => region.x !== undefined && region.y !== undefined && region.width !== undefined &&
              region.height !== undefined && visible.some(category => category === region.category) &&
              <span key={index} className="invoice-highlight-region" data-category={region.category}
                aria-hidden="true" style={{
                  left: `${region.x * 100}%`, top: `${region.y * 100}%`,
                  width: `${region.width * 100}%`, height: `${region.height * 100}%`,
                }}>
                {confidenceLabel(region.confidence) && <span className="invoice-highlight-confidence">{confidenceLabel(region.confidence)}</span>}
              </span>)}
          </div>
          <figcaption className="invoice-muted">Page {source.page} · {source.terms ? 'Sample field highlights' : 'Source preview'}</figcaption>
        </figure>}
        <div className="invoice-evidence-fields">
          <h3>Extracted fields</h3>
          {page.regions.some(region => confidenceLabel(region.confidence)) && <p className="invoice-confidence-note">Percentages show Azure field extraction confidence, not a guarantee of accuracy.</p>}
          {categories.filter(category => page.regions.some(region => region.category === category.id)).map(category => <section key={category.id} data-category={category.id}>
            <h4><span className="invoice-swatch" aria-hidden="true" />{category.label}</h4>
            <dl>
              {page.regions.filter(region => region.category === category.id).map((region, index) =>
                <div key={index}><dt>{region.label}{confidenceLabel(region.confidence) && <span className="invoice-field-confidence"> · Confidence {confidenceLabel(region.confidence)}</span>}</dt><dd>{region.value}</dd></div>)}
              {category.id === 'amount' && source.currency && <div><dt>Currency</dt><dd>{source.currency}</dd></div>}
            </dl>
          </section>)}
          {page.text && <p className="invoice-extracted-text">{page.text}</p>}
          {!page.regions.length && !page.text && <p>No structured fields were found on this page.</p>}
        </div>
      </div>
    </section>
  )
}

export function AzureSourceEvidence({ source }: { source: Source }) {
  const [page, setPage] = useState(source.page)
  const [evidence, setEvidence] = useState<DocumentEvidence | null>(null)
  const [error, setError] = useState('')
  const pageCount = source.pageCount ?? 1
  useEffect(() => {
    const controller = new AbortController()
    loadInvoiceEvidence(source.id, page, controller.signal).then(setEvidence).catch(error => {
      if (!controller.signal.aborted) setError(error.message)
    })
    return () => controller.abort()
  }, [source.id, page])

  return <>
    {pageCount > 1 && ['pdf', 'image'].includes(source.format) && <label className="invoice-template-picker">Page
      <select value={page} onChange={event => {
        setEvidence(null)
        setError('')
        setPage(Number(event.target.value))
      }}>
        {Array.from({ length: pageCount }, (_, index) => <option key={index} value={index + 1}>{index + 1}</option>)}
      </select>
    </label>}
    {error ? <p role="alert">{error}</p>
      : evidence ? <SourceEvidence source={{ ...source, page, evidence }} />
        : <p role="status">Loading source…</p>}
  </>
}
