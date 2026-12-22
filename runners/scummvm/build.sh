# FluidSynth plays the MIDI music of games with the sound font ScummVM ships.
# Debian's package pulls in JACK and libinstpatch; ScummVM mixes the audio
# itself, so FluidSynth is built without any audio or MIDI driver.
FLUIDSYNTH_VERSION=2.6.4
FLUIDSYNTH_PREFIX=/usr/local
# Its release archives lack the libraries it builds with, and its test data is huge
FLUIDSYNTH_SUBMODULES="gcem signalsmith-audio-basics"

git clone --quiet --depth 1 --branch "v${FLUIDSYNTH_VERSION}" https://github.com/FluidSynth/fluidsynth.git
git -C fluidsynth submodule --quiet update --init --depth 1 $FLUIDSYNTH_SUBMODULES
cmake -S fluidsynth -B fluidsynth-build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$FLUIDSYNTH_PREFIX" \
    -DCMAKE_INSTALL_LIBDIR=lib \
    -Denable-jack=off \
    -Denable-alsa=off \
    -Denable-pulseaudio=off \
    -Denable-pipewire=off \
    -Denable-oss=off \
    -Denable-sdl2=off \
    -Denable-sdl3=off \
    -Denable-portaudio=off \
    -Denable-dbus=off \
    -Denable-ladspa=off \
    -Denable-libinstpatch=off \
    -Denable-readline=off \
    -Denable-systemd=off \
    -Denable-network=off
cmake --build fluidsynth-build
cmake --install fluidsynth-build
ldconfig

src_archive="scummvm-${RUNNER_VERSION}.tar.gz"
wget --no-verbose -O "$src_archive" "https://github.com/scummvm/scummvm/archive/refs/tags/v${RUNNER_VERSION}.tar.gz"
tar xzf "$src_archive"

cd "scummvm-${RUNNER_VERSION}"
./configure --prefix="$INSTALL_DIR" --enable-release --enable-fluidsynth
make
make install
