"""Check the catalog identity, version bounds, package integrity and source links."""
import json
from pathlib import Path
import tempfile
import zipfile
import release

sha = "a" * 40
tag = "v2026.11.16-edge.12345678901"
plugin, = json.loads(Path("manifest.json").read_text())
assert plugin["name"] == plugin["owner"] == "Mediatheka"
assert plugin["guid"] == "60b0b958-e53f-443d-b4dc-43c950bc75de" and plugin["versions"] == []
for path in ["build.yaml", "Jellyfin.Plugin.Mediatheka/Constants.cs",
	"Jellyfin.Plugin.Mediatheka/Configuration/configPage.html"]:
	assert plugin["guid"] in Path(path).read_text(), path
assert release.identity(tag, sha, 123) == "1.6.0.123"
assert release.identity(tag, sha, 65535) == "1.6.1.0"
for number in [0, 65535 ** 2]:
	try:
		release.identity(tag, sha, number)
	except ValueError:
		continue
	raise AssertionError(number)
for invalid in ["v1.4.5", "v2026.02.30-edge.1", "v2026.11.16-edge.0", "../bad", "v2026.11.16.4294836225"]:
	try:
		release.identity(invalid, sha, 123)
	except ValueError:
		continue
	raise AssertionError(invalid)

with tempfile.TemporaryDirectory() as temp:
	directory = Path(temp)
	package = directory / release.ASSET
	def prepare(filename):
		with zipfile.ZipFile(package, "w") as archive:
			archive.writestr(filename, b"test payload")
		manifest = release.catalog(tag, sha, package.read_bytes(), "2026-11-16T00:00:00Z", 123)
		(directory / "manifest.json").write_text(json.dumps(manifest))
		return manifest

	def reject():
		try:
			release.verify(directory, tag, sha, 123)
		except ValueError:
			return
		raise AssertionError("Tampered package accepted")

	manifest = prepare(release.DLL)
	release.verify(directory, tag, sha, 123)
	entry = manifest[0]["versions"][0]
	assert entry["version"] == "1.6.0.123" and entry["targetAbi"] == "12.4.0.0"
	assert entry["sourceUrl"] == f"https://github.com/{release.REPO}/releases/download/{tag}/{release.ASSET}"
	for field in ["sourceUrl", "targetAbi", "version", "checksum", "timestamp"]:
		original = entry[field]
		entry[field] = "invalid"
		(directory / "manifest.json").write_text(json.dumps(manifest))
		reject()
		entry[field] = original
	prepare(release.DLL)
	package.write_bytes(package.read_bytes() + b"changed")
	reject()
	prepare("../unexpected.dll")
	reject()
print("Release checks passed")
