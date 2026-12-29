# shellcheck shell=bash
# Functions shared by the runner build tools, on the host and in the build container.
# Source lib/container.env first.

# Runners state the runtime they are built for with the names the Lutris API
# uses; this gives the name of the matching Steam Linux Runtime image.
function runtime_image_name {
    case "$1" in
        steamrt3) echo "sniper" ;;
        steamrt4) echo "steamrt4" ;;
        *)
            echo "Unknown runtime '$1', expected steamrt3 or steamrt4" >&2
            return 1
            ;;
    esac
}

function runtime_image {
    local runtime=$1
    local flavor=$2
    local name
    name=$(runtime_image_name "$runtime") || return 1
    echo "${STEAMRT_REGISTRY}/${name}/${flavor}:${STEAMRT_IMAGE_TAG}"
}

function load_runner {
    # Read the recipe of a runner; root_dir is the buildbot checkout
    local runner=$1
    local recipe="${root_dir}/runners/${runner}/runner.env"
    if [ ! -f "$recipe" ]; then
        echo "No recipe for '${runner}': ${recipe} is missing" >&2
        return 1
    fi
    RUNNER_BUILD_DEPS=""
    # The folder Lutris keeps the runner in, when it isn't named like the runner
    RUNNER_FOLDER=$runner
    source "$recipe"
    for setting in RUNNER_VERSION RUNNER_RUNTIME RUNNER_EXECUTABLES RUNNER_UPSTREAM; do
        if [ -z "${!setting}" ]; then
            echo "${recipe} doesn't set ${setting}" >&2
            return 1
        fi
    done
    RUNNER_NAME=$runner
}

function runner_arch {
    # Architecture names as the Lutris API spells them
    case "$(uname -m)" in
        i?86) echo "i386" ;;
        *) uname -m ;;
    esac
}

function runner_archive_name {
    # The runtime is part of the name: host builds of the same version stay
    # online for older Lutris clients, and must not be overwritten.
    echo "${RUNNER_NAME}-${RUNNER_VERSION}-${RUNNER_RUNTIME}-$(runner_arch).${RUNNER_ARCHIVE_EXT}"
}
