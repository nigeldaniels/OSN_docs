#!/usr/bin/env bash
# Render only. A missing or malformed pin must fail before kubectl receives YAML.
set -euo pipefail

if [[ ! ${DOCS_REVISION:-} =~ ^[0-9a-f]{40}$ ]]; then
  echo 'Set DOCS_REVISION to the reviewed 40-character Git commit.' >&2
  exit 1
fi
if [[ ! ${DOCS_DIGEST:-} =~ ^sha256:[0-9a-f]{64}$ ]]; then
  echo 'Set DOCS_DIGEST to the registry digest from the docs workflow.' >&2
  exit 1
fi
if [[ -n ${DOCS_PULL_SECRET:-} && ! $DOCS_PULL_SECRET =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$ ]]; then
  echo 'Use a Kubernetes label name for DOCS_PULL_SECRET or leave it unset.' >&2
  exit 1
fi

cd "$(dirname "$0")"
envsubst '${DOCS_REVISION} ${DOCS_DIGEST} ${DOCS_PULL_SECRET}' < application.yaml.in
