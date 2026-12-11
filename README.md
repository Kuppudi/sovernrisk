# SovereignRisk AI

VEGA shows country debt pressure and the World Bank’s government debt outlook. Select a country on the map to see its assessment, debt chart, and research chat. The Invoice Assistant shares the same application at `/invoices`.

## Run locally

With Python 3.13 and Node.js 22.12 or later, run these commands from the repository root:

```sh
npm --prefix app run setup
npm --prefix app run serve
```

Open [VEGA](http://127.0.0.1:8000/) or the [Invoice Assistant](http://127.0.0.1:8000/invoices).

The app lives in `app/`. Its source is organized into `backend/`, `frontend/`, and `vega/`, alongside the launch configuration.

- [Documentation index](docs/README.md)
- [App, services, ML, RAG and Azure resource diagrams](docs/diagrams/README.md)
- [Local development](docs/DEVELOPMENT.md)
- [VEGA notebooks and data](app/vega/README.md)
- [Azure App Service deployment](docs/DEPLOYMENT.md)
