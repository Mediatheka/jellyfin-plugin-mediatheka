# Mediatheka for Jellyfin

deploy: staged

This file is public: name no private host, account or path.

- Every push to `main` that passes the Edge workflow publishes an edge prerelease. Never create edge tags or releases by hand.
- Only the maintainer’s 👍 on the candidate comment approves a stable release. Promotion reuses the edge ZIP unchanged.
- Commits on `main` are signed by the maintainer. Keep history linear, without internal issue numbers or agent attribution.
- Run the checks under Development in the README before a push. After changes to scanning, resolving or seasons, also run `scripts/test-seasons.py`.
- Keep the plugin ID, the assembly name and saved settings compatible with installed versions.
