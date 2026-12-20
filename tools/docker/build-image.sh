#!/bin/bash

# Builds the buildbot docker image used by the Makefile and docker-winebuild.sh
# (for example when we want to change the buildbot container host distro).
# Image name, base distro and build user are set in lib/container.env

set -e

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "${root_dir}/lib/container.env"

setup_container="${BUILDBOT_CONTAINER}-setup"
setup_script="setup-buildbot.sh"

docker pull "$BUILDBOT_BASE_IMAGE"
docker create --interactive --name "$setup_container" "$BUILDBOT_BASE_IMAGE"
docker start "$setup_container"
docker cp "${root_dir}/${setup_script}" "${setup_container}:/"
docker exec "$setup_container" bash -c "/${setup_script} ${BUILDBOT_USER} $(id -u)"
docker exec "$setup_container" bash -c "rm /${setup_script}"
docker stop "$setup_container"

docker commit "$setup_container" "$BUILDBOT_IMAGE"
docker rm "$setup_container"
