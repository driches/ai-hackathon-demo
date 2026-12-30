# Tutorial URLs

The same static build serves the [catalog](https://learn.douglasriches.com/)
and [How AI Agents Use Tools and Find Answers](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/).
The guide and all of its chapters live under `/ai-agents-document-tools-tutorial/`,
including `/ai-agents-document-tools-tutorial/terminal/` and
`/ai-agents-document-tools-tutorial/lab/`. The guide's search index, scripts
and illustrations are in the same folder. The catalog and guide share the
site stylesheet and icon. The offline reader still starts at `#welcome`.

The catalog uses a separate template without the tutorial's introductory
article, chapter sidebar, search or reader scripts. Chapter links, the guide
logo and search results point inside the tutorial folder. Each page has its
own canonical URL.

## Add another tutorial

1. Reserve an unused path such as `/statistics/`. Keep the existing chapter
   paths, root assets and heading IDs stable. Give new lessons their own
   prefix, for example `/statistics/sampling/`.
2. In [build.py](build.py), generate the new entry as
   `pages["statistics/index.html"]` and add its path, title, summary and
   cover filename to `TUTORIALS`. Add new artwork to the explicit asset
   list. Keep the guide's chapter order in `CONTENTS` separate.
3. Include new pages in the sitemap and give each a matching canonical
   URL. For a new chapter tree, scope its navigation and search to its
   own guide. Extend the path check in [check_site.py](check_site.py)
   for that prefix and check the new guide's search index separately.
   Keep the published paths in the regression check.
4. Run `make guide test-site` from the repository root. Preview with
   `.venv/bin/python -m http.server 8001 --bind 127.0.0.1 --directory reports/site`.
   Check the catalog, each guide entry, back links and bookmarked headings.

The build writes only to `reports/`. The hosting configuration serves the
static site with trailing slashes. The former root-level chapter URLs and
`/nasa/` are no longer served.

If a previous build left the old chapter files in `reports/site/`, the builder
will report an unexpected file. Move that directory aside and run `make site`
again to build the new layout. Review the old output before removing it.

## Hosted styles and search privacy

The web edition loads CSS from the same origin. Keep the hosted pages free
of style attributes and `<style>` blocks. [The builder](build.py) writes
diagram width limits to `reader.css` and maps Markdown cell alignments to
classes. The offline file embeds its own copy of the stylesheet so it can
open without a network connection.

The catalog and the search box link to [Search and privacy](../README.md#search-and-privacy).
Keep the search index at its fixed URL. Search terms belong in the browser,
outside URLs and analytics requests. The [Chrome checks](../../tests/README.md#check-live-analytics)
exercise a search and follow a result to another chapter.

## Publish the site

Pin every GitHub Action to its full commit SHA. This repository enforces
that setting, including for actions maintained by GitHub. The
[review check](../../tests/README.md#how-a-pull-request-reaches-production)
must pass for the current pull request commit.

A push to `main` starts [NASA demo checks](../../.github/workflows/ci.yml).
When [GitHub Actions merges a PR](../../.github/workflows/merge.yml), it
explicitly starts those same checks with a `guide-auto-merged` event.
Only the Actions bot can publish this way, and the event must name the
current commit on `main`.

The Python 3.15 job builds the guide and runs the Chrome, Worker and Docker
tests plus the [fresh-clone walkthrough](../../tests/README.md#rehearse-every-chapter).
It saves `reports/site/`, the Worker, its Wrangler configuration and the
Chrome test with its lockfile, along with the release scripts and the
Wrangler manifest and lockfile. Both CI and the publish job run
`npm ci --ignore-scripts` and check that the locked CLI starts before
the first step that needs Cloudflare credentials.
After all four Python jobs pass, the publish job downloads that same build.
Deployments run one at a time. An older run skips publishing if `main` has
moved on.

The `learn-production` GitHub environment allows only the `main` branch.
Its two secrets are `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`.
When rotating the token, grant [Individual Workers Editor](https://developers.cloudflare.com/workers/authorization/workers/)
only on `douglasriches-document-qa`. The workflow deploys a tagged version
of the existing Worker and leaves the custom domain in place.

Check **Actions → NASA demo checks → Publish learn.douglasriches.com**.
The job checks the catalog link, chapter URLs, script nonce and revision.
It also compares the live search index with the tested file. After each
successful Worker deployment, the [live Chrome check](../../tests/README.md#check-live-analytics)
runs against that commit, even if the earlier checks failed. Chrome uses
the public site token. The steps that inspect, publish and restore Worker
versions receive Cloudflare credentials. Chrome receives no API credentials.

Cloudflare can update the workflow chapter before the tutorial homepage.
If Chrome sees the previous verified commit on the homepage, it waits five
seconds and starts a fresh session. It can start up to 12 visits within a
minute. Both the page and the second request that checks nonce rotation must
show the target commit. During recovery the two commits switch roles. Only
the version being replaced can trigger a retry. An unexpected commit, a
failed security check or an expired wait still fails the job.

### Upgrade Wrangler

From the repository root, update the CLI in a clean checkout using Node 24.
Substitute the exact reviewed release for `VERSION`.

```sh
npm install --prefix scripts/guide-cli --save-exact --ignore-scripts --package-lock-only wrangler@VERSION
```

Review and commit both files in `scripts/guide-cli/`. CI installs into
a temporary directory, so installed packages stay out of the site and
the release artifact.

## Check public HTTPS

[Guide HTTPS monitor](https://github.com/driches/ai-hackathon-demo/actions/workflows/guide-https.yml)
runs daily at 19:17 UTC and on demand from **Run workflow** on `main`.
It checks the public site without deployment credentials. Failures
appear in GitHub Actions. Enable [Actions notifications](https://github.com/settings/notifications)
for failed runs. GitHub sends scheduled notifications to the user who
last edited the schedule. Public repository schedules can pause after
60 days of inactivity, so check the last run after a quiet period.

Open the failed step to see which check failed. Confirm the result from
another connection before making changes. For a runner or network error,
retry the job. For a policy change, check these Cloudflare settings.

* **SSL/TLS → Edge Certificates** for `douglasriches.com` should show
  Always Use HTTPS on, minimum TLS 1.2 and TLS 1.3 enabled. Confirm an
  active certificate covers `learn.douglasriches.com` and investigate
  renewal if it has 14 days or less remaining.
* **Rules → Response Header Transform Rules** should set
  `Strict-Transport-Security` to `max-age=31536000` on HTTPS responses
  for `learn.douglasriches.com` only. Keep the scope limited to
  `(http.host eq "learn.douglasriches.com" and ssl)`.
* For a page status or redirect failure, check the production Worker
  version, its custom domain and the [published paths](#tutorial-urls).
  Re-run the monitor once the setting or route is restored.

This monitor never rolls back a Worker. A Worker rollback cannot restore
Cloudflare zone settings.

## Recover a failed deployment

Before publication, [the release script](../../scripts/guide_release.py)
matches the active Worker version’s `ci-RUN-ATTEMPT` tag to its GitHub Actions
run. The commit and workflow must match and both live checks must have passed
on that attempt. If the current version lacks that proof, the script looks
back through recent deployments. It stops before publishing if it cannot
confirm a target or traffic is split. Keep the two live step names in sync
with the script so it can recognize previous successful releases.

If either live check fails, the job compares Cloudflare’s current deployment
and version IDs with Wrangler’s records for this attempt. If both still match,
it [rolls back](https://developers.cloudflare.com/workers/versions-and-deployments/rollbacks/)
to the verified version at 100% traffic. A newer deployment prevents that
rollback. Avoid manual changes during publication because the provider
check and traffic change are separate operations.

The job verifies the restored version, public pages, original CSP and both
Cloudflare services. It compares the search index with the digest saved on
the restored version. For older versions without a digest, it checks the
index structure. A successful recovery leaves the original job red. Read
the run summary to confirm recovery. If the rollback or its checks fail,
inspect the active deployment and the failed step before retrying. A Worker
rollback leaves external services and zone settings unchanged.

For a transient failure, re-run the failed job on the current `main` run.
If the seven-day artifact has expired, re-run all jobs on that revision.
**Run workflow** for NASA demo checks starts a test-only run.

### Rehearse a rollback

Use the successful publish job for the current `main` commit. Set the
`learn-production` environment variable `GUIDE_ROLLBACK_DRILL` to the run ID
and next attempt number joined by a hyphen, such as `123456789-2`. Re-run
only the publish job. This deploys another version of the same commit, runs
the live checks and deliberately fails the Chrome step. The drill requires
a rerun and a verified target with the same commit. It uses the ordinary
rollback path. Remove the variable, confirm the original version and both
recovery checks in the run, then re-run the job normally.

## Check Cloudflare Web Analytics

Cloudflare adds the script nonce to **both** automatically injected tags.
To keep the analytics script subject to both pins, a [Web Analytics rule](https://developers.cloudflare.com/web-analytics/configuration-options/rules/)
excludes only `learn.douglasriches.com` on all paths from automatic
injection. Leave the default rule for the rest of the zone in place.
The [Worker](worker.mjs) adds the beacon without a nonce on successful
browser document visits. Local builds and the offline edition omit it.

Set `WEB_ANALYTICS_SITE_TOKEN` in the `learn-production` GitHub environment
variables to the public site token from Cloudflare's Web Analytics snippet.
The deployment passes it to the Worker. Never use an API credential here.
The reviewed beacon supports `send.to`, which we set to `/cdn-cgi/rum` to
keep reports on this origin. Recheck this option when upgrading.

The comma in [the CSP header](_headers) separates
[two enforced policies](https://www.w3.org/TR/CSP3/#csp-header).
The first requires the reviewed SHA-512 integrity value on an external
script. The second requires the versioned Cloudflare script path. Putting
both in one source list would allow either to authorize a script.
The analytics tag must have no nonce so that both checks apply.

To upgrade, obtain the [versioned URL and integrity value](https://developers.cloudflare.com/web-analytics/faq/#how-can-i-enforce-subresource-integrity-sri-with-the-js-beacon)
from an automatically instrumented page in the zone. Review the new
script and verify its SHA-512 digest against the tag's `integrity` value.
Update the path and digest together. Run `make test-site` and check the
live Chrome result in the deployment summary.

## Cloudflare JavaScript Detections

The [Worker](worker.mjs) generates a fresh, unpredictable nonce for each
HTML response, including the 404 page. It adds that value to the script
directives in both policies. [Cloudflare reads the header](https://developers.cloudflare.com/cloudflare-challenges/challenge-types/javascript-detections/#if-you-have-a-content-security-policy)
and adds the nonce to its inline bot check. The Worker never adds a nonce
to page content. Other inline scripts stay blocked.

HTML uses `private, no-store` so a browser cannot reuse an old page with a
new nonce. Keep the [static file exceptions](wrangler.toml) limited to
published assets. Scripts, stylesheets, images and search data can still
use the static cache. The offline guide has no bot check.

The live test checks execution and cookie delivery. The cookie can carry
either detection outcome. Cloudflare's firewall rules govern enforcement.
