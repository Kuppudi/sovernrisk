import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import React from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

test('VEGA shows checked evidence, flags mismatches and handles citation-only or unsupported answers', async () => {
  const bundle = JSON.parse(await readFile(new URL('../public/vega/risk.json', import.meta.url), 'utf8'))
  const server = await createServer({
    configFile: false, server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  try {
    const { ChatAnswerChecks } = await server.ssrLoadModule('/src/components/CountryResearchChat.tsx')
    const render = answer => renderToStaticMarkup(React.createElement(ChatAnswerChecks, { iso3: 'VNM', bundle, answer }))
    const source = {
      id: 'R1', title: `World Bank MPO · ${bundle.edition_name}`,
      url: 'https://data360.worldbank.org/en/dataset/WB_MPO', text: '2025: 33.3% of GDP (historical)',
    }
    const structured = {
      mode: 'sources', answer: `${source.text} [r1]`, sources: [source],
      structured_evidence: {
        kind: 'snapshot_facts', iso3: 'VNM', edition: bundle.edition, citation: 'R1',
        facts: [{ field: 'government_debt_pct_gdp', year: 2025, value: 33.27296442,
          unit: 'percent_of_gdp', period_type: 'historical' }],
      },
    }
    assert.match(render(structured), /Snapshot evidence checks · 3\/3 passed/)
    assert.match(render(structured), /Citation links · 1\/1 resolved · Answer confidence uncalibrated/)

    const wrongDisplay = { ...structured, answer: '2025: 36.3% of GDP (historical) [R1]' }
    assert.match(render(wrongDisplay), /Snapshot evidence checks · 2\/3 passed/)
    assert.match(render(wrongDisplay), /Needs review · Displayed figures/)
    const wrongSnapshot = structuredClone(structured)
    wrongSnapshot.structured_evidence.facts[0].value = 33.31
    assert.match(render(wrongSnapshot), /Needs review · Values, years and units/)

    const generated = { mode: 'generated', answer: 'A generated claim [R1]', sources: [source, source] }
    assert.match(render(generated), /Structured evidence checks unavailable/)
    assert.match(render(generated), /Citation links · 0\/1 resolved/)
    const abstention = { mode: 'sources', answer: 'Insufficient evidence to confirm the grant amount.', sources: [] }
    assert.match(render(abstention), /No inline citations/)
    assert.doesNotMatch(render(abstention), /0\/0/)

    const operation = {
      iso3: 'VNM', funders: ['World Bank'], title: 'Example project', source_id: 'P123',
      record_type: 'project', status: 'Active', url: 'https://example.org/P123', citation: 'R1', city_evidence: null,
    }
    const leading = 'Showing the first 1 World Bank operation. More matches are available.'
    const listing = {
      mode: 'sources', answer: `${leading}\n- Example project (PROJECT P123, status: Active) [R1]`,
      sources: [{ id: 'R1', title: operation.title, url: operation.url }],
      structured_evidence: {
        kind: 'operation_list', iso3: 'VNM', release_id: 'test-release',
        filters: { funder: 'World Bank', active_only: true, city: null },
        limit: 1, has_more: true, operations: [operation],
      },
    }
    assert.match(render(listing), /Project evidence checks · 3\/3 passed/)
    const withoutCapDisclosure = { ...listing, answer: listing.answer.replace(' More matches are available.', '') }
    assert.match(render(withoutCapDisclosure), /Needs review · Displayed count and result limit/)
  } finally {
    await server.close()
  }
})
