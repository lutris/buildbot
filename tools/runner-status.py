#!/usr/bin/env python3
"""Shows where each runner stands: the version its recipe builds, the latest
upstream release, what lutris.net delivers and whether a build is waiting to
be uploaded.

usage: tools/runner-status.py [runner ...]"""

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from enum import Enum

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNERS_DIR = os.path.join(ROOT_DIR, "runners")
BUILDS_DIR = os.path.join(ROOT_DIR, "builds", "runners")
RECIPE_FILENAME = "runner.env"
RECIPE_SETTINGS = ("RUNNER_VERSION", "RUNNER_RUNTIME", "RUNNER_UPSTREAM")
METADATA_EXT = ".json"
LUTRIS_RUNNERS_URL = "https://lutris.net/api/runners?format=json"
GITHUB_API_URL = "https://api.github.com/repos"
USER_AGENT = "lutris-buildbot"
REQUEST_TIMEOUT = 30
UNKNOWN = "?"
NONE = "-"
HOST_RUNTIME = "host"
VERSION_PREFIX = "v"


class Upstream(Enum):
    """Where the latest version of a runner is looked up, the first part of RUNNER_UPSTREAM"""

    GITHUB_RELEASE = "github-release"  # github-release:owner/repo
    GITHUB_TAG = "github-tag"  # github-tag:owner/repo
    URL_REGEX = (
        "url-regex"  # url-regex:<page url> <regex with the version as its group>
    )


class State(Enum):
    NOT_MIGRATED = "not migrated"
    RECIPE_OUTDATED = "new upstream release"
    NEEDS_BUILD = "needs build"
    NEEDS_UPLOAD = "needs upload"
    NOT_DEFAULT = "uploaded, not the default"
    UP_TO_DATE = "up to date"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        return response.read().decode()


def version_key(version):
    return [
        int(part) if part.isdigit() else part for part in re.split(r"[.\-_]", version)
    ]


def normalize_version(version):
    return version.removeprefix(VERSION_PREFIX)


def get_upstream_version(upstream):
    """Return the latest version the upstream project released"""
    kind, _separator, location = upstream.partition(":")
    try:
        source = Upstream(kind)
        if source == Upstream.GITHUB_RELEASE:
            release = json.loads(fetch(f"{GITHUB_API_URL}/{location}/releases/latest"))
            return normalize_version(release["tag_name"])
        if source == Upstream.GITHUB_TAG:
            tags = json.loads(fetch(f"{GITHUB_API_URL}/{location}/tags"))
            return max(
                (normalize_version(tag["name"]) for tag in tags), key=version_key
            )
        url, pattern = location.split(" ", 1)
        return max(re.findall(pattern, fetch(url)), key=version_key)
    except (ValueError, KeyError, TypeError, urllib.error.URLError) as ex:
        print(
            f"Could not get the latest version from {upstream}: {ex}", file=sys.stderr
        )
        return UNKNOWN


def read_recipe(runner):
    """Return the settings of a runner's recipe, or None if it has none yet"""
    recipe_path = os.path.join(RUNNERS_DIR, runner, RECIPE_FILENAME)
    if not os.path.isfile(recipe_path):
        return None
    script = 'source "$0"; for name in "$@"; do printf "%s\\0" "${!name}"; done'
    output = subprocess.run(
        ["bash", "-c", script, recipe_path, *RECIPE_SETTINGS],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return dict(zip(RECIPE_SETTINGS, output.split("\0")))


def get_built_metadata(runner, version, runtime):
    """Return the description of the local build of that version, if there is one"""
    build_dir = os.path.join(BUILDS_DIR, runner)
    if not os.path.isdir(build_dir):
        return None
    for filename in sorted(os.listdir(build_dir)):
        if not filename.endswith(METADATA_EXT):
            continue
        with open(os.path.join(build_dir, filename), encoding="utf-8") as metadata_file:
            metadata = json.load(metadata_file)
        if metadata["version"] == version and metadata["runtime"] == runtime:
            return metadata
    return None


def get_published_versions():
    """Return every build lutris.net has of each runner"""
    published = {}
    url = LUTRIS_RUNNERS_URL
    try:
        while url:
            page = json.loads(fetch(url))
            for runner in page["results"]:
                published[runner["slug"]] = runner["versions"]
            url = page.get("next")
    except (ValueError, KeyError, urllib.error.URLError) as ex:
        print(
            f"Could not get the published runners from {LUTRIS_RUNNERS_URL}: {ex}",
            file=sys.stderr,
        )
    return published


def describe_published(published, recipe_build):
    """The builds given to clients by default, and the build of the recipe once uploaded"""
    shown = {
        (build["version"], build.get("runtime", HOST_RUNTIME))
        for build in published
        if build.get("default")
    }
    if recipe_build in get_builds(published):
        shown.add(recipe_build)
    return (
        ", ".join(f"{version} ({runtime})" for version, runtime in sorted(shown))
        or NONE
    )


def get_builds(published):
    return {
        (build["version"], build.get("runtime", HOST_RUNTIME)) for build in published
    }


def is_default(published, recipe_build):
    return any(
        build.get("default")
        and (build["version"], build.get("runtime", HOST_RUNTIME)) == recipe_build
        for build in published
    )


def get_status(runner, published_versions):
    published = published_versions.get(runner, [])
    recipe = read_recipe(runner)
    if not recipe:
        return [
            runner,
            NONE,
            NONE,
            NONE,
            describe_published(published, None),
            NONE,
            State.NOT_MIGRATED.value,
        ]
    version, runtime = recipe["RUNNER_VERSION"], recipe["RUNNER_RUNTIME"]
    upstream_version = get_upstream_version(recipe["RUNNER_UPSTREAM"])
    is_built = bool(get_built_metadata(runner, version, runtime))
    recipe_build = (version, runtime)
    is_published = recipe_build in get_builds(published)
    if upstream_version != UNKNOWN and version_key(upstream_version) > version_key(
        version
    ):
        state = State.RECIPE_OUTDATED
    elif is_published and is_default(published, recipe_build):
        state = State.UP_TO_DATE
    elif is_published:
        state = State.NOT_DEFAULT
    elif is_built:
        state = State.NEEDS_UPLOAD
    else:
        state = State.NEEDS_BUILD
    return [
        runner,
        version,
        runtime,
        upstream_version,
        describe_published(published, recipe_build),
        "yes" if is_built else "no",
        state.value,
    ]


def print_table(rows):
    headers = ["runner", "recipe", "runtime", "upstream", "published", "built", "state"]
    widths = [
        max(len(str(row[index])) for row in [headers, *rows])
        for index in range(len(headers))
    ]
    for row in [headers, *rows]:
        print(
            "  ".join(
                str(cell).ljust(width) for cell, width in zip(row, widths)
            ).rstrip()
        )


def main():
    runners = sys.argv[1:] or sorted(
        name
        for name in os.listdir(RUNNERS_DIR)
        if os.path.isdir(os.path.join(RUNNERS_DIR, name))
    )
    published_versions = get_published_versions()
    print_table([get_status(runner, published_versions) for runner in runners])


if __name__ == "__main__":
    main()
