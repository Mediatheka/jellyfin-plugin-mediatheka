"""Check feed selection and the boundary between release channels."""
from feeds import edge_candidates, validate

from release import ASSET, REPO, catalog

def release(tag, prerelease=True, draft=False):
	return dict(tag_name=tag, prerelease=prerelease, draft=draft)

old = release("v2026.12.20-edge.9")
new = release("v2026.12.21-edge.10")
stable = release("v2026.12.21", False)
candidates = edge_candidates([old, stable, release("v2026.12.21-edge.11", draft=True),
	release("unrelated"), new, release("v2026.12.21-edge.12", False)])
assert candidates == [(10, new), (9, old)]

package = b"fixture"
manifest = catalog(new["tag_name"], "a" * 40, package, "2026-12-21T00:00:00Z", 6)
entry = manifest[0]["versions"][0]
validate(manifest, package, new["tag_name"])

def reject(tag, content):
	try:
		validate(manifest, content, tag)
	except ValueError:
		return
	raise AssertionError("Invalid feed accepted")

reject(stable["tag_name"], package)
reject(new["tag_name"], b"changed")
entry["sourceUrl"] = f"https://github.com/{REPO}/releases/download/{stable['tag_name']}/{ASSET}"
validate(manifest, package, stable["tag_name"])
manifest[0]["guid"] = "wrong"
reject(stable["tag_name"], package)
print("Feed checks passed")
