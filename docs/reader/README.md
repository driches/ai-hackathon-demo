# Tutorial URLs

The same static build serves the [catalog](https://learn.douglasriches.com/)
and the [NASA guide](https://learn.douglasriches.com/nasa/). Share
`/nasa/` for the guide. Its chapters keep their original top-level addresses
such as `/terminal/` and `/lab/`. The offline reader still starts at
`#welcome`.

Existing root links like `/#welcome--try-a-question-on-paper` must keep
working. The catalog uses a separate template without the chapter sidebar,
search or reader scripts. CSS reveals the original welcome article when
the article or one of its headings is the fragment target. The page stays
at the old URL. New chapter links, the NASA logo and search results point
to the canonical guide entry. Each page has its own canonical URL.

## Add another tutorial

1. Reserve an unused path such as `/statistics/`. Keep the NASA chapter
   paths, root assets and heading IDs stable. Give new lessons their own
   prefix, for example `/statistics/sampling/`.
2. In [build.py](build.py), generate the new entry as
   `pages["statistics/index.html"]` and add its path, title, summary and
   cover filename to `TUTORIALS`. Add new artwork to the explicit asset
   list. Keep the NASA chapter order in `CONTENTS` separate.
3. Include new pages in the sitemap and give each a matching canonical
   URL. For a new chapter tree, scope its navigation and search to its
   own guide. Extend the one-level path check in [check_site.py](check_site.py)
   for that prefix and check the new guide's search index separately.
   Keep the published NASA paths in the regression check.
4. Run `make guide test-site` from the repository root. Preview with
   `.venv/bin/python -m http.server 8001 --bind 127.0.0.1 --directory reports/site`.
   Check the catalog, each guide entry, back links and bookmarked headings.

The build writes only to `reports/`. The existing hosting configuration
serves the static site with trailing slashes. No redirects are required.
