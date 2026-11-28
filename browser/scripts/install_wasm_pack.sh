#!/usr/bin/env bash
# Install the LATEST wasm-pack into ~/.local/bin (official GitHub binaries).
#
# Why not `cargo install wasm-pack`: it compiles for minutes on every CI
# job; the official release tarballs are prebuilt for all our targets.
# Why not pin: same policy as install_binaryen.sh — always latest, fix
# forward on a real break (dependency-upgrade spec).
#
# Usage: browser/scripts/install_wasm_pack.sh
# In CI, the install dir is also appended to $GITHUB_PATH when present.
set -euo pipefail

say() { echo "[install_wasm_pack] $*"; }

say "querying latest release tag..."
# Unauthenticated api.github.com is rate-limited to 60 req/h per IP —
# GitHub-hosted runners share IPs, so parallel jobs hit 403. In CI,
# export GITHUB_TOKEN (the workflow's built-in token, 5000 req/h) on
# the step that runs this script.
if [ -n "${GITHUB_TOKEN:-}" ]; then
  tag=$(curl -fsSL -H "Authorization: Bearer $GITHUB_TOKEN" \
    https://api.github.com/repos/wasm-bindgen/wasm-pack/releases/latest \
    | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)
else
  tag=$(curl -fsSL https://api.github.com/repos/wasm-bindgen/wasm-pack/releases/latest \
    | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1)
fi
say "latest tag: ${tag}"
os=$(uname -s)
arch=$(uname -m)
case "$os:$arch" in
  Linux:x86_64) plat="x86_64-unknown-linux-musl" ;;
  Linux:aarch64) plat="aarch64-unknown-linux-musl" ;;
  Darwin:x86_64) plat="x86_64-apple-darwin" ;;
  Darwin:arm64) plat="aarch64-apple-darwin" ;;
  MINGW*:x86_64|MSYS*:x86_64) plat="x86_64-pc-windows-msvc" ;;
  *) echo "unsupported platform: $os/$arch" >&2; exit 1 ;;
esac
url="https://github.com/wasm-bindgen/wasm-pack/releases/download/${tag}/wasm-pack-${tag}-${plat}.tar.gz"

say "downloading ${url}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fL --retry 3 --retry-all-errors --progress-bar -o "$tmp/wasm-pack.tar.gz" "$url"
say "download done ($(du -h "$tmp/wasm-pack.tar.gz" | cut -f1)), extracting..."
tar xzf "$tmp/wasm-pack.tar.gz" -C "$tmp"

bindir="$HOME/.local/bin"
mkdir -p "$bindir"
say "installing to ${bindir}..."
# Make the freshly installed binary visible to *this* shell too: CI's
# GITHUB_PATH only applies to later steps, and Windows runners do not
# have ~/.local/bin on PATH by default.
export PATH="$bindir:$PATH"
# Windows ships wasm-pack.exe; cp keeps the name as-is on other platforms.
cp "$tmp/wasm-pack-${tag}-${plat}/"wasm-pack* "$bindir/"
chmod +x "$bindir"/wasm-pack*
say "installed wasm-pack ${tag} (${plat}) -> $bindir"
"$bindir/wasm-pack" --version || "$bindir/wasm-pack.exe" --version

if [ -n "${GITHUB_PATH:-}" ]; then
  # GITHUB_PATH is consumed by later steps running in the *default*
  # Windows shell (pwsh), which cannot resolve MSYS paths like
  # /c/Users/... — convert to native form (cygpath exists only on
  # Windows; elsewhere it is a no-op passthrough).
  npath() { command -v cygpath >/dev/null 2>&1 && cygpath -w "$1" || echo "$1"; }
  echo "$(npath "$bindir")" >> "$GITHUB_PATH"
fi
