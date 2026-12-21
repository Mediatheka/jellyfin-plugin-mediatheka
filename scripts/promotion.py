"""Request approval for a verified edge or promote its unchanged Jellyfin ZIP."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zoneinfo import ZoneInfo

from release import ASSET, REPO, verify

BOT = 41898282
MAINTAINER = 6586185


def require(condition, message):
	if not condition:
		raise ValueError(message)


def gh(*args):
	return subprocess.check_output(["gh", *args], text=True)


def api(path, **fields):
	args = ["api", f"repos/{REPO}/{path}"]
	for key, value in fields.items():
		args.extend(["-f", f"{key}={value}"])
	return json.loads(gh(*args))


def pages(path):
	return [item for page in json.loads(gh("api", "--paginate", "--slurp", f"repos/{REPO}/{path}"))
		for item in page]


def approval(issue, comments, reactions, title, body):
	require(issue["user"]["id"] == BOT and issue["state"] == "open" and "pull_request" not in issue
		and issue["title"] == title, "Expected an open release request")
	require(len(comments) == 1, "Expected a single candidate comment")
	comment = comments[0]
	require(comment["user"]["id"] == BOT and comment["body"] == body
		and comment["created_at"] == comment["updated_at"], "Candidate changed")
	votes = [r for r in reactions if r["user"]["id"] == MAINTAINER and r["content"] == "+1"]
	require(len(votes) == 1, "Missing maintainer approval")
	return datetime.fromisoformat(votes[0]["created_at"].replace("Z", "+00:00")).astimezone(
		ZoneInfo("Europe/Berlin")).strftime("v%Y.%m.%d")


def next_tag(day, tags):
	tag = day
	n = 0
	while tag in tags:
		n += 1
		tag = f"{day}.{n}"
	return tag


def digest(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()


def summary(text):
	with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as output:
		print(text, file=output)


def require_edge_run(run):
	require(run["workflow_id"] == 454168799 and run["event"] == "push" and run["head_branch"] == "main"
		and run["conclusion"] == "success" and run["head_repository"]["full_name"] == REPO, "Ineligible build")


def promote(edge, issue, directory):
	match = re.fullmatch(r"v\d{4}\.\d{2}\.\d{2}-edge\.([1-9]\d*)", edge)
	require(match and (not issue or re.fullmatch("[1-9][0-9]*", issue)), "Invalid candidate")
	run = api(f"actions/runs/{match[1]}")
	require_edge_run(run)
	sha = run["head_sha"]
	release = api(f"releases/tags/{edge}")
	require(release["prerelease"] and not release["draft"] and release["author"]["id"] == BOT
		and api(f"commits/{edge}")["sha"] == sha, "Edge tag or author mismatch")
	gh("release", "download", edge, "--repo", REPO, "--dir", str(directory), "--pattern", ASSET,
		"--pattern", "manifest.json")
	verify(directory, edge, sha, run["run_number"])
	package = directory / ASSET
	catalog = directory / "manifest.json"
	checksum = digest(package)
	manifest = json.loads(catalog.read_text())
	entry = manifest[0]["versions"][0]
	latest = api("releases/latest")["tag_name"]
	previous = json.loads(gh("release", "download", latest, "--repo", REPO, "--pattern", "manifest.json",
		"--output", "-"))[0]["versions"][0]
	require(tuple(map(int, entry["version"].split("."))) > tuple(map(int, previous["version"].split("."))),
		"Candidate has been superseded")
	title = f"Promote {edge} to stable"
	body = (f"Only the maintainer’s 👍 on this comment approves this exact plugin package.\n\n"
		f"- Edge [{edge}](https://github.com/{REPO}/releases/tag/{edge})\n- Revision `{sha}`\n"
		f"- Jellyfin version `{entry['version']}`\n- ZIP SHA-256 `{checksum}`\n"
		f"- Manifest SHA-256 `{digest(catalog)}`\n- Previous stable `{latest}`")
	if not issue:
		require(not any(i["title"] == title for i in pages("issues?state=open")), "Request already open")
		request = api("issues", title=title, body="Review the candidate below. Close this issue to cancel.")
		comment = api(f"issues/{request['number']}/comments", body=body)
		summary(comment["html_url"])
		return

	path = f"issues/{issue}"
	comments = [c for c in pages(path + "/comments") if c["user"]["id"] == BOT]
	require(len(comments) == 1, "Expected one approval comment")
	reactions = pages(f"issues/comments/{comments[0]['id']}/reactions")
	day = approval(api(path), comments, reactions, title, body)
	tag = next_tag(day, {r["name"] for r in pages("tags")})
	entry["sourceUrl"] = entry["sourceUrl"].replace(f"/{edge}/", f"/{tag}/")
	catalog.write_text(json.dumps(manifest, indent=2) + "\n")
	gh("release", "create", tag, str(package), str(catalog), "--repo", REPO, "--target", sha,
		"--title", f"Mediatheka for Jellyfin {tag}", "--generate-notes", "--notes-start-tag", latest)
	delivered = directory / "delivered"
	gh("release", "download", tag, "--repo", REPO, "--dir", str(delivered))
	require(api(f"commits/{tag}")["sha"] == sha and api("releases/latest")["tag_name"] == tag
		and all(digest(delivered / f.name) == digest(f) for f in (package, catalog)), "Stable verification failed")
	summary(f"Verified {tag} at {sha}\n\nZIP SHA-256 {checksum}\n\nManifest SHA-256 {digest(catalog)}")
	api(path + "/comments", body=f"Verified {tag} with the approved ZIP SHA-256 `{checksum}`.")
	gh("api", "-X", "PATCH", f"repos/{REPO}/{path}", "-f", "state=closed")


if __name__ == "__main__":
	with tempfile.TemporaryDirectory() as temp:
		promote(os.environ["EDGE"], os.environ["ISSUE"], Path(temp))
