# Upstream archives have no folder at their root
archive="dxvk-nvapi-${COMPONENT_TAG}.tar.gz"
wget --no-verbose "https://github.com/jp7677/dxvk-nvapi/releases/download/${COMPONENT_TAG}/${archive}"
tar xzf "$archive" -C "$PACKAGE_DIR"
