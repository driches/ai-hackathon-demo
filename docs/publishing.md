# Publishing the reference chapters

This repository supplies the Python app, examples and seven reference
chapters for [How AI Agents Use Tools and Find Answers](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/).
The private Learn repository owns the lessons, illustrations, shared
reader, [tutorial catalog](https://learn.douglasriches.com/) and deployment.
You can contribute project documentation here without access to Learn.

| To update | Edit |
| --- | --- |
| Setup and first run | [Project README](../README.md) |
| Commands and settings | [User guide](README.md) |
| Presenter walkthrough | [Five-minute demo](demo.md) |
| Docker and MCP | [Integrations](integrations.md) |
| Troubleshooting | [Common problems](troubleshooting.md) |
| Developer guide | [Code reference](../common/README.md) |
| Test guide | [Testing and CI](../tests/README.md) |

Keep relative Markdown links between project files and use the published
URL for a lesson. Copy the entire URL, including the fragment, when
linking to a section. For example, link to the
[PDF indexing exercise](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--6-build-a-persistent-pdf-index).

## Publish the site

1. Run `make setup` and `make check`. Follow the
   [review process](../tests/README.md#how-a-pull-request-reaches-production).
2. After merge, find the commit in [NASA demo checks](https://github.com/driches/ai-hackathon-demo/actions/workflows/ci.yml).
   Check that all four Python jobs passed on `main`. If a job failed,
   open its log to see which step failed. A passing pull request run
   alone cannot publish the documentation.
3. Learn periodically checks for a new passing `main` revision and also
   builds when the website changes. Learn tests the complete catalog
   before publishing. The demo workflow needs no access to the private
   repository or Cloudflare.
4. To confirm what readers see, open the [workflow lesson](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/workflow/).
   Follow a source code link to GitHub and compare the commit after
   `/blob/` in the address bar with the checked `main` revision.
   If an older commit is still live, ask a Learn maintainer to check
   the latest website build and deployment.

Run `make guide` with internet access to download the published archive
and extract `reports/field-guide.html`. Open it in a browser to read the
chapters offline. Rerun the command after publication to refresh the file.

## Recover a failed deployment

Learn checks the live revision, catalog, chapter URLs, script policy,
search index and Cloudflare services. If a live check fails, the release
job attempts to restore a previously verified version. A newer deployment
blocks automatic rollback. The run stays red even after recovery.
Check the restored revision before presenting. Learn maintainers should
inspect the failed step and recovery checks before retrying.

## Check public HTTPS

Learn's daily monitor checks the certificate, supported TLS versions,
HTTP redirects and Strict-Transport-Security header. If your browser
warns about the connection, use the saved offline edition and report the
URL and time to a maintainer. The monitor cannot change Cloudflare settings.

## Check Cloudflare Web Analytics

The live Chrome check verifies the pinned analytics script and a
successful report to `/cdn-cgi/rum`. When changing the beacon, update
its versioned URL and integrity value together in Learn, run the browser
tests there and verify the first deployment's live result.

## Cloudflare JavaScript Detections

Learn checks that Cloudflare's browser script runs with a fresh nonce
and that the browser receives a `cf_clearance` cookie. The offline edition
contains neither the analytics beacon nor the browser check.
