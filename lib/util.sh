function clone {
    local repo_url=$1
    local source_dir=$2
    local recurse=$3
    local tag=$4
    local branch="master"

    if [ "$recurse" ]; then
        recurse="--recursive"
    else
        recurse=""
    fi
    if [ -d ${source_dir} ]; then
        echo "Updating sources"
        cd ${source_dir}
        git checkout $branch
        git clean -dfx
        git reset --hard
        git pull origin $branch
        cd ..
    else
        echo "Cloning sources"
        git clone ${recurse} ${repo_url} ${source_dir}
    fi
    if [ "$tag" ]; then
        cd ${source_dir}
        git checkout ${tag}
        cd ..
    fi
}

function install_deps {
    echo "Installing $@"
    sudo DEBIAN_FRONTEND=noninteractive /usr/bin/apt-get install -y --yes $@
}

function publish {
    # Copy a build artifact to the publish dir. The artifact, and any folder
    # created on the way, get the owner of the nearest existing folder, so that
    # builds running as root in a container don't leave root owned files on
    # the host.
    local artifact=$1
    local publish_dir=$2
    local owner_ref=$publish_dir
    local created=()

    while [ ! -e "$owner_ref" ]; do
        created+=("$owner_ref")
        owner_ref=$(dirname "$owner_ref")
    done

    mkdir -p "$publish_dir"
    cp "$artifact" "$publish_dir"
    chown --reference="$owner_ref" "${created[@]}" "${publish_dir%/}/$(basename "$artifact")"
}
