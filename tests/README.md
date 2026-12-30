# Verify NASA document Q&A

For a gentle introduction, [score three searches and run one test](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/testing/).

On Windows, start with [the Windows setup page](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/windows/).
Run commands from the repository root on macOS or Linux. See the
[setup guide](../README.md#setup) for Python 3.12–3.15, uv and Make. The first
install downloads dependencies. The routine checks need no API keys, installed
models, NASA PDFs or Docker.

```sh
make setup
UV_OFFLINE=1 make check
```

Expect a clean dependency and formatting report followed by passing tests.
A failed check returns a nonzero exit code.

## Vector lab

`make check` uses tiny artificial vectors to test the maths, reuse and
error paths offline. It also runs the CLI against a real local MCP server.
For the [fuel gauge lab](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/), start Ollama and run
`ollama pull all-minilm` once. Then run the real embedding check locally.

```sh
uv run --locked python -m pytest -qs tests/verify_vectors.py
```

It prints the first rank containing the target phrase for each method and
checks both fuel paraphrases, two mission questions, a camera question and
an absent identifier. No chat model or paid service is involved.

For [PDF retrieval](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--6-build-a-persistent-pdf-index),
keep Ollama running. Build the NASA vectors **after** source verification.

```sh
make verify-sources
uv run --locked python ingest.py --embed ollama
uv run --locked python -m pytest -qs tests/verify_pdf_vectors.py
```

This also creates a temporary two-page manual, rebuilds it twice and
compares identical queries on each index. The offline suite checks failed
replacement, stale files, model changes, missing vectors and scans.

## Choose a check

| Command | Coverage |
| --- | --- |
| `make lint` | Check the lockfile, Ruff lint and formatting, and installed package compatibility. |
| `make test` | Run all `test_*.py` files. The LangChain adapters and LangGraph workflow run with simulated HTTP responses. |
| `make check` or `make debug` | Run lint and the full offline suite. |
| `make guide` | Download the published tutorial and extract `reports/field-guide.html`. Requires internet access. |
| `make test-walkthrough` | Rehearse each chapter from a fresh clone. Requires Git, curl, uv, Make, internet access and Docker Compose v2. |
| `make test-retrieval` | Exercise reviewed notes, mission identifiers, PDF extraction, repeat ingestion and index recovery. |
| `make mcp-test` | Start temporary stdio and loopback HTTP servers. Check tool behavior, file boundaries, limits, errors and stopping the HTTP server with Ctrl+C. No existing server is needed. |
| `make verify-sources` | Download missing NASA PDFs, verify checksums, rebuild the local index and run two [source tests](verify_sources.py). |
| `make docker-test` | Check a citation, non-root execution, absence of an OpenAI key and env files, and the no-evidence path with Compose v2. Also test an owner-only checkout. No model calls. |
| `make test-ollama` | Run four live CLI questions against the chosen local Ollama model. |
| `make test-live` | Run four **billable OpenAI** questions, even if `AI_PROVIDER=ollama`. |
| `make compare` | Present the [side-by-side demo](../docs/demo.md#run-the-comparison) with both live providers and a local PDF check. Up to four **billable OpenAI** requests. |
| `make verify-all` | Run `check`, `verify-sources`, `docker-test`, `test-ollama` and `test-live`. Includes both live providers and OpenAI charges. |

For real PDF checks, keep custom documents outside `data/`. Ingestion processes
all PDFs there. With the three pinned editions, expect 353 searchable pages out
of 354. The second page of the CLPS kit is blank. The tests compare 26 physical
page references with the PDFs and index, then check six searches, including
the page with the planned CubeSat count even when a note matches every term.
The [review record](../REVIEW.md) explains the evidence and limits.

The [Docker permissions regression](docker_permissions.sh) runs as part of
`make docker-test`. It builds a temporary image from copies of the scripts
and notes with mode `0600`. Expect an Artemis I citation from the default
user and a successful read check as UID 12345. Both containers run with a
read-only filesystem and networking disabled. The test leaves checkout
permissions unchanged.

### Rehearse every chapter

Run `make test-walkthrough` from a trusted checkout with Docker running and
internet access. Commit changes first. The [walkthrough](verify_walkthrough.py)
clones the exact local Git commit once per chapter, including the proposed
merge in CI. Uncommitted edits, private settings, previous lessons and
downloaded PDFs stay out of the clones. Each run downloads the published guide and its examples.
The first run also downloads packages and builds a Docker image.

Each result names the chapter. For example, to repeat just the agent lab,
run `uv run --locked python -m pytest -v 'tests/verify_walkthrough.py::test_chapter[lab]'`.
The walkthrough checks representative exercises, including the intended
failing test and one-line fix in the library project. It starts the real
MCP server on a free port. The Windows case runs the shared Linux steps in CI.
It doesn't install WSL or provision a Codespace.

The check generates a small practice PDF for page numbers and ranking. A
loopback server returns predictable vectors so Python still has to build
and reopen the index. To check the originals or real models, run
[`make verify-sources`](#choose-a-check) or the [vector lab](#vector-lab)
separately. No chat model, API key or model download is needed for CI.

The `welcome` case checks every chapter in the published offline edition.
Learn tests every search destination on desktop and mobile, online and
offline. Add an exercise to `CHAPTERS` when adding a lesson.

Learn generates [the exercise data](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/exercises.json)
from the code examples and prerequisites. The walkthrough checks the
[reviewed SHA-256](exercises.sha256) before using any downloaded inputs.
If it changes, compare the new examples against the lessons, review every
executable change and update the digest in a PR. Never repin a failed
download or an unreviewed change.

### Preview the searchable guide

Open the [published tutorial](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/),
search for `source_id` and press Enter once. Check that the first matching
section opens. For the offline edition, run `make guide`, open
`reports/field-guide.html` and try the chapter title filter. Both editions
reflect the published content. To preview local edits to a reference page,
open the Markdown in a viewer before submitting the change.

The [download tests](test_download_guide.py) use in-memory ZIP files.
They check that a failed download, an oversized or invalid archive, or a
failed replacement leaves your previous copy intact.

The private Learn repository builds the site and runs the browser and
Worker tests. These check the [privacy links](../docs/README.md#search-and-privacy)
with JavaScript disabled, reject inline styles on the public site and verify
that stylesheets must come from the same origin.
Learn picks up updates after the [demo checks](../.github/workflows/ci.yml)
pass on `main`. See [site deployment](../docs/publishing.md#publish-the-site)
for how to confirm the live revision.

### Check public HTTPS

Learn runs an independent [HTTPS monitor](../docs/publishing.md#check-public-https)
every day. It checks the certificate, TLS versions, redirects and HSTS
on the public site. A failed check requires investigation even when the
most recent deployment succeeded.

### Check live analytics

Learn opens the deployed tutorial in a fresh Chrome session, sends real
page views to Cloudflare Web Analytics and verifies
[JavaScript Detections](../docs/publishing.md#cloudflare-javascript-detections).
Chrome enters a unique test string, waits for the search index and then
opens a matching chapter with `source_id`. It checks that neither search
appears in request URLs or bodies, including analytics during navigation.
The local browser test exercises the same search without sending analytics.

If Chrome still sees the outgoing revision, it waits briefly and retries
in a clean session. Each visit can generate page views. Missing, mixed or
unrelated revisions fail immediately.
If either the live page checks or the Chrome check fails, Learn attempts to
[restore the last verified version](../docs/publishing.md#recover-a-failed-deployment).
The failed deployment stays red after recovery. For changes to the analytics
script, see the [beacon update instructions](../docs/publishing.md#check-cloudflare-web-analytics).

## Run one test or investigate a failure

```sh
uv run --locked python -m pytest -q tests/test_cli.py tests/test_bundle.py
uv run --locked python -m pytest -q tests/test_loan_desk.py
uv run --locked python -m pytest -q tests/test_fetch.py
uv run --locked python -m pytest -q tests/test_compare.py tests/test_demo_pdf.py tests/test_demo_report.py
uv run --locked python -m pytest -vv -x tests/test_answers.py::test_local_failure_never_uses_openai
```

The [Part 2 tutorial tests](test_loan_desk.py) run the
[library example](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/build/) with the sample handbook and
simulated Ollama responses. They check line numbers, evidence selection,
abstention and rejection of invalid citations without starting a model.
Learn checks that the lesson’s five code blocks assemble into the reference program.

Use `-x` to stop at the first failure and `-vv` to see individual cases. Ordinary
pytest discovery excludes the `verify_*.py` files. Follow the separate
instructions for [vectors](#vector-lab), [source documents](#choose-a-check),
[guide search](#preview-the-searchable-guide) and [live models](#verify-live-answers).

- **Lock or import failure** — Run `make setup` with network access. Check that
  `pyproject.toml` and `uv.lock` come from the same revision.
- **Checksum mismatch** — Preserve the original PDF. Compare its edition with
  the [source catalog](../fetch_nasa_data.py) before revising any pins or page
  references. Rebuild a stale index with `make ingest`.
- **MCP connection failure** — Check that the test environment permits
  subprocesses and binding an ephemeral port on `127.0.0.1`.
- **Docker failure** — Check `docker version` and `docker compose version`.
  Run `make docker-build` alone to isolate image and dependency downloads.

## Check the side-by-side demo

`make check` includes [comparison tests](test_compare.py),
[CubeSat PDF tests](test_demo_pdf.py) and [report tests](test_demo_report.py)
that run offline. The live `make compare` command is separate from CI
and `make verify-all`. Running both live commands can incur eight OpenAI
requests in total.

For a live rehearsal, [configure both providers](../docs/README.md#compare-ollama-and-openai)
and run `make compare` once. Check the terminal and `reports/comparison.html`
for a separate Ollama warm-up time, both model names and page references.
On a successful run, each mean should include exactly four timed answers.
Expect an insufficient-evidence response only for the measured temperature.
Check the two shared CubeSat excerpts against the Artemis I press kit.

If a provider fails or an answer misses the live test expectations, the command
shows the available results, flags the affected question and exits with a
nonzero status. A keyword mismatch may be a paraphrase. Inspect the citation
before judging the answer. Each CLI call has a 180-second limit with no retry.
Check the [provider settings](../docs/troubleshooting.md#generated-answers)
before running the comparison again.

## Verify live answers

Start Ollama and use `ollama list` to find a local model with structured JSON
support. Set `OLLAMA_MODEL` if it differs from `qwen3.8:27b-mlx`. For OpenAI,
set `OPENAI_API_KEY` in the shell or an untracked `.env`. Shell settings win.
Run each provider's target separately to isolate configuration or quota errors.

[The live tests](verify_providers.py) launch the CLI with an explicit provider
and an empty temporary PDF directory for each question. They use the checked-out
[notes](../knowledge/index.md), so keep those public when testing OpenAI.
The tests check the expected PDF, page link and key terms for Artemis I, CLPS
and engineering risk. A request for the actual measured peak temperature must
return the insufficient-evidence message. Each CLI process has a 180-second
timeout.

If a model returns unusable citations, compare its response with the selected
note and the [validation rules](../common/README.md). A correct answer can
use different wording. Check the facts before adjusting a keyword assertion.

## GitHub Actions

The [NASA demo checks workflow](../.github/workflows/ci.yml) runs on pull
requests targeting `main`, pushes to `main` and automatic merges.
Each Ubuntu job installs the locked environment and runs `make check`
with uv offline on one Python version from 3.12 through 3.15. The 3.15
job also runs `make docker-test` and `make test-walkthrough`. A failed
walkthrough blocks automatic merging and publication. PRs to other
branches run the [walkthrough separately](../.github/workflows/walkthrough.yml)
with read-only access. Their results cannot qualify a merge into `main`. Learn handles publication separately.

Select **Actions → NASA demo checks → Run workflow** to include
`make verify-sources` in the 3.15 job.
No workflow runs the live model tests or downloads model weights. Run
`make verify-all` locally before a demo that needs both providers.

### How a pull request reaches production

Open a ready PR against `main`. Each push starts fresh tests and requests
exhaustive code review and security review in [Codex](https://chatgpt.com/settings/code-review).
The Codex summary on the PR shows which commit each review covers. The
[merge workflow](../.github/workflows/merge.yml) checks that same commit
again just before merging.

| If the PR is waiting | What to check |
| --- | --- |
| Tests are incomplete | All four Python jobs and any other PR checks must pass. If the tested base has changed, update the branch from `main`. |
| Codex is still reviewing | Both reviews must finish on the latest commit without unresolved findings. If Codex leaves both security finding fields blank, look for its fresh thumbs-up or its written all-clear for that review. |
| Someone found a problem | Address the feedback, resolve the discussion and clear any requests for changes. An outdated thread can still be open. |
| Another PR shares the commit | GitHub applies a status to the whole commit. Close the duplicate PR or give it a distinct commit. The merger checks every open PR targeting `main`, including drafts and forks. |
| The change comes from outside | For any fork or author without write access, **driches** must approve the latest commit on GitHub. Another push requires fresh approval. A writer using a branch in this repository can merge automatically without human approval. |

Codex may post “No security issues were found in this pull request” just
before it marks a security review complete. The merger checks the edit
history of the Codex summary. It accepts one visible, unedited Codex receipt
posted during that review, with a short commit ID that GitHub resolves to
the full commit under review. A copied comment or an earlier review of the
same commit cannot provide clearance. If the result is missing, you can
request a fresh review by commenting `@codex security review` on the PR.

[GitHub code review limits](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/managing-pull-request-reviews-in-your-repository)
restrict approvals and requests for changes to people with explicit repository access. If you
add a collaborator, GitHub may let them click **Approve**. The [merge
script](../scripts/merge_reviewed.py) accepts only the owner's account ID
and login for outside contributions.

Completed PR checks and Codex summary updates trigger an evaluation. The scheduled
run checks again twice an hour for approvals and resolved discussions.
**Actions → Merge reviewed pull requests → Run workflow** on `main` checks
all open PRs immediately and can merge any eligible one. To inspect the
decision without merging, run `python3 -I scripts/merge_reviewed.py` with
an authenticated GitHub CLI from a trusted copy of `main`. The
[policy tests](test_merge_reviewed.py) run offline in `make check`.

If GitHub returns only part of the review or check history, the script
leaves the PR open. Check the workflow log if a PR has more than 100
comments, review threads, reviewers or checks, or if more than 100 PRs target
`main` at once. A changed Codex summary
format also stops automatic merging until the parser and tests are updated.

After the bot merges, look for a new **NASA demo checks** run on the merge
commit. If the request to start it was lost, the next evaluation checks
the current tip of `main` and starts the missing run. An existing failed
run needs [separate investigation](../docs/publishing.md#publish-the-site).

### Require the review decision in GitHub

Automatic merges require **Driches Tutorial Review Gate**. This
[dedicated GitHub App](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/making-authenticated-api-requests-with-a-github-app-in-a-github-actions-workflow)
publishes the review decision. A missing token or unexpected bot ID stops
the merger. When maintaining this integration, check the following settings.

1. Install a private App on this repository alone. Grant **Commit statuses**
   read and write and the mandatory metadata access. Disable webhooks.
2. Restrict the `review-gate` environment to the **branch** `main` before
   adding credentials. Keep the private key in the environment secret
   `REVIEW_APP_PRIVATE_KEY`. Store the client ID as `REVIEW_APP_CLIENT_ID`
   in the same environment. The script verifies the App’s bot user ID
   (`375730805`) before publishing a decision and checks the status author.
3. Run **Merge reviewed pull requests** on `main`. Check that the App
   publishes **Codex review and approval** on an open PR. A pending decision
   states what is missing. The workflow uses its ordinary GitHub token for
   review data, merging and starting the demo checks on `main`.
4. Add **Codex review and approval** to the [required checks on main](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass-before-merging).
   Select this App as the expected source using **App ID 6470940**. Keep the
   Python checks and conversation resolution required. Accepting any source
   or the shared GitHub Actions identity would let other workflows grant
   clearance.

If the workflow cannot confirm the merge after posting success, it tries to
return the status to pending. Inspect the latest run before retrying. A
failed API request or cancelled job may require a new evaluation.
