# What FS-UAE needs at run time: it looks for fs-uae.dat next to its executable
# and for its translations and other data in the share folder beside it
runner_files="fs-uae fs-uae.dat fs-uae-device-helper share licenses README"

src_archive="fs-uae-${RUNNER_VERSION}.tar.xz"
wget --no-verbose "https://github.com/FrodeSolheim/fs-uae/releases/download/v${RUNNER_VERSION}/${src_archive}"
tar xJf "$src_archive"

cd "fs-uae-${RUNNER_VERSION}"
./configure
make

mkdir -p "$INSTALL_DIR"
cp -a $runner_files "$INSTALL_DIR"
