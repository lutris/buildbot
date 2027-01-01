#!/usr/bin/env python3
"""Uploads the build of a runner to the Lutris storage and registers it on
lutris.net with the runtime it is made for. The new version is not a default
one: once it is tested, run the tool again with --default.

usage: tools/upload-runner.py [--dry-run] [--replace] [--min-client-version 0.6.0] runner
       tools/upload-runner.py [--dry-run] --default runner
       tools/upload-runner.py [...] libretro --cores [core ...]

The archive comes from tools/build-runner.sh. The cores of libretro, which
lutris.net lists as versions of the runner, come from
tools/package-libretro-cores.sh; without a core name, all of them are uploaded.
A build for newer clients takes the place of the builds of the same version
they were given until then. Likewise, a default build for newer clients leaves
older clients the default they had. awscli has to be configured for
the storage, in the profile LUTRIS_STORAGE_PROFILE names or the default one,
and ~/.lutris_token has to hold an API token."""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "lib"))

from common import (
    BUILDS_DIR,
    LUTRIS_URL,
    REQUEST_TIMEOUT,
    TOKEN_PATH,
    USER_AGENT,
    log,
    read_token,
)
from storage import get_public_url, get_storage_path, is_stored, store

RUNNER_BUILDS_DIR = os.path.join(BUILDS_DIR, "runners")
METADATA_EXT = ".json"
STORAGE_RUNNERS_DIR = "runners"
CORES_DIR = "cores"
HOST_RUNTIME = "host"
VERSIONS_ENDPOINT = "versions"
DEFAULT_ENDPOINT = "default"
ERROR_EXCERPT_LENGTH = 200


def read_builds(build_dir):
    """Return the descriptions of the builds in a folder"""
    builds = []
    if os.path.isdir(build_dir):
        for filename in sorted(os.listdir(build_dir)):
            if filename.endswith(METADATA_EXT):
                with open(
                    os.path.join(build_dir, filename), encoding="utf-8"
                ) as metadata_file:
                    builds.append(json.load(metadata_file))
    return builds


def find_build(runner):
    """Return the folder and the description of the most recent build of a runner"""
    build_dir = os.path.join(RUNNER_BUILDS_DIR, runner)
    builds = read_builds(build_dir)
    if not builds:
        raise SystemExit(
            f"No build of {runner} in {build_dir}, run tools/build-runner.sh {runner} first"
        )
    return build_dir, max(builds, key=lambda build: build["built_at"])


def find_cores(runner, cores):
    """Return the folder of the packaged cores of a runner and the descriptions
    of the given ones, or of all of them"""
    build_dir = os.path.join(RUNNER_BUILDS_DIR, runner, CORES_DIR)
    builds = read_builds(build_dir)
    if not builds:
        raise SystemExit(
            f"No cores of {runner} in {build_dir}, run tools/package-{runner}-cores.sh first"
        )
    if not cores:
        return build_dir, builds
    missing = sorted(set(cores) - {build["version"] for build in builds})
    if missing:
        raise SystemExit(f"No such cores in {build_dir}: {', '.join(missing)}")
    return build_dir, [build for build in builds if build["version"] in cores]


def get_registered_versions(runner):
    request = urllib.request.Request(
        f"{LUTRIS_URL}/api/runners/{runner}?format=json",
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        return json.load(response)["versions"]


def is_registered(build, versions):
    return any(
        version["version"] == build["version"]
        and version["architecture"] == build["architecture"]
        and version.get("runtime", HOST_RUNTIME) == build["runtime"]
        for version in versions
    )


def get_build_fields(build):
    """Return what tells a build from the others of its runner on lutris.net"""
    return {
        "version": build["version"],
        "architecture": build["architecture"],
        "runtime": build["runtime"],
    }


def describe(build):
    return f"{build['runner']} {build['version']} ({build['runtime']}, {build['architecture']})"


def post(build, endpoint, fields):
    """Send the fields to an endpoint of the runner of a build, return the status"""
    request = urllib.request.Request(
        f"{LUTRIS_URL}/api/runners/{build['runner']}/{endpoint}",
        data=urllib.parse.urlencode(fields).encode(),
        headers={"Authorization": f"Token {read_token()}", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.status
    except urllib.error.HTTPError as ex:
        raise SystemExit(
            f"{LUTRIS_URL} refused {describe(build)}: "
            f"HTTP {ex.code} {ex.read().decode()[:ERROR_EXCERPT_LENGTH]}"
        ) from ex


def register(build, url, min_client_version):
    fields = {**get_build_fields(build), "url": url}
    if min_client_version:
        fields["min_client_version"] = min_client_version
    status = post(build, VERSIONS_ENDPOINT, fields)
    log(f"Registered on {LUTRIS_URL}: HTTP {status}")


def is_default(build, versions):
    fields = get_build_fields(build)
    return any(
        version.get("default")
        and {**version, "runtime": version.get("runtime", HOST_RUNTIME)}.items()
        >= fields.items()
        for version in versions
    )


def make_default(build, registered_versions, dry_run):
    description = describe(build)
    if not is_registered(build, registered_versions):
        raise SystemExit(
            f"{description} is not registered on {LUTRIS_URL}, upload it first"
        )
    if is_default(build, registered_versions):
        log(f"{description} is already the default, nothing to do")
    elif dry_run:
        log(f"Would make {description} the default on {LUTRIS_URL}")
    else:
        status = post(build, DEFAULT_ENDPOINT, get_build_fields(build))
        log(f"{description} is now the default on {LUTRIS_URL}: HTTP {status}")


def upload(build_dir, build, registered_versions, args):
    filename = build["filename"]
    storage_dir = f"{STORAGE_RUNNERS_DIR}/{build['runner']}"
    storage_path = get_storage_path(storage_dir, filename)
    url = get_public_url(storage_dir, filename)
    description = describe(build)

    archive_path = os.path.join(build_dir, filename)
    if is_registered(build, registered_versions):
        if not args.replace:
            log(f"{description} is already registered on {LUTRIS_URL}, nothing to do")
        elif args.dry_run:
            log(f"Would replace {storage_path} with {archive_path}")
        else:
            log(f"Replacing {storage_path} with {filename}")
            store(archive_path, storage_path)
        return
    if args.replace:
        raise SystemExit(
            f"{description} is not registered, there is nothing to replace"
        )
    if args.dry_run:
        log(f"Would upload {archive_path} to {storage_path}")
        log(f"Would register {description} on {LUTRIS_URL} with {url}")
        if args.min_client_version:
            log(f"Would deliver it to Lutris {args.min_client_version} and later")
        return
    if not os.path.isfile(TOKEN_PATH):
        raise SystemExit(f"{TOKEN_PATH} is missing, can't register the build")
    # Published archives are never replaced: clients may be downloading them
    if is_stored(url):
        raise SystemExit(f"{storage_path} already exists, refusing to overwrite it")
    log(f"Uploading {filename} to {storage_path}")
    store(archive_path, storage_path)
    register(build, url, args.min_client_version)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("runner")
    parser.add_argument(
        "--dry-run", action="store_true", help="only show what would be done"
    )
    parser.add_argument(
        "--min-client-version", help="first Lutris version the build is delivered to"
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="replace the archive of a build that is already registered; "
        "only for builds no released Lutris is given yet",
    )
    parser.add_argument(
        "--default",
        action="store_true",
        help="make the build, which is already registered, the default one for "
        "the clients it is delivered to",
    )
    parser.add_argument(
        "--cores",
        nargs="*",
        metavar="core",
        help="upload the packaged cores of the runner and not the runner itself: "
        "the given ones, or all of them",
    )
    args = parser.parse_args()
    if args.default and (
        args.cores is not None or args.replace or args.min_client_version
    ):
        parser.error("--default only goes with --dry-run")

    if args.cores is None:
        build_dir, build = find_build(args.runner)
        builds = [build]
    else:
        build_dir, builds = find_cores(args.runner, args.cores)
    registered_versions = get_registered_versions(args.runner)
    for build in builds:
        if args.default:
            make_default(build, registered_versions, args.dry_run)
        else:
            upload(build_dir, build, registered_versions, args)


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, urllib.error.URLError, OSError) as error:
        sys.exit(f"Upload failed: {error}")
