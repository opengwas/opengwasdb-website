# Launching the site

What to do to put the site on the public internet, in order. Dates are from
[#5](https://github.com/opengwas/opengwasdb-website/issues/5). Steps marked
**Server** need access to the public server and DNS.

## Where it runs

The site runs on the OpenGWAS server in Bristol, beside the catalogue: nginx, and
a small app that makes Analysis pages and search results on request (decision 18).
The public server, which already serves opengwas.io, passes visitors' requests on
to it and keeps copies of the pages they open. If Bristol doesn't answer, visitors
still get those copies; searches and pages with no copy fail until it is back.

| | Beta | From 25 January 2027 | From 31 March 2027 |
|---|---|---|---|
| New site | `beta.opengwas.io` | `opengwas.io` | `opengwas.io` |
| Legacy site | `opengwas.io` | `legacy.opengwas.io` | retired |
| `api.opengwas.io` | unchanged | unchanged | see "Sign-in" |
| `OPENGWAS_LEGACY_URL` | `https://opengwas.io` | `https://legacy.opengwas.io` | empty |

`OPENGWAS_LEGACY_URL` is where old dataset links go. Set it in the environment, or
an `.env` file, that `docker compose` reads in Bristol, then run
`docker compose up -d` again. **It must never be the address the new site is served
at,** or those links redirect to themselves.

## 1. Beta

1. In Bristol, put the scheduled job back (`deploy/README.md`) and let it publish.
   Then start both containers from the hosting checkout. In that order, because the
   app runs from the new release; releases from before it can't be rolled back to.
2. **University IT:** give the site an `https://` address that reaches port 8080
   on that server, as the Data API has for its own port, and allow the public
   server to use it. Nothing else outside the University needs port 8080.
3. **Server:** point DNS for `beta.opengwas.io` at the public server, and get a
   certificate that covers it.
4. **Server:** add `deploy/public-proxy.conf.example`, with the name from step 2
   (without `https://`) as `ORIGIN` and `beta.opengwas.io` as `SITE`.
5. Run the checks below against `https://beta.opengwas.io`. Then stop the Bristol
   web container for a minute, and check that a page you have opened still loads.

## 2. Before 25 January

- **Terms:** the pages under `content/legal/` hold drafts that the University is
  still reviewing. Put in the approved text, the version and the effective date,
  and remove the notices. If the review isn't finished, decide whether to launch
  with the drafts showing or go back to the previous text (in git history).
- **Privacy notice:** it still describes the old service and needs its own review.
- **Home page:** measure the timings and sizes again on the current Stores.
- **Accessibility statement** and the **first news post**.
- **The legacy site at its new address**
  ([MRCIEU/opengwas-website](https://github.com/MRCIEU/opengwas-website)):
  - `datasets/index.html` and `stats.html` treat only the hostname `opengwas.io`
    as production. Add `legacy.opengwas.io`, or dataset links there fall back to
    `/datasets/dataset.html?id=…`.
  - `common/header.html` and `common/footer.html` link to `https://opengwas.io/…`.
    Make those links relative, or they lead to the new site.
- **Server:** `api.opengwas.io` allows browser requests only from
  `https://opengwas.io`. Allow `https://legacy.opengwas.io` too, or downloads from
  legacy dataset pages will fail.
- **Server:** set up `legacy.opengwas.io` early, with DNS and a certificate, and
  try it while the legacy site is still at `opengwas.io` too.

## 3. The switch, 25 January

1. In `data/site.yaml`, set `base_url` to `https://opengwas.io` and `beta` to
   `false`, and take "beta" out of the notice. In `content/transition.md`,
   `content/licensing.md` and the legal notices, change links to the current site
   to `https://legacy.opengwas.io`.
2. Merge that, and check the new build has arrived before moving any traffic.
   `https://beta.opengwas.io/` should now have a canonical link to
   `https://opengwas.io/` and no `noindex`. This prints "ready" only if so:

   ```sh
   page=$(curl -sf https://beta.opengwas.io/) &&
     grep -q 'rel="canonical" href="https://opengwas.io/"' <<<"$page" &&
     ! grep -qi noindex <<<"$page" && echo ready || echo "not ready"
   ```

3. **Server:** check that `legacy.opengwas.io` works. Then, in Bristol, set
   `OPENGWAS_LEGACY_URL` to `https://legacy.opengwas.io`.
4. **Server:** serve the new site at `opengwas.io`, redirect `http://` to
   `https://`, and redirect `beta.opengwas.io` there.
5. **Server:** leave `api.opengwas.io` as it is. Users still sign in and create
   their tokens there.
6. Run the checks below against `https://opengwas.io`.
7. Redirect `blog.opengwas.io` to `/news/` only once its posts and the package
   documentation under it have somewhere to go. It isn't needed on the day.

**To go back:** serve the legacy site at `opengwas.io` again, set
`OPENGWAS_LEGACY_URL` back to `https://opengwas.io`, serve the new site at
`beta.opengwas.io` instead of redirecting it, undo the change in step 1, and
remove the blog redirect if step 7 was done.
Nothing is deleted by the switch. Make the beta redirect temporary (302), as the
site's own are, so browsers don't remember it.

## 4. 31 March

- **Sign-in must have moved first.** Tokens come from the legacy system at
  `api.opengwas.io`. If it is switched off before the new portal issues tokens,
  nobody can get one.
- **Server:** set `OPENGWAS_LEGACY_URL` to empty (`OPENGWAS_LEGACY_URL=`,
  not unset). Old dataset links then get the page that explains legacy IDs.

## Checks

With `U` set to the site's address:

```sh
curl -sI $U/ | head -1                                    # 200
curl -s -o /dev/null -w '%{http_code}\n' $U/nope          # 404
curl -sI $U/datasets/ieu-a-2 | grep -i '^HTTP\|^location' # 302 to the legacy site
curl -sI $U/policies/eula | grep -i '^location'           # /legal/terms/
curl -s "$U/data/search.json?q=asthma" | head -c 200          # {"total":…,"rows":[…
A=$(curl -s $U/data/ | grep -o '/data/analyses/[^"]*/' | head -1)
curl -sI $U$A | head -1                                   # 200
curl -sI $U/.app/assets.json | head -1                    # 404
```

Then search for a trait on the Data page, in a browser.
