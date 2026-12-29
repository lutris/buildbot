"""Finds the latest version upstream projects have released. Recipes say where
to look with a setting like RUNNER_UPSTREAM."""

import json
import re
import sys
import urllib.error
from enum import Enum

from common import fetch

GITHUB_API_URL = "https://api.github.com/repos"
UNKNOWN = "?"
VERSION_PREFIX = "v"


class Upstream(Enum):
    """Where the latest version is looked up, the first part of the setting"""

    GITHUB_RELEASE = "github-release"  # github-release:owner/repo
    GITHUB_TAG = "github-tag"  # github-tag:owner/repo
    URL_REGEX = (
        "url-regex"  # url-regex:<page url> <regex with the version as its group>
    )


def version_key(version):
    return [
        int(part) if part.isdigit() else part for part in re.split(r"[.\-_]", version)
    ]


def normalize_version(version):
    return version.removeprefix(VERSION_PREFIX)


def get_github_repo(upstream):
    """Return the owner/repo of an upstream that is on GitHub, None for the others"""
    kind, _separator, location = upstream.partition(":")
    if Upstream(kind) in (Upstream.GITHUB_RELEASE, Upstream.GITHUB_TAG):
        return location
    return None


def get_latest_tag(upstream):
    """Return the latest version the upstream project released, as it names it"""
    kind, _separator, location = upstream.partition(":")
    source = Upstream(kind)
    if source == Upstream.GITHUB_RELEASE:
        release = json.loads(fetch(f"{GITHUB_API_URL}/{location}/releases/latest"))
        return release["tag_name"]
    if source == Upstream.GITHUB_TAG:
        tags = json.loads(fetch(f"{GITHUB_API_URL}/{location}/tags"))
        return max(
            (tag["name"] for tag in tags),
            key=lambda name: version_key(normalize_version(name)),
        )
    url, pattern = location.split(" ", 1)
    return max(re.findall(pattern, fetch(url)), key=version_key)


def get_upstream_tag(upstream):
    """Return the latest tag of the upstream project, or UNKNOWN if it can't be found"""
    try:
        return get_latest_tag(upstream)
    except (ValueError, KeyError, TypeError, urllib.error.URLError) as ex:
        print(
            f"Could not get the latest version from {upstream}: {ex}", file=sys.stderr
        )
        return UNKNOWN


def get_upstream_version(upstream):
    """Return the latest version the upstream project released"""
    return normalize_version(get_upstream_tag(upstream))
