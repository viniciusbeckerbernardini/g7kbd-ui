#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Standalone .deb package builder for Debian 13 (Trixie).

Stages the exact package root layout and builds `dist/g7kbd-ui_1.0.0-1_all.deb`
using `dpkg-deb --build --root-owner-group` when available (standard on all Debian
systems without requiring debhelper), or falls back to building the equivalent
GNU `ar` + `control.tar.gz` + `data.tar.gz` archive in pure Python.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_NAME = "g7kbd-ui"
PKG_VERSION = "1.0.0-1"
DEB_FILENAME = f"{PKG_NAME}_{PKG_VERSION}_all.deb"


def _collect_payload() -> list[tuple[str, bytes, int]]:
    """Return sorted list of `(rel_posix_path, bytes, mode)` without leading slash."""
    items: list[tuple[str, bytes, int]] = []

    def add_repo_file(src_rel: str, dst_rel: str, mode: int = 0o644, transform=None) -> None:
        raw = (REPO_ROOT / src_rel).read_bytes()
        if transform is not None:
            raw = transform(raw.decode("utf-8")).encode("utf-8")
        items.append((dst_rel.lstrip("./"), raw, mode))

    add_repo_file("g7kbd.py", "usr/bin/g7kbd", 0o755)
    add_repo_file("g7kbd-hotkeyd.py", "usr/bin/g7kbd-hotkeyd", 0o755)
    add_repo_file("g7kbd-ui", "usr/bin/g7kbd-ui", 0o755)
    add_repo_file("g7kbd_ui/helpers/pkexec_helper.py", "usr/libexec/g7kbd-ui-pkexec-helper", 0o755)
    add_repo_file("g7kbd.py", "usr/share/g7kbd-ui/g7kbd.py", 0o755)
    add_repo_file("g7kbd.conf", "etc/g7kbd.conf", 0o644)
    add_repo_file(
        "60-dellg7-keyboard-lights.rules",
        "usr/lib/udev/rules.d/60-dellg7-keyboard-lights.rules",
        0o644,
    )
    add_repo_file(
        "61-g7kbd-hotkey.hwdb",
        "usr/lib/udev/hwdb.d/61-g7kbd-hotkey.hwdb",
        0o644,
    )

    add_repo_file(
        "systemd/g7kbd.service",
        "usr/lib/systemd/system/g7kbd.service",
        0o644,
        transform=lambda s: s.replace("/usr/local/bin/g7kbd", "/usr/bin/g7kbd"),
    )
    add_repo_file(
        "systemd/g7kbd-resume.service",
        "usr/lib/systemd/system/g7kbd-resume.service",
        0o644,
    )
    add_repo_file(
        "systemd/g7kbd-hotkey.service",
        "usr/lib/systemd/system/g7kbd-hotkey.service",
        0o644,
        transform=lambda s: s.replace("/usr/local/bin/g7kbd-hotkeyd", "/usr/bin/g7kbd-hotkeyd").replace(
            "[Service]\n", "[Service]\nEnvironment=G7KBD=/usr/bin/g7kbd\n"
        ),
    )

    add_repo_file("data/g7kbd-ui.desktop", "usr/share/applications/g7kbd-ui.desktop", 0o644)
    add_repo_file("data/g7kbd-ui.svg", "usr/share/icons/hicolor/scalable/apps/g7kbd-ui.svg", 0o644)
    add_repo_file(
        "data/com.github.viniciusbeckerbernardini.g7kbd_ui.policy",
        "usr/share/polkit-1/actions/com.github.viniciusbeckerbernardini.g7kbd_ui.policy",
        0o644,
    )
    add_repo_file(
        "data/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml",
        "usr/share/metainfo/com.github.viniciusbeckerbernardini.g7kbd_ui.metainfo.xml",
        0o644,
    )
    add_repo_file("LICENSE", "usr/share/doc/g7kbd-ui/copyright", 0o644)

    pkg_dir = REPO_ROOT / "g7kbd_ui"
    for py_file in sorted(pkg_dir.rglob("*.py")):
        rel = py_file.relative_to(REPO_ROOT).as_posix()
        mode = 0o755 if (py_file.stat().st_mode & stat.S_IXUSR) else 0o644
        items.append((f"usr/share/g7kbd-ui/{rel}", py_file.read_bytes(), mode))

    return items


def _control_metadata(installed_kib: int, md5_lines: list[str]) -> dict[str, tuple[bytes, int]]:
    control_text = (
        f"Package: {PKG_NAME}\n"
        f"Version: {PKG_VERSION}\n"
        "Section: utils\n"
        "Priority: optional\n"
        "Architecture: all\n"
        f"Installed-Size: {installed_kib}\n"
        "Depends: python3 (>= 3.11), python3-pyqt6, python3-pyqt6.qtsvg, pkexec | policykit-1, udev, systemd\n"
        "Provides: g7kbd\n"
        "Maintainer: Vinícius Becker Bernardini <vinicius@users.noreply.github.com>\n"
        "Homepage: https://github.com/viniciusbeckerbernardini/g7kbd-ui\n"
        "Description: Graphical RGB keyboard backlight controller for Dell G-Series laptops\n"
        " Native Qt6 / KDE Plasma graphical command center for the 4-zone RGB keyboard\n"
        " backlight of Dell G-Series laptops (AW-ELC 187c:0550 / 187c:0551), built on\n"
        " top of g7kbd.\n"
    ).encode("utf-8")

    postinst = (
        (REPO_ROOT / "debian" / "postinst")
        .read_text(encoding="utf-8")
        .replace("#DEBHELPER#\n", "")
        .encode("utf-8")
    )
    prerm = (
        (REPO_ROOT / "debian" / "prerm")
        .read_text(encoding="utf-8")
        .replace("#DEBHELPER#\n", "")
        .encode("utf-8")
    )
    conffiles = (REPO_ROOT / "debian" / "conffiles").read_bytes()
    md5sums = ("\n".join(md5_lines) + "\n").encode("utf-8")

    return {
        "control": (control_text, 0o644),
        "conffiles": (conffiles, 0o644),
        "postinst": (postinst, 0o755),
        "prerm": (prerm, 0o755),
        "md5sums": (md5sums, 0o644),
    }


def build_with_dpkg_deb(dpkg_deb: str, output_path: Path) -> bool:
    payload = _collect_payload()
    md5_lines: list[str] = []
    total_kib = 0

    with tempfile.TemporaryDirectory(prefix="g7kbd-ui-deb-") as tmpdir:
        root = Path(tmpdir)
        for rel_path, content, mode in payload:
            dst = root / rel_path
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(content)
            os.chmod(dst, mode)
            total_kib += max(1, (len(content) + 1023) // 1024)
            if not rel_path.startswith("etc/"):
                md5_lines.append(f"{hashlib.md5(content).hexdigest()}  {rel_path}")

        deb_meta = root / "DEBIAN"
        deb_meta.mkdir(parents=True, exist_ok=True)
        for fname, (cdata, cmode) in _control_metadata(total_kib, md5_lines).items():
            cpath = deb_meta / fname
            cpath.write_bytes(cdata)
            os.chmod(cpath, cmode)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [dpkg_deb, "--build", "--root-owner-group", str(root), str(output_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return True
        sys.stderr.write(proc.stderr or proc.stdout)
        return False


def _add_dir_to_tar(tf: tarfile.TarFile, arcname: str, mtime: int) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.type = tarfile.DIRTYPE
    info.mode = 0o755
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.mtime = mtime
    tf.addfile(info)


def _add_bytes_to_tar(
    tf: tarfile.TarFile,
    arcname: str,
    data: bytes,
    mode: int,
    mtime: int,
) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.mtime = mtime
    tf.addfile(info, io.BytesIO(data))


def _ar_member(name: str, content: bytes, mtime: int) -> bytes:
    header = (
        f"{name:<16}"
        f"{mtime:<12}"
        f"{0:<6}"
        f"{0:<6}"
        f"{0o100644:<8o}"
        f"{len(content):<10}"
        "`\n"
    ).encode("ascii")
    pad = b"\n" if (len(content) % 2 == 1) else b""
    return header + content + pad


def build_pure_python_deb(output_path: Path) -> Path:
    mtime = int(time.time())
    payload = _collect_payload()
    md5_lines: list[str] = []
    total_kib = 0

    data_buf = io.BytesIO()
    seen_dirs: set[str] = set()

    with gzip.GzipFile(filename="", mode="wb", fileobj=data_buf, mtime=mtime) as gz:
        with tarfile.open(mode="w", fileobj=gz, format=tarfile.GNU_FORMAT) as tf:
            _add_dir_to_tar(tf, "./", mtime)
            seen_dirs.add("./")
            for rel_path, content, mode in payload:
                segments = rel_path.split("/")
                # Ensure every parent directory './usr/', './usr/share/', etc. is added in order!
                for depth in range(1, len(segments)):
                    dir_arc = "./" + "/".join(segments[:depth]) + "/"
                    if dir_arc not in seen_dirs:
                        seen_dirs.add(dir_arc)
                        _add_dir_to_tar(tf, dir_arc, mtime)

                file_arc = "./" + rel_path
                _add_bytes_to_tar(tf, file_arc, content, mode=mode, mtime=mtime)
                total_kib += max(1, (len(content) + 1023) // 1024)
                if not rel_path.startswith("etc/"):
                    md5_lines.append(f"{hashlib.md5(content).hexdigest()}  {rel_path}")

    data_tar_gz = data_buf.getvalue()

    ctrl_buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=ctrl_buf, mtime=mtime) as gz:
        with tarfile.open(mode="w", fileobj=gz, format=tarfile.GNU_FORMAT) as tf:
            _add_dir_to_tar(tf, "./", mtime)
            for fname, (cdata, cmode) in _control_metadata(total_kib, md5_lines).items():
                _add_bytes_to_tar(tf, f"./{fname}", cdata, mode=cmode, mtime=mtime)

    control_tar_gz = ctrl_buf.getvalue()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    ar_archive = (
        b"!<arch>\n"
        + _ar_member("debian-binary", b"2.0\n", mtime)
        + _ar_member("control.tar.gz", control_tar_gz, mtime)
        + _ar_member("data.tar.gz", data_tar_gz, mtime)
    )
    output_path.write_bytes(ar_archive)
    return output_path


def main() -> int:
    dist_dir = REPO_ROOT / "dist"
    deb_path = dist_dir / DEB_FILENAME

    dpkg_deb = shutil.which("dpkg-deb")
    if dpkg_deb and os.environ.get("G7KBD_FORCE_PURE_DEB") != "1":
        print("Construindo pacote .deb via dpkg-deb...")
        if build_with_dpkg_deb(dpkg_deb, deb_path):
            print(f"Pacote Debian 13 (.deb) gerado com sucesso em: {deb_path} ({deb_path.stat().st_size} bytes)")
            return 0

    build_pure_python_deb(deb_path)
    print(f"Pacote Debian 13 (.deb) gerado com sucesso em: {deb_path} ({deb_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
