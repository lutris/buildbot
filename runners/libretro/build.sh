# RetroArch, the frontend of the libretro runner. The cores are not part of the
# build: Lutris installs them one at a time, outside of the folder of the build.

# The files RetroArch reads at run time have their own repositories, tagged when
# they change and not at every RetroArch release: these are the tags that go
# with RUNNER_VERSION
assets_tag="v1.22.0"
autoconfig_tag="v1.22.0"
database_tag="v1.22.1"
# Menu themes left out for the size of the download, along with what other
# platforms use
unused_assets="switch nxrgui ctr wallpapers xmb/automatic xmb/dot-art xmb/retrosystem xmb/systematic"

function clone_tag {
    git clone --quiet --depth 1 --config advice.detachedHead=false --branch "$2" "https://github.com/libretro/$1.git"
}

clone_tag RetroArch "v${RUNNER_VERSION}"
clone_tag retroarch-assets "$assets_tag"
clone_tag retroarch-joypad-autoconfig "$autoconfig_tag"
clone_tag libretro-database "$database_tag"

cd RetroArch
# The runtimes have no Qt (the desktop menu) and no FFmpeg (recording and the
# movie player); MIDI goes through ALSA, so JACK isn't needed
./configure --disable-qt --disable-ffmpeg --disable-jack
make

mkdir -p "$INSTALL_DIR"
cp retroarch COPYING "$INSTALL_DIR"
cd ..

# Lutris points RetroArch to these folders of the build
make -C retroarch-assets install DESTDIR="$INSTALL_DIR" INSTALLDIR=/assets
for unused in $unused_assets; do
    rm -r "${INSTALL_DIR}/assets/${unused}"
done
make -C retroarch-joypad-autoconfig install DESTDIR="$INSTALL_DIR" INSTALLDIR=/autoconfig DOC_DIR=/autoconfig
make -C libretro-database install DESTDIR="$INSTALL_DIR" INSTALLDIR=/database
