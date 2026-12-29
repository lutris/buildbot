"""The storage Lutris serves its own archives from"""

import os
import subprocess
import urllib.error
import urllib.request

from common import REQUEST_TIMEOUT, USER_AGENT

STORAGE_ENDPOINT = "https://nyc3.digitaloceanspaces.com"
STORAGE_BUCKET = "s3://lutris"
STORAGE_PUBLIC_URL = "https://lutris.nyc3.cdn.digitaloceanspaces.com"
STORAGE_PUBLIC_ACL = "public-read"
# The storage answers 403 for a file that doesn't exist
STORAGE_MISSING_STATUSES = (403, 404)
STORAGE_PROFILE_VARIABLE = "LUTRIS_STORAGE_PROFILE"


def get_storage_path(storage_dir, filename):
    return f"{STORAGE_BUCKET}/{storage_dir}/{filename}"


def get_public_url(storage_dir, filename):
    return f"{STORAGE_PUBLIC_URL}/{storage_dir}/{filename}"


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
