#!/usr/bin/env bash
# Rebuild the hosted site when its branch or the Analysis Catalog changes, and
# make sure the web server is running (decisions 12 and 14). Run from cron in a
# checkout used only for hosting, never a working copy:
#
#   */5 * * * * /data/opengwasdb/website/repo/deploy/update.sh >> /data/opengwasdb/website/logs/update.log 2>&1
#
# Settings, from the environment:
#   OPENGWAS_WEB_BASE    everything the hosted site uses     (/data/opengwasdb/website)
#   OPENGWAS_WEB_BRANCH  the branch to publish               (main)
#   OPENGWAS_WEB_SERVER  container: the server is Docker's (deploy/compose.yaml)  (container)
#                        native: keep deploy/web.py's nginx running instead
#   OPENGWAS_CATALOG     the Analysis Catalog root           (/data/opengwasdb/stores-0.4.0/catalog)
#
# Layout of OPENGWAS_WEB_BASE:
#   repo/      this checkout
#   www/site   a link to the release being served, in www/releases/ (the previous one is kept)
#   staging/   the next release, until it passes its checks
#   run/       the native nginx's config, pid and logs
set -euo pipefail
umask 022  # the containers read these files as another user

BASE=${OPENGWAS_WEB_BASE:-/data/opengwasdb/website}
BRANCH=${OPENGWAS_WEB_BRANCH:-main}
SERVER=${OPENGWAS_WEB_SERVER:-container}
CATALOG=${OPENGWAS_CATALOG:-/data/opengwasdb/stores-0.4.0/catalog}
REPO="$BASE/repo"
export PATH="$HOME/.pixi/bin:$PATH" OPENGWAS_WEB_ROOT="$BASE/www" OPENGWAS_WEB_RUN="$BASE/run"

exec 9>"$BASE/update.lock"
flock -n 9 || exit 0  # a rebuild is already running
cd "$REPO"
say() { echo "$(date -Is) $*"; }

if [ "$SERVER" = native ]; then
  pixi run -q -e web python deploy/web.py ensure
fi

git fetch -q origin "$BRANCH"
want=$(git rev-parse "origin/$BRANCH")
catalogue=$(readlink -f "$CATALOG/current")
built=$(cat "$BASE/.built" 2>/dev/null || true)

if [ "$built" = "$want $catalogue" ] && [ -d "$BASE/www/site" ]; then
  exit 0
fi

say "building $BRANCH at ${want:0:7}, catalogue $(basename "$catalogue")"
git checkout -q --detach "$want"
rm -rf "$BASE/staging"
pixi run -q python -m sitegen build --catalog "$CATALOG" --out "$BASE/staging/site"
pixi run -q python -m sitegen check --out "$BASE/staging/site"
chmod -R a+rX "$BASE/staging/site"  # whatever the checkout's own permissions

# Publish: move the checked site into releases/ and point the site link at it in
# one rename, so no request ever finds a half-swapped site. The app that makes
# pages on request follows the link by itself (deploy/wsgi.py). Keep the previous
# release for rollback (point the link back at it); delete older ones.
release="$(date +%Y%m%dT%H%M%S)-${want:0:7}"
mkdir -p "$BASE/www/releases"
previous=$(basename "$(readlink "$BASE/www/site" || true)")
mv "$BASE/staging/site" "$BASE/www/releases/$release"
ln -sfn "releases/$release" "$BASE/www/site.next"
mv -T "$BASE/www/site.next" "$BASE/www/site"
rm -rf "$BASE/staging"
for r in "$BASE/www/releases"/*/; do
  case "$(basename "$r")" in "$release" | "$previous") ;; *) rm -rf -- "$r" ;; esac
done
[ "$SERVER" = native ] && pixi run -q -e web python deploy/web.py reload
echo "$want $catalogue" > "$BASE/.built"
say "published"
