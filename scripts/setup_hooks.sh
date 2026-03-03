#!/usr/bin/env bash
set -euo pipefail

# TRACE: ARCH-004
# TRACE: DEC-001

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

git config core.hooksPath .githooks
echo "Git hooks path set to .githooks/"
