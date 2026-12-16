import assert from 'node:assert/strict'
import { test } from 'node:test'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

test('invoice overlay and field list display available confidence, including zero', async () => {
  const server = await createServer({
    configFile: false, server: { middlewareMode: true }, appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  try {
    const { SourceEvidence } = await server.ssrLoadModule('/src/features/invoices/SourceEvidence.tsx')
    const source = {
      fileName: 'invoice.pdf', page: 1, reviewed: false,
      evidence: { image: '/preview', regions: [
        { category: 'detail', label: 'Invoice number', value: 'INV-1', x: 0.1, y: 0.2, width: 0.2, height: 0.1, confidence: 0.931 },
        { category: 'amount', label: 'Total', value: '10', x: 0.1, y: 0.4, width: 0.2, height: 0.1, confidence: 0 },
        { category: 'company', label: 'Seller', value: 'Example' },
      ] },
    }
    const html = renderToStaticMarkup(React.createElement(SourceEvidence, { source }))
    assert.match(html, /invoice-highlight-confidence">93\.1%/)
    assert.match(html, /invoice-highlight-confidence">0\.0%/)
    assert.match(html, /Confidence 93\.1%/)
    assert.match(html, /Confidence 0\.0%/)
    assert.doesNotMatch(html, /Confidence (?:NaN|undefined)/)
    assert.match(html, /Seller<\/dt><dd>Example/)
  } finally {
    await server.close()
  }
})