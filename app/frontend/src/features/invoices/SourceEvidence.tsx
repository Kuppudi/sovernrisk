import { useState } from 'react'
import type { HighlightCategory, Source } from './demo'

const categories = [
  { id: 'company', label: 'Companies' },
  { id: 'item', label: 'Goods and services' },
  { id: 'amount', label: 'Amounts' },
  { id: 'detail', label: 'Invoice details' },
] satisfies Array<{ id: HighlightCategory; label: string }>

export function SourceEvidence({ source }: { source: Source }) {
  const [visible, setVisible] = useState<HighlightCategory[]>(categories.map(category => category.id))
  const page = source.evidence
  if (!page) return null

  return (
    <section className="invoice-evidence" aria-label="Highlighted source comparison">
      <div className="invoice-row invoice-evidence-legend" role="group" aria-label="Highlight categories">
        {categories.map(category => (
          <button key={category.id} type="button" className="invoice-highlight-toggle" data-category={category.id}
            aria-pressed={visible.includes(category.id)} onClick={() => setVisible(previous =>
              previous.includes(category.id) ? previous.filter(value => value !== category.id) : [...previous, category.id])}>
            <span className="invoice-swatch" aria-hidden="true" />{category.label}
          </button>
        ))}
      </div>
      <div className="invoice-evidence-comparison">
        <figure className="invoice-source-image">
          <div className="invoice-source-sheet">
            <img src={page.image} alt={`${source.fileName}, page ${source.page}. Highlighted values are listed next to the page.`} />
            {page.regions.filter(region => visible.some(category => category === region.category)).map(region =>
              <span key={`${region.x}-${region.y}`} className="invoice-highlight-region" data-category={region.category}
                aria-hidden="true" style={{
                  left: `${region.x * 100}%`, top: `${region.y * 100}%`,
                  width: `${region.width * 100}%`, height: `${region.height * 100}%`,
                }} />)}
          </div>
          <figcaption className="invoice-muted">Page {source.page} · Sample field highlights</figcaption>
        </figure>
        <div className="invoice-evidence-fields">
          <h3>Extracted fields</h3>
          {categories.map(category => <section key={category.id} data-category={category.id}>
            <h4><span className="invoice-swatch" aria-hidden="true" />{category.label}</h4>
            <dl>
              {page.regions.filter(region => region.category === category.id).map(region =>
                <div key={`${region.x}-${region.y}`}><dt>{region.label}</dt><dd>{region.value}</dd></div>)}
              {category.id === 'amount' && <div><dt>Currency</dt><dd>{source.currency}</dd></div>}
            </dl>
          </section>)}
        </div>
      </div>
    </section>
  )
}
