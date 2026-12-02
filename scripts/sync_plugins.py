#!/usr/bin/env python3
"""Build the merged Valenced format-1 plugin index from configured upstream indexes."""

from __future__ import annotations

import copy
import json
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCES_FILE = ROOT / "sources.json"
DEDUPE_FILE = ROOT / "dedupe.json"
CACHE_DIR = ROOT / "sources-cache"
OUTPUT_FILE = ROOT / "index.json"
USER_AGENT = "lesbunny-valenced-index-sync/1.0 (+https://github.com/lesbunny/Valenced)"


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def validate_index(value: Any, source_name: str) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("format") != 1:
        raise ValueError(f"{source_name}: expected a format 1 index")
    plugins = value.get("plugins")
    if not isinstance(plugins, dict):
        raise ValueError(f"{source_name}: index has no plugins object")
    return value


def fetch_index(source: dict[str, Any]) -> dict[str, Any]:
    source_id = source["id"]
    cache_path = CACHE_DIR / f"{source_id}.json"
    request = urllib.request.Request(
        source["url"],
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain;q=0.9, */*;q=0.8",
            "Cache-Control": "no-cache",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            raw = response.read()
        parsed = validate_index(json.loads(raw.decode("utf-8-sig")), source["name"])
        write_json(cache_path, parsed)
        print(f"[fresh] {source['name']}: {len(parsed['plugins'])} plugins")
        return parsed
    except Exception as error:
        if cache_path.is_file():
            cached = validate_index(read_json(cache_path), source["name"])
            print(
                f"[cached] {source['name']}: {len(cached['plugins'])} plugins "
                f"(upstream fetch failed: {error})",
                file=sys.stderr,
            )
            return cached
        raise RuntimeError(
            f"{source['name']} could not be fetched and has no last-known-good cache: {error}"
        ) from error


def version_key(version: str) -> tuple[Any, ...]:
    """Sort dotted numeric versions; prereleases rank below the corresponding release."""
    text = str(version)
    match = re.fullmatch(r"(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.-]+))?", text)
    if not match:
        return ((0,) * 8, 0, ((1, text.lower()),))
    numbers = [int(part) for part in match.group(1).split(".")[:8]]
    numbers.extend([0] * (8 - len(numbers)))
    prerelease = match.group(2)
    if not prerelease:
        return (tuple(numbers), 1, ())
    parts: list[tuple[int, Any]] = []
    for part in prerelease.split("."):
        parts.append((0, int(part)) if part.isdigit() else (1, part.lower()))
    return (tuple(numbers), 0, tuple(parts))


def is_prerelease(version: str) -> bool:
    return "-" in str(version)


def valid_plugin(plugin_id: str, plugin: Any, source_name: str) -> bool:
    if not isinstance(plugin_id, str) or not plugin_id.strip() or not isinstance(plugin, dict):
        print(f"[skip] malformed plugin entry in {source_name}", file=sys.stderr)
        return False
    versions = plugin.get("versions")
    channels = plugin.get("channels")
    if not isinstance(versions, dict) or not versions:
        print(f"[skip] {source_name}: {plugin_id} has no versions", file=sys.stderr)
        return False
    if not isinstance(channels, dict) or not channels.get("latest"):
        print(f"[skip] {source_name}: {plugin_id} has no latest channel", file=sys.stderr)
        return False
    if channels["latest"] not in versions:
        print(
            f"[skip] {source_name}: {plugin_id} latest points to a missing version",
            file=sys.stderr,
        )
        return False
    return True


def merge_plugin(
    plugin_id: str, candidates: list[tuple[int, str, dict[str, Any]]]
) -> dict[str, Any]:
    # Lower source priority number wins on same-version artifact conflicts.
    candidates.sort(key=lambda item: item[0])
    versions: dict[str, Any] = {}
    channel_candidates: dict[str, list[str]] = defaultdict(list)

    for _priority, _source_id, plugin in candidates:
        for version, artifact in plugin.get("versions", {}).items():
            if version not in versions:
                versions[version] = copy.deepcopy(artifact)
            elif versions[version].get("sha256") != artifact.get("sha256"):
                print(
                    f"[conflict] {plugin_id}@{version}: keeping higher-priority artifact "
                    f"{versions[version].get('url')}",
                    file=sys.stderr,
                )

        for channel, version in plugin.get("channels", {}).items():
            if version in plugin.get("versions", {}):
                channel_candidates[channel].append(version)

    # Select metadata from the entry advertising the newest latest version.
    metadata_source = max(
        candidates,
        key=lambda item: (version_key(item[2]["channels"]["latest"]), -item[0]),
    )[2]
    result = {
        key: copy.deepcopy(value)
        for key, value in metadata_source.items()
        if key not in {"versions", "channels", "contributors"}
    }

    latest_candidates = [
        version for version in versions if not is_prerelease(version)
    ] or list(versions)
    latest = max(latest_candidates, key=version_key)

    channels: dict[str, str] = {"latest": latest}
    for channel, candidates_for_channel in channel_candidates.items():
        if channel == "latest" or not candidates_for_channel:
            continue
        channels[channel] = max(candidates_for_channel, key=version_key)

    contributors: list[Any] = []
    seen_contributors: set[str] = set()
    for _priority, _source_id, plugin in candidates:
        for contributor in plugin.get("contributors", []) or []:
            marker = json.dumps(contributor, ensure_ascii=False, sort_keys=True)
            if marker not in seen_contributors:
                seen_contributors.add(marker)
                contributors.append(copy.deepcopy(contributor))
    if contributors:
        result["contributors"] = contributors

    result["channels"] = channels
    result["versions"] = dict(sorted(versions.items(), key=lambda item: version_key(item[0])))
    return result


def build() -> dict[str, Any]:
    source_config = read_json(SOURCES_FILE)
    dedupe_config = read_json(DEDUPE_FILE)
    sources = source_config.get("sources")
    duplicates = dedupe_config.get("duplicates", {})
    if not isinstance(sources, list) or len(sources) != 8:
        raise ValueError("sources.json must contain exactly eight sources")

    grouped: dict[str, list[tuple[int, str, dict[str, Any]]]] = defaultdict(list)
    fetched = 0

    # Fetch every source before writing index.json. A first-run failure must not publish a partial index.
    for source in sorted(sources, key=lambda item: int(item["priority"])):
        index = fetch_index(source)
        fetched += 1
        for plugin_id, plugin in index["plugins"].items():
            if plugin_id in duplicates:
                continue
            if not valid_plugin(plugin_id, plugin, source["name"]):
                continue
            grouped[plugin_id].append(
                (int(source["priority"]), source["id"], plugin)
            )

    if fetched != len(sources):
        raise RuntimeError("Not all configured source indexes were loaded")

    merged = {
        plugin_id: merge_plugin(plugin_id, candidates)
        for plugin_id, candidates in sorted(grouped.items())
        if candidates
    }

    return {
        "format": 1,
        "name": "lesbunny's Valenced Mega Repository",
        "description": (
            "A merged catalogue of Valenced community plugins. Packages remain hosted "
            "by their original publishers; duplicate plugins are consolidated."
        ),
        "plugins": merged,
    }


def main() -> int:
    try:
        index = build()
        write_json(OUTPUT_FILE, index)
        print(f"Published {len(index['plugins'])} unique plugins to index.json")
        return 0
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as error:
        print(f"Index refresh failed: {error}", file=sys.stderr)
        print("The existing index.json was left unchanged.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
