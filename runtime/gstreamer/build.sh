#!/bin/bash

# Builds the GStreamer libraries and plugins vanilla Wine and Wine Staging use
# for media playback (winegstreamer). The plugin selection follows Proton's,
# plus the libav and ASF plugins so codecs are decoded by our own FFmpeg build.
# Everything else these libraries need is provided by the Steam Linux Runtime.
#
# usage: ./build.sh [--version gstreamer_tag]
# output: build/ (headers, libraries, plugins and pkg-config files)
#
# FFmpeg has to be built first, see ../ffmpeg/build.sh

set -e

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${root_dir}"

repo_url="https://gitlab.freedesktop.org/gstreamer/gstreamer.git"
version="1.28.10"
source_dir="${root_dir}/gstreamer-src"
meson_dir="${source_dir}/builddir"
build_dir="${root_dir}/build"
version_file="${build_dir}/VERSION"
ffmpeg_path="$(readlink -f "${root_dir}/../ffmpeg/build")"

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

if [ ! -f "${ffmpeg_path}/VERSION" ]; then
	echo "FFmpeg not found in ${ffmpeg_path}, build it first"
	exit 2
fi

echo "Building GStreamer ${version} with FFmpeg $(cat "${ffmpeg_path}/VERSION")"
rm -rf "${source_dir}" "${build_dir}"
git clone --depth 1 --branch "${version}" "${repo_url}" "${source_dir}"

PKG_CONFIG_PATH="${ffmpeg_path}/lib/pkgconfig" \
LD_LIBRARY_PATH="${ffmpeg_path}/lib" \
meson setup "${meson_dir}" "${source_dir}" \
	--prefix="${build_dir}" \
	--libdir=lib \
	--buildtype=release \
	--force-fallback-for=orc \
	-Dauto_features=disabled \
	-Dorc=enabled \
	-Dbase=enabled \
	-Dgood=enabled \
	-Dbad=enabled \
	-Dugly=enabled \
	-Dlibav=enabled \
	-Dgstreamer:check=enabled \
	-Dgst-plugins-base:adder=enabled \
	-Dgst-plugins-base:app=enabled \
	-Dgst-plugins-base:audioconvert=enabled \
	-Dgst-plugins-base:audioresample=enabled \
	-Dgst-plugins-base:ogg=enabled \
	-Dgst-plugins-base:opus=enabled \
	-Dgst-plugins-base:pbtypes=enabled \
	-Dgst-plugins-base:playback=enabled \
	-Dgst-plugins-base:theora=enabled \
	-Dgst-plugins-base:typefind=enabled \
	-Dgst-plugins-base:videoconvertscale=enabled \
	-Dgst-plugins-base:vorbis=enabled \
	-Dgst-plugins-base:x11=enabled \
	-Dgst-plugins-base:gl=enabled \
	-Dgst-plugins-base:gl-graphene=enabled \
	-Dgst-plugins-base:gl_platform=glx,egl \
	-Dgst-plugins-good:apetag=enabled \
	-Dgst-plugins-good:audioparsers=enabled \
	-Dgst-plugins-good:autodetect=enabled \
	-Dgst-plugins-good:avi=enabled \
	-Dgst-plugins-good:debugutils=enabled \
	-Dgst-plugins-good:deinterlace=enabled \
	-Dgst-plugins-good:icydemux=enabled \
	-Dgst-plugins-good:id3demux=enabled \
	-Dgst-plugins-good:isomp4=enabled \
	-Dgst-plugins-good:matroska=enabled \
	-Dgst-plugins-good:mpg123=enabled \
	-Dgst-plugins-good:soup=enabled \
	-Dgst-plugins-good:videobox=enabled \
	-Dgst-plugins-good:videofilter=enabled \
	-Dgst-plugins-good:vpx=enabled \
	-Dgst-plugins-good:wavparse=enabled \
	-Dgst-plugins-bad:audiobuffersplit=enabled \
	-Dgst-plugins-bad:hls=enabled \
	-Dgst-plugins-bad:mpegtsdemux=enabled \
	-Dgst-plugins-bad:videoparsers=enabled \
	-Dgst-plugins-ugly:asfdemux=enabled
ninja -C "${meson_dir}"
ninja -C "${meson_dir}" install

echo "${version}" > "${version_file}"
echo "GStreamer ${version} installed in ${build_dir}"
