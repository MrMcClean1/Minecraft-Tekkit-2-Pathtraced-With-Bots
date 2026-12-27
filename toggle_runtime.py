#!/usr/bin/env python3
"""
Reversible 1.12.2 runtime switcher: Forge 14.23.5.2860 (Java 8) <-> Cleanroom 0.7.14-alpha (Java 25).

Works for both MultiMC client instances and dedicated servers while keeping worlds, configs,
and shared mods completely intact.

Examples:
  python toggle_1122_runtime.py --status
  python toggle_1122_runtime.py --instance SevTechAges-PT --mode cleanroom25
  python toggle_1122_runtime.py --instance SevTechAges-PT --mode forge8
  python toggle_1122_runtime.py --server-dir D:/MinecraftServer-Archive/Tekkit2-PT --mode cleanroom25
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


FORGE8_MMC_PACK = {
    "components": [
        {
            "cachedName": "LWJGL 2",
            "cachedVersion": "2.9.4-nightly-20150209",
            "cachedVolatile": True,
            "dependencyOnly": True,
            "uid": "org.lwjgl",
            "version": "2.9.4-nightly-20150209",
        },
        {
            "cachedName": "Minecraft",
            "cachedRequires": [{"suggests": "2.9.4-nightly-20150209", "uid": "org.lwjgl"}],
            "cachedVersion": "1.12.2",
            "important": True,
            "uid": "net.minecraft",
            "version": "1.12.2",
        },
        {
            "cachedName": "Forge",
            "cachedRequires": [{"equals": "1.12.2", "uid": "net.minecraft"}],
            "cachedVersion": "14.23.5.2860",
            "uid": "net.minecraftforge",
            "version": "14.23.5.2860",
        },
    ],
    "formatVersion": 1,
}

CLEANROOM25_MMC_PACK = {
    "components": [
        {
            "cachedName": "Minecraft",
            "cachedRequires": [{"suggests": "2.9.4-nightly-20150209", "uid": "org.lwjgl"}],
            "cachedVersion": "1.12.2",
            "important": True,
            "uid": "net.minecraft",
            "version": "1.12.2",
        },
        {
            "cachedName": "LWJGL 3",
            "cachedVersion": "3.4.3",
            "uid": "org.lwjgl",
            "version": "3.4.3",
        },
        {
            "cachedName": "Cleanroom",
            "cachedRequires": [
                {"equals": "1.12.2", "uid": "net.minecraft"},
                {"equals": "3.4.3", "uid": "org.lwjgl"},
            ],
            "cachedVersion": "0.7.14-alpha",
            "uid": "net.minecraftforge",
            "version": "0.7.14-alpha",
        },
    ],
    "formatVersion": 1,
}

FORGE8_JVM_ARGS = (
    "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions -XX:MaxGCPauseMillis=25 "
    "-XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=45 -XX:G1HeapRegionSize=16M "
    "-XX:G1ReservePercent=20 -XX:G1MixedGCCountTarget=4 -XX:InitiatingHeapOccupancyPercent=20 "
    "-XX:G1MixedGCLiveThresholdPercent=90 -XX:SurvivorRatio=32 -XX:MaxTenuringThreshold=1 "
    "-XX:+ParallelRefProcEnabled -XX:+ExplicitGCInvokesConcurrent -XX:+AlwaysPreTouch "
    "-XX:+PerfDisableSharedMem -XX:+UseStringDeduplication -Dfml.readTimeout=180"
)

CLEANROOM25_JVM_ARGS = (
    "-XX:+UseZGC -XX:+UseCompactObjectHeaders -XX:+AlwaysPreTouch "
    "-XX:+PerfDisableSharedMem --enable-native-access=ALL-UNNAMED -Dfml.readTimeout=180"
)

# Mods that belong exclusively to Forge Java 8 and conflict with Cleanroom Java 25
J8_ONLY_PATTERNS = (
    "mixinbooter",
    "mixinbootstrap",
    "smoothfont",
    "betterfps",
    "phosphor",
    "serializationisbad",
    "censoredasm",
    "sledgehammer",
    "configanytime",
)

# Companion mods needed exclusively by Cleanroom Java 25
J25_ONLY_PATTERNS = (
    "+fugue",
    "fugue-",
    "scalar-",
)


def detect_java(mmc_dir: Path, major: int) -> str:
    if major == 8:
        candidates = [
            mmc_dir / "java" / "jdk8u504-b01-jre" / "bin" / "javaw.exe",
            Path(r"C:\Program Files\Java\jre1.8.0_503\bin\javaw.exe"),
        ]
        for base in (Path(r"C:\Program Files\Eclipse Adoptium"), Path(r"C:\Program Files\Java")):
            if base.exists():
                for d in sorted(base.glob("*8*"), reverse=True):
                    candidates.append(d / "bin" / "javaw.exe")
    else:
        candidates = [
            mmc_dir / "java" / "jdk-25.0.5+8-jre" / "bin" / "javaw.exe",
        ]
        for base in (Path(r"C:\Program Files\Eclipse Adoptium"), Path(r"C:\Program Files\Java")):
            if base.exists():
                for d in sorted(base.glob("*25*"), reverse=True):
                    candidates.append(d / "bin" / "javaw.exe")
    for p in candidates:
        if p.exists():
            return str(p).replace("\\", "/")
    return "javaw"


def update_instance_cfg(cfg_path: Path, updates: dict[str, str]) -> None:
    lines = cfg_path.read_text(encoding="utf-8").splitlines() if cfg_path.exists() else []
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        if "=" in line:
            k = line.split("=", 1)[0].strip()
            if k in updates:
                out.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
    cfg_path.write_text("\n".join(out) + "\n", encoding="utf-8")


def toggle_mods_dir(mods_dir: Path, mode: str, mmc_dir: Path | None = None) -> tuple[int, int]:
    enabled = 0
    disabled = 0
    if not mods_dir.exists():
        return enabled, disabled

    # Ensure Cleanroom companion jars exist if switching to cleanroom25
    if mode == "cleanroom25" and mmc_dir:
        src_j25 = mmc_dir / "instances" / "TekkitSMP-J25" / ".minecraft" / "mods"
        for name in ("+Fugue-0.25.5.jar", "scalar-1.12.2-2.11.1.jar"):
            if not (mods_dir / name).exists() and not (mods_dir / (name + ".j25only")).exists():
                if (src_j25 / name).exists():
                    shutil.copy2(src_j25 / name, mods_dir / (name + ".j25only"))

    if mode == "cleanroom25":
        # Disable J8-only active jars -> .j8only
        for f in list(mods_dir.glob("*.jar")):
            if any(p in f.name.lower() for p in J8_ONLY_PATTERNS):
                dst = f.with_name(f.name + ".j8only")
                if dst.exists():
                    dst.unlink()
                f.rename(dst)
                disabled += 1
        # Enable .j25only jars -> .jar
        for f in list(mods_dir.glob("*.j25only")):
            dst = f.with_name(f.name[: -len(".j25only")])
            if dst.exists():
                dst.unlink()
            f.rename(dst)
            enabled += 1
    else:
        # Disable J25-only active jars -> .j25only
        for f in list(mods_dir.glob("*.jar")):
            if any(p in f.name.lower() for p in J25_ONLY_PATTERNS):
                dst = f.with_name(f.name + ".j25only")
                if dst.exists():
                    dst.unlink()
                f.rename(dst)
                disabled += 1
        # Restore .j8only jars -> .jar
        for f in list(mods_dir.glob("*.j8only")):
            dst = f.with_name(f.name[: -len(".j8only")])
            if dst.exists():
                dst.unlink()
            f.rename(dst)
            enabled += 1
    return enabled, disabled


def get_instance_mode(inst_dir: Path) -> str:
    pack_json = inst_dir / "mmc-pack.json"
    if not pack_json.exists():
        return "unknown"
    data = json.loads(pack_json.read_text(encoding="utf-8"))
    comps = data.get("components", [])
    mc_ver = next((str(c.get("version", "")) for c in comps if c.get("uid") == "net.minecraft"), "")
    if mc_ver != "1.12.2":
        return f"mc-{mc_ver or 'unknown'}"
    for comp in comps:
        if comp.get("uid") == "net.minecraftforge":
            ver = str(comp.get("version", ""))
            if "cleanroom" in str(comp.get("cachedName", "")).lower() or ver.startswith("0."):
                return f"cleanroom25 ({ver})"
            return f"forge8 ({ver})"
    return "non-1.12.2"


def switch_multimc_instance(mmc_dir: Path, inst_name: str, mode: str) -> None:
    inst_dir = mmc_dir / "instances" / inst_name
    if not inst_dir.exists():
        raise FileNotFoundError(f"MultiMC instance not found: {inst_dir}")

    patches_active = inst_dir / "patches"
    patches_staged = inst_dir / "patches.cleanroom"
    template_patches = mmc_dir / "instances" / "TekkitSMP-J25" / "patches"

    if mode == "cleanroom25":
        if not patches_active.exists():
            if patches_staged.exists():
                patches_staged.rename(patches_active)
            elif template_patches.exists():
                shutil.copytree(template_patches, patches_active)
            else:
                raise RuntimeError("Cleanroom patches not found in patches.cleanroom or TekkitSMP-J25/patches")
        (inst_dir / "mmc-pack.json").write_text(json.dumps(CLEANROOM25_MMC_PACK, indent=4) + "\n", encoding="utf-8")
        update_instance_cfg(
            inst_dir / "instance.cfg",
            {
                "JavaPath": detect_java(mmc_dir, 25),
                "JavaVersion": "25.0.5",
                "JvmArgs": CLEANROOM25_JVM_ARGS,
                "IgnoreJavaCompatibility": "true",
                "OverrideJavaArgs": "true",
                "OverrideJavaLocation": "true",
            },
        )
    else:
        if patches_active.exists():
            if patches_staged.exists():
                shutil.rmtree(patches_staged)
            patches_active.rename(patches_staged)
        (inst_dir / "mmc-pack.json").write_text(json.dumps(FORGE8_MMC_PACK, indent=4) + "\n", encoding="utf-8")
        update_instance_cfg(
            inst_dir / "instance.cfg",
            {
                "JavaPath": detect_java(mmc_dir, 8),
                "JavaVersion": "1.8.0",
                "JvmArgs": FORGE8_JVM_ARGS,
                "IgnoreJavaCompatibility": "false",
                "OverrideJavaArgs": "true",
                "OverrideJavaLocation": "true",
            },
        )

    en, dis = toggle_mods_dir(inst_dir / ".minecraft" / "mods", mode, mmc_dir)
    print(f"[MultiMC] {inst_name} -> {mode} (enabled {en} jars, stashed {dis} jars)")


def switch_server_dir(server_dir: Path, mode: str) -> None:
    if not server_dir.exists():
        raise FileNotFoundError(f"Server directory not found: {server_dir}")
    marker = server_dir / "runtime-mode.txt"
    marker.write_text(mode + "\n", encoding="utf-8")
    en, dis = toggle_mods_dir(server_dir / "mods", mode)
    print(f"[Server] {server_dir.name} -> {mode} (enabled {en} jars, stashed {dis} jars)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Switch 1.12.2 packs between Forge Java 8 and Cleanroom Java 25.")
    ap.add_argument("--multimc-dir", default=str(Path.home() / "Desktop" / "MultiMC"))
    ap.add_argument("--instance", help="MultiMC instance folder name to switch.")
    ap.add_argument("--server-dir", help="Dedicated server directory to switch.")
    ap.add_argument("--mode", choices=["forge8", "cleanroom25"], help="Target runtime mode.")
    ap.add_argument("--status", action="store_true", help="List runtime modes for all 1.12.2 MultiMC instances.")
    args = ap.parse_args()

    mmc_dir = Path(args.multimc_dir)
    if args.status:
        inst_root = mmc_dir / "instances"
        if inst_root.exists():
            for d in sorted(inst_root.iterdir()):
                if d.is_dir():
                    m = get_instance_mode(d)
                    if m.startswith(("forge8", "cleanroom25")):
                        print(f"  {d.name:24s} : {m}")
        return 0

    if not args.mode:
        ap.error("--mode is required unless --status is passed")
    if args.instance:
        switch_multimc_instance(mmc_dir, args.instance, args.mode)
    if args.server_dir:
        switch_server_dir(Path(args.server_dir), args.mode)
    if not args.instance and not args.server_dir:
        ap.error("Specify --instance or --server-dir")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
