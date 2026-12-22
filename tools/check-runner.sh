#!/bin/bash

# Checks the archive built for a runner in the platform container of its runtime:
# the executables are there and every binary finds its libraries.
#
# usage: tools/check-runner.sh runner

set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${root_dir}/lib/container.env"
source "${root_dir}/lib/runner.sh"

if [ $# -ne 1 ]; then
    echo "usage: $0 runner" >&2
    exit 1
fi
runner=$1
load_runner "$runner"

archive="${root_dir}/builds/runners/${runner}/$(runner_archive_name)"
if [ ! -f "$archive" ]; then
    echo "${archive} is not built" >&2
    exit 1
fi

platform_image=$(runtime_image "$RUNNER_RUNTIME" platform)
check_dir=$(mktemp -d)
trap 'rm -rf "$check_dir"' EXIT
tar -xf "$archive" -C "$check_dir"

echo "Checking $(basename "$archive") in ${platform_image}"
docker run --rm \
    --security-opt label=disable \
    --mount type=bind,source="${root_dir}/lib",destination="${RUNNER_BUILDBOT_DIR}/lib",readonly \
    --mount type=bind,source="${check_dir}/${runner}",destination="${RUNNER_WORK_DIR}/${runner}",readonly \
    "$platform_image" \
    "${RUNNER_BUILDBOT_DIR}/lib/runner-check.sh" "${RUNNER_WORK_DIR}/${runner}" $RUNNER_EXECUTABLES
