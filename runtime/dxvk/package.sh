archive="dxvk-${COMPONENT_VERSION}.tar.gz"
wget --no-verbose "https://github.com/doitsujin/dxvk/releases/download/${COMPONENT_TAG}/${archive}"
tar xzf "$archive" --strip-components=1 -C "$PACKAGE_DIR"
