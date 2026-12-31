# Launching the site

What to do to put the site on the public internet, in order. Dates are from
[#5](https://github.com/opengwas/opengwasdb-website/issues/5). Steps marked
**Server** need access to the public server and DNS.

## Where it runs

The site is built on the OpenGWAS build server in Bristol, because the catalogue
is there. `deploy/update.sh` then sends each release to the public server, which
serves plain files. The public server never needs to reach Bristol.

| | Beta | From 25 January 2027 | From 31 March 2027 |
|---|---|---|---|
| New site | `beta.opengwas.io` | `opengwas.io` | `opengwas.io` |
| Legacy site | `opengwas.io` | `legacy.opengwas.io` | retired |
| `api.opengwas.io` | unchanged | unchanged | see "Sign-in" |
| `OPENGWAS_LEGACY_URL` | `https://opengwas.io` | `https://legacy.opengwas.io` | empty |

`OPENGWAS_LEGACY_URL` is where old dataset links go. Set it in the environment, or
an `.env` file, that `docker compose` reads, then run `docker compose up -d`
again. If the rules are copied into openresty instead, it is `${LEGACY_URL}` in
the template. **It must never be the address the new site is served at,** or
those links redirect to themselves.

## 1. Beta

1. **Server:** make a folder for the site, such as `/srv/opengwas-website`, and a
   user that can write there and nowhere else. Give it the build server's public
   SSH key. On the build server, connect once by hand as the user cron runs as, and
   check the server's host key, because the scheduled job can't answer that prompt.
2. **Server:** point DNS for `beta.opengwas.io` at the server, and get a
   certificate that covers it.
3. **Server:** serve the folder, either by running the container in `deploy/`
   with `OPENGWAS_WEB_ROOT` set to it, behind the existing proxy, or by copying
   the rules in `deploy/site.conf.template` into the existing openresty. For a
   container behind a proxy on the same machine, set `OPENGWAS_WEB_BIND=127.0.0.1`,
   so that port 8080 isn't open to everyone. The
   proxy must pass `Range` headers through, must not compress `.sqlite`, and
   should use HTTP/2.
4. On the build server, put the scheduled job back, with the public server added:

   ```text
   */5 * * * * OPENGWAS_WEB_REMOTE=user@host:/srv/opengwas-website /data/opengwasdb/website/repo/deploy/update.sh >> /data/opengwasdb/website/logs/update.log 2>&1
   ```

   Add `OPENGWAS_WEB_SERVER=native` if the internal preview isn't run by Docker.
5. Run the checks below against `https://beta.opengwas.io`.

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

3. **Server:** check that `legacy.opengwas.io` works, then set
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
- **Server:** set `OPENGWAS_LEGACY_URL` to empty (`OPENGWAS_LEGACY_URL=`, not unset). Old dataset links then get the page that
  explains legacy IDs.

## Checks

With `U` set to the site's address:

```sh
curl -sI $U/ | head -1                                    # 200
curl -s -o /dev/null -w '%{http_code}\n' $U/nope          # 404
curl -sI $U/datasets/ieu-a-2 | grep -i '^HTTP\|^location' # 302 to the legacy site
curl -sI $U/policies/eula | grep -i '^location'           # /legal/terms/
V=$(curl -s $U/data/ | grep -o '/data/catalog/[0-9a-f]*/catalog.sqlite' | head -1)
curl -s -o /dev/null -D- -H 'Range: bytes=0-99' -H 'Accept-Encoding: gzip' $U$V
#   206, 100 bytes, no Content-Encoding
curl -sI $U/assets/vendor/sql.js-httpvfs/sql-wasm.wasm | grep -i '^content-type'  # application/wasm
```

Then search for a trait on the Data page, in a browser.
