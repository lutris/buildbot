cp -a ../../lib .
mkdir -p build
chcon -Rt svirt_sandbox_file_t build
docker build -t pcsx2build .
rm -rf ./lib
docker run \
    --rm -it --name pcsx2 \
    --mount type=bind,source="$(pwd)/build",target=/build/artifacts \
    pcsx2build
