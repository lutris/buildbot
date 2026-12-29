"""Runtime components: the tools and DLLs Lutris downloads to its runtime
folder, repackaged from what their projects release. Each has a recipe in
runtime/<component>."""

import json
import os
from dataclasses import dataclass
from enum import Enum

from common import BUILDS_DIR, LUTRIS_URL, ROOT_DIR, fetch, read_recipe
from storage import get_public_url
from upstream import normalize_version, version_key

COMPONENTS_DIR = os.path.join(ROOT_DIR, "runtime")
COMPONENT_BUILDS_DIR = os.path.join(BUILDS_DIR, "components")
RECIPE_FILENAME = "component.env"
PACKAGE_SCRIPT = "package.sh"
ARCHIVE_EXT = ".tar.xz"
RUNTIMES_URL = f"{LUTRIS_URL}/api/runtimes"
GITHUB_URL = "https://github.com"
# Components that are the same for every architecture
ALL_ARCHITECTURES = "all"


class Setting(Enum):
    """What a recipe sets"""

    # Where upstream releases are announced, like RUNNER_UPSTREAM
    UPSTREAM = "COMPONENT_UPSTREAM"
    # Where the archives are published
    DESTINATION = "COMPONENT_DESTINATION"
    # The files that have to be in the archive
    FILES = "COMPONENT_FILES"
    # Optional: the architectures to package, as lutris.net names them
    ARCHITECTURES = "COMPONENT_ARCHITECTURES"


REQUIRED_SETTINGS = (Setting.UPSTREAM, Setting.DESTINATION, Setting.FILES)


class Destination(Enum):
    """Where the archives are published, the first part of COMPONENT_DESTINATION"""

    GITHUB = "github"  # github:owner/repo, in a release named like the upstream one
    STORAGE = "storage"  # storage:<folder of the Lutris storage>


@dataclass
class Component:
    name: str
    upstream: str
    destination: Destination
    location: str  # the repository or the storage folder
    files: list[str]
    architectures: list[str]

    @property
    def recipe_dir(self):
        return os.path.join(COMPONENTS_DIR, self.name)

    @property
    def build_dir(self):
        return os.path.join(COMPONENT_BUILDS_DIR, self.name)

    def get_package_name(self, tag, architecture):
        """The name of the archive, less its extension, and of the folder in it"""
        if architecture == ALL_ARCHITECTURES:
            return f"{self.name}-{tag}"
        return f"{self.name}-{tag}-{architecture}"

    def get_archive_name(self, tag, architecture):
        return self.get_package_name(tag, architecture) + ARCHIVE_EXT

    def get_archive_path(self, tag, architecture):
        return os.path.join(self.build_dir, self.get_archive_name(tag, architecture))

    def get_archive_url(self, tag, architecture):
        """Where clients download the archive from once it is published"""
        filename = self.get_archive_name(tag, architecture)
        if self.destination == Destination.GITHUB:
            return f"{GITHUB_URL}/{self.location}/releases/download/{tag}/{filename}"
        return get_public_url(self.location, filename)


def list_components():
    return sorted(
        name
        for name in os.listdir(COMPONENTS_DIR)
        if os.path.isfile(os.path.join(COMPONENTS_DIR, name, RECIPE_FILENAME))
    )


def load_component(name):
    recipe_path = os.path.join(COMPONENTS_DIR, name, RECIPE_FILENAME)
    if not os.path.isfile(recipe_path):
        raise SystemExit(f"No recipe for '{name}': {recipe_path} is missing")
    recipe = read_recipe(recipe_path, [setting.value for setting in Setting])
    for setting in REQUIRED_SETTINGS:
        if not recipe[setting.value]:
            raise SystemExit(f"{recipe_path} doesn't set {setting.value}")
    kind, _separator, location = recipe[Setting.DESTINATION.value].partition(":")
    try:
        destination = Destination(kind)
    except ValueError as ex:
        raise SystemExit(
            f"{recipe_path}: unknown destination '{kind}', expected one of "
            + ", ".join(destination.value for destination in Destination)
        ) from ex
    return Component(
        name=name,
        upstream=recipe[Setting.UPSTREAM.value],
        destination=destination,
        location=location,
        files=recipe[Setting.FILES.value].split(),
        architectures=recipe[Setting.ARCHITECTURES.value].split()
        or [ALL_ARCHITECTURES],
    )


def get_runtimes():
    """Return every runtime lutris.net has, the most recent first"""
    return json.loads(fetch(RUNTIMES_URL))


def find_runtime(runtimes, component, architecture):
    """Return the runtime of lutris.net to point at new versions of a component.
    A component can have others, which keep an old version for the systems
    that need it: the one with the highest version is the one kept up to date."""
    candidates = [
        runtime
        for runtime in runtimes
        if runtime["name"] == component.name and runtime["architecture"] == architecture
    ]
    if not candidates:
        return None
    if all(runtime.get("version") for runtime in candidates):
        return max(
            candidates,
            key=lambda runtime: version_key(normalize_version(runtime["version"])),
        )
    return candidates[0]


def get_published_version(runtime):
    """What to show for the version lutris.net delivers: runtimes that aren't
    versioned may not have one, only the name of their archive tells"""
    return runtime.get("version") or os.path.basename(runtime["url"])


def is_published(runtime, tag):
    """Whether lutris.net delivers that version of the component"""
    if runtime.get("version"):
        return runtime["version"] == tag
    return normalize_version(tag) in os.path.basename(runtime["url"])


def is_newer_published(runtime, tag):
    """Whether lutris.net delivers a later version than that one"""
    if not runtime.get("version"):
        return False
    try:
        return version_key(normalize_version(runtime["version"])) > version_key(
            normalize_version(tag)
        )
    except TypeError:
        return False
