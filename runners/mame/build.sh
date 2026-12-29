# MAME tags its releases without the dot of the version: mame0289 for 0.289
tag="mame${RUNNER_VERSION//./}"
# Programs that come with MAME: disk image, ROM and laserdisc tools
tools="castool chdman floptool imgtool jedutil ldresample ldverify nltool nlwav pngcmp regrep romcmp split srcclean testkeys unidasm"
# Files MAME reads at run time; Lutris gives it their location in the runner
data_dirs="artwork bgfx ctrlr hash keymaps language plugins samples"

# From git and not from the release archive: MAME reads its revision from the
# repository, and reports "unknown" without it
git clone --quiet --depth 1 --branch "$tag" https://github.com/mamedev/mame.git mame-src

cd mame-src
# The runtimes have no Qt: the debugger uses MAME's own interface instead
make REGENIE=1 TOOLS=1 USE_QTDEBUG=0 PYTHON_EXECUTABLE=python3

mkdir -p "$INSTALL_DIR"
cp mame $tools "$INSTALL_DIR"
cp -a $data_dirs "$INSTALL_DIR"
cp -a "${RECIPE_DIR}/shaders" "$INSTALL_DIR"
cp COPYING "$INSTALL_DIR"
