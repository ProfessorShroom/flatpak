#!/usr/bin/env bash
# Copyright © Charlie Howard 2026 All rights reserved

set -euo pipefail

if [ $# -ne 2 ] && [ $# -ne 5 ]; then
  echo "Usage: GPG_KEY=<fingerprint> GNUPGHOME=<dir> $0 <site-url> <site-dir> [<app-id> <version> <bundle.flatpak>]" >&2
  exit 1
fi
: "${GPG_KEY:?GPG_KEY must be set}"
: "${GNUPGHOME:?GNUPGHOME must be set}"

URL="${1%/}/"
SITE="$2"
APP_ID="${3:-}"
VERSION="${4:-}"
VERSION="${VERSION#v}"
BUNDLE="${5:-}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
PUBKEY="${FLATPAK_PUBKEY:-$HERE/keys/professorshroom-flatpak.gpg}"
ARCH=x86_64
REPO="$SITE/repo"
SIGN=(--gpg-sign="$GPG_KEY" --gpg-homedir="$GNUPGHOME")

ref() { echo "app/$1/$ARCH/$2"; }
newer() { python3 "$HERE/scripts/version.py" newer "$1" "$2"; }

if [ -n "$APP_ID" ] && ! python3 -c 'import json, sys; sys.exit(0 if sys.argv[1] in json.load(open(sys.argv[2])) else 1)' "$APP_ID" "$HERE/apps.json"; then
  echo "::error::$APP_ID isn't listed in apps.json."
  exit 1
fi

rm -rf "$SITE"
mkdir -p "$SITE"
ostree init --mode=archive-z2 --repo="$REPO"

LIVE="$SITE/branches.live"
STATUS=$(curl -s -o "$LIVE" -w '%{http_code}' "${URL}branches.txt?nocache=$(date +%s%N)")
if [ "$STATUS" = 200 ]; then
  echo "Copying the published repository from ${URL}repo/"
  ostree remote add --repo="$REPO" --gpg-import="$PUBKEY" live "${URL}repo/"
  ostree pull --repo="$REPO" --mirror live
  ostree remote delete --repo="$REPO" live
  while read -r app branch version commit; do
    [ -n "$app" ] || continue
    got=$(ostree rev-parse --repo="$REPO" "$(ref "$app" "$branch")" 2>/dev/null || true)
    if [ "$got" != "$commit" ]; then
      echo "::error::The published $app $branch branch ($version) should be commit $commit, but the copy has '${got:-nothing}'. The site may still be updating: re-run this job in a few minutes."
      exit 1
    fi
  done < "$LIVE"
elif [ "$STATUS" = 404 ]; then
  echo "Nothing published yet, starting a new repository."
  : > "$LIVE"
else
  echo "::error::Couldn't read ${URL}branches.txt (HTTP $STATUS), so the published apps can't be kept."
  exit 1
fi

declare -A VERSIONS
while read -r app branch version commit; do
  if [ -n "$app" ]; then
    VERSIONS["$app $branch"]="$version"
  fi
done < "$LIVE"
rm -f "$LIVE"

if [ -n "$APP_ID" ]; then
  case "$VERSION" in *b*) BRANCH=beta ;; *) BRANCH=master ;; esac
  current="${VERSIONS["$APP_ID $BRANCH"]:-}"
  if [ -n "$current" ] && newer "$current" "$VERSION"; then
    if [ -z "${REPLACE_NEWER:-}" ]; then
      echo "::error::$APP_ID $BRANCH already has $current, which is newer than $VERSION. Nothing was changed."
      exit 1
    fi
    echo "::warning::Replacing $APP_ID $BRANCH $current with the older $VERSION."
  fi

  echo "Importing $APP_ID $VERSION into the $BRANCH branch"
  flatpak build-import-bundle "${SIGN[@]}" --no-update-summary --ref="$(ref "$APP_ID" "$BRANCH")" "$REPO" "$BUNDLE"
  VERSIONS["$APP_ID $BRANCH"]="$VERSION"

  if [ "$BRANCH" = master ]; then
    beta="${VERSIONS["$APP_ID beta"]:-}"
    if [ -z "$beta" ] || ! newer "$beta" "$VERSION" || { [ -n "${REPLACE_NEWER:-}" ] && [ "$beta" = "$current" ]; }; then
      echo "The beta branch gets $VERSION too (it had ${beta:-nothing})"
      flatpak build-commit-from "${SIGN[@]}" --no-update-summary --src-ref="$(ref "$APP_ID" master)" "$REPO" "$(ref "$APP_ID" beta)"
      VERSIONS["$APP_ID beta"]="$VERSION"
    else
      echo "The beta branch keeps $beta, which is newer than $VERSION"
    fi
  fi
fi

flatpak build-update-repo "${SIGN[@]}" \
  --title="ProfessorShroom" \
  --homepage=https://professorshroom.com/ \
  --default-branch=master \
  --prune --prune-depth=0 \
  "$REPO"
rm -rf "${REPO:?}/tmp/"*

: > "$SITE/branches.txt"
for key in "${!VERSIONS[@]}"; do
  app="${key% *}"
  branch="${key#* }"
  commit=$(ostree rev-parse --repo="$REPO" "$(ref "$app" "$branch")" 2>/dev/null || true)
  if [ -n "$commit" ]; then
    echo "$app $branch ${VERSIONS[$key]} $commit" >> "$SITE/branches.txt"
  fi
done
sort -o "$SITE/branches.txt" "$SITE/branches.txt"
cat "$SITE/branches.txt"

python3 "$HERE/scripts/site.py" "$SITE" "$URL" "$PUBKEY"
