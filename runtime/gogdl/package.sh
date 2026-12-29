case "$COMPONENT_ARCH" in
    x86_64) binary="gogdl_linux_x86_64" ;;
    armv7) binary="gogdl_linux_arm64" ;;
    *)
        echo "No gogdl build for ${COMPONENT_ARCH}" >&2
        exit 1
        ;;
esac
wget --no-verbose "https://github.com/Heroic-Games-Launcher/heroic-gogdl/releases/download/${COMPONENT_TAG}/${binary}"
install -m 755 "$binary" "$PACKAGE_DIR/gogdl"
