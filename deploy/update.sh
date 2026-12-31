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
#   OPENGWAS_WEB_REMOTE  also send each release to this folder on the public server, as user@host:/path  (unset)
#   OPENGWAS_CATALOG     the Analysis Catalog root           (/data/opengwasdb/stores-0.4.0/catalog)
#
# Layout of OPENGWAS_WEB_BASE:
#   repo/      this checkout
#   www/site   a link to the release being served, in www/releases/ (the previous one is kept)
#   staging/   the next release, until it passes its checks
#   run/       the native nginx's config, pid and logs
set -euo pipefail

BASE=${OPENGWAS_WEB_BASE:-/data/opengwasdb/website}
BRANCH=${OPENGWAS_WEB_BRANCH:-main}
SERVER=${OPENGWAS_WEB_SERVER:-container}
REMOTE=${OPENGWAS_WEB_REMOTE:-}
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
# Send the release being served to the public server, laid out as it is here, and
# switch to it in one rename. It is uploaded to incoming/ and only moved into
# releases/ once complete, so every folder there is whole. Files that haven't
# changed are hard-linked to the last release's (so their times are left alone).
# If this fails, the next run tries again without rebuilding.
send() {
  [ -n "$REMOTE" ] || return 0
  local release host dir
  release=$(basename "$(readlink "$BASE/www/site")")
  [ "$(cat "$BASE/.sent" 2>/dev/null || true)" = "$REMOTE $release" ] && return 0
  # These go into commands on the public server, so allow only plain names.
  if ! [[ "$REMOTE" =~ ^[A-Za-z0-9_][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9.-]*:/[A-Za-z0-9._/-]+$ && "$release" =~ ^[A-Za-z0-9._-]+$ ]]; then
    say "OPENGWAS_WEB_REMOTE must be user@host:/path, with no spaces or quotes"
    return 1
  fi
  host=${REMOTE%%:*} dir=${REMOTE#*:}
  local ssh=(ssh -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
  "${ssh[@]}" "$host" "mkdir -p $dir/releases $dir/incoming"
  rsync -rlp --checksum --delete --timeout=300 -e "${ssh[*]}" --link-dest=../site/ "$BASE/www/site/" "$host:$dir/incoming/"
  "${ssh[@]}" "$host" bash -s -- "$dir" "$release" <<'REMOTE_SCRIPT'
set -eu
cd "$1"
previous=$(basename "$(readlink site || true)")
if [ -d "releases/$2" ]; then rm -rf incoming; else mv incoming "releases/$2"; fi
ln -sfn "releases/$2" site.next
mv -T site.next site
# Keep this release and the one it replaced, for rollback; delete older ones.
if [ "$previous" != "$2" ]; then
  for r in releases/*; do
    case "$r" in "releases/$2" | "releases/$previous") ;; *) rm -rf -- "$r" ;; esac
  done
fi
REMOTE_SCRIPT
  echo "$REMOTE $release" > "$BASE/.sent"
  say "sent $release to $host"
}

if [ "$built" = "$want $catalogue" ] && [ -d "$BASE/www/site" ]; then
  send
  exit 0
fi

say "building $BRANCH at ${want:0:7}, catalogue $(basename "$catalogue")"
git checkout -q --detach "$want"
rm -rf "$BASE/staging"
pixi run -q python -m sitegen build --catalog "$CATALOG" --out "$BASE/staging/site"
pixi run -q python -m sitegen check --out "$BASE/staging/site"

# Publish: move the checked site into releases/ and point the site link at it in
# one rename, so no request ever finds a half-swapped site. Keep the previous
# release for rollback (point the link back at it); delete older ones.
release="$(date +%Y%m%dT%H%M%S)-${want:0:7}"
mkdir -p "$BASE/www/releases"
mv "$BASE/staging/site" "$BASE/www/releases/$release"
ln -sfn "releases/$release" "$BASE/www/site.next"
mv -T "$BASE/www/site.next" "$BASE/www/site"
rm -rf "$BASE/staging"
ls -1dt "$BASE/www/releases"/*/ | tail -n +3 | xargs -r rm -rf --
[ "$SERVER" = native ] && pixi run -q -e web python deploy/web.py reload
echo "$want $catalogue" > "$BASE/.built"
say "published"
send
