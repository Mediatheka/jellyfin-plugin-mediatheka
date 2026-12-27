"""Scan synthetic channel files with a disposable Jellyfin 12.4 server."""
import http.server
import json
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

CHANNEL = "UCabcdefghijklmnopqrstuv"
VIDEOS = ["aYH1lPm41-0", "a5KH4bUt8X8", "aS4X1JfX6_Q"]
# Jellyfin reads S73E7 from this folder name and merges every video in it into one episode.
NUMBERED_CHANNEL = "UCabcdefgh73-7ijklmnopqr"
NUMBERED_VIDEOS = ["bcdefghijkl", "cdefghijklm", "defghijklmn"]
PLUGIN = "Jellyfin.Plugin.YouTubeArchivar.dll"


class Metadata(http.server.BaseHTTPRequestHandler):
	def do_GET(self):
		key = self.path.split("/")[-2]
		channel_id = NUMBERED_CHANNEL if key in (NUMBERED_CHANNEL, *NUMBERED_VIDEOS) else CHANNEL
		channel = dict(channel_name=channel_id, channel_id=channel_id, channel_description="Example", channel_tags=[])
		video = dict(title=key, channel=channel, youtube_id=key, description="Example", tags=[],
			published="2021-06-05T00:00:00Z")
		self.send_response(200)
		self.end_headers()
		self.wfile.write(json.dumps(channel if key == channel_id else video).encode())


def check(root, port, metadata_port, server):
	auth = 'MediaBrowser Client="Scan", Device="Test", DeviceId="scan", Version="1"'

	def api(path, data=None):
		request = urllib.request.Request(f"http://127.0.0.1:{port}/{path}",
			None if data is None else json.dumps(data).encode(),
			{"Authorization": auth, "Content-Type": "application/json"})
		with urllib.request.urlopen(request, timeout=15) as response:
			raw = response.read()
			return json.loads(raw) if raw else None

	for _ in range(90):
		if server.poll() is not None:
			raise RuntimeError("Jellyfin exited during startup")
		try:
			api("Startup/User")
			break
		except urllib.error.URLError:
			time.sleep(1)
	else:
		raise TimeoutError("Jellyfin startup")

	password = secrets.token_hex()
	api("Startup/User", dict(Name="test", Password=password))
	api("Startup/Complete", {})
	login = api("Users/AuthenticateByName", dict(Username="test", Pw=password))
	token = login["AccessToken"]
	user_id = login["User"]["Id"]
	auth += f', Token="{token}"'

	def configure(title):
		api("Plugins/60b0b958-e53f-443d-b4dc-43c950bc75de/Configuration",
			dict(CollectionTitle=title, ServerUrl=f"http://127.0.0.1:{metadata_port}",
				ApiKey="fixture", MaxDescriptionLength=500))

	# Scan without the plugin first to start from a library Jellyfin has already merged.
	configure("Unused")
	options = [dict(Type=k, MetadataFetchers=["Mediatheka"], ImageFetchers=[]) for k in ("Series", "Episode", "Season")]
	for name in ("Archive", "Other"):
		params = urllib.parse.urlencode(dict(name=name, collectionType="tvshows",
			paths=str(root / name), refreshLibrary="false"))
		api("Library/VirtualFolders?" + params, dict(LibraryOptions=dict(TypeOptions=options, EnableRealtimeMonitor=False)))

	def refresh():
		def library_task():
			return next(t for t in api("ScheduledTasks") if t["Key"] == "RefreshLibrary")

		previous = library_task().get("LastExecutionResult")
		api("Library/Refresh", {})
		for _ in range(90):
			time.sleep(1)
			task = library_task()
			if task["State"] == "Idle" and task.get("LastExecutionResult") != previous:
				assert task["LastExecutionResult"]["Status"] == "Completed"
				break
		else:
			raise TimeoutError("Library scan")
		return api("Items?recursive=true&includeItemTypes=Episode,Season&fields=Path,ProviderIds")["Items"]

	def scan():
		items = refresh()
		numbered = [e for e in items if e["Type"] == "Episode" and NUMBERED_CHANNEL in Path(e["Path"]).parts]
		assert sorted(e["Name"] for e in numbered) == NUMBERED_VIDEOS, numbered
		assert all(e["ParentIndexNumber"] == 2021 and e["IndexNumber"] == 20210605 for e in numbered), numbered
		assert all(e["ProviderIds"].get("Mediatheka") == e["Name"] for e in numbered), numbered
		years = [s for s in items if s["Type"] == "Season" and s["SeriesId"] == numbered[0]["SeriesId"]]
		assert [s["IndexNumber"] for s in years] == [2021], years
		assert all(e.get("SeasonId") == years[0]["Id"] for e in numbered), numbered
		listed = api(f"Shows/{numbered[0]['SeriesId']}/Episodes?userId={user_id}")["Items"]
		assert sorted(e["Name"] for e in listed) == NUMBERED_VIDEOS, listed
		episodes = [e for e in items if e["Type"] == "Episode" and NUMBERED_CHANNEL not in Path(e["Path"]).parts]
		owned = [e for e in episodes if "Archive" in Path(e["Path"]).parts]
		other = [e for e in episodes if "Other" in Path(e["Path"]).parts]
		numbers = {Path(e["Path"]).stem: e.get("ParentIndexNumber") for e in other}
		assert numbers == dict(zip(VIDEOS, [41, 8, 4])), numbers
		assert {e["Name"] for e in owned} == set(VIDEOS)
		assert all(e["ParentIndexNumber"] == 2021 and e["IndexNumber"] == 20210605 for e in owned)
		seasons = [s for s in items if s["Type"] == "Season" and s["SeriesId"] == owned[0]["SeriesId"]]
		assert [s["IndexNumber"] for s in seasons] == [2021]
		assert all(e["SeasonId"] == seasons[0]["Id"] for e in owned)
		# The channel page filters out seasons marked missing, even with real episodes.
		series = owned[0]["SeriesId"]
		visible = api(f"Shows/{series}/Seasons?userId={user_id}")["Items"]
		assert [s["Id"] for s in visible] == [seasons[0]["Id"]]
		return {e["Id"]: e["UserData"]["Played"] for e in owned}

	merged = [e for e in refresh() if e["Type"] == "Episode"]
	assert len(merged) == 1, merged
	add_channel(root, CHANNEL, VIDEOS)
	configure("Archive")
	# In a merged library the one visible episode already has its metadata.
	visible = merged[0]["Id"]
	api(f"Items/{visible}/Refresh?metadataRefreshMode=FullRefresh&replaceAllMetadata=true", {})
	for _ in range(30):
		if api("Items/" + visible)["ProviderIds"].get("Mediatheka"):
			break
		time.sleep(1)
	else:
		raise TimeoutError("Episode refresh")
	before = scan()
	first = next(iter(before))
	api("UserPlayedItems/" + first, {})
	before[first] = True
	# Existing libraries retain the original provider name across plugin upgrades.
	item = api("Items/" + first)
	item.pop("Trickplay", None)
	legacy = {"YouTube Archivar": item["ProviderIds"]["Mediatheka"]}
	item["ProviderIds"] = legacy
	item["ParentIndexNumber"] = 4
	api("Items/" + first, item)
	assert api("Items/" + first)["ParentIndexNumber"] == 4
	assert scan() == before
	assert api("Items/" + first)["ProviderIds"] == legacy
	print("Channel season checks passed")


def add_channel(root, channel, videos, names=("Archive", "Other")):
	for name in names:
		folder = root / name / channel
		folder.mkdir(parents=True)
		for video in videos:
			shutil.copy(root / "sample.mp4", folder / (video + ".mp4"))


def run(root, metadata):
	plugins = root / "plugins/Mediatheka"
	plugins.mkdir(parents=True)
	shutil.copy(Path("Jellyfin.Plugin.Mediatheka/bin/Release/net10.0") / PLUGIN, plugins)
	subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=s=160x90:r=1",
		"-t", "180", "-c:v", "mpeg4", root / "sample.mp4"], check=True)
	add_channel(root, NUMBERED_CHANNEL, NUMBERED_VIDEOS, ["Archive"])
	(root / "Other").mkdir()
	with socket.socket() as sock:
		sock.bind(("127.0.0.1", 0))
		port = sock.getsockname()[1]
	config = root / "config"
	config.mkdir()
	(config / "network.xml").write_text(f"""<NetworkConfiguration>
		<InternalHttpPort>{port}</InternalHttpPort><EnableRemoteAccess>false</EnableRemoteAccess>
		<LocalNetworkAddresses><string>127.0.0.1</string></LocalNetworkAddresses>
		<EnableAutoDiscovery>false</EnableAutoDiscovery></NetworkConfiguration>""")
	threading.Thread(target=metadata.serve_forever, daemon=True).start()
	server = subprocess.Popen(["dotnet", Path(sys.argv[1]).resolve(), "--datadir", root, "--configdir", config,
		"--cachedir", root / "cache", "--nowebclient", "--ffmpeg", shutil.which("ffmpeg")], cwd=root,
		stdout=subprocess.DEVNULL)
	try:
		check(root, port, metadata.server_port, server)
	finally:
		server.terminate()
		server.wait(timeout=30)
		metadata.shutdown()


with tempfile.TemporaryDirectory() as temp, http.server.ThreadingHTTPServer(("127.0.0.1", 0), Metadata) as fixture:
	run(Path(temp).resolve(), fixture)
