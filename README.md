# Mediatheka for Jellyfin

<img src="images/mediatheka.svg" width="64" height="64" alt="">

Mediatheka for Jellyfin shows your Mediatheka library in Jellyfin: channels become shows, videos become episodes, and publication years become seasons. Each video stays its own episode, even when a channel or video ID looks like an episode number to Jellyfin. After a full library scan, the plugin checks each channel episode’s publication year and season link. It corrects wrong season numbers and asks Jellyfin to rebuild links and show hidden seasons that contain videos. This also covers episodes indexed by YouTube Archivar. It leaves files, watch history, playlists and the Mediatheka server unchanged.

## Requirements

- Jellyfin 12.4 (the plugin targets ABI 12.4.0.0).
- A Mediatheka server and an API token from its settings.
- Jellyfin access to the server's media folder, which stores each video as `<channel_id>/<video_id>.mp4`. The plugin finds channels and videos by these folder and file names.

## Install

In **Dashboard → Plugins → Repositories**, add **Mediatheka Stable** for approved releases. To test new builds, also add **Mediatheka Edge**. Replace any previous Mediatheka repository entries.

| Name | Repository URL |
| --- | --- |
| Mediatheka Stable | `https://mediatheka.eu/jellyfin-plugin-mediatheka/stable/manifest.json` |
| Mediatheka Edge | `https://mediatheka.eu/jellyfin-plugin-mediatheka/edge/manifest.json` |

Jellyfin combines versions from enabled repositories. With Edge enabled, automatic updates can install prereleases. Disable Edge to return to stable updates. Jellyfin keeps the installed version until a newer one is available.

Install Mediatheka from the catalog and restart Jellyfin when it asks you to. If the download fails, retry later.

## Configure

1. Add a Shows library over the server's media folder.
2. Open Dashboard → Plugins → Mediatheka.
3. Enter the library name exactly as Jellyfin shows it, the server URL and your API token, then save. The providers only act on items in this library.
4. In the library settings, turn on the Mediatheka metadata and image providers for shows and episodes. Turn off other providers if you do not want their metadata.
5. Refresh the library's metadata.

The settings page also sets the maximum description length (500 characters by default) and the episode numbering. By default, episodes are numbered by publication date, for example 20250804 for a video published on 2025-08-04, so each season stays in chronological order. Without numbering, Jellyfin orders the episodes.

Use an `https://` server URL. A URL without a scheme is treated as `http://`, which sends the API token and metadata unencrypted over the network.

## Update

Jellyfin offers new versions through the catalog. Install the update and restart Jellyfin. Your saved settings carry over.

## Uninstall and rollback

To uninstall, open Dashboard → Plugins → Mediatheka, choose Uninstall and restart Jellyfin.

Before updating, back up the plugin folder and configuration and keep a copy of the current release’s `jellyfin-plugin-mediatheka.zip`. To roll back, stop Jellyfin, restore the previous plugin folder and configuration, then start Jellyfin again.

## Privacy and network connections

The plugin connects only to the configured server URL. For items in the configured library, it reads channel and video details from `api/channel/<channel_id>/` and `api/video/<video_id>/`, and artwork from `media/thumb/`. Every request is a read-only GET that carries the API token in the `Authorization` header. The plugin sends nothing else from Jellyfin, such as watch history, to the server.

The plugin refuses redirects, requests outside the configured server URL, and artwork from other hosts or unknown paths, so the API token never leaves the server URL and never appears in an image URL.

Jellyfin stores the API token in plain text in the plugin's configuration file and returns it to the settings page, so Jellyfin administrators can read it.

## Support

Report problems in the [issue tracker](https://github.com/Mediatheka/jellyfin-plugin-mediatheka/issues).

## Development

The plugin targets .NET 10 (`net10.0`) and Jellyfin 12.4.0; CI uses the .NET SDK 10.0.400. Run these checks before you send a change:

```
python3 scripts/test-release.py
python3 scripts/test-feeds.py
python3 scripts/test-promotion.py
dotnet build Mediatheka.sln -c Release
dotnet run --file scripts/test-configuration.cs -c Release
dotnet run --file scripts/test-season-repair.cs -c Release
```

To exercise real library scans, run `python3 scripts/test-seasons.py /path/to/jellyfin.dll` with the Jellyfin 12.4 server assembly and FFmpeg on the path. This starts a temporary local server, serves synthetic metadata and checks the archive and a separate library across two scans.

### Edge and stable releases

Every successful push build on `main` publishes a GitHub prerelease tagged `vYYYY.MM.DD-edge.RUN_ID`. Pull requests only build and test. Jellyfin version `1.6.Q.R` uses the quotient and remainder of the Edge workflow run number divided by 65535. Edge leaves the stable catalog unchanged.

1. Run **Request release approval or promote** on `main` with the tested edge tag and a blank issue number.
2. Review the version, commit and checksums in the linked issue. Only the maintainer’s 👍 on the bot’s candidate comment approves the release.
3. Run the same workflow with the edge tag and issue number. It verifies approval, reuses the ZIP byte for byte and updates the manifest download URL. Stable tags use the Berlin approval date, starting at `vYYYY.MM.DD` with `.1`, `.2` and so on for additional releases that day.

### Repository updates

After a successful edge build or stable promotion, **Jellyfin repositories** verifies the release downloads and publishes both manifests together on GitHub Pages. The plugin ZIPs stay on GitHub Releases. Run the workflow manually on `main` to restore the feeds without creating another release.

To test a specific build, disable both feeds and use the direct link to that release’s `manifest.json`.

## Licence and attribution

Licensed under GPL-3.0; see [LICENSE](LICENSE).

Mediatheka for Jellyfin is derived from the [TubeArchivist Jellyfin plugin](https://github.com/tubearchivist/tubearchivist-jf-plugin) by DarkFighterLuke and contributors.
