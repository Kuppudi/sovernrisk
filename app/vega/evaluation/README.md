# VEGA country-chat evaluation pilot

**All cases are draft / review pending and have not been human reviewed.** This is an independent, standard-library-only pilot, not a correctness benchmark. A person must review the references, questions, patterns, responses, and source support before drawing conclusions. The 10 cases cover six snapshot countries, debt figures, a relative risk score, Brazil's bundled outlook and Treasury evidence, and one deliberately unsupported grant request.

## Run

Start the existing application separately, then from the repository root, for example:

```powershell
python app/vega/evaluation/run_eval.py --base-url http://127.0.0.1:8000 --output vega-eval-results.json
```

Specify the base URL of the server you intend to test. The runner posts each question with an empty `previous_question` to `/api/vega/countries/{iso3}/chat`; it does not start or configure the server. It writes one JSON report containing every individual result and check, the complete decoded HTTP response body, parsed response when available, HTTP status, local provenance results, and errors. Reports may contain sensitive server responses: store and share them appropriately. The output path must not already exist. Use `--timeout` to adjust the per-request timeout in seconds and `--cases` to select an alternative case file. Inspect and trust alternative case files before running them: their regular expressions are executable matching rules.

Exit codes: `0` means all cases passed all automated checks; `1` means at least one check failed or a request/response failed; `2` means setup, reference drift, or report-writing failure. A passing result is **not** a correctness, accuracy, groundedness, or citation-support score. A missing pattern only means the expected wording was not matched; it does not establish that the answer is wrong. The summary counts passed checks and cases whose checks all passed; request errors are separately counted, not silently counted as passed checks.

## Frozen references and scope

The reference file records SHA256 hashes of [the snapshot](../../frontend/public/vega/risk.json) and [bundled evidence](../../backend/app/services/vega_evidence.json), and each expected fact identifies its field or evidence document and page. The runner hashes the local files before any network request, fails closed if either is missing or different, and reports the expected and actual fingerprints. Use `--allow-drift` only for an explicitly exploratory run: it warns and continues, and records the mismatch in the report. An override does not update or validate the references.

These hashes verify **only the local files used to author the draft references**. They cannot verify that a remote server uses those files, nor freeze the server's runtime date, configuration, model, deployed code, or retrieval corpus. The application can use locally prepared reports or an external project store in addition to the bundled evidence; these are neither assumed to be present nor included in the frozen corpus. They may change the answer and sources. To compare runs, independently record and control the server deployment and its actual data/configuration; do not treat the local hash check as server attestation. The unsupported-grant case asserts only that the supplied frozen files do not establish that invented claim, not that no external evidence could exist.

## What is checked

Each must-have rule passes if any of its case-insensitive, dot-matches-newline regex alternatives appears in the answer. Each must-not-have rule passes if none appears. Citation-required cases must contain an inline `[R#]` marker; all cases check that recognized inline `[R#]` markers resolve to unique, well-formed `R#` IDs in the returned `sources` list. Abstention does not require a citation, but any recognized marker must resolve. No check verifies that a source is authentic, accessible, relevant, supports a claim, or is the expected reference; malformed citation styles outside `[R#]` are not detected. Patterns may miss equivalent wording or match text in a negation, quotation, or unrelated sentence. Numbers and expected interpretation are tied to the frozen edition; projections are not realized outcomes. Inspect the complete answer and sources manually, including temporal context, unsupported claims, abstention, and citation grounding.

## Chat confidence display

The API reports `quality.confidence` as `null` and the UI displays **Answer confidence: not calibrated**. No probability of correctness can be inferred without an independently reviewed, representative calibration dataset. The separate citation reference check is the percentage of recognized inline citation occurrences whose IDs resolve to exactly one returned source. It is unavailable when there are no inline citations. It does not check whether citations support the claims or whether the answer is correct; even 100% can accompany a wrong or incomplete answer. The deterministic project listing may return sources without inline citations, in which case the check is unavailable. Reviewing the sources and the evaluation cases remains necessary.

An initial local fallback-only run against the frozen bundled snapshot and evidence passed all automated checks for 8 of 10 draft cases. The Brazil debt-pressure case missed the weak-primary-balance pattern and the unsupported-grant case missed the abstention pattern. These are review leads, not verified error rates; this run did not use a generated answer, external evidence, or a human correctness review.

## Human correctness review

This separate, offline, standard-library workflow records **human labels**, not LLM grades. First generate a template from the exact report to be reviewed:

```powershell
python app/vega/evaluation/review_eval.py template --report vega-eval-results.json --output vega-review.json
```

In the template, enter the human reviewer's nonblank name in `reviewer.name`. For each case, inspect the complete answer, the report's returned sources and HTTP/error details, and the original references and their context; the template's expected reference checks are aids, not verified ground truth. Set `label` to `"correct"`, `"incorrect"`, or `"unverifiable"`, and provide a nonblank `rationale` for each rated case. Leave `label` as `null` for cases not reviewed; cases may also be omitted for a partial submission. A justified abstention may be `"correct"` when the evidence and question make abstaining appropriate. Missing, empty, and error responses cannot be labeled correct; they can be left unreviewed or marked incorrect/unverifiable with an explanation. Automated check passes never create labels. Errors in existing reports have no expected checks in the template because the runner did not record them; consult the original case file and references when reviewing those cases.

Validate the submitted review and write a separate summary:

```powershell
python app/vega/evaluation/review_eval.py summary --report vega-eval-results.json --review vega-review.json --output vega-review-summary.json
```

The summary counts `correct`, `incorrect`, `unverifiable`, and `not_reviewed` over all report cases, including omitted ones. Correctness is `correct / (correct + incorrect)`; unverifiable and unreviewed cases are excluded. A zero denominator produces JSON `null`, not a zero or perfect score. Check the counts and denominator alongside the rate; partial and small samples do not establish overall system accuracy. Both commands return `0` on success and `2` on validation or I/O failure, and refuse to overwrite existing output files.

The template contains a SHA256 of the **exact report bytes**. Summary validation rejects a different report, duplicate or unknown case IDs, duplicate JSON keys, invalid labels or reviewer metadata, missing rationales for rated cases, and altered questions, answers, or expected checks. Do not edit the report after template creation, including formatting. This binding detects accidental mismatches, not malicious tampering: someone who can edit both files can recompute the hash. Reviewer identity is self-reported, not authenticated, and the workflow does not establish independence, verify rationales, or adjudicate disagreements. It does not update the references: they remain draft and human-review-pending even after an answer review. Store report, review, and summary files securely; they may contain sensitive response text or reviewer identity.

## Tests

From the repository root:

```powershell
python -m unittest discover -s app/backend/tests -p test_vega_chat_eval.py -v
```

The tests use fake responses, temporary review files, and a local HTTP server; they do not call a live VEGA deployment or require external services.