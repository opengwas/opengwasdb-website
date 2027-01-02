# Website decisions

These decisions answer the open questions in [`audit.md`](audit.md) §6. Each
entry gives the decision and then what it means for the site.

## 2026-11-02

### Platform and API

- **The platform page is on hold.** It is being built independently and waits
  on the API.
- **Architecture (for reference):**
  - A data-interface API serves queries.
  - It sits behind a middleware API that handles queueing, authentication,
    authorisation, tokens and logging.
  - The middleware is the user-facing entry point, at
    **`platform.opengwas.io`**. This hostname is assumed; the original note
    said "platform.opengwasio.io".
- *Means for this site:*
  - Navigation needs a slot for "Platform" that links out to
    `platform.opengwas.io`.
  - Until the platform launches, that slot reads "coming soon" or is hidden.
  - Nothing on this site documents tokens, quotas or endpoints. That belongs to
    the platform.

### Legal terms

- **The terms will be rewritten for the new model**, which actively encourages
  bulk download as well as API use.
- *Means for this site:*
  - The conflicts noted in the audit go away: EULA 2.1 and 4.3 (no
    downloading or mirroring), 4.1 (limits defined by a page that will
    disappear), and the "cloud-based… API" wording in the Service Description
    and Privacy Notice.
  - Until the new text exists, carry the current documents across from
    `current-site/snapshots/`, marked with their effective date.
  - Give every legal page a version and an effective date.

### Catalogue numbers

- **The catalogue is updated periodically and has no target size.** The site
  must reflect it faithfully.
- *Means for this site:*
  - Every number the site shows comes from the published catalogue at build or
    view time. No number is hand-typed.
  - The news feed comes from each catalogue version's "Change since the
    previous version" section and `changes.tsv`.

### 1. Platform page

Hold it (see "Platform and API" above).

### 2. Continuity with the legacy service

- **The legacy service and the new one run in parallel for a while.** The new
  site points to the new one and explains the differences.
- *Means for this site:*
  - Add a "What's changed" (transition) page. It covers:
    - data model: Analyses and Stores rather than datasets and batches;
    - IDs;
    - genome build;
    - access: download plus API, versus the legacy JWT API;
    - which tools work with which;
    - why numbers differ between the two.
  - Link it from the home page during the transition.
  - The legacy site's headline (~50k datasets) and the new catalogue's count
    (35,109 Analyses on 2026-11-01) will both be visible. The transition page
    must explain the difference.

### 3. Commercial licence

- **Current thinking:** the licence grants access to the resource for its
  duration. Commercial users may do what they want with the data they obtain,
  within the terms of the original data provider. This may be refined.
- *Means for this site:*
  - The pitch becomes "subscribe, download, keep, within source terms".
  - The commercial page explains this in plain language and links to the
    rewritten terms.
  - Because a user's rights to retained data depend on the **source**
    licence:
    - every Analysis shows its source licence;
    - the licence also appears in bulk-download metadata;
    - the site **links to the provider's terms rather than paraphrasing
      them**, so it avoids implying rights it cannot grant.
  - The licence field is blank for 72% of listed Analyses (MVP and eQTLGen).
    Filling it is a prerequisite for the commercial page, not polish.

### 4. Legacy ID mapping

- **The mapping lives in the analytical tools, not on this website.**
- *Means for this site:* the transition page says that the tools handle legacy
  IDs, and links to their docs.

### 5. News and the blog

- **Start fresh** with a news section on this site.
- The `opengwasdb-stores` project site
  (`blog.opengwas.io/opengwasdb-stores/`) stays as the development and
  transparency site, and the About page mentions it.
- *Means for this site:*
  - The two 2024 blog posts are not migrated.
  - What happens to `blog.opengwas.io` is settled in decision 10.

### 6. Catalogue fields for the front page

Agreed. The catalogue should **store** the values the front page needs:

- total associations (today only 2 of 10 Stores report it);
- Store sizes (empty today);
- reference assembly (blank today);
- licence for MVP and eQTLGen.

### 7. Datasets page reads the catalogue SQLite directly

_Partly replaced by decision 18._

- **SQLite was chosen so the website can use it directly**, for example
  DataTables with server-side-style pagination.
- *Feasibility, checked against the 2026-11-01 catalogue:*
  - **File:** 31 MB, 4 KB pages, journal mode `delete` (not WAL).
  - **Indexes:** on label, ancestry, outcome type, trait class, tissue, sample
    size, store, region and trait ontology label.
  - **Search:** an FTS5 index (`analysis_search`).
  - That layout suits **querying the file in the browser over HTTP range
    requests**: SQLite compiled to WASM, with a virtual file system that
    fetches only the 4 KB pages a query touches. Each query fetches tens to
    hundreds of KB rather than the whole file. Compare today's 9.1 MB JSON.
  - DataTables' server-side mode accepts a custom `ajax` function, so "server
    side" can be a SQL query run in a Web Worker. No server is needed, and the
    site stays static and independent of the platform API, which matters while
    the API is on hold.
- *Constraints this creates:*
  1. **The host must honour `Range` requests and serve the file
     uncompressed.** The current opengwas.io server (openresty) returns
     `206 Partial Content`. GitHub Pages and other hosts would need testing
     with a real SQLite file.
  2. **Publish each catalogue version at an immutable URL**, following the
     catalogue's own `versions/<hash>` layout, and add a small pointer to the
     current version. If the file is replaced mid-session, range reads mix
     pages from two versions and the results are corrupt.
  3. **Only sort on indexed columns.** Sorting or filtering an unindexed column
     (for example first author or DOI) scans the whole table, which means
     fetching nearly all 31 MB. Either limit which columns can be sorted or add
     indexes in the catalogue build.
  4. **The WASM SQLite build must include FTS5** for the search box to use
     `analysis_search`.
  5. **The home page should not load the SQL engine** just to show headline
     numbers. The catalogue build can also emit a small JSON file (counts,
     `catalog_meta`, the latest changes) for the home page and the news feed.
  6. **Analysis pages** (one page per Analysis, for search engines and
     citation) can be static HTML generated from the same SQLite at build
     time, or rendered client-side from it. Pre-rendering is what gets them
     indexed.
- **Open:** if range requests on the chosen host prove unreliable, the
  fallback is a small query endpoint. That makes the site depend on an API,
  which is better avoided.

## 2026-11-02 (follow-up)

### 8. Legacy URLs and shutdown

- **There will be a grace period, after which the old site is shut down.**
  Archived legacy data stays available for those who still need it, with
  documentation.
- **A 404 page specific to `/datasets/` points to that documentation.**
- *Means for this site:*
  - **New Analysis pages must not live where legacy IDs did**, or the
    datasets 404 cannot tell an old link from a broken new one. Either use a
    separate path (for example `/analyses/OGS-00009/ukb-b-10001`), or rely on
    new IDs always starting with `OGS-`.
  - **Static hosts serve one site-wide 404.** For a page specific to
    `/datasets/`, either add a per-path rule on the server (on nginx or
    openresty: `location /datasets/ { error_page 404 /datasets/404.html; }`),
    or have a single `404.html` check `location.pathname` and show the legacy
    message. The server rule keeps the real status code. After the old site is
    shut down, consider `410 Gone`, which tells search engines to drop the URL.
  - **The 404 can name the ID from the URL**, for example "`ieu-a-2` is a
    legacy OpenGWAS ID". It then links to the archive documentation and to the
    tools that map legacy IDs (decision 4).
  - **Optional:** some legacy IDs survive unchanged as Analysis IDs. Every
    `ukb-b-*` ID is in OGS-00009. The 404 could run one exact-match lookup
    against the catalogue and link to the new page if one is found. That is a
    lookup, not a mapping, so it stays within decision 4. Skip it if it blurs
    the line.

### 9. Hosting

- **Host the site on `opengwas.io`**, the current server (openresty).
- *Means for this site:*
  - Constraint 1 under decision 7 is met in principle. The server returned
    `206 Partial Content` for a ranged request on 2026-11-02.
  - Before launch, check two things with a real `.sqlite` file:
    - that ranged requests return 206;
    - that no gzip is applied to the file.
  - The server also allows the `/datasets/` 404 rule from decision 8.
  - While here, redirect `http://` to `https://`; today the server serves
    plain HTTP. The audit noted this.

### 10. blog.opengwas.io and the stores site

- **These will be handled separately.** The stores development site will
  likely move to a `github.io` address, and `blog.opengwas.io` will redirect to
  this site's news page.
- *Means for this site:*
  - The About page links to the stores site's new `github.io` address once it
    moves.
  - The two old post URLs redirect to news along with everything else. Nothing
    here needs to change.

### 11. Home page: variant D, "the architecture"

_The layout was replaced on 2 January 2027 by decision 19. The rules for numbers still apply._

- **Approved.** Variant D of the prototype, which is kept unmerged on the
  branch `prototype/home-variants` (folder `prototype/home/`).
- **Why:** the home page should sell what the new architecture makes possible,
  not describe the catalogue:
  - stores are imputed, and imputed values are flagged;
  - they are about a tenth of the size of their source;
  - they are fast to query in every direction: PheWAS, top hits, HapMap3,
    region, lookup and whole analysis;
  - they are low-friction to use from a laptop, a cluster or analysis tools.
- **What came from the other variants:**
  - Variant A's commercial-use wording, kept verbatim: "Free for
    non-commercial research. Companies need a licence, and licence fees keep
    the resource running."
  - Variant C's catalogue overview moves to `/data/`, with a short version on
    `/about/`.
  - Variant B's four steps move to `/about/`.
- **Rules carried into the real build:**
  - Every number comes from data: the catalogue for counts, benchmark records
    for timings, and measured bytes for sizes. Nothing is hand-typed.
  - Timings shown are only those measured on the **published, imputed**
    release of a Store. A Store without one is left out of the demo, not
    approximated.
  - Size claims state their range and their exceptions. Sparse QTL stores do
    not shrink.
  - The query tour pauses on hover, has a Pause/Play control, stops when the
    visitor chooses a query, and does not start under reduced motion.
  - "Available now", "Coming soon" and "In progress" statuses must be true on
    launch day. "Available now" for local use needs a pip/conda release and a
    download route.

### 12. Site generator and publishing

_Partly replaced by decision 18._

- **Python and Jinja, run with pixi**, as the opengwasdb repos are. A small
  build (`sitegen/`) turns Markdown, a few YAML files and the Analysis Catalog
  into plain HTML. It builds about 35,000 pages in about 20 seconds.
- **Words live in Markdown and YAML**, so news posts and text changes need no
  code and can be made in GitHub's web editor. That includes every word on
  the home page (`data/home.yaml`) and the "How it works" page (`data/how.yaml`).
- **Publishing:**
  - Every pull request runs a GitHub check, on GitHub's own machines. It runs
    the tests, builds the site from a small copy of the catalogue, and checks
    every internal link.
  - The OpenGWAS server publishes. Every few minutes it looks for a new
    commit on `main` or a new catalogue version, then builds and swaps the new
    site into place. So catalogue updates appear without anyone pushing
    anything.
  - The build runs on the server, not on GitHub, because it reads the
    catalogue and the benchmark records from there. Nothing on GitHub needs
    access to the server.
  - GitHub's option to run its build jobs on our own server is ruled out. On
    a public repo, anyone's pull request could then run code on the server.
- *Means for this site:*
  - The server's scheduled rebuild still has to be set up, together with
    whoever runs openresty.
  - Benchmark timings and sizes are collected on the server into
    `data/benchmarks.json`, which is committed so that changes show up in
    review. That stays until the catalogue carries them (the catalogue gaps
    in `site-structure.md`).

### 13. Data page search

_Partly replaced by decision 18._

- **Library: sql.js-httpvfs 0.8.12**, approved on 2026-11-02 and vendored in
  `static/vendor/`.
  - It runs SQLite 3.35 with FTS5 in a Web Worker and reads the catalogue over
    range requests.
  - Checked: it reads the catalogue written by SQLite 3.54, including its
    full-text index.
  - It has not been updated since 2022. Replacing it touches only
    `static/js/catalogue-search.js`.
- **Plain JavaScript, not DataTables.** DataTables needs jQuery and doesn't
  give phone-friendly result cards. The idea is the same: each page of results
  is one SQL query.
  - The table is laid out the way DataTables lays one out, with a filter
    under each column's name and one search box above. It was reconsidered
    for that layout on 2026-11-05 and still not used:
    - its server-side mode wants the filtered total with each page of rows,
      and counting a search with filters is the slow query, so results would
      wait for the count;
    - it sorts and filters every column, and most columns have no index;
    - it doesn't show the per-option counts that the build works out.
  - Only Analysis and Sample size sort, and each sorts one way, because only
    those have an index to walk (decision 7, point 3).
- **Requests matter more than bytes.** The library fetches one range at a
  time, so every request is a network round trip. The page is written to make
  few:
  - **Counts are worked out at build time.** The build counts the analyses
    in every combination of filter values (20 today) and puts the counts in
    the page. That gives exact totals and per-option counts, and an empty
    combination is never queried.
  - **Small filters:** a filter that selects at most 2,000 analyses reads its
    own rows through its index. Rows sit together by Store in the file.
  - **Everything else** walks the index for the chosen sort.
  - **While the page is idle,** it opens the catalogue and reads the top of
    each tree a search walks, so the first search starts with them in memory.
- **Measured** on 2026-11-02 with each response delayed, as a remote
  connection would delay it. The figures are wall-clock time from opening a
  link, or from pressing Enter, to the results.

  | At 40 ms per request | Current catalogue | Proposed catalogue |
  |---|---:|---:|
  | Search "asthma", from a link | 46 requests, 2.5 s | 25 requests, 1.5 s |
  | First search on the page | 42 requests | 18 requests, 0.9 s |
  | Later searches | | 2–15 requests, 0.1–0.7 s |
  | European + binary, by name | 27 requests, 8.9 MB, 1.7 s | 6 requests, 0.3 MB, 0.6 s |
  | eQTLGen, by sample size | 27 requests, 8.9 MB, 1.7 s | 9 requests, 2.1 MB, 0.8 s |
  | Molecular, by sample size | 41 requests, 10.6 MB, 2.3 s | 9 requests, 2.1 MB, 0.8 s |
  | Changing a filter or the sort on the page | | 2–5 requests, 0.2 s |

  - **At 100 ms per request,** roughly a visitor across the Atlantic:
    - the proposed catalogue takes 1.2–1.8 s from a link with filters, 2.0 s
      for the first search, and 0.3 s per filter change;
    - the current catalogue takes 3.5–5.5 s.
  - **Before the planning above,** "European + binary, by name" took 1,155
    requests, about 35 s at 30 ms each.
- **Proposed for the catalogue build** (`opengwasdb-stores`), and **built into
  it since 7 Nov 2026** (opengwasdb-stores#452, its ADR 0041). The browser
  tests run against the catalogue as built, and against a copy without the
  covering indexes.
  - **Two covering indexes.** Each holds every column the results table
    shows, so filters are checked and results read without fetching rows.
    The size index runs largest-first, because the library's read-ahead only
    speeds up forward reads; a backward read took 746 requests.
  - **32 KB pages instead of 4 KB.** Each request then brings back eight
    times as much, and trees are shallower.
    - 16 KB pages were in between.
    - 64 KB pages saved a few more requests but tripled what a search
      downloads (3.2 MB for "asthma").
  - **The FTS5 `optimize` command,** run once the search index is filled.
  - Together they grow the file from 31.1 to 37.5 MB.
  - The page detects the indexes and uses them. Without them it still works,
    with the costs in the first column.
- **Not done: a narrow copy of the results columns.** Searches in best-match
  order fetch each match's whole row, and catalogue rows are wide (38
  columns).
  - A narrow table of the 8 displayed columns cut fetching 26 rows from 11
    requests to 6, and the file would grow by about 4 MB.
  - It needs a new table, since SQLite can't index by row number. Worth
    adding only if searches still feel slow.
- *Means for the server:*
  - Connections are kept open between requests (HTTP/1.1 keep-alive, or
    HTTP/2), because the page makes many small requests.
  - `.sqlite` files are sent with `Accept-Ranges: bytes` and without gzip.
  - The `.wasm` file is sent as `application/wasm`.
  - Every catalogue version's files stay published, so a page that is open
    while a new version arrives keeps working.

### 14. Hosting: in a container, on the Bristol build server for development

- **The site and its catalogue files are served by nginx** from one server
  block, `deploy/site.conf.template`.
  - The container (`deploy/Dockerfile`, `deploy/compose.yaml`) runs it as an
    unprivileged user.
  - Where Docker isn't available, the same block runs natively through pixi.
- **For development and feedback,** it is hosted on the OpenGWAS build server
  in Bristol (`app-dc3-ogws-p0.services.bris.ac.uk`, port 8080). That server
  is reachable inside the University network and over VPN, not from the
  internet.
- **The catalogue is served from the same address** as the pages, under
  `/data/catalog/<version>/`.
  - These are the catalogue's own files, so their checksums match the real
    catalogue's. Until 7 Nov 2026 the current version was a copy re-indexed
    for browsing. The catalogue build now does that itself
    (opengwas/opengwasdb-stores#452).
- **Corrects decision 12.** opengwas.io and the legacy API run on an Oracle
  Cloud VM (132.145.36.155), not on the server that holds the catalogue.
  - **Building:** Bristol builds, because the catalogue and benchmarks are
    there. Every five minutes, cron runs `deploy/update.sh` from a checkout
    kept for hosting.
    - It rebuilds when the branch or the catalogue changes.
    - It checks every link, then switches to the new release in one rename,
      keeping the previous release.
  - **Production, decided at launch (#5):** either run the same container on
    the VM and copy each release there, or keep it here behind a public proxy.
- **Not chosen: GitHub Pages.**
  - The catalogue would need a separate hostname with CORS.
  - Pages allows one 404 page, so Analysis pages drawn in the browser (#6)
    would be served as 404s.
  - Pages caps a site at 1 GB, and the catalogue is expected to reach GBs
    (ADR 0039).

### 15. Whole-store downloads

- **Decided 2026-11-26.** Every public store (store release, genotype store,
  LD store, LD panel) downloads whole, as one Store Archive. How archives are
  built, held and handed out is a decision across repositories, recorded in
  og-dev-hub ADR 0006 with the term in og-dev-hub's `CONTEXT.md`. In short:
  the stores pipeline builds the archives and records them in the catalogue's
  `store_archives` table, ogdb-api hands an authenticated user a link that
  expires, and a download host on the build server serves it.
- *Means for this site:*
  - The site never handles archives or links. It shows what the catalogue
    records about each archive (file, size, release, date, SHA-256) on the
    page of the store it holds, and nothing where there is none, where the
    store is not public, or where the archive is of an earlier release.
  - The Download tab says how downloading works: one archive per store, an
    OpenGWAS account, a link asked for through the OpenGWAS API or with
    opengwasr or opengwaspy. It names no endpoint, function or token
    (decision 1, "Platform and API").
  - Until a user can download a store with opengwasr and opengwaspy, and the
    terms of use allow it, `downloads.live` in `data/site.yaml` is false and
    the pages say downloads are coming soon.

### 16. The site reads the format 0.4.0 catalogue

- The site builds from `/data/opengwasdb/stores-0.4.0/catalog`, the catalogue
  of the Stores that replace the 0.3.0 set. The one under `stores/` has not
  been updated since 2 December 2026.
- *Means for this site:*
  - The timings on the home page, and the timings and sizes on "How it works", were measured on builds from before
    format 0.3.0, so the page calls them earlier builds until they are
    measured again.
  - `scripts/collect_benchmarks.py` still reads the 0.3.0 Stores. Point it at
    the new ones when they are benchmarked.
  - `OPENGWAS_CATALOG` still overrides the path.

### 17. The beta, the switch and old links

_Partly replaced by decision 18._

- **Production is the server that already serves opengwas.io** (settles decision
  14). Bristol builds and sends it each release. The steps are in
  [`launch.md`](launch.md).
- **Old `/datasets/` links redirect to the legacy site** until it is retired on
  31 March 2027. Decision 8's page for legacy IDs applies after that (#16, #17).
- **The legal pages show the draft terms and service description,** marked as not
  yet in force, until the University has reviewed them.
- **Tokens still come from the legacy service** at `api.opengwas.io` until
  sign-in moves to the new system.

### 18. Analysis pages and search are made on request, and the site runs in Bristol

- **Decided 2026-12-31.** The catalogue is heading for millions of Analyses, and one
  file per Analysis would grow with it. Replaces the parts of decisions 7, 12, 13
  and 17 about pages built in advance, search in the browser, and sending releases
  to the public server.
- **A small read-only app** (`sitegen/app.py`) fills in `templates/analysis.html`
  for the Analysis asked for, and answers the Data page's search at
  `/data/search.json`. Every other page is still a file, made by the build.
  - Addresses, page design and the sitemap are unchanged.
  - A search still running after 5 seconds is stopped.
  - The build puts the app's code, templates and settings in the release, in
    `.app/`. Switching the site link, forwards or back, switches pages, code and
    catalogue together.
- **The site runs on the OpenGWAS server in Bristol,** where the catalogue is, as the
  Data API does. The public server passes requests on and keeps copies of pages in
  case Bristol doesn't answer. The site now depends on that server, which also runs
  the Store builds, so the app has its own processor and memory limits.
- **Measured 2026-12-31** on that server, with the catalogue copied up to 1,033,162
  Analyses (1.2 GB):

  | | One file per Analysis | On request |
  |---|---:|---:|
  | Build and link check | about 23 minutes (scaled from 54 s for 39,737) | 14 s |
  | Files in a release | about 1 million | 135 |

  - Most searches took under 100 ms. The broadest, single letters matching hundreds
    of thousands of Analyses, took up to 0.9 s.
  - In the browser, one search would have fetched 60 to 240 pieces of the file, 2
    to 8 MB in all.
- **Still grows with the catalogue:** each release holds a copy of every catalogue
  version's files, about 1.2 GB per version at a million Analyses.

### 19. The home page starts with search, purpose and current status

- **Approved** on 2 January 2027, in place of decision 11's layout. Most visitors
  arrive with a trait or gene in mind, and the stores' design was too technical a
  place to start.
- **The page holds** search, what OpenGWAS is for, current status, one example, an
  infrastructure overview, the current service's retirement, commercial use and
  updates.
- **Style:** formal and matter of fact, in the passive where that is natural. It
  should not read like a sales pitch. Variant A's commercial-use wording was
  restyled to match, with the same meaning.
- **"GWASs", not "analyses":** "analysis" is our own term and may not be understood.
  Addresses, IDs and the catalogue's columns keep it.
- **The query demo, imputation and sizes** moved to `/how-it-works/`.
- **Counts of associations** are shown only when the catalogue has one for every
  listed analysis, so a partial total is never published.

## Still open

Nothing blocks starting the design work.
