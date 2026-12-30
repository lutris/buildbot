#!/usr/bin/env python3
"""Brings runtime components up to date: repackages the latest upstream release
of each one for Lutris, publishes the archive and points lutris.net at it. Every
client is given the new version as soon as lutris.net has it.

usage: tools/update-components.py [--dry-run] [--package-only] [--yes]
                                  [--version TAG] [component ...]

Without a component, all of them are checked; the ones lutris.net already
delivers the latest version of are left alone. Archives go where the recipe
says: to a release of a GitHub repository, which needs gh to be logged in and
git to have push access over SSH, or to the Lutris storage, which needs awscli
to be configured (in the profile LUTRIS_STORAGE_PROFILE names or the default
one). ~/.lutris_token has to hold an API token of an admin of lutris.net."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "lib"))

from common import BUILDS_DIR, LUTRIS_URL, REQUEST_TIMEOUT, USER_AGENT, log, read_token
from components import (
    GITHUB_URL,
    PACKAGE_SCRIPT,
    RUNTIMES_URL,
    Destination,
    find_runtime,
    get_published_version,
    get_runtimes,
    is_newer_published,
    is_published,
    list_components,
    load_component,
)
from storage import get_storage_path, is_stored, store
from upstream import get_github_repo, get_latest_tag, normalize_version

LOG_EXT = ".log"
PARTIAL_EXT = ".part"
SOURCE_DIR = "src"
TAG_REF_PREFIX = "refs/tags/"
BRANCH_REF_PREFIX = "refs/heads/"
GITHUB_SSH_URL = "git@github.com"
GIT_CACHE_DIR = os.path.join(BUILDS_DIR, "cache", "git")
CONFIRM_ANSWER = "y"


class UpdateError(Exception):
    """A component could not be updated; the others still are"""


def run_logged(command, log_file, **kwargs):
    """Run a command, with its output both shown and kept in the log"""
    with subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **kwargs
    ) as process:
        for line in process.stdout:
            sys.stdout.write(line)
            log_file.write(line)
    if process.returncode:
        raise UpdateError(f"{command[0]} failed with status {process.returncode}")


def package(component, tag, architecture):
    """Run the recipe of the component and make the archive Lutris downloads"""
    archive_path = component.get_archive_path(tag, architecture)
    if os.path.isfile(archive_path):
        log(f"{archive_path} is already packaged")
        return archive_path
    os.makedirs(component.build_dir, exist_ok=True)
    package_name = component.get_package_name(tag, architecture)
    log_path = archive_path + LOG_EXT
    log(f"Packaging {package_name}, log in {log_path}")
    with (
        tempfile.TemporaryDirectory(dir=component.build_dir) as work_dir,
        open(log_path, "w", encoding="utf-8") as log_file,
    ):
        source_dir = os.path.join(work_dir, SOURCE_DIR)
        package_dir = os.path.join(work_dir, package_name)
        os.mkdir(source_dir)
        os.mkdir(package_dir)
        environment = {
            **os.environ,
            "COMPONENT_NAME": component.name,
            "COMPONENT_TAG": tag,
            "COMPONENT_VERSION": normalize_version(tag),
            "COMPONENT_ARCH": architecture,
            "PACKAGE_DIR": package_dir,
            "RECIPE_DIR": component.recipe_dir,
        }
        run_logged(
            [
                "bash",
                "-euo",
                "pipefail",
                os.path.join(component.recipe_dir, PACKAGE_SCRIPT),
            ],
            log_file,
            cwd=source_dir,
            env=environment,
        )
        missing = [
            path
            for path in component.files
            if not os.path.isfile(os.path.join(package_dir, path))
        ]
        if missing:
            raise UpdateError(
                f"{package_name} lacks {', '.join(missing)}: upstream may have "
                "changed its archive, check the recipe"
            )
        # Only complete archives get the name that marks them as packaged
        partial_path = archive_path + PARTIAL_EXT
        run_logged(
            [
                "tar",
                "--owner=0",
                "--group=0",
                "-cJvf",
                partial_path,
                "-C",
                work_dir,
                package_name,
            ],
            log_file,
        )
        os.rename(partial_path, archive_path)
    log(f"Packaged {archive_path}")
    return archive_path


def gh(*args, check=True):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def has_tag(repository, tag):
    return not gh(
        "api", f"repos/{repository}/git/ref/tags/{tag}", check=False
    ).returncode


def git(repository_dir, *args):
    return subprocess.run(
        ["git", "-C", repository_dir, *args], capture_output=True, text=True, check=True
    )


def get_default_branch(repository):
    return json.loads(gh("api", f"repos/{repository}").stdout)["default_branch"]


def create_tag(component, tag):
    """Give the repository the tag of the upstream release, like the other
    releases of the fork have. This goes through git: the GitHub API refuses
    tags that bring changes to workflows unless gh has the workflow scope."""
    repository = component.location
    upstream_repository = get_github_repo(component.upstream)
    if not upstream_repository or upstream_repository == repository:
        raise UpdateError(f"{repository} has no tag {tag}")
    upstream_url = f"{GITHUB_URL}/{upstream_repository}.git"
    push_url = f"{GITHUB_SSH_URL}:{repository}.git"
    clone_dir = os.path.join(GIT_CACHE_DIR, component.name)
    if not os.path.isdir(clone_dir):
        os.makedirs(clone_dir)
        git(clone_dir, "init", "--bare")
    tag_ref = f"{TAG_REF_PREFIX}{tag}"
    upstream_branch = f"{BRANCH_REF_PREFIX}{get_default_branch(upstream_repository)}"
    log(f"Fetching {tag} from {upstream_repository}")
    git(
        clone_dir,
        "fetch",
        "--no-tags",
        "--force",
        upstream_url,
        f"{tag_ref}:{tag_ref}",
        f"{upstream_branch}:{upstream_branch}",
    )
    log(f"Syncing {repository} with {upstream_repository}")
    try:
        git(
            clone_dir,
            "push",
            push_url,
            f"{upstream_branch}:{BRANCH_REF_PREFIX}{get_default_branch(repository)}",
        )
    except subprocess.CalledProcessError as ex:
        # The release only needs the tag
        log(f"Could not sync the default branch: {ex.stderr.strip()}")
    log(f"Creating the tag {tag} in {repository}")
    git(clone_dir, "push", push_url, tag_ref)


def release(component, tag, archive_path):
    """Attach the archive to the release of that tag. Lutris takes the first
    file of a release, so the archive has to be the only one."""
    repository = component.location
    filename = os.path.basename(archive_path)
    existing = gh(
        "release", "view", tag, "--repo", repository, "--json", "assets", check=False
    )
    if not existing.returncode:
        assets = [asset["name"] for asset in json.loads(existing.stdout)["assets"]]
        if filename in assets:
            log(f"{repository} already has {filename} in its release {tag}")
            return
        if assets:
            raise UpdateError(
                f"The release {tag} of {repository} has other files: {', '.join(assets)}"
            )
        log(f"Adding {filename} to the release {tag} of {repository}")
        gh("release", "upload", tag, archive_path, "--repo", repository)
        return
    if not has_tag(repository, tag):
        create_tag(component, tag)
    log(f"Creating the release {tag} of {repository} with {filename}")
    gh(
        "release",
        "create",
        tag,
        archive_path,
        "--repo",
        repository,
        "--verify-tag",
        "--title",
        tag,
        "--notes",
        f"{component.name} {tag} packaged for Lutris.",
    )


def publish(component, tag, architecture, archive_path):
    if component.destination == Destination.GITHUB:
        release(component, tag, archive_path)
        return
    # Published archives are never replaced: clients may be downloading them
    if is_stored(component.get_archive_url(tag, architecture)):
        log(f"{os.path.basename(archive_path)} is already in the storage")
        return
    storage_path = get_storage_path(component.location, os.path.basename(archive_path))
    log(f"Uploading {archive_path} to {storage_path}")
    store(archive_path, storage_path)


def register(runtime, tag, url):
    """Point the runtime of lutris.net at the archive"""
    request = urllib.request.Request(
        f"{RUNTIMES_URL}/{runtime['id']}",
        method="PATCH",
        data=urllib.parse.urlencode({"url": url, "version": tag}).encode(),
        headers={"Authorization": f"Token {read_token()}", "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            log(f"{LUTRIS_URL} now delivers {url}: HTTP {response.status}")
    except urllib.error.HTTPError as ex:
        raise UpdateError(
            f"{LUTRIS_URL} refused the update: HTTP {ex.code} {ex.read().decode()[:200]}"
        ) from ex


def is_confirmed(question, args):
    if args.yes:
        return True
    if not sys.stdin.isatty():
        log(f"{question}: not confirmed, pass --yes to publish without being asked")
        return False
    return input(f"{question}? [y/N] ").strip().lower() == CONFIRM_ANSWER


def update(name, runtimes, args):
    component = load_component(name)
    tag = args.version or get_latest_tag(component.upstream)
    pending = []
    for architecture in component.architectures:
        description = component.get_package_name(tag, architecture)
        runtime = find_runtime(runtimes, component, architecture)
        if not runtime:
            raise UpdateError(
                f"{LUTRIS_URL} has no runtime named {name} for {architecture}, "
                "create it in the admin first"
            )
        if is_published(runtime, tag):
            log(f"{description}: up to date")
        elif not args.version and is_newer_published(runtime, tag):
            log(
                f"{description}: {LUTRIS_URL} delivers {get_published_version(runtime)}, "
                "which is later; pass --version to go back"
            )
        else:
            log(
                f"{description}: {LUTRIS_URL} delivers {get_published_version(runtime)}"
            )
            pending.append((architecture, runtime))
    if not pending:
        return
    if args.dry_run:
        for architecture, runtime in pending:
            log(
                f"Would package {component.get_archive_path(tag, architecture)}, "
                f"publish it and point the runtime {runtime['id']} of {LUTRIS_URL} "
                f"at {component.get_archive_url(tag, architecture)}"
            )
        return
    archives = [
        (architecture, runtime, package(component, tag, architecture))
        for architecture, runtime in pending
    ]
    if args.package_only:
        return
    if not is_confirmed(f"Publish {name} {tag} and deliver it to every client", args):
        return
    # Everything is published before any client is told about it
    for architecture, _runtime, archive_path in archives:
        publish(component, tag, architecture, archive_path)
    for architecture, runtime, _archive_path in archives:
        register(runtime, tag, component.get_archive_url(tag, architecture))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("components", nargs="*", metavar="component")
    parser.add_argument(
        "--dry-run", action="store_true", help="only show what would be done"
    )
    parser.add_argument(
        "--package-only",
        action="store_true",
        help="make the archives in builds/components and publish nothing",
    )
    parser.add_argument(
        "--yes", action="store_true", help="publish without asking for confirmation"
    )
    parser.add_argument(
        "--version",
        help="the upstream tag to package instead of the latest, for one component",
    )
    args = parser.parse_args()
    if args.version and len(args.components) != 1:
        parser.error("--version needs exactly one component")

    for tool in ("gh", "aws"):
        if not shutil.which(tool):
            log(f"{tool} is not installed, components published with it will fail")
    runtimes = get_runtimes()
    failed = []
    for name in args.components or list_components():
        try:
            update(name, runtimes, args)
        except (
            UpdateError,
            subprocess.CalledProcessError,
            urllib.error.URLError,
            OSError,
            KeyError,
            ValueError,
        ) as error:
            details = getattr(error, "stderr", None)
            log(f"{name}: update failed: {error}" + (f"\n{details}" if details else ""))
            failed.append(name)
    if failed:
        sys.exit(f"Not updated: {', '.join(failed)}")


if __name__ == "__main__":
    main()
