# Upstream archives are compressed with zstd, which Lutris can't extract
archive="vkd3d-proton-${COMPONENT_VERSION}.tar.zst"
wget --no-verbose "https://github.com/HansKristian-Work/vkd3d-proton/releases/download/${COMPONENT_TAG}/${archive}"
tar --zstd -xf "$archive" --strip-components=1 -C "$PACKAGE_DIR"
