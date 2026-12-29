#!/usr/bin/env python3
"""Patch a built DeepSeek Harness Linux AppImage for desktop integration and updates.

Upstream's electron-builder Linux target produces an AppImage that:

* ships only one icon, ``usr/share/icons/hicolor/1024x1024/apps/deepseek-harness.png``.
  The hicolor theme's index.theme does not list a 1024x1024 directory, so
  ``Gtk.IconTheme.lookup_icon('deepseek-harness', <size>)`` returns None for every
  size and desktop environments fall back to a plain document icon.
* writes ``StartupWMClass=DeepSeek Harness`` in deepseek-harness.desktop while the
  actual Electron window reports ``WM_CLASS=deepseek-ai-dsh-desktop``. Cinnamon's
  window list then cannot associate the window with its desktop entry and shows
  a generic gear icon.

The unsigned build also omits ``resources/app-update.yml``. Upstream's desktop
update coordinator refuses to check for updates unless that file exists, so the
workflow passes ``--update-url`` to embed a generic feed pointing at the rolling
``stable-linux.yml`` release asset.

This script unpacks the AppImage, adds the missing hicolor sizes (generated from
the existing 1024px source), fixes StartupWMClass, and repacks the AppImage with
the original runtime. It is idempotent.

Usage: python3 patch_linux_appimage.py /path/to/deepseek-harness-*.AppImage \\
           --update-url https://github.com/<owner>/<repo>/releases/download/dsh-linux-update-feed \\
           [--channel stable]
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import argparse
from pathlib import Path

# The exact directory list is read from the hicolor index.theme at run time; this
# fallback covers the sizes present on Ubuntu 24.04's hicolor theme.
FALLBACK_SIZES = (16, 22, 24, 32, 36, 48, 64, 72, 96, 128, 192, 256, 512)
DESKTOP_NAME = "deepseek-harness.desktop"
ICON_NAME = "deepseek-harness"
ICON_REL = "usr/share/icons/hicolor/1024x1024/apps/deepseek-harness.png"
WM_CLASS = "deepseek-ai-dsh-desktop"
UPDATER_CACHE_DIR = "deepseek-harness-updater"
UPDATE_CONFIG_REL = "resources/app-update.yml"


def hicolor_app_dirs() -> list[tuple[str, int]]:
    """Return (directory name, pixel size) pairs for every numeric hicolor apps dir."""
    index = Path("/usr/share/icons/hicolor/index.theme")
    if index.is_file():
        for line in index.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("Directories="):
                out: list[tuple[str, int]] = []
                for entry in line.split("=", 1)[1].split(","):
                    if not entry.endswith("/apps"):
                        continue
                    name = entry.split("/", 1)[0]
                    if "x" not in name:
                        continue
                    base = name.split("@", 1)[0]
                    try:
                        n = int(base.split("x", 1)[0])
                    except ValueError:
                        continue
                    scale = int(name.split("@", 1)[1]) if "@" in name else 1
                    out.append((name, n * scale))
                if out:
                    return out
    out = []
    for n in FALLBACK_SIZES:
        out.append((f"{n}x{n}", n))
        out.append((f"{n}x{n}@2", n * 2))
    return out


def patch_desktop(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    replaced = False
    new_lines: list[str] = []
    for line in lines:
        if line.startswith("StartupWMClass="):
            new_lines.append(f"StartupWMClass={WM_CLASS}\n")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines[-1] += "\n"
        new_lines.append(f"StartupWMClass={WM_CLASS}\n")
    path.write_text("".join(new_lines), encoding="utf-8")


def run(cmd: list[str], **kwargs) -> None:
    subprocess.run(cmd, check=True, **kwargs)


def make_sizes(root: Path) -> list[tuple[str, int]]:
    src = root / ICON_REL
    if not src.is_file():
        raise SystemExit(f"icon source not found: {src}")
    pairs = hicolor_app_dirs()
    for dirname, px in pairs:
        dst_dir = root / "usr/share/icons/hicolor" / dirname / "apps"
        dst_dir.mkdir(parents=True, exist_ok=True)
        dst = dst_dir / f"{ICON_NAME}.png"
        # Convert with ImageMagick: same source, exact pixel size, strip metadata.
        run(["convert", str(src), "-resize", f"{px}x{px}", "-strip", f"PNG32:{dst}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return pairs


def find_resources_dir(root: Path) -> Path:
    """Locate the Electron resources directory inside an extracted AppImage."""
    direct = root / "resources"
    if (direct / "app.asar").is_file():
        return direct
    for asar in sorted(root.glob("**/resources/app.asar")):
        return asar.parent
    return direct


def write_update_config(root: Path, url: str, channel: str) -> Path:
    """Write the generic update feed consumed by electron-updater on Linux."""
    resources = find_resources_dir(root)
    resources.mkdir(parents=True, exist_ok=True)
    target = resources / "app-update.yml"
    target.write_text(
        "provider: generic\n"
        f"url: {url.rstrip('/')}\n"
        f"channel: {channel}\n"
        f"updaterCacheDirName: {UPDATER_CACHE_DIR}\n",
        encoding="utf-8",
    )
    return target


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Patch the desktop entry, icon sizes and update feed of a DeepSeek Harness AppImage.",
    )
    parser.add_argument("appimage", help="path to deepseek-harness-*.AppImage")
    parser.add_argument(
        "--update-url",
        default=os.environ.get("DSH_UPDATE_URL", ""),
        help="generic update feed base URL (defaults to $DSH_UPDATE_URL)",
    )
    parser.add_argument(
        "--channel",
        default=os.environ.get("DSH_UPDATE_CHANNEL", "stable"),
        help="update channel written to app-update.yml (default: stable)",
    )
    args = parser.parse_args()
    appimage = Path(args.appimage).resolve()
    if not appimage.is_file():
        raise SystemExit(f"AppImage not found: {appimage}")
    if not os.access(appimage, os.X_OK):
        os.chmod(appimage, os.stat(appimage).st_mode | 0o111)

    offset = int(subprocess.check_output([str(appimage), "--appimage-offset"], text=True).strip())
    with appimage.open("rb") as fh:
        runtime = fh.read(offset)

    with tempfile.TemporaryDirectory(prefix="dsh-appimage-patch-") as tmp:
        tmpdir = Path(tmp)
        run([str(appimage), "--appimage-extract"], cwd=tmpdir, stdout=subprocess.DEVNULL)
        root = tmpdir / "squashfs-root"
        if not root.is_dir():
            raise SystemExit("--appimage-extract did not create squashfs-root")

        desktop = root / DESKTOP_NAME
        if not desktop.is_file():
            raise SystemExit(f"desktop entry not found in AppImage: {desktop}")
        patch_desktop(desktop)

        pairs = make_sizes(root)
        print(f"desktop patched; icon sizes: {len(pairs)}")

        if args.update_url:
            config = write_update_config(root, args.update_url, args.channel)
            print(f"update feed embedded at {config.relative_to(root)} -> {args.update_url}")
        else:
            print("::warning::no --update-url given; AppImage will have no in-app update source")

        sqfs = tmpdir / "new.squashfs"
        run(["mksquashfs", str(root), str(sqfs), "-noappend", "-comp", "zstd",
             "-b", "131072", "-no-xattrs", "-no-fragments", "-all-root"],
            stdout=subprocess.DEVNULL)

        patched = appimage.with_name(appimage.name + ".patched")
        with patched.open("wb") as fh:
            fh.write(runtime)
            with sqfs.open("rb") as src:
                shutil.copyfileobj(src, fh)
        os.chmod(patched, os.stat(appimage).st_mode)

        got = int(subprocess.check_output([str(patched), "--appimage-offset"], text=True).strip())
        if got != offset:
            raise SystemExit(f"patched AppImage offset mismatch: {got} != {offset}")
        os.replace(patched, appimage)
        print(f"patched {appimage} ({appimage.stat().st_size} bytes)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
