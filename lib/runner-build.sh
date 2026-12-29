#!/bin/bash

# Builds and packages a runner. This runs inside the SDK container of the
# runtime the runner targets; use tools/build-runner.sh to start it.

set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${root_dir}/lib/container.env"
source "${root_dir}/lib/util.sh"
source "${root_dir}/lib/runner.sh"

runner=$1
platform_libraries=$2
publish_dir=$3

load_runner "$runner"

export RUNNER_NAME RUNNER_VERSION
export WORK_DIR="${RUNNER_WORK_DIR}"
export INSTALL_DIR="${RUNNER_WORK_DIR}/${RUNNER_NAME}"
# Where the recipe keeps the files it adds to the runner
export RECIPE_DIR="${root_dir}/runners/${runner}"
export MAKEFLAGS="-j$(nproc)"

echo "== Building ${RUNNER_NAME} ${RUNNER_VERSION} for ${RUNNER_RUNTIME} ($(runner_arch))"
# The sources are kept apart from the runner being assembled in INSTALL_DIR
source_dir="${WORK_DIR}/src"
mkdir -p "$source_dir"

echo "== Installing build dependencies"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends patchelf $RUNNER_BUILD_DEPS

echo "== Running the build script"
cd "$source_dir"
bash -euo pipefail "${root_dir}/runners/${runner}/build.sh"

for executable in $RUNNER_EXECUTABLES; do
    if [ ! -x "${INSTALL_DIR}/${executable}" ]; then
        echo "The build did not produce the executable ${executable}" >&2
        exit 1
    fi
done

echo "== Bundling the libraries the runtime doesn't provide"
bundled_libraries="${WORK_DIR}/bundled-libraries.txt"
python3 "${root_dir}/lib/bundle_libs.py" "$INSTALL_DIR" "$RUNNER_LIB_DIR" "$platform_libraries" > "$bundled_libraries"

echo "== Packaging"
# Once the files are final: stripping and bundling libraries changes them
python3 "${root_dir}/lib/runner_file_list.py" "$INSTALL_DIR"
archive="$(runner_archive_name)"
cd "$WORK_DIR"
tar -cJf "$archive" "$RUNNER_NAME"
python3 "${root_dir}/lib/runner_metadata.py" write \
    --archive "$archive" \
    --runner "$RUNNER_NAME" \
    --version "$RUNNER_VERSION" \
    --architecture "$(runner_arch)" \
    --runtime "$RUNNER_RUNTIME" \
    --upstream "$RUNNER_UPSTREAM" \
    --bundled-libraries "$bundled_libraries" \
    $RUNNER_EXECUTABLES
publish "$archive" "$publish_dir"
publish "${archive}.json" "$publish_dir"
echo "== Built ${publish_dir}/${archive}"
