# Valenced Mega Repository

A single Valenced plugin catalogue that combines eight upstream repositories and removes known duplicates.

## Add this repository in Valenced

`https://raw.githubusercontent.com/lesbunny/Valenced/main/index.json`

Open **Settings → Valenced → Plugins → settings gear → Add repository**, paste the URL, and add it. Valenced will use this one index for browsing and update checks.

## How it works

- `index.json` follows Valenced's format 1 repository schema.
- Plugin ZIPs remain hosted by their original publishers. The merged index preserves each publisher's direct download URL, SHA-256 checksum, file size, dependencies and release versions.
- GitHub Actions polls all eight upstream indexes every six hours. Changes to this repo's source list, duplicate rules or builder also trigger a refresh; you can run it manually from the Actions tab.
- If an upstream index temporarily fails, the last successfully fetched copy is used. On the first run, the workflow requires all eight sources to be reachable before publishing, so it cannot silently create an incomplete catalogue.
- Versions for identical plugin IDs are merged. Conflicting artifacts for the same ID and version prefer the source order in `sources.json`; channel pointers are recalculated from the merged versions.

## Included upstream repositories

1. [ndb1995's plugins](https://raw.githubusercontent.com/ndb1995/valenced-plugins/main/index.json)
2. [Valenced Community Plugins](https://community.valenced.app/index.json)
3. [Bazinga Plugins](https://bleelblep.github.io/bleel-bazinga-repo/index.json)
4. [dxckie-cell plugins](https://dxckie-cell.github.io/valenced-plugins/)
5. [Axonyum's Plugins](https://apollyxnhashed.github.io/Valenced-Plugins/index.json)
6. [coder.gg's plugins](https://il1ll.github.io/ValencedPlugins/)
7. [mlem plugins](https://67.mlem.my/index.json)
8. [Freestyle](https://yumistra.github.io/Freestyle-Valenced/)

## Duplicate decisions

The rules are in [dedupe.json](dedupe.json). They are based on overlapping functionality, source manifests and code review where source was available. Important decisions:

- **Character Counter:** keep Bazinga's version, which includes a reviewable long-message splitting flow; remove the community repository's basic counter.
- **Picture Links:** keep Picture Links+, which also supports server banners; the Bazinga version has save/share functionality, so this is a deliberate trade-off in favour of broader image coverage.
- **Text Animation:** keep coder.gg's native implementation with richer effects and Arabic support.
- **Read All:** keep Read All+, which handles both servers and DMs and supports exclusions.
- **Selectable Profiles:** keep the implementation that supports display name, pronouns, status and bio, rather than bio-only selection.
- **Catbox Upload:** keep ndb1995's uploader, with host fallback between Catbox, Litterbox and Pomf.
- **Style rewriting:** keep Style Translate's range of styles instead of separate Tsundereify and UwUify variants.
- **Logging:** keep Ghost Log Next Gen for encrypted deleted-message logging, edit history and saved media. The community Message Logger overlaps; Freestyle's Everything Logger also overlaps but its publisher documents an optional Discord Watch companion that uses a selfbot and may get an account banned, so it is excluded.
- **Hide Call Buttons** and **Show Tag** share IDs across Bazinga and the community index. Their version histories are merged so the newer releases remain available.

This is a catalogue merge, not a code rewrite or endorsement of every upstream plugin. Some upstream projects publish their source alongside the packages; others expose only a package index. Review a plugin before installing it.

## Security note

Valenced plugins run inside your Discord client and can access client data, including messages, account details and authentication tokens. Only install plugins and repositories you trust.

## Maintenance

- Workflow: [Refresh merged plugin index](.github/workflows/sync-plugins.yml)
- Sources: [sources.json](sources.json)
- Duplicate rules: [dedupe.json](dedupe.json)
- Builder: [scripts/sync_plugins.py](scripts/sync_plugins.py)
