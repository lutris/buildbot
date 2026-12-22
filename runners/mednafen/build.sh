src_archive="mednafen-${RUNNER_VERSION}.tar.xz"
wget --no-verbose "https://mednafen.github.io/releases/files/${src_archive}"
tar xJf "$src_archive"

cd mednafen
./configure --prefix="$INSTALL_DIR"
make
make install
