#!/bin/bash

# Makes an archive of each core of the libretro release that goes with the
# version of RetroArch the libretro recipe builds. This runs inside the SDK
# container of the runtime; use tools/package-libretro-cores.sh to start it.

set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${root_dir}/lib/container.env"
source "${root_dir}/lib/util.sh"
source "${root_dir}/lib/runner.sh"

# Where the cores are left as they come, to be checked in the runtime
cores_dir=$1
publish_dir=$2

load_runner "$LIBRETRO_RUNNER"

echo "== Fetching the cores of RetroArch ${RUNNER_VERSION}"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends 7zip
mkdir -p "$RUNNER_WORK_DIR"
cd "$RUNNER_WORK_DIR"
wget --no-verbose -O cores.7z "$LIBRETRO_CORES_URL"
# Without the folders they are in
7z e -bso0 -bsp0 -o"$cores_dir" cores.7z "*${LIBRETRO_CORE_SUFFIX}" -r

echo "== Packaging"
# Cores are libraries of RetroArch: nothing to launch, nothing to bundle
no_libraries=$(mktemp)
core_count=0
for core_path in "$cores_dir"/*"$LIBRETRO_CORE_SUFFIX"; do
    core_file=$(basename "$core_path")
    core=${core_file%"$LIBRETRO_CORE_SUFFIX"}
    # Lutris extracts the cores into the folder RetroArch loads them from. On
    # lutris.net a core is a version of the runner, named after the core;
    # RUNNER_VERSION is in the name of the archive to tell the releases apart.
    archive="${RUNNER_NAME}-${core}-${RUNNER_VERSION}-${RUNNER_RUNTIME}-$(runner_arch).${RUNNER_ARCHIVE_EXT}"
    XZ_OPT=--threads=0 tar -cJf "$archive" --owner=0 --group=0 -C "$cores_dir" "$core_file"
    python3 "${root_dir}/lib/runner_metadata.py" write \
        --archive "$archive" \
        --runner "$RUNNER_NAME" \
        --version "$core" \
        --architecture "$(runner_arch)" \
        --runtime "$RUNNER_RUNTIME" \
        --upstream "$LIBRETRO_CORES_URL" \
        --bundled-libraries "$no_libraries"
    publish "$archive" "$publish_dir"
    publish "${archive}.json" "$publish_dir"
    rm "$archive" "${archive}.json"
    core_count=$((core_count + 1))
done
echo "== Packaged ${core_count} cores in ${publish_dir}"
