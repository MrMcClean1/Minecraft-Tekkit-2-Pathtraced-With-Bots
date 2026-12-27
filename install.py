#!/usr/bin/env python3
"""
Standalone 1-click installer for Tekkit 2 v1.2.6 (Path Traced + Distant Horizons + AI Bots).
Downloads official upstream modpack files, Distant Horizons, and MrMcClean's MIT-licensed
Path Tracer (+ AI Bots where applicable) release JARs into a MultiMC/Prism Launcher instance
or a dedicated multiplayer server folder.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

USER_AGENT = "MrMcClean-GuidedPackInstaller/1.0"

PACK_CONFIG: dict[str, Any] = {
    "repo": "Minecraft-Tekkit-2-Pathtraced-With-Bots",
    "title": "Tekkit 2 v1.2.6 (Path Traced + Distant Horizons + AI Bots)",
    "instance_dir": "Tekkit2-PT",
    "mc_version": "1.12.2",
    "loader": "forge1122",
    "source_kind": "solder",
    "manifest_url": "https://solder.technicpack.net/api/modpack/tekkit-2/1.2.6",
    "dh_jar": "DistantHorizons-3.3.3-1.12.2-forge.jar",
    "dh_url": "https://cdn.modrinth.com/data/uCdwusMi/versions/LUdAElGz/DistantHorizons-3.5.0-1.12.2-forge.jar",
    "max_mem_mb": 6144,
    "disable_client_mods": ["betterfoliage"],
    "server_level_type": "DEFAULT",
}

RELEASE_ASSETS: list[dict[str, Any]] = [
    {
        "filename": "tekkitpt-2.0.61.jar",
        "url": "https://github.com/MrMcClean1/Minecraft-Tekkit-2-Pathtraced-With-Bots/releases/download/v1.0.0/tekkitpt-2.0.61.jar",
        "server": false
    },
    {
        "filename": "tekkitbots-2.1.2.jar",
        "url": "https://github.com/MrMcClean1/Minecraft-Tekkit-2-Pathtraced-With-Bots/releases/download/v1.0.0/tekkitbots-2.1.2.jar",
        "server": true
    },
    {
        "filename": "packmusic-2.0.0.jar",
        "url": "https://github.com/MrMcClean1/Minecraft-Tekkit-2-Pathtraced-With-Bots/releases/download/v1.0.0/packmusic-2.0.0.jar",
        "server": false
    }
]

MIXINBOOTER_JAR = "!mixinbooter-12.8.jar"
MIXINBOOTER_URL = "https://cdn.modrinth.com/data/G1ckZuWK/versions/Sxi2Z9wV/%21mixinbooter-12.8.jar"
FUGUE_JAR = "+Fugue-0.25.5.jar"
FUGUE_URL = "https://cdn.modrinth.com/data/vylTACsh/versions/ijk8Zy92/%2BFugue-0.25.5.jar"

SERVER_SKIP_PATTERNS = (
    "betterfoliage", "optifine", "dynamiclights", "soundfilters", "ambientsounds",
    "custommainmenu", "resourceloader", "fancymenu", "drippyloadingscreen",
    "blur", "smoothfont", "tipthescales", "toastcontrol", "tips", "controlling",
    "mousetweaks", "appleskin", "neat", "jeiintegration", "jeresources",
    "xaerominimap", "xaeroworldmap", "journeymap", "embeddium", "rubidium",
    "sodium", "iris", "oculus", "monocle", "immediatelyfast", "entityculling",
    "sound_physics", "soundphysics", "dynamic-fps", "dynamicfps", "chat_heads",
    "screenshot", "freecam", "minetogether", "discord", "bhmenu", "catalogue",
    "modnametooltip", "enchdesc", "betteradvancements", "packmusic", "tekkitpt",
    "moderntekkitpt", "notenoughcrashes", "findme", "light-overlay", "damagetilt",
)


def http_get_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))


def hash_file(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def verify_cached(path: Path, sha1: str | None, md5: str | None, size: int | None) -> bool:
    if not path.exists():
        return False
    actual = path.stat().st_size
    if size is not None and size == 0:
        return actual == 0
    if actual == 0:
        return False
    if size and size > 0 and actual != size:
        return False
    if sha1:
        return hash_file(path, "sha1") == sha1.lower()
    if md5:
        return hash_file(path, "md5") == md5.lower()
    return True


def encode_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(parsed.path), safe="/:@!$&'()*+,;=-._~")
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, path, parsed.query, parsed.fragment))


def download_to_cache(
    url: str,
    cache_path: Path,
    sha1: str | None = None,
    md5: str | None = None,
    size: int | None = None,
    retries: int = 4,
) -> Path:
    if size is not None and size == 0:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(b"")
        return cache_path
    if verify_cached(cache_path, sha1, md5, size):
        return cache_path
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(cache_path.suffix + f".part.{os.getpid()}")
    safe_url = encode_url(url)
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=90) as resp, tmp.open("wb") as out:
                shutil.copyfileobj(resp, out, length=1 << 16)
            if verify_cached(tmp, sha1, md5, size):
                tmp.replace(cache_path)
                return cache_path
            raise IOError(f"Checksum/size mismatch for {cache_path.name}")
        except Exception as e:
            last_err = e
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            time.sleep(min(6, attempt * 1.5))
    raise RuntimeError(f"Failed to download {url}: {last_err}")


def safe_extract_zip(zip_path: Path, dest_dir: Path, strip_prefix: str = "") -> int:
    count = 0
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = info.filename.replace("\\", "/")
            if strip_prefix and rel.startswith(strip_prefix):
                rel = rel[len(strip_prefix):]
            elif strip_prefix:
                continue
            rel = rel.lstrip("/")
            if not rel:
                continue
            target = (dest_dir / rel).resolve()
            if not str(target).startswith(str(dest_resolved)):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            count += 1
    return count


def install_upstream_files(game_dir: Path, cache_dir: Path, server_mode: bool, workers: int) -> None:
    kind = PACK_CONFIG["source_kind"]
    url = PACK_CONFIG["manifest_url"]
    print(f"[Upstream] Fetching manifest: {url}")
    manifest = http_get_json(url)
    pack_cache = cache_dir / PACK_CONFIG["instance_dir"]

    if kind == "ftb_api":
        files = manifest.get("files", [])
        print(f"[Upstream] Manifest entries: {len(files)} (server_mode={server_mode})")
        cf_extracts = []
        regular = []
        for f in files:
            if server_mode and f.get("clientonly"):
                continue
            furl = f.get("url")
            if not furl:
                continue
            fname = f.get("name", "")
            sha1 = f.get("sha1") or None
            md5 = f.get("md5") or None
            size = int(f["size"]) if f.get("size") is not None else None
            ck = sha1 or md5 or hashlib.sha1(furl.encode("utf-8")).hexdigest()
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", fname)
            cf = pack_cache / ck[:2] / f"{ck}_{safe}"
            if f.get("type") == "cf-extract":
                cf_extracts.append((f, cf))
                continue
            rel_dir = (f.get("path") or "./").replace("\\", "/").lstrip("./")
            dest = game_dir / rel_dir / fname if rel_dir else game_dir / fname
            if server_mode and dest.suffix.lower() == ".jar" and rel_dir.startswith("mods"):
                if any(pat in fname.lower() for pat in SERVER_SKIP_PATTERNS):
                    continue
            regular.append((f, cf, dest))

        for f, cf in cf_extracts:
            download_to_cache(f["url"], cf, f.get("sha1"), f.get("md5"), int(f["size"]) if f.get("size") is not None else None)
            n = safe_extract_zip(cf, game_dir, strip_prefix="overrides/")
            print(f"[Upstream] Extracted {n} override files")

        def _dl(item: tuple[dict[str, Any], Path, Path]) -> str | None:
            f, cf, dest = item
            try:
                download_to_cache(f["url"], cf, f.get("sha1"), f.get("md5"), int(f["size"]) if f.get("size") is not None else None)
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists() or dest.stat().st_size != cf.stat().st_size:
                    shutil.copy2(cf, dest)
                return None
            except Exception as e:
                return f"{f.get('name')}: {e}"

        failed = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for i, fut in enumerate(concurrent.futures.as_completed([ex.submit(_dl, t) for t in regular]), 1):
                err = fut.result()
                if err:
                    failed.append(err)
                if i % 150 == 0 or i == len(regular):
                    print(f"[Upstream] Progress: {i}/{len(regular)} (failed={len(failed)})")
        if len(failed) > 5:
            raise RuntimeError(f"Too many download failures ({len(failed)}): {failed[:5]}")

    elif kind == "solder":
        mods = manifest.get("mods", [])
        print(f"[Upstream] Solder archives: {len(mods)} (server_mode={server_mode})")
        tasks = []
        for m in mods:
            name = m["name"].lower()
            if name == "forge":
                continue
            if server_mode and any(pat in name for pat in SERVER_SKIP_PATTERNS):
                continue
            cf = pack_cache / f"{m['name']}-{m['version']}.zip"
            tasks.append((m, cf))

        def _dl_solder(item: tuple[dict[str, Any], Path]) -> tuple[dict[str, Any], Path]:
            m, cf = item
            download_to_cache(m["url"], cf, md5=m.get("md5") or None, size=int(m.get("filesize") or 0) or None)
            return m, cf

        downloaded = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for i, fut in enumerate(concurrent.futures.as_completed([ex.submit(_dl_solder, t) for t in tasks]), 1):
                downloaded.append(fut.result())
                if i % 30 == 0 or i == len(tasks):
                    print(f"[Upstream] Downloaded {i}/{len(tasks)} archives")
        downloaded.sort(key=lambda pair: pair[0]["name"].lower())
        total = sum(safe_extract_zip(zpath, game_dir) for _, zpath in downloaded)
        print(f"[Upstream] Extracted {total} files")
        if server_mode and (game_dir / "mods").exists():
            for jar in list((game_dir / "mods").glob("*.jar")):
                if any(pat in jar.name.lower() for pat in SERVER_SKIP_PATTERNS):
                    jar.unlink()


def install_overlays_and_dh(repo_dir: Path, game_dir: Path, cache_dir: Path, server_mode: bool) -> None:
    mods_dir = game_dir / "mods"
    mods_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir = game_dir / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)

    # Disable conflicting client mods (e.g. Iris / Monocle on 1.21.1, BetterFoliage on 1.12.2)
    if not server_mode:
        for jar in list(mods_dir.glob("*.jar")):
            if any(pat in jar.name.lower() for pat in PACK_CONFIG["disable_client_mods"]):
                disabled = jar.with_name(jar.name + ".disabled")
                if disabled.exists():
                    disabled.unlink()
                jar.rename(disabled)
                print(f"[Overlay] Disabled conflicting mod: {jar.name}")

    # 1.12.2 MixinBooter (fetched from Modrinth) + Cleanroom Fugue staged inactive
    if PACK_CONFIG["loader"] == "forge1122":
        for old in list(mods_dir.glob("*.jar")):
            ln = old.name.lower()
            if "mixinbootstrap" in ln or "mixinbooter" in ln:
                old.rename(old.with_name(old.name + ".replaced"))
        mb_cache = cache_dir / "common" / MIXINBOOTER_JAR
        download_to_cache(MIXINBOOTER_URL, mb_cache)
        shutil.copy2(mb_cache, mods_dir / MIXINBOOTER_JAR)
        if not server_mode:
            fg_cache = cache_dir / "common" / FUGUE_JAR
            download_to_cache(FUGUE_URL, fg_cache)
            shutil.copy2(fg_cache, mods_dir / (FUGUE_JAR + ".j25only"))

    # Project Ages space_shaders.js Iris guard
    space_js = game_dir / "kubejs" / "client_scripts" / "space_shaders.js"
    if not server_mode and space_js.exists():
        txt = space_js.read_text(encoding="utf-8", errors="replace")
        if "const $PaSpaceIris = Java.loadClass('net.irisshaders.iris.Iris')" in txt:
            txt = txt.replace(
                "const $PaSpaceIris = Java.loadClass('net.irisshaders.iris.Iris')",
                "let $PaSpaceIris = null\ntry { if (Platform.isLoaded('iris')) $PaSpaceIris = Java.loadClass('net.irisshaders.iris.Iris') } catch (e) { $PaSpaceIris = null }",
            ).replace("var paSpaceFailed = false", "var paSpaceFailed = ($PaSpaceIris == null)")
            space_js.write_text(txt, encoding="utf-8")

    # MrMcClean Path Tracer & Bots JARs (check local overlay/mods first, else download from GitHub Release v1.0.0)
    for asset in RELEASE_ASSETS:
        if server_mode and not asset["server"]:
            continue
        fname = asset["filename"]
        local_jar = repo_dir / "overlay" / "mods" / fname
        if local_jar.exists():
            shutil.copy2(local_jar, mods_dir / fname)
        else:
            cached = cache_dir / "releases" / PACK_CONFIG["repo"] / fname
            print(f"[Release] Downloading {fname}...")
            download_to_cache(asset["url"], cached)
            shutil.copy2(cached, mods_dir / fname)

    # Distant Horizons (fetched directly from Modrinth)
    dh_cache = cache_dir / "distanthorizons" / PACK_CONFIG["dh_jar"]
    print(f"[DistantHorizons] Ensuring {PACK_CONFIG['dh_jar']}...")
    download_to_cache(PACK_CONFIG["dh_url"], dh_cache)
    for old in list(mods_dir.glob("DistantHorizons*.jar")):
        if old.name != dh_cache.name:
            old.unlink()
    shutil.copy2(dh_cache, mods_dir / dh_cache.name)

    # Copy tuned configs bundled in this repo
    src_cfg = repo_dir / "config"
    if src_cfg.exists():
        for f in src_cfg.iterdir():
            if not f.is_file():
                continue
            if f.name == "DistantHorizons.server.toml":
                if server_mode:
                    shutil.copy2(f, cfg_dir / "DistantHorizons.toml")
                continue
            if f.name == "DistantHorizons.toml" and server_mode:
                continue
            if f.name == "lwjgl3-3.3.1-template.json":
                continue
            dest = cfg_dir / f.name
            if not dest.exists() or f.name == "DistantHorizons.toml":
                shutil.copy2(f, dest)

    # Audio ON by default for first boot
    if not server_mode:
        opt = game_dir / "options.txt"
        if not opt.exists():
            opt.write_text(
                "soundCategory_master:1.0\n"
                "soundCategory_music:0.5\n"
                "soundCategory_record:1.0\n"
                "soundCategory_weather:0.8\n"
                "soundCategory_block:1.0\n"
                "soundCategory_hostile:1.0\n"
                "soundCategory_neutral:1.0\n"
                "soundCategory_player:1.0\n"
                "soundCategory_ambient:0.8\n"
                "soundCategory_voice:1.0\n"
                "pauseOnLostFocus:false\n",
                encoding="utf-8",
            )
    else:
        props = game_dir / "server.properties"
        if not props.exists():
            props.write_text(
                f"motd=Tekkit 2 v1.2.6 (Path Traced + Distant Horizons + AI Bots)\n"
                f"level-type=DEFAULT\n"
                "enable-command-block=true\n"
                "max-tick-time=180000\n"
                "view-distance=10\n"
                "simulation-distance=8\n",
                encoding="utf-8",
            )


def write_launcher_metadata(repo_dir: Path, inst_dir: Path, launcher_dir: Path) -> None:
    loader = PACK_CONFIG["loader"]
    max_mem = PACK_CONFIG["max_mem_mb"]
    if loader == "forge1122":
        mmc_pack = {
            "formatVersion": 1,
            "components": [
                {"uid": "org.lwjgl", "version": "2.9.4-nightly-20150209", "cachedVersion": "2.9.4-nightly-20150209", "cachedVolatile": True, "dependencyOnly": True},
                {"uid": "net.minecraft", "version": "1.12.2", "cachedVersion": "1.12.2", "important": True},
                {"uid": "net.minecraftforge", "version": "14.23.5.2860", "cachedVersion": "14.23.5.2860"},
            ],
        }
        jvm_args = "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions -XX:MaxGCPauseMillis=25 -XX:+ParallelRefProcEnabled -XX:+AlwaysPreTouch -Dfml.readTimeout=180"
    elif loader == "forge1165":
        mmc_pack = {
            "formatVersion": 1,
            "components": [
                {"uid": "org.lwjgl3", "version": "3.2.2", "cachedVersion": "3.2.2"},
                {"uid": "net.minecraft", "version": "1.16.5", "cachedVersion": "1.16.5", "important": True},
                {"uid": "net.minecraftforge", "version": "36.2.34", "cachedVersion": "36.2.34"},
            ],
        }
        jvm_args = "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions -XX:MaxGCPauseMillis=25 -XX:+ParallelRefProcEnabled -XX:+AlwaysPreTouch"
        # Write conflict-free patches/org.lwjgl3.json providing LWJGL 3.3.1 + Vulkan for MC 1.16.5
        patches = inst_dir / "patches"
        patches.mkdir(parents=True, exist_ok=True)
        tpl = repo_dir / "config" / "lwjgl3-3.3.1-template.json"
        if tpl.exists():
            shutil.copy2(tpl, patches / "org.lwjgl3.json")
    elif loader == "forge1192":
        mmc_pack = {
            "formatVersion": 1,
            "components": [
                {"uid": "net.minecraft", "version": "1.19.2", "cachedVersion": "1.19.2", "important": True},
                {"uid": "net.minecraftforge", "version": "43.4.5", "cachedVersion": "43.4.5"},
            ],
        }
        jvm_args = "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=50 -XX:+AlwaysPreTouch"
    else:
        mmc_pack = {
            "formatVersion": 1,
            "components": [
                {"uid": "net.minecraft", "version": "1.21.1", "cachedVersion": "1.21.1", "important": True},
                {"uid": "net.neoforged", "version": "21.1.268", "cachedVersion": "21.1.268"},
            ],
        }
        jvm_args = "-XX:+UseZGC -XX:+ZGenerational -XX:+AlwaysPreTouch --enable-native-access=ALL-UNNAMED"

    (inst_dir / "mmc-pack.json").write_text(json.dumps(mmc_pack, indent=4) + "\n", encoding="utf-8")
    (inst_dir / "instance.cfg").write_text(
        "InstanceType=OneSix\n"
        f"name={PACK_CONFIG['title']}\n"
        f"JvmArgs={jvm_args}\n"
        f"MaxMemAlloc={max_mem}\n"
        f"MinMemAlloc={min(max_mem, 4096)}\n"
        "OverrideJavaArgs=true\n"
        "OverrideMemory=true\n"
        "ShowConsole=false\n"
        "ShowConsoleOnError=true\n",
        encoding="utf-8",
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=f"Install {PACK_CONFIG['title']}")
    ap.add_argument("--launcher-dir", default="", help="MultiMC or Prism Launcher root directory")
    ap.add_argument("--server", default="", help="Build a dedicated server into this folder instead of a client")
    ap.add_argument("--cache-dir", default=str(Path.home() / ".cache" / "mrmcclean-modpacks"))
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    repo_dir = Path(__file__).resolve().parent
    cache_dir = Path(args.cache_dir)
    server_mode = bool(args.server)

    if server_mode:
        game_dir = Path(args.server)
        game_dir.mkdir(parents=True, exist_ok=True)
    else:
        if not args.launcher_dir:
            print("ERROR: Provide --launcher-dir <MultiMC/Prism folder> or --server <dir>", file=sys.stderr)
            return 2
        launcher_dir = Path(args.launcher_dir)
        inst_dir = launcher_dir / "instances" / PACK_CONFIG["instance_dir"]
        inst_dir.mkdir(parents=True, exist_ok=True)
        write_launcher_metadata(repo_dir, inst_dir, launcher_dir)
        game_dir = inst_dir / ".minecraft"
        game_dir.mkdir(parents=True, exist_ok=True)

    install_upstream_files(game_dir, cache_dir, server_mode, args.workers)
    install_overlays_and_dh(repo_dir, game_dir, cache_dir, server_mode)
    jar_count = len(list((game_dir / "mods").glob("*.jar")))
    print(f"\n[OK] {PACK_CONFIG['title']} installed to {game_dir} ({jar_count} active JARs).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
