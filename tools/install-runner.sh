#!/bin/bash

# Installs the archive built for a runner into the local Lutris, the way Lutris
# installs it from lutris.net, to test a build before uploading it. The build
# goes in its own <version>-<arch> folder next to any existing install of the
# runner, which is left alone; delete that folder to go back.
#
# usage: tools/install-runner.sh runner
#
# Set LUTRIS_RUNNER_DIR if the runners aren't in ~/.local/share/lutris/runners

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

runner_dir="${LUTRIS_RUNNER_DIR:-${HOME}/.local/share/lutris/runners}"
version_dir="${runner_dir}/${RUNNER_FOLDER}/${RUNNER_VERSION}-$(runner_arch)"
if [ -e "$version_dir" ]; then
    echo "${version_dir} already exists, delete it first to install the build again" >&2
    exit 1
fi

mkdir -p "$version_dir"
tar -xf "$archive" -C "$version_dir" --strip-components=1
echo "Installed ${runner} ${RUNNER_VERSION} in ${version_dir}"
echo "Lutris runs it in the Steam Linux Runtime 4 unless told otherwise; this build is"
echo "made for ${RUNNER_RUNTIME}, select it in the Runtime option of the runner if it differs."
