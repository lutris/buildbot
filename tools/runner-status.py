#!/usr/bin/env python3
"""Shows where each runner stands: the version its recipe builds, the latest
upstream release, what lutris.net delivers and whether a build is waiting to
be uploaded.

usage: tools/runner-status.py [runner ...]"""

import json
import os
import sys
import urllib.error
from enum import Enum

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "lib"))

from common import BUILDS_DIR, LUTRIS_URL, fetch, print_table, read_recipe
from upstream import UNKNOWN, get_upstream_version, version_key

RUNNERS_DIR = os.path.join(ROOT_DIR, "runners")
RUNNER_BUILDS_DIR = os.path.join(BUILDS_DIR, "runners")
RECIPE_FILENAME = "runner.env"
RECIPE_SETTINGS = ("RUNNER_VERSION", "RUNNER_RUNTIME", "RUNNER_UPSTREAM")
METADATA_EXT = ".json"
LUTRIS_RUNNERS_URL = f"{LUTRIS_URL}/api/runners?format=json"
NONE = "-"
HOST_RUNTIME = "host"
HEADERS = ["runner", "recipe", "runtime", "upstream", "published", "built", "state"]


class State(Enum):
    NOT_MIGRATED = "not migrated"
    RECIPE_OUTDATED = "new upstream release"
    NEEDS_BUILD = "needs build"
    NEEDS_UPLOAD = "needs upload"
    NOT_DEFAULT = "uploaded, not the default"
    UP_TO_DATE = "up to date"


def read_runner_recipe(runner):
    """Return the settings of a runner's recipe, or None if it has none yet"""
    recipe_path = os.path.join(RUNNERS_DIR, runner, RECIPE_FILENAME)
    if not os.path.isfile(recipe_path):
        return None
    return read_recipe(recipe_path, RECIPE_SETTINGS)


def get_built_metadata(runner, version, runtime):
    """Return the description of the local build of that version, if there is one"""
    build_dir = os.path.join(RUNNER_BUILDS_DIR, runner)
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
    recipe = read_runner_recipe(runner)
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


def main():
    runners = sys.argv[1:] or sorted(
        name
        for name in os.listdir(RUNNERS_DIR)
        if os.path.isdir(os.path.join(RUNNERS_DIR, name))
    )
    published_versions = get_published_versions()
    print_table(HEADERS, [get_status(runner, published_versions) for runner in runners])


if __name__ == "__main__":
    main()
