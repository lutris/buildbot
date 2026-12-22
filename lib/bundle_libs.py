#!/usr/bin/env python3
"""Makes a runner self-contained for a Steam Linux Runtime: copies the shared
libraries its binaries need and that the runtime's platform doesn't provide
into the runner, and makes the binaries look for them there.

Usage: bundle_libs.py <install dir> <lib dir name> <platform library list>

The platform library list has the file name of every shared library of the
platform image, one per line. The names of the bundled libraries are printed, one per line."""

import os
import re
import shutil
import subprocess
import sys

ELF_MAGIC = b"\x7fELF"
ELF_TYPE_OFFSET = 16
ELF_TYPE_SIZE = 2
ELF_LINKED_TYPES = (2, 3)  # ET_EXEC, ET_DYN
ORIGIN = "$ORIGIN"
# "libfoo.so.1 => /usr/lib/x86_64-linux-gnu/libfoo.so.1 (0x00007f...)"
LDD_LINE = re.compile(r"^\s*(\S+) => (\S+)")
LDD_NOT_FOUND = "not found"
# Every platform has these; bundling them would mean its library list is wrong
SYSTEM_LIBRARY_PREFIXES = ("libc.so", "libm.so", "ld-linux")


def log(message):
    print(message, file=sys.stderr)


def is_elf(path):
    """True for programs and shared libraries; object files are left alone"""
    if os.path.islink(path) or not os.path.isfile(path):
        return False
    with open(path, "rb") as elf_file:
        header = elf_file.read(ELF_TYPE_OFFSET + ELF_TYPE_SIZE)
    if (
        not header.startswith(ELF_MAGIC)
        or len(header) < ELF_TYPE_OFFSET + ELF_TYPE_SIZE
    ):
        return False
    return int.from_bytes(header[ELF_TYPE_OFFSET:], sys.byteorder) in ELF_LINKED_TYPES


def find_elf_files(install_dir):
    for dir_path, _dir_names, file_names in os.walk(install_dir):
        for file_name in file_names:
            path = os.path.join(dir_path, file_name)
            if is_elf(path):
                yield path


def read_platform_libraries(path):
    with open(path, encoding="utf-8") as library_list:
        return set(library_list.read().split())


def get_dependencies(path, library_dir):
    """Return the sonames a binary needs and where they are found in the SDK"""
    env = {**os.environ, "LD_LIBRARY_PATH": library_dir}
    result = subprocess.run(
        ["ldd", path], capture_output=True, text=True, env=env, check=False
    )
    dependencies = {}
    for line in result.stdout.splitlines():
        if LDD_NOT_FOUND in line:
            raise RuntimeError(f"{path}: {line.strip()}")
        match = LDD_LINE.match(line)
        if match:
            dependencies[match.group(1)] = match.group(2)
    return dependencies


def set_library_path(path, library_dir):
    relative_path = os.path.relpath(library_dir, os.path.dirname(path))
    rpath = (
        ORIGIN if relative_path == os.curdir else os.path.join(ORIGIN, relative_path)
    )
    subprocess.run(["patchelf", "--set-rpath", rpath, path], check=True)


def bundle_libraries(install_dir, library_dir_name, platform_libraries):
    library_dir = os.path.join(install_dir, library_dir_name)
    pending = list(find_elf_files(install_dir))
    own_libraries = {os.path.basename(path) for path in pending}
    bundled = []
    while pending:
        path = pending.pop()
        for soname, source_path in get_dependencies(path, library_dir).items():
            if soname in platform_libraries or soname in own_libraries:
                continue
            if soname.startswith(SYSTEM_LIBRARY_PREFIXES):
                raise RuntimeError(
                    f"{soname} is not in the platform library list, which can't be right"
                )
            os.makedirs(library_dir, exist_ok=True)
            bundled_path = os.path.join(library_dir, soname)
            log(
                f"Bundling {soname} from {source_path}, needed by {os.path.relpath(path, install_dir)}"
            )
            shutil.copy(source_path, bundled_path)
            own_libraries.add(soname)
            bundled.append(soname)
            pending.append(bundled_path)
    has_bundled_libraries = os.path.isdir(library_dir)
    for path in find_elf_files(install_dir):
        subprocess.run(["strip", "--strip-unneeded", path], check=True)
        if has_bundled_libraries:
            set_library_path(path, library_dir)
    return sorted(bundled)


def main():
    install_dir, library_dir_name, platform_library_list = sys.argv[1:4]
    platform_libraries = read_platform_libraries(platform_library_list)
    if not platform_libraries:
        raise SystemExit(f"No libraries listed in {platform_library_list}")
    for soname in bundle_libraries(install_dir, library_dir_name, platform_libraries):
        print(soname)


if __name__ == "__main__":
    main()
