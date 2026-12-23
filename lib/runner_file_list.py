#!/usr/bin/env python3
"""Writes the list of the files of a runner inside the runner itself, with their
size. Lutris compares it with what is on disk to find the files that were added
to an installed runner or modified in it, which don't belong there: a runner is
deleted when it is updated.

Usage: runner_file_list.py <install dir>

The format is the one of the file lists of Lutris (lutris/util/files.py)."""

import json
import os
import sys

FILE_LIST_NAME = ".lutris-files.json"
INSTALL_SECTION = "install"
SECTION_FILES_KEY = "files"
FILE_NAME_KEY = "file"
FILE_SIZE_KEY = "size"


def get_file_list(install_dir):
    """Return the files of a folder with their name relative to it and their size;
    links are listed as such, like Lutris does."""
    file_list = []
    for dir_path, _dir_names, file_names in os.walk(install_dir):
        for file_name in file_names:
            path = os.path.join(dir_path, file_name)
            name = os.path.relpath(path, install_dir)
            if name != FILE_LIST_NAME:
                file_list.append(
                    {FILE_NAME_KEY: name, FILE_SIZE_KEY: os.lstat(path).st_size}
                )
    return sorted(file_list, key=lambda file_info: file_info[FILE_NAME_KEY])


def main():
    install_dir = sys.argv[1]
    document = {INSTALL_SECTION: {SECTION_FILES_KEY: get_file_list(install_dir)}}
    with open(
        os.path.join(install_dir, FILE_LIST_NAME), "w", encoding="utf-8"
    ) as file_list_file:
        json.dump(document, file_list_file, indent=2)
        file_list_file.write("\n")


if __name__ == "__main__":
    main()
