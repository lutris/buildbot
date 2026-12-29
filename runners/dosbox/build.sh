# The DOSBox Staging project publishes a Linux build that has its libraries
# linked in, FluidSynth and the MT-32 emulation included: it is repackaged as
# it is. The name of its top folder ends with a commit hash.
archive="dosbox-staging-linux-x86_64-v${RUNNER_VERSION}.tar.xz"
wget --no-verbose "https://github.com/dosbox-staging/dosbox-staging/releases/download/v${RUNNER_VERSION}/${archive}"

mkdir -p "$INSTALL_DIR"
tar xJf "$archive" -C "$INSTALL_DIR" --strip-components=1
