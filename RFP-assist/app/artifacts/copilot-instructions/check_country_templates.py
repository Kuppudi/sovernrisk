"""Run deterministic and optional Azure OpenAI review over the local template pairs."""

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

SCRIPT = Path(__file__).resolve()
ARTIFACT_ROOT = SCRIPT.parents[1]
REPO_ROOT = SCRIPT.parents[4]
BACKEND = REPO_ROOT / "RFP-assist" / "app" / "backend"
sys.path.insert(0, str(BACKEND))

from template_checker import CountryTemplateChecker, TemplateCheckError  # noqa: E402


def markdown_report(report: dict) -> str:
    lines = [
        "# Country template checker report",
        "",
        f"- Run time: {report['checked_at']} UTC",
        f"- Model: {report['model_used'] or 'not used'}",
        f"- Deployment: {report['deployment'] or 'not used'}",
        f"- Overall static checks: {report['overall_status']} ({report['deterministic_checks_passed']}/{report['deterministic_checks_total']})",
        f"- Documents: {report['document_count']} across {report['project_pair_count']} project pairs",
        f"- Unfilled placeholders: {report['unfilled_field_count']}",
        "- Readiness: incomplete templates remain drafts; listed placeholders must be completed and reviewed.",
        "",
        f"> Evidence boundary: {report['evidence_limit']}",
        "",
        "The Azure OpenAI review is a second-pass flagging aid, not proof of correctness. A human must inspect each finding and source. No confidence score is produced.",
        "",
    ]
    for pair in report["pairs"]:
        lines.extend([f"## {pair['project_id']} · {pair['country_code']} · {pair['project_title']}", ""])
        failures = [
            name for role, checks in pair["deterministic_checks"].items()
            for name, passed in checks.items() if not passed
        ] + [name for name, passed in pair["pair_checks"].items() if not passed]
        lines.append("- Deterministic validation: " + ("PASS" if not failures else "ATTENTION — " + ", ".join(failures)))
        for role, fields in pair["missing_fields"].items():
            lines.append(f"- Unfilled fields ({role}): {len(fields)}")
            lines.extend(f"  - {field}" for field in fields)
        review = pair["llm_review"]
        if review:
            lines.append(f"- Azure OpenAI summary: {review['summary']}")
            if review["findings"]:
                for finding in review["findings"]:
                    lines.append(f"  - {finding['status']} · {finding['document_role']}: “{finding['quote']}” — {finding['reason']} [evidence fields: {', '.join(finding['evidence_fields']) or 'none'}]")
            else:
                lines.append("- Azure OpenAI potential-misrepresentation findings: none returned.")
        else:
            lines.append("- Azure OpenAI review: skipped (static checks only).")
        lines.append("- Human review required: yes")
        lines.append("")
    return "\n".join(lines)


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Call the existing Azure OpenAI deployment; sends only public project metadata and generated demo text.")
    parser.add_argument("--output", type=Path, default=ARTIFACT_ROOT / "country-templates" / "checker-report.json")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT / ".env", override=False)
    try:
        report = await CountryTemplateChecker().check_library(ARTIFACT_ROOT, use_llm=args.live)
    except TemplateCheckError as error:
        print(f"Checker stopped safely: {error}", file=sys.stderr)
        return 2
    except Exception as error:
        # Do not echo provider exceptions; they may contain request metadata.
        from foundry_model import FoundryConfigurationError, FoundryInvocationError
        if isinstance(error, (FoundryConfigurationError, FoundryInvocationError)):
            print(f"Azure OpenAI checker call failed: {error}", file=sys.stderr)
            return 3
        raise

    report["checked_at"] = datetime.now(timezone.utc).isoformat()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path = args.output.with_suffix(".md")
    md_path.write_text(markdown_report(report), encoding="utf-8")
    print(f"Static checks: {report['overall_status']} ({report['deterministic_checks_passed']}/{report['deterministic_checks_total']})")
    print(f"Documents: {report['document_count']} across {report['project_pair_count']} pairs")
    print(f"Review mode: {report['model_used'] or 'static only'}; deployment: {report['deployment'] or '—'}")
    print(f"JSON report: {args.output}")
    print(f"Human-readable report: {md_path}")
    return 0 if report["overall_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
