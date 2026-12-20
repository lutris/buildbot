#!/bin/bash

# usage: ./setup-buildbot.sh build_user [build_uid]
# Installs the build dependencies and creates the user the builds run as.
# Give the uid of the host user as build_uid so that nothing the builds write
# to the mounted folders ends up owned by someone else.

set -e

build_user="$1"
build_uid="$2"
if [[ -z "$build_user" ]]; then
	echo "usage: $0 build_user [build_uid]"
	exit 2
fi

export DEBIAN_FRONTEND=noninteractive;
echo 'path-exclude=/usr/share/doc/*' > /etc/dpkg/dpkg.cfg.d/99-exclude-cruft
echo 'path-exclude=/usr/share/locale/*' >> /etc/dpkg/dpkg.cfg.d/99-exclude-cruft
echo 'path-exclude=/usr/share/man/*' >> /etc/dpkg/dpkg.cfg.d/99-exclude-cruft
echo 'APT::Install-Recommends "false";' > /etc/apt/apt.conf
echo '#!/bin/sh' > /usr/sbin/policy-rc.d
echo 'exit 101' >> /usr/sbin/policy-rc.d
chmod +x /usr/sbin/policy-rc.d
apt-get update

# Wine dependencies
apt-get install -y gcc gcc-mingw-w64-x86-64 gcc-mingw-w64-i686 \
                git sudo autoconf flex bison perl gettext \
                libasound2-dev:amd64 \
                libcapi20-dev:amd64 \
                libcups2-dev:amd64 \
                libdbus-1-dev:amd64 \
                libfontconfig-dev:amd64 \
                libfreetype-dev:amd64 \
                libgl1-mesa-dev:amd64 \
                libgnutls28-dev:amd64 \
                libgphoto2-dev:amd64 \
                libice-dev:amd64 \
                libkrb5-dev:amd64 \
                libosmesa6-dev:amd64 \
                libpcap-dev:amd64 \
                libpcsclite-dev:amd64 \
                libpulse-dev:amd64 \
                libsane-dev:amd64 \
                libsdl2-dev:amd64 \
                libudev-dev:amd64 \
                libusb-1.0-0-dev:amd64 \
                libv4l-dev:amd64 \
                libvulkan-dev:amd64 \
                libwayland-dev:amd64 libxkbregistry-dev:amd64 \
                libx11-dev:amd64 \
                libxcomposite-dev:amd64 \
                libxcursor-dev:amd64 \
                libxext-dev:amd64 \
                libxi-dev:amd64 \
                libxinerama-dev:amd64 \
                libxrandr-dev:amd64 \
                libxrender-dev:amd64 \
                libxxf86vm-dev:amd64 \
                linux-libc-dev:amd64 \
                ocl-icd-opencl-dev:amd64 \
                samba-dev:amd64 \
                unixodbc-dev:amd64 \
                gudev-1.0:amd64 \
                libgcrypt-dev libgpg-error-dev \
                x11proto-dev
# More wine dependencies
apt-get install -y ccache netbase curl ca-certificates xserver-xorg-video-dummy xserver-xorg xfonts-base xinit fvwm \
                    winbind fonts-liberation2 fonts-noto-core fonts-noto-cjk pulseaudio libdrm-dev:amd64
# FFmpeg and GStreamer are built from source (runtime/ffmpeg, runtime/gstreamer)
apt-get install -y meson ninja-build nasm \
                    libglib2.0-dev libdav1d-dev liblzma-dev libbz2-dev \
                    libogg-dev libvorbis-dev libtheora-dev libopus-dev libmpg123-dev libvpx-dev \
                    libsoup-3.0-dev libgraphene-1.0-dev
# Misc utilities (not sure if fontconfig is required)
apt-get -y install wget build-essential vim nano fontconfig
# Runtime dependencies
apt-get -y install lsb-release
apt-get clean

# Set root shell as bash
usermod -s /bin/bash root

if ! id "$build_user" &>/dev/null; then
	# Setup the build user in case it doesnt exist yet
	useradd -m -s /bin/bash -G sudo ${build_uid:+-u "$build_uid"} "$build_user"

	# The build scripts call sudo non-interactively
	echo "$build_user ALL=(ALL) NOPASSWD:ALL" > "/etc/sudoers.d/$build_user"
	chmod 0440 "/etc/sudoers.d/$build_user"
fi
