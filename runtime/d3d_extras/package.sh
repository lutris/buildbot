archive="${COMPONENT_TAG}.tar.gz"
wget --no-verbose "https://github.com/lutris/d3d_extras/archive/refs/tags/${archive}"
tar xzf "$archive" --strip-components=1 -C "$PACKAGE_DIR"
