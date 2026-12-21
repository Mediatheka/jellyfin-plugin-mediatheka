"""Build the Jellyfin package and a single-version catalog for GitHub Releases."""
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

REPO = "Mediatheka/jellyfin-plugin-mediatheka"
ASSET = "jellyfin-plugin-mediatheka.zip"
DLL = "Jellyfin.Plugin.YouTubeArchivar.dll"
TARGET_ABI = "12.4.0.0"


def identity(tag, sha, number):
	match = re.fullmatch(r"v(\d{4})\.(\d{2})\.(\d{2})-edge\.([1-9]\d*)", tag)
	if not match or not re.fullmatch("[0-9a-f]{40}", sha):
		raise ValueError("Invalid release identity")
	datetime.date(*map(int, match.groups()[:3]))
	if number < 1:
		raise ValueError("Invalid run number")
	major, minor = divmod(number, 65535)
	if major >= 65535:
		raise ValueError("Assembly version space exhausted")
	return f"1.6.{major}.{minor}"


def catalog(tag, sha, package, timestamp, number):
	plugin, = json.loads(Path("manifest.json").read_text())
	plugin["imageUrl"] = f"https://raw.githubusercontent.com/{REPO}/{sha}/images/logo.png"
	plugin["versions"] = [dict(
		version=identity(tag, sha, number), targetAbi=TARGET_ABI,
		sourceUrl=f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}",
		checksum=hashlib.md5(package).hexdigest(),  # Jellyfin's catalog format
		timestamp=timestamp, changelog=f"Mediatheka {tag} ({sha})",
	)]
	return [plugin]


def verify(directory, tag, sha, number):
	package = (directory / ASSET).read_bytes()
	manifest = json.loads((directory / "manifest.json").read_text())
	timestamp = manifest[0]["versions"][0]["timestamp"]
	if not timestamp.endswith("Z"):
		raise ValueError("Expected a UTC timestamp")
	datetime.datetime.fromisoformat(timestamp[:-1] + "+00:00")
	if manifest != catalog(tag, sha, package, timestamp, number):
		raise ValueError("Release catalog mismatch")
	with zipfile.ZipFile(directory / ASSET) as archive:
		if archive.namelist() != [DLL] or archive.testzip() is not None or not archive.getinfo(DLL).file_size:
			raise ValueError("Invalid plugin archive")


def build(tag, sha, directory, number):
	version = identity(tag, sha, number)
	if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != sha:
		raise ValueError("Release revision differs from checkout")
	subprocess.run(["dotnet", "build", "Mediatheka.sln", "-c", "Release",
		f"-p:Version={version}", f"-p:AssemblyVersion={version}", f"-p:FileVersion={version}"], check=True)
	directory.mkdir()
	dll = Path("Jellyfin.Plugin.Mediatheka/bin/Release/net10.0", DLL).read_bytes()
	with zipfile.ZipFile(directory / ASSET, "w") as archive:
		archive.writestr(zipfile.ZipInfo(DLL), dll, compress_type=zipfile.ZIP_DEFLATED)
	now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
	manifest = catalog(tag, sha, (directory / ASSET).read_bytes(), now, number)
	(directory / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
	verify(directory, tag, sha, number)


if __name__ == "__main__":
	build(sys.argv[1], sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]))
