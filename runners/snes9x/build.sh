git clone --depth 1 --branch "$RUNNER_VERSION" --recursive --shallow-submodules \
    https://github.com/snes9xgit/snes9x.git snes9x-src

mkdir snes9x-cmake-build
cd snes9x-cmake-build
cmake -DCMAKE_INSTALL_PREFIX="$INSTALL_DIR" -DCMAKE_BUILD_TYPE=Release -DUSE_XV=OFF ../snes9x-src/gtk
make
make install
