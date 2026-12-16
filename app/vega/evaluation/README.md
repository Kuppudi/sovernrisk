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

The reference file records SHA256 hashes of [the snapshot](../../frontend/public/vega/risk.json) and [bundled evidence](../../backend/app/services/vega_evidence.json). Git checks out both files with LF line endings on every platform. The runner also normalizes CRLF to LF before hashing, so Windows checkout conversion does not look like changed reference content. It stops when either file is missing or its normalized content differs. An exploratory run with `--allow-drift` records the mismatch and skips snapshot fact checks if the snapshot hash differs.

These hashes verify **only the local files used to author the draft references**. They cannot verify that a remote server uses those files, nor freeze the server's runtime date, configuration, model, deployed code, or retrieval corpus. The application can use locally prepared reports or an external project store in addition to the bundled evidence; these are neither assumed to be present nor included in the frozen corpus. They may change the answer and sources. To compare runs, independently record and control the server deployment and its actual data/configuration; do not treat the local hash check as server attestation. The unsupported-grant case asserts only that the supplied frozen files do not establish that invented claim, not that no external evidence could exist.

## What is checked

The text rules check for expected or forbidden patterns. The citation rules check whether recognized inline `[R#]` markers resolve to unique source IDs.

Seven of the default cases specify a `snapshot_field`. For a fallback response, the runner compares the structured country, edition, reporting year, unit, period type and exact value against the frozen snapshot. It also checks the displayed value and its linked MPO source. Generated prose and the three narrative or abstention cases still need claim-by-claim review.

Project-list checks compare the returned rows with the declared query filters and inline source links. An optional `operation_filters` object in a case specifies the expected `funder`, `active_only` boolean and `city` string or null. The runner checks country, funder, status, and any city excerpt, plus the count and disclosure of a 20-result cap. These checks use the returned release and record metadata. For live evaluation, confirm the metadata against the intended project release. Structured results are counted separately in the report.

## Chat confidence display

The API reports `quality.confidence` as `null` and the UI shows **Answer confidence uncalibrated**. For structured replies, the chat also shows how many evidence checks passed and lists each check. The browser compares snapshot facts with the snapshot displayed in the simulator. For project replies, it checks the returned filters, count, limit disclosure, and per-record source links. Generated prose can show resolved citation links while structured evidence checks are unavailable. These checks measure consistency with the returned evidence.

An initial local fallback-only run against the frozen bundled snapshot and evidence passed all automated checks for 8 of 10 draft cases. The Brazil debt-pressure case missed the weak-primary-balance pattern and the unsupported-grant case missed the abstention pattern. These are review leads, not verified error rates; this run did not use a generated answer, external evidence, or a human correctness review.

## Human correctness review

To review without editing JSON, create a self-contained browser page from the report:

```powershell
python app/vega/evaluation/review_eval.py ui --report vega-eval-results.json --output vega-human-review.html
```

Open the HTML file in a browser. Select a question to read the full VEGA reply, its sources, and any automated flags. Enter your name, select **Correct**, **Not correct**, or **Unverifiable**, and add your reasoning. Download a review JSON at any point to save completed ratings. The page saves a draft when browser storage is available, and **Resume from JSON** restores a downloaded review for the same report. The downloaded JSON works with the `summary` command below.

The page includes the report's questions, answers, and sources for offline review. Keep the HTML with the evaluation outputs that contain the same information.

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
