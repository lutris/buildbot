#!/bin/bash

# Builds a runner in the SDK container of the Steam Linux Runtime it targets,
# then checks the result in the platform container of that runtime.
#
# usage:   tools/build-runner.sh runner
# example: tools/build-runner.sh mednafen
# output:  builds/runners/mednafen/mednafen-<version>-<runtime>-<arch>.tar.xz
#          and a .json description and a .log next to it
#
# The recipe is in runners/<runner>: runner.env states the version, the runtime
# and the executables, build.sh compiles the sources into $INSTALL_DIR.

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

sdk_image=$(runtime_image "$RUNNER_RUNTIME" sdk)
platform_image=$(runtime_image "$RUNNER_RUNTIME" platform)
builds_dir="${root_dir}/builds"
cache_dir="${builds_dir}/cache"
publish_dir="${builds_dir}/runners/${runner}"
platform_libraries="${RUNNER_RUNTIME}-platform-libraries.txt"
archive="$(runner_archive_name)"
log_file="${publish_dir}/${archive}.log"

mkdir -p "$cache_dir" "$publish_dir"

echo "Listing the libraries of ${platform_image}"
# Every library file counts, not only the ones in the loader's cache: some are
# private to another library, which finds them on its own.
docker run --rm "$platform_image" \
    sh -c 'find -L "/lib/$(uname -m)-linux-gnu" "/usr/lib/$(uname -m)-linux-gnu" -name "*.so*" -printf "%f\n"' | sort -u > "${cache_dir}/${platform_libraries}"

echo "Building ${runner} ${RUNNER_VERSION} in ${sdk_image}, log in ${log_file}"
docker run --rm \
    --security-opt label=disable \
    --network "$RUNNER_BUILD_NETWORK" \
    --mount type=bind,source="${root_dir}",destination="${RUNNER_BUILDBOT_DIR}",readonly \
    --mount type=bind,source="${builds_dir}",destination="${BUILDBOT_PUBLISH_DIR}" \
    "$sdk_image" \
    "${RUNNER_BUILDBOT_DIR}/lib/runner-build.sh" \
    "$runner" \
    "${BUILDBOT_PUBLISH_DIR}/cache/${platform_libraries}" \
    "${BUILDBOT_PUBLISH_DIR}/runners/${runner}" \
    2>&1 | tee "$log_file"

"${root_dir}/tools/check-runner.sh" "$runner"
