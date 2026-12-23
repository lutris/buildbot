# The components are cloned side by side: each one finds the API headers of the core there
components="core ui-console audio-sdl input-sdl rsp-hle video-rice video-glide64mk2"
# Everything goes in one folder, like in the bundles of the Mupen64Plus project;
# Lutris gives the core library, the plugins and the data files of that folder to the emulator.
install_dirs="BINDIR= LIBDIR= PLUGINDIR= SHAREDIR= MANDIR=man APPSDIR=applications ICONSDIR=icons INCDIR=api LDCONFIG=true"

for component in $components; do
    git clone --depth 1 --branch "$RUNNER_VERSION" "https://github.com/mupen64plus/mupen64plus-${component}.git"
    make -C "mupen64plus-${component}/projects/unix" all
    make -C "mupen64plus-${component}/projects/unix" install $install_dirs DESTDIR="${INSTALL_DIR}/"
done
