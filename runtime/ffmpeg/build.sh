#!/bin/bash

# Builds the FFmpeg libraries Wine uses for media playback (winedmo).
# The configuration is the one Proton uses, so the libraries only depend on
# what the Steam Linux Runtime provides.
#
# usage: ./build.sh [--version ffmpeg_tag]
# output: build/ (headers, libraries and pkg-config files)

set -e

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${root_dir}"

repo_url="https://github.com/FFmpeg/FFmpeg.git"
version="n8.1.4"
source_dir="${root_dir}/ffmpeg-src"
build_dir="${root_dir}/build"
version_file="${build_dir}/VERSION"

params=$(getopt -n "$0" -o v: --long version: -- "$@")
eval set -- "$params"
while true; do
	case "$1" in
	-v | --version)
		version=$2
		shift 2
		;;
	*)
		shift
		break
		;;
	esac
done

echo "Building FFmpeg ${version}"
rm -rf "${source_dir}" "${build_dir}"
git clone --depth 1 --branch "${version}" "${repo_url}" "${source_dir}"

cd "${source_dir}"
./configure \
	--prefix="${build_dir}" \
	--enable-shared \
	--disable-static \
	--disable-everything \
	--disable-programs \
	--disable-doc \
	--disable-inline-asm \
	--enable-lzma \
	--enable-bzlib \
	--enable-gnutls \
	--enable-libdav1d \
	--enable-demuxers \
	--enable-protocol=https \
	--enable-protocol=crypto \
	--enable-protocol=rtmp \
	--enable-protocol=rtmps \
	--enable-decoders \
	--enable-encoders \
	--enable-bsfs \
	--disable-decoder=vvc
make -s -j"$(nproc)"
make -s install

echo "${version}" > "${version_file}"
echo "FFmpeg ${version} installed in ${build_dir}"
