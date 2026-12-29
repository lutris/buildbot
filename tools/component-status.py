#!/usr/bin/env python3
"""Shows where each runtime component stands: the latest upstream release, what
lutris.net delivers and whether an archive is waiting to be published.

usage: tools/component-status.py [component ...]"""

import os
import sys
from enum import Enum

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "lib"))

from common import print_table
from components import (
    find_runtime,
    get_published_version,
    get_runtimes,
    is_newer_published,
    is_published,
    list_components,
    load_component,
)
from upstream import UNKNOWN, get_upstream_tag

NONE = "-"
HEADERS = ["component", "architecture", "upstream", "published", "packaged", "state"]


class State(Enum):
    UNKNOWN_UPSTREAM = "upstream version unknown"
    NOT_REGISTERED = "not on lutris.net"
    NEEDS_PACKAGE = "new upstream release"
    NEEDS_PUBLISH = "needs publishing"
    UP_TO_DATE = "up to date"
    AHEAD = "ahead of upstream"


def get_state(runtime, tag, is_packaged):
    if not runtime:
        return State.NOT_REGISTERED
    if tag == UNKNOWN:
        return State.UNKNOWN_UPSTREAM
    if is_published(runtime, tag):
        return State.UP_TO_DATE
    if is_newer_published(runtime, tag):
        return State.AHEAD
    if is_packaged:
        return State.NEEDS_PUBLISH
    return State.NEEDS_PACKAGE


def get_status(name, runtimes):
    component = load_component(name)
    tag = get_upstream_tag(component.upstream)
    rows = []
    for architecture in component.architectures:
        runtime = find_runtime(runtimes, component, architecture)
        is_packaged = tag != UNKNOWN and os.path.isfile(
            component.get_archive_path(tag, architecture)
        )
        rows.append(
            [
                name,
                architecture,
                tag,
                get_published_version(runtime) if runtime else NONE,
                "yes" if is_packaged else "no",
                get_state(runtime, tag, is_packaged).value,
            ]
        )
    return rows


def main():
    names = sys.argv[1:] or list_components()
    runtimes = get_runtimes()
    print_table(HEADERS, [row for name in names for row in get_status(name, runtimes)])


if __name__ == "__main__":
    main()
