"""What the tools share: where things are, how to talk to lutris.net and how
to report."""

import os
import subprocess
import urllib.request

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDS_DIR = os.path.join(ROOT_DIR, "builds")
# Set LUTRIS_URL to try the tools against a development server
LUTRIS_URL = os.environ.get("LUTRIS_URL", "https://lutris.net")
TOKEN_PATH = os.path.expanduser("~/.lutris_token")
USER_AGENT = "lutris-buildbot"
REQUEST_TIMEOUT = 60


def log(message):
    print(message, flush=True)


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        return response.read().decode()


def read_token():
    """Return the API token of lutris.net"""
    if not os.path.isfile(TOKEN_PATH):
        raise SystemExit(f"{TOKEN_PATH} is missing, can't publish on {LUTRIS_URL}")
    with open(TOKEN_PATH, encoding="utf-8") as token_file:
        return token_file.read().strip()


def read_recipe(recipe_path, settings):
    """Return the given settings of a recipe, which is a bash file; the ones it
    doesn't set are empty"""
    script = 'source "$0"; for name in "$@"; do printf "%s\\0" "${!name:-}"; done'
    output = subprocess.run(
        ["bash", "-c", script, recipe_path, *settings],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return dict(zip(settings, output.split("\0")))


def print_table(headers, rows):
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
