#!/bin/bash

# Makes Lutris archives of the cores libretro releases with the version of
# RetroArch the libretro recipe builds, one archive for each core, then checks
# that every core finds its libraries in the runtime RetroArch is built for.
# The cores are the builds of libretro, which run in the runtime as they are.
#
# usage:  tools/package-libretro-cores.sh
# output: builds/runners/libretro/cores/libretro-<core>-<version>-<runtime>-<arch>.tar.xz
#         with a .json description next to each, and one .log for all of them
#
# tools/upload-runner.py --cores libretro uploads them.

set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${root_dir}/lib/container.env"
source "${root_dir}/lib/runner.sh"

load_runner "$LIBRETRO_RUNNER"

sdk_image=$(runtime_image "$RUNNER_RUNTIME" sdk)
platform_image=$(runtime_image "$RUNNER_RUNTIME" platform)
builds_dir="${root_dir}/builds"
publish_subdir="runners/${RUNNER_NAME}/${LIBRETRO_CORES_DIR}"
publish_dir="${builds_dir}/${publish_subdir}"
log_file="${publish_dir}/${RUNNER_NAME}-cores-${RUNNER_VERSION}-${RUNNER_RUNTIME}.log"
mkdir -p "${builds_dir}/cache" "$publish_dir"
cores_dir=$(mktemp -d "${builds_dir}/cache/libretro-cores.XXXXXX")
trap 'rm -rf "$cores_dir"' EXIT

echo "Packaging the cores of RetroArch ${RUNNER_VERSION} in ${sdk_image}, log in ${log_file}"
docker run --rm \
    --security-opt label=disable \
    --network "$RUNNER_BUILD_NETWORK" \
    --mount type=bind,source="${root_dir}",destination="${RUNNER_BUILDBOT_DIR}",readonly \
    --mount type=bind,source="${builds_dir}",destination="${BUILDBOT_PUBLISH_DIR}" \
    "$sdk_image" \
    "${RUNNER_BUILDBOT_DIR}/lib/libretro-cores.sh" \
    "${BUILDBOT_PUBLISH_DIR}/cache/$(basename "$cores_dir")" \
    "${BUILDBOT_PUBLISH_DIR}/${publish_subdir}" \
    2>&1 | tee "$log_file"

echo "Checking the cores in ${platform_image}"
docker run --rm \
    --security-opt label=disable \
    --mount type=bind,source="${root_dir}/lib",destination="${RUNNER_BUILDBOT_DIR}/lib",readonly \
    --mount type=bind,source="${cores_dir}",destination="${RUNNER_WORK_DIR}/${LIBRETRO_CORES_DIR}",readonly \
    "$platform_image" \
    "${RUNNER_BUILDBOT_DIR}/lib/runner-check.sh" "${RUNNER_WORK_DIR}/${LIBRETRO_CORES_DIR}" \
    2>&1 | tee -a "$log_file"
