"""Run: python -m backend.ingestion.cli --countries USA IND BRA --start-year 2015 --end-year 2025"""

import argparse
import asyncio
from datetime import date
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging import configure_logging
from backend.app.db.session import get_engine
from backend.ingestion.connectors.world_bank import WorldBankClient
from backend.ingestion.connectors.imf import ImfClient
from backend.ingestion.connectors.adb import AdbClient
from backend.ingestion.connectors.http import SourceError
from backend.ingestion.pipelines.additional_sources import ingest_source
from backend.ingestion.pipelines.world_bank import ingest_world_bank


async def run(args) -> None:
    settings = get_settings()
    async with httpx.AsyncClient(
        headers={"User-Agent": "SovereignRiskPlatform/0.1 (economic research)"}
    ) as client:
        with Session(get_engine()) as db:
            if args.source == "world-bank":
                connector = WorldBankClient(client, settings.world_bank_base_url)
                import_data = ingest_world_bank
            elif args.source == "imf":
                connector = ImfClient(client)
                import_data = ingest_source
            else:
                connector = AdbClient(client)
                import_data = ingest_source
            options = {"downloads": args.wdi_downloads} if args.wdi_downloads else {}
            result = await import_data(
                db,
                connector,
                None if args.all_countries else args.countries,
                args.start_year,
                args.end_year,
                settings.raw_data_dir,
                **options,
            )
            print(
                f"Completed {result.id}: {result.records_processed} observations; dataset {result.dataset_version}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import official economic data, preserving sources and revisions"
    )
    parser.add_argument(
        "--source", choices=["world-bank", "imf", "adb"], default="world-bank"
    )
    countries = parser.add_mutually_exclusive_group()
    countries.add_argument(
        "--countries", nargs="+", default=["USA", "IND", "BRA", "DEU", "JPN", "ZAF"]
    )
    countries.add_argument(
        "--all-countries", action="store_true", help="Import all World Bank economies"
    )
    parser.add_argument(
        "--wdi-downloads",
        type=Path,
        help="Reuse a directory of WDI indicator ZIP files named by code",
    )
    parser.add_argument("--start-year", type=int, default=2015)
    parser.add_argument("--end-year", type=int, default=date.today().year - 1)
    configure_logging()
    args = parser.parse_args()
    if args.all_countries and args.source != "world-bank":
        parser.error("--all-countries requires the World Bank source")
    if args.wdi_downloads and not args.all_countries:
        parser.error("--wdi-downloads requires --all-countries")
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        parser.exit(130, "Ingestion interrupted.\n")
    except SourceError as exc:
        # Connector errors contain curated explanations, never database credentials.
        parser.exit(1, f"Ingestion failed: {exc}\n")
    except Exception as exc:
        # Do not print database URLs or library tracebacks containing secrets.
        parser.exit(
            1,
            f"Ingestion failed ({type(exc).__name__}). Check source availability, database migrations, and requested country/year scope.\n",
        )


if __name__ == "__main__":
    main()
