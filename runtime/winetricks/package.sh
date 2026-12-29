archive="${COMPONENT_TAG}.tar.gz"
wget --no-verbose "https://github.com/Winetricks/winetricks/archive/refs/tags/${archive}"
tar xzf "$archive"
install -m 755 "winetricks-${COMPONENT_TAG}/src/winetricks" "$PACKAGE_DIR/winetricks"

# Winetricks is shipped with a zenity for the systems that have none. It is
# taken from the last archive it was built for, tools/winetricks/build.sh
# builds a new one.
zenity_archive="winetricks-20250413-x86_64.tar.xz"
wget --no-verbose "https://lutris.nyc3.cdn.digitaloceanspaces.com/tools/winetricks/${zenity_archive}"
tar xJf "$zenity_archive" --strip-components=1 -C "$PACKAGE_DIR" winetricks/zenity winetricks/zenity.ui
