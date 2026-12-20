#!/bin/bash

# usage: ./docker-winebuild.sh name winerepo branch
# example: ./docker-winebuild.sh lutris-GE https://github.com/GloriousEggroll/proton-wine Proton8-15
# build name output: builds/runners/wine/wine-lutris-GE-Proton8-15-x86_64.tar.xz

source "$(dirname "${BASH_SOURCE[0]}")/lib/container.env"

wine_dir="${BUILDBOT_SRC_DIR}/runners/wine"

if [[ ! -d builds ]]; then
	mkdir -p builds
fi
if [[ -z $(docker container list -a | grep "$BUILDBOT_CONTAINER") ]]; then
	docker create --interactive --name "$BUILDBOT_CONTAINER" --mount type=bind,source="$PWD"/builds,destination="$BUILDBOT_PUBLISH_DIR",readonly=false --mount type=bind,source="$PWD",destination="$BUILDBOT_SRC_DIR",readonly=false "$BUILDBOT_IMAGE"
fi

docker start "$BUILDBOT_CONTAINER"

# cleanup any old builds first
docker exec --user "$BUILDBOT_USER" "$BUILDBOT_CONTAINER" bash -c "rm -Rf ${wine_dir}/wine-src/"

# start build
docker exec --user "$BUILDBOT_USER" "$BUILDBOT_CONTAINER" bash -c "cd ${wine_dir} && ./build.sh --as $1 --version $3 --with $2 --branch $3"

docker stop "$BUILDBOT_CONTAINER"
