#!/bin/bash

set +x

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd ${root_dir}

lib_path="../../lib/"
ffmpeg_dir=$(readlink -f "../../runtime/ffmpeg/")
ffmpeg_path="${ffmpeg_dir}/build"
gstreamer_dir=$(readlink -f "../../runtime/gstreamer/")
gstreamer_path="${gstreamer_dir}/build"
gstreamer_plugins="gstreamer-1.0"
source ${lib_path}path.sh
source ${lib_path}util.sh

runner_name=$(get_runner)
source_dir="${root_dir}/${runner_name}-src"
build_dir="${root_dir}/${runner_name}"
publish_dir="/builds/runners/${runner_name}"
wine_archs="i386,x86_64"
configure_opts="--disable-tests --with-x --with-mingw --with-gstreamer --with-ffmpeg --enable-archs=${wine_archs}"
arch=$(uname -m)
version="8.0"
addons_url="https://dl.winehq.org/wine"

params=$(getopt -n $0 -o a:b:w:v:t --long as:,branch:,with:,version:,nostrip -- "$@")
eval set -- $params
while true; do
	case "$1" in
	-a | --as)
		build_name=$2
		shift 2
		;;
	-b | --branch)
		branch_name=$2
		shift 2
		;;
	-w | --with)
		repo_url=$2
		shift 2
		;;
	-v | --version)
		version=$2
		shift 2
		;;
	-t | --nostrip)
		NOSTRIP=1
		shift
		;;
	*)
		shift
		break
		;;
	esac
done

if [ "$build_name" ]; then
	filename_opts="${build_name}-"
fi

bin_dir="${filename_opts}${version}-${arch}"

archive_filename="wine-${filename_opts}${version}-${arch}.tar.xz"

if [[ ! $repo_url ]]; then
	echo "Please provide repo URL"
	exit 2
fi
# The branch name defaults to the build name
branch_name=${branch_name:-$build_name}
if [ -d "$source_dir" ]; then
	git -C "$source_dir" clean -dfx
	if [ $(git -C "$source_dir" branch -v | grep -o -E "$branch_name\s+") ]; then
		git -C "$source_dir" branch -m "$branch_name" "$branch_name"-old
	fi
	git -C "$source_dir" fetch "$repo_url" "$branch_name":"$branch_name"
	git -C "$source_dir" checkout "$branch_name"
	git -C "$source_dir" pull --tags origin "$branch_name"
	if [ $(git -C "$source_dir" branch -v | grep -o -E "$branch_name-old\s+") ]; then
		git -C "$source_dir" branch -D "$branch_name"-old
	fi
else
	git clone -b "$branch_name" "$repo_url" "$source_dir"
fi

install_root="${HOME}/runners/${runner_name}"
export BASEDIR=${install_root}/$bin_dir
mkdir -p $BASEDIR

if [ ! -f "${ffmpeg_path}/VERSION" ]; then
	"${ffmpeg_dir}/build.sh" || exit 2
fi
echo "Using FFmpeg $(cat "${ffmpeg_path}/VERSION")"
if [ ! -f "${gstreamer_path}/VERSION" ]; then
	"${gstreamer_dir}/build.sh" || exit 2
fi
echo "Using GStreamer $(cat "${gstreamer_path}/VERSION")"
media_libs="${ffmpeg_path}/lib:${gstreamer_path}/lib"

cd ${source_dir}
echo "Building $(git log -1)"
echo "---"

# The only error we should see after configure is for inotify:
# $ cd ~/buildbot/runners/wine/wine-src/build
# $ cat config.log | grep -i "was not found"
# configure:15812: libinotify errors: Package libinotify was not found in the pkg-config search path.
# https://wiki.winehq.org/Building_Wine

# Library name 	Debian 	Fedora 	Arch 	Function 	                Notes
# libinotify 	N/A 	N/A 	N/A 	File change notification 	Only necessary for some platforms (Linux does not need this.)

# Gecko and Mono versions have to match the ones this Wine version asks for
addons_source="dlls/appwiz.cpl/addons.c"
WINE_GECKO=$(sed -n 's/^#define GECKO_VERSION "\(.*\)"/\1/p' "$addons_source")
WINE_MONO=$(sed -n 's/^#define MONO_VERSION "\(.*\)"/\1/p' "$addons_source")
if [[ -z "$WINE_GECKO" || -z "$WINE_MONO" ]]; then
	echo "Unable to read the Gecko and Mono versions from $addons_source"
	exit 2
fi
echo "Using Wine Gecko $WINE_GECKO and Wine Mono $WINE_MONO"

# WoW64 build: a single 64 bit build that also runs 32 bit Windows programs,
# without needing any 32 bit host libraries.
echo "Configuring WoW64 build (${wine_archs})"
mkdir -p build
cd build
CC="ccache gcc" \
x86_64_CC="ccache x86_64-w64-mingw32-gcc" \
i386_CC="ccache i686-w64-mingw32-gcc" \
CUPS_CFLAGS="-I/usr/include" \
PKG_CONFIG_PATH=${ffmpeg_path}/lib/pkgconfig:${gstreamer_path}/lib/pkgconfig:/usr/share/pkgconfig \
LDFLAGS="-L${ffmpeg_path}/lib -L${gstreamer_path}/lib -Wl,-rpath-link,${media_libs}" \
../configure -q -C \
--libdir="$BASEDIR"/lib64 \
--bindir="$BASEDIR"/bin \
--datadir="$BASEDIR"/share \
--mandir="$BASEDIR"/share/man \
${configure_opts}
LD_LIBRARY_PATH=${media_libs} make -s -j$(nproc)
cd ..

if ! test -s .git/rebase-merge/git-rebase-todo; then
	echo "Creating build at $build_dir"
	LD_LIBRARY_PATH=${media_libs} make -s -j$(nproc) -C build install-lib
fi

if [ -z $NOSTRIP ]; then
	echo "stripping build"
	find "$BASEDIR"/bin -type f -exec strip {} \;
	for _f in "$BASEDIR"/{bin,lib64}/{wine/{x86_64-unix,x86_64-windows,i386-windows}/*,*}; do
		if [[ "$_f" = *.so ]] || [[ "$_f" = *.dll ]]; then
			strip --strip-unneeded "$_f" || true
		fi
	done
fi

echo "Copying FFmpeg and GStreamer libraries to build"
cp -a "$ffmpeg_path"/lib/*.so* "$BASEDIR"/lib64/
cp -a "$gstreamer_path"/lib/*.so* "$BASEDIR"/lib64/
cp -a "$gstreamer_path"/lib/"$gstreamer_plugins" "$BASEDIR"/lib64/

echo "Cleaning include files from build"
rm -rf "$BASEDIR"/include

echo "Cleaning old gecko + mono files from previous builds"
rm -Rf "$BASEDIR"/share/wine/{gecko,mono}

echo "Add wine gecko + mono to the build"

mkdir -p "$BASEDIR"/share/wine/{gecko,mono}

wget ${addons_url}/wine-gecko/$WINE_GECKO/wine-gecko-$WINE_GECKO-x86_64.tar.xz -P "$BASEDIR"/share/wine/gecko/
tar -xf "$BASEDIR"/share/wine/gecko/wine-gecko-$WINE_GECKO-x86_64.tar.xz -C "$BASEDIR"/share/wine/gecko/
rm "$BASEDIR"/share/wine/gecko/wine-gecko-$WINE_GECKO-x86_64.tar.xz

wget ${addons_url}/wine-gecko/$WINE_GECKO/wine-gecko-$WINE_GECKO-x86.tar.xz -P "$BASEDIR"/share/wine/gecko/
tar -xf "$BASEDIR"/share/wine/gecko/wine-gecko-$WINE_GECKO-x86.tar.xz -C "$BASEDIR"/share/wine/gecko/
rm "$BASEDIR"/share/wine/gecko/wine-gecko-$WINE_GECKO-x86.tar.xz

wget ${addons_url}/wine-mono/$WINE_MONO/wine-mono-$WINE_MONO-x86.tar.xz -P "$BASEDIR"/share/wine/mono/
tar -xf "$BASEDIR"/share/wine/mono/wine-mono-$WINE_MONO-x86.tar.xz -C "$BASEDIR"/share/wine/mono/
rm "$BASEDIR"/share/wine/mono/wine-mono-$WINE_MONO-x86.tar.xz

echo "Creating tarball from build at $BASEDIR"
cd "${install_root}" && tar cvJf ${archive_filename} ${bin_dir}
mkdir -p $publish_dir
mv ${archive_filename} $publish_dir

echo "Build complete!"
