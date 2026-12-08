#!/usr/bin/env bash
# Run every gate in the toolchain the manifest declares.
#
# This is the single definition of "the gates" for CI: the release workflow's verify job
# and the pull-request `build` check both call it, so a gate cannot exist in one and be
# missing from the other. `make check` remains the source of what runs; this wrapper
# only prepares the environment and names the shell.
set -euo pipefail

cd "$(dirname "$0")/../.."

"$(dirname "$0")/prepare-guix.sh"

# The manifest reads pnpm out of the organisation's channel, so the channel has to
# be on disk before `guix shell` can resolve `(astra packages pnpm)`. Both scripts
# are idempotent: the second call in a job costs a stat.
"$(dirname "$0")/fetch-channel.sh"

exec guix shell -L .guix -L .guix/channel -m .guix/manifest.scm -- make check
