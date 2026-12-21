"""Publish the verified release manifests without rebuilding the plugin."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

from promotion import BOT, api, digest, gh, pages, require, require_edge_run
from release import ASSET, REPO, verify


def edge_candidates(releases):
	candidates = []
	for release in releases:
		match = re.fullmatch(r"v\d{4}\.\d{2}\.\d{2}-edge\.([1-9]\d*)", release["tag_name"])
		if match and release["prerelease"] and not release["draft"]:
			candidates.append((int(match[1]), release))
	return sorted(candidates, key=lambda pair: pair[0], reverse=True)


def latest_edge():
	for run_id, release in edge_candidates(pages("releases?per_page=100")):
		run = api(f"actions/runs/{run_id}")
		if run["conclusion"] != "success":
			continue
		require_edge_run(run)
		require(run["head_sha"] == release["target_commitish"], "Edge build mismatch")
		return release, run["run_number"]
	raise ValueError("No successful edge release")


def validate(manifest, package, tag):
	plugin, = manifest
	template, = json.loads(Path("manifest.json").read_text())
	require(plugin["guid"] == template["guid"], "Unexpected plugin")
	entry, = plugin["versions"]
	require(entry["sourceUrl"] == f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}",
		"Unexpected release URL")
	require(entry["checksum"] == hashlib.md5(package).hexdigest(), "Jellyfin checksum mismatch")


def publish(folder, release, number=None):
	tag = release["tag_name"]
	require(release["author"]["id"] == BOT and not release["draft"], "Unexpected release publisher")
	if number is None:
		require(not release["prerelease"] and re.fullmatch(r"v\d{4}\.\d{2}\.\d{2}(?:\.\d+)?", tag),
			"Expected a stable release")
	with tempfile.TemporaryDirectory() as temp:
		directory = Path(temp)
		gh("release", "download", tag, "--repo", REPO, "--dir", temp, "--pattern", ASSET,
			"--pattern", "manifest.json")
		hashes = {a["name"]: a["digest"] for a in release["assets"]}
		for filename in (ASSET, "manifest.json"):
			require(hashes[filename] == "sha256:" + digest(directory / filename), "Asset digest mismatch")
		if number is not None:
			verify(directory, tag, release["target_commitish"], number)
		manifest = directory / "manifest.json"
		validate(json.loads(manifest.read_text()), (directory / ASSET).read_bytes(), tag)
		folder.mkdir(parents=True)
		shutil.copyfile(manifest, folder / "manifest.json")
		print(folder.name, tag, hashes["manifest.json"])


if __name__ == "__main__":
	root = Path(sys.argv[1])
	publish(root / "stable", api("releases/latest"))
	publish(root / "edge", *latest_edge())
