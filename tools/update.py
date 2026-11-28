#!/usr/bin/env python3
"""Moves the app to the newest upstream Ground Control version.

Upstream (jxlarrea/kiosk-satellite-ground-control) publishes version tags, not GitHub releases.
This script:
  1. finds the newest upstream tag,
  2. stops if the app already has it,
  3. stops if the "<version>-vulkan" image is not published yet (the next run tries again),
  4. changes only the `version:` line of ground_control_vulkan/config.yaml.

It reads upstream's own config.yaml only to compare the names of its options with ours and prints a
warning when they differ. It never copies upstream's files into this repository.

  python tools/update.py            # update the file
  python tools/update.py --dry-run  # only print what would happen
  python tools/update.py --version 2026.11.18 --dry-run
"""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

UPSTREAM = "jxlarrea/kiosk-satellite-ground-control"
CONFIG = pathlib.Path(__file__).resolve().parent.parent / "ground_control_vulkan" / "config.yaml"


def fetch(url, headers=None, method="GET"):
    req = urllib.request.Request(url, headers={"User-Agent": "ground-control-vulkan-updater", **(headers or {})}, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def version_key(text):
    return tuple(int(part) for part in text.split("."))


def latest_upstream():
    headers = {}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    tags = json.loads(fetch(f"https://api.github.com/repos/{UPSTREAM}/tags?per_page=30", headers))
    versions = [t["name"][1:] for t in tags if re.fullmatch(r"v\d{4}\.\d+\.\d+", t["name"])]
    if not versions:
        raise SystemExit("no version tags found upstream")
    return max(versions, key=version_key)


def image_published(tag):
    token = json.loads(fetch(f"https://ghcr.io/token?scope=repository:{UPSTREAM}:pull"))["token"]
    accept = ", ".join([
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ])
    try:
        fetch(f"https://ghcr.io/v2/{UPSTREAM}/manifests/{tag}", {"Authorization": "Bearer " + token, "Accept": accept}, method="HEAD")
        return True
    except urllib.error.HTTPError as err:
        if err.code in (401, 404):
            return False
        raise


def top_level_keys(text, section):
    """Names directly under `section:` in a flat YAML file, without a YAML library."""
    keys, inside = set(), False
    for line in text.replace("\r\n", "\n").split("\n"):
        if re.match(r"^\S", line):
            inside = line.startswith(section + ":")
            continue
        match = re.match(r"^  ([A-Za-z0-9_]+):", line)
        if inside and match:
            keys.add(match.group(1))
    return keys


def option_drift(version):
    """Names of options and schema entries that differ between upstream's app and ours."""
    try:
        upstream = fetch(f"https://raw.githubusercontent.com/{UPSTREAM}/v{version}/kiosk_satellite_ground_control/config.yaml")
    except urllib.error.URLError as err:
        return [f"could not read upstream's config to compare options ({err})"]
    ours = CONFIG.read_text(encoding="utf-8")
    notes = []
    for section in ("options", "schema"):
        added = top_level_keys(upstream, section) - top_level_keys(ours, section)
        removed = top_level_keys(ours, section) - top_level_keys(upstream, section)
        if added:
            notes.append(f"upstream added {section}: {', '.join(sorted(added))}")
        if removed:
            notes.append(f"upstream no longer has {section}: {', '.join(sorted(removed))}")
    return notes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--version", default="")
    args = parser.parse_args()

    text = CONFIG.read_text(encoding="utf-8")
    found = re.search(r'^version:\s*"?(\d{4}\.\d+\.\d+)-vulkan"?\s*$', text, re.M)
    if not found:
        raise SystemExit("config.yaml has no version line like 2026.11.18-vulkan")
    current = found.group(1)
    latest = args.version.lstrip("v") or latest_upstream()
    print(f"upstream latest {latest}, app has {current}")

    if not args.version and version_key(latest) <= version_key(current):
        print("already up to date")
        return
    tag = f"{latest}-vulkan"
    if not image_published(tag):
        print(f"image {tag} is not published yet; the next run tries again")
        return

    drift = option_drift(latest)
    for note in drift:
        print("WARNING:", note)

    new_text = re.sub(r'^version:.*$', f'version: "{tag}"', text, count=1, flags=re.M)
    if args.dry_run:
        print(f"dry run: would change version {current}-vulkan -> {tag}")
        return
    CONFIG.write_text(new_text, encoding="utf-8", newline="\n")
    print(f"version is now {tag}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(f"Updated to {tag}\n")
            for note in drift:
                handle.write(f"- WARNING: {note}\n")
    message = os.environ.get("COMMIT_MESSAGE_FILE")
    if message:
        pathlib.Path(message).write_text(
            f"Update to {tag}\n\n" + "".join(f"WARNING: {note}\n" for note in drift), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
