#!/usr/bin/env bash
# Synthetic CI qualification only; no published binaries or runtime toolchain.
set -euo pipefail
if [[ $# != 2 || "$(uname -m)" != x86_64 || "$(uname -s)" != Linux ]]; then
    echo 'Expected Linux x86-64, build context and evidence directory' >&2
    exit 1
fi
context="$(realpath "$1")"
evidence="$(realpath "$2")"
work="$(mktemp -d)"
# Go deliberately makes extracted module cache directories read-only.
# Restore owner write permission only in this isolated cache, after compilation.
cleanup() {
    local status=$?
    trap - EXIT
    if [[ -d "$work/modules" ]]; then
        chmod -R u+w "$work/modules" || exit 1
    fi
    cd /
    rm -rf -- "$work" || exit 1
    exit "$status"
}
trap cleanup EXIT
commit=29b939aa5bd4dc588af765b8248f6e39150d2565
go_sha=174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91
curl --fail --show-error --silent --location --proto '=https' --proto-redir '=https' --max-time 180 https://go.dev/dl/go1.27.5.linux-amd64.tar.gz -o "$work/go.tar.gz"
printf '%s  %s\n' "$go_sha" "$work/go.tar.gz" | sha256sum --check
tar -xzf "$work/go.tar.gz" -C "$work"
git init --quiet "$work/source"
git -C "$work/source" fetch --no-tags --depth 1 https://github.com/tianon/gosu.git "$commit"
git -C "$work/source" checkout --quiet --detach FETCH_HEAD
test "$(git -C "$work/source" rev-parse HEAD)" = "$commit"
export GOTOOLCHAIN=local GOWORK=off GOENV=off CGO_ENABLED=0 GOOS=linux GOARCH=amd64
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org GOPRIVATE='' GONOSUMDB='' GONOPROXY=''
export GOMODCACHE="$work/modules" GOCACHE="$work/cache"
go="$work/go/bin/go"
test "$("$go" version)" = 'go version go1.27.5 linux/amd64'
cd "$work/source"
"$go" mod download
"$go" mod verify
git diff --exit-code -- go.mod go.sum
GOPROXY=off "$go" build -mod=readonly -trimpath -buildvcs=true -o "$context/gosu" .
git diff --exit-code -- go.mod go.sum
"$go" version -m "$context/gosu" | tee "$evidence/gosu-build-info.txt"
grep -F 'go1.27.5' "$evidence/gosu-build-info.txt"
grep -F "vcs.revision=$commit" "$evidence/gosu-build-info.txt"
grep -F 'vcs.modified=false' "$evidence/gosu-build-info.txt"
sha256sum "$context/gosu" | awk '{print $1}' > "$evidence/gosu-sha256.txt"
printf 'source_commit=%s\ngo_archive_sha256=%s\n' "$commit" "$go_sha" > "$evidence/gosu-source.txt"
