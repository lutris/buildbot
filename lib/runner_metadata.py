#!/usr/bin/env python3
"""Reads and writes the description stored next to each runner archive, which
the upload and status tools use.

Usage: runner_metadata.py write --archive <file> --runner <name> ... <executable>...
       runner_metadata.py get <metadata file> <key>"""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone

METADATA_EXT = ".json"
CHECKSUM_TYPE = "sha256"
CHUNK_SIZE = 1024 * 1024
KEY_RUNNER = "runner"
KEY_VERSION = "version"
KEY_ARCHITECTURE = "architecture"
KEY_RUNTIME = "runtime"
KEY_FILENAME = "filename"
KEY_SIZE = "size"
KEY_EXECUTABLES = "executables"
KEY_BUNDLED_LIBRARIES = "bundled_libraries"
KEY_UPSTREAM = "upstream"
KEY_BUILT_AT = "built_at"


def get_checksum(path):
    hasher = hashlib.new(CHECKSUM_TYPE)
    with open(path, "rb") as archive:
        for chunk in iter(lambda: archive.read(CHUNK_SIZE), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_metadata(path):
    with open(path, encoding="utf-8") as metadata_file:
        return json.load(metadata_file)


def write_metadata(args):
    with open(args.bundled_libraries, encoding="utf-8") as library_list:
        bundled_libraries = library_list.read().split()
    metadata = {
        KEY_RUNNER: args.runner,
        KEY_VERSION: args.version,
        KEY_ARCHITECTURE: args.architecture,
        KEY_RUNTIME: args.runtime,
        KEY_FILENAME: os.path.basename(args.archive),
        KEY_SIZE: os.path.getsize(args.archive),
        CHECKSUM_TYPE: get_checksum(args.archive),
        KEY_EXECUTABLES: args.executables,
        KEY_BUNDLED_LIBRARIES: bundled_libraries,
        KEY_UPSTREAM: args.upstream,
        KEY_BUILT_AT: datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    with open(args.archive + METADATA_EXT, "w", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, indent=2)
        metadata_file.write("\n")


def print_value(args):
    value = read_metadata(args.metadata)[args.key]
    print(" ".join(value) if isinstance(value, list) else value)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(required=True)
    write = commands.add_parser("write")
    write.add_argument("--archive", required=True)
    write.add_argument("--runner", required=True)
    write.add_argument("--version", required=True)
    write.add_argument("--architecture", required=True)
    write.add_argument("--runtime", required=True)
    write.add_argument("--upstream", required=True)
    write.add_argument("--bundled-libraries", required=True)
    write.add_argument("executables", nargs="+")
    write.set_defaults(function=write_metadata)
    get = commands.add_parser("get")
    get.add_argument("metadata")
    get.add_argument("key")
    get.set_defaults(function=print_value)
    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
