# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests verifying generated .deb archive structure and parent directory ordering."""

from __future__ import annotations

import importlib.util
import io
import subprocess
import tarfile
from pathlib import Path


def test_pure_python_deb_contains_valid_ordered_parent_dirs(tmp_path: Path) -> None:
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "build-deb.sh"
    spec = importlib.util.spec_from_loader(
        "build_deb_mod",
        importlib.machinery.SourceFileLoader("build_deb_mod", str(script_path)),
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    deb_out = tmp_path / "g7kbd-ui_1.0.0-1_all.deb"
    mod.build_pure_python_deb(deb_out)
    assert deb_out.is_file()

    data_bytes = subprocess.check_output(["ar", "p", str(deb_out), "data.tar.gz"])
    with tarfile.open(fileobj=io.BytesIO(data_bytes), mode="r:gz") as tf:
        seen_dirs: set[str] = set()
        members = tf.getmembers()
        names = {m.name for m in members}
        assert "./usr/bin/g7kbd-ui" in names
        assert "./usr/share/g7kbd-ui/g7kbd.py" in names
        for m in members:
            if m.isdir():
                seen_dirs.add(m.name.rstrip("/"))
            else:
                parent = m.name.rsplit("/", 1)[0]
                assert parent in seen_dirs, f"Diretório pai ausente antes de {m.name}: {parent}"
