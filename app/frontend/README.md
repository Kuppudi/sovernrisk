# SovereignRisk AI frontend

React, TypeScript, Vite and Tailwind. The configured local interface contains a
map, simulator, expandable country indicators and summary with both estimates
and report citations. The ordinary unconfigured dashboard remains available.

Use the repository-root commands:

```powershell
npm --prefix app run setup
npm --prefix app run prepare
npm --prefix app run train
npm --prefix app run dev
```

Vite opens at <http://127.0.0.1:5173> and proxies to the model API on port 8000.
For the built frontend/API together on port 8000 use `npm --prefix app start` instead.
`npm --prefix app run dev -- --port 8001` changes the API port and proxy together.

Frontend-only commands inside this folder remain `npm ci`, `npm run dev`,
`npm test` and `npm run build`; that separate dev command requires an API already
running. `API_PROXY_TARGET` can configure its target.

`src/main.tsx` defines routes; `Simulator.tsx`/`ScenarioPanel.tsx` implement the
local flow; `Dashboard.tsx`, `MapExplorer.tsx` and `CountryAnalysis.tsx` provide the
unconfigured dashboard; `WorldMap.tsx` handles interaction and outlines. Old
unimported comparison/explorer/report pages and CountryPreview are preserved in
`app/test_junk/legacy/frontend/`, outside TypeScript's source/build tree.

API requests are same-origin and world outlines are bundled locally. See
[map source details](public/maps/README.md) and
[the root command guide](../../docs/REPOSITORY_LAYOUT.md).
