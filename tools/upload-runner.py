#!/usr/bin/env python3
"""Uploads the build of a runner to the Lutris storage and registers it on
lutris.net with the runtime it is made for. The new version is not a default
one: make it the default from the website admin once it is tested.

usage: tools/upload-runner.py [--dry-run] [--replace] [--min-client-version 0.6.0] runner

The archive comes from tools/build-runner.sh. awscli has to be configured for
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
BUILDS_DIR = os.path.join(ROOT_DIR, "builds", "runners")
METADATA_EXT = ".json"
TOKEN_PATH = os.path.expanduser("~/.lutris_token")
LUTRIS_URL = "https://lutris.net"
STORAGE_ENDPOINT = "https://nyc3.digitaloceanspaces.com"
STORAGE_BUCKET = "s3://lutris"
STORAGE_PUBLIC_URL = "https://lutris.nyc3.cdn.digitaloceanspaces.com"
STORAGE_RUNNERS_DIR = "runners"
STORAGE_PUBLIC_ACL = "public-read"
# The storage answers 403 for a file that doesn't exist
STORAGE_MISSING_STATUSES = (403, 404)
STORAGE_PROFILE_VARIABLE = "LUTRIS_STORAGE_PROFILE"
USER_AGENT = "lutris-buildbot"
REQUEST_TIMEOUT = 60
HOST_RUNTIME = "host"


def log(message):
    print(message, flush=True)


def find_build(runner):
    """Return the folder and the description of the most recent build of a runner"""
    build_dir = os.path.join(BUILDS_DIR, runner)
    builds = []
    if os.path.isdir(build_dir):
        for filename in os.listdir(build_dir):
            if filename.endswith(METADATA_EXT):
                with open(
                    os.path.join(build_dir, filename), encoding="utf-8"
                ) as metadata_file:
                    builds.append(json.load(metadata_file))
    if not builds:
        raise SystemExit(
            f"No build of {runner} in {build_dir}, run tools/build-runner.sh {runner} first"
        )
    return build_dir, max(builds, key=lambda build: build["built_at"])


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


def is_stored(url):
    """Published archives are public, so this needs no credentials"""
    request = urllib.request.Request(
        url, method="HEAD", headers={"User-Agent": USER_AGENT}
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT):
            return True
    except urllib.error.HTTPError as ex:
        if ex.code in STORAGE_MISSING_STATUSES:
            return False
        raise


def store(archive_path, storage_path):
    command = ["aws", "s3", f"--endpoint-url={STORAGE_ENDPOINT}"]
    profile = os.environ.get(STORAGE_PROFILE_VARIABLE)
    if profile:
        command.append(f"--profile={profile}")
    subprocess.run(
        [*command, "cp", f"--acl={STORAGE_PUBLIC_ACL}", archive_path, storage_path],
        check=True,
    )


def register(build, url, min_client_version):
    with open(TOKEN_PATH, encoding="utf-8") as token_file:
        token = token_file.read().strip()
    fields = {
        "version": build["version"],
        "architecture": build["architecture"],
        "runtime": build["runtime"],
        "url": url,
    }
    if min_client_version:
        fields["min_client_version"] = min_client_version
    request = urllib.request.Request(
        f"{LUTRIS_URL}/api/runners/{build['runner']}/versions",
        data=urllib.parse.urlencode(fields).encode(),
        headers={"Authorization": f"Token {token}", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            log(f"Registered on {LUTRIS_URL}: HTTP {response.status}")
    except urllib.error.HTTPError as ex:
        raise SystemExit(
            f"{LUTRIS_URL} refused the version: HTTP {ex.code} {ex.read().decode()[:200]}"
        ) from ex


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
    args = parser.parse_args()

    build_dir, build = find_build(args.runner)
    filename = build["filename"]
    storage_dir = f"{STORAGE_RUNNERS_DIR}/{build['runner']}"
    storage_path = f"{STORAGE_BUCKET}/{storage_dir}/{filename}"
    url = f"{STORAGE_PUBLIC_URL}/{storage_dir}/{filename}"
    description = f"{build['runner']} {build['version']} ({build['runtime']}, {build['architecture']})"

    archive_path = os.path.join(build_dir, filename)
    if is_registered(build, get_registered_versions(build["runner"])):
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


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, urllib.error.URLError, OSError) as error:
        sys.exit(f"Upload failed: {error}")
