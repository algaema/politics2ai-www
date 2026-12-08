#!/usr/bin/env bash
# Argo CD reads rendered manifests from the "deploy" branch, so main can stay protected.
#   deploy-branch.sh lab <image@sha256:...>   render deploy/base with this image into lab/
#   deploy-branch.sh prod                     copy lab/ to prod/
set -euo pipefail
env=$1
out=$(mktemp -d)
if [ "$env" = lab ]; then
  [[ $2 =~ ^ghcr\.io/algaema/politics2ai-www@sha256:[0-9a-f]{64}$ ]] || { echo "bad image: $2" >&2; exit 1; }
  kubectl kustomize deploy/base | sed -E "s#image: ghcr\.io/algaema/politics2ai-www.*#image: $2#" > "$out/manifests.yaml"
  grep -q "image: $2" "$out/manifests.yaml"
fi
msg="$env: $(git rev-parse --short HEAD)"
tree=$(mktemp -d)
if git fetch -q origin deploy 2>/dev/null; then
  git worktree add -q -B deploy "$tree" FETCH_HEAD
else
  git worktree add -q --orphan -b deploy "$tree"
fi
cd "$tree"
mkdir -p "$env"
if [ "$env" = lab ]; then
  cp "$out/manifests.yaml" lab/
else
  cp lab/manifests.yaml prod/
  msg="prod: promote $(git log -1 --format=%s -- lab)"
fi
git add -A
if git diff --cached --quiet; then echo "no change"; exit 0; fi
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' commit -qm "$msg"
git push -q origin deploy
git show --stat --format=%s HEAD
