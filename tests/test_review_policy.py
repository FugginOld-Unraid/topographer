#!/usr/bin/env python3
"""Pins the mechanically checkable claims in docs/review-policy.md.

The policy names seams by function and file. A rename would leave it silently
protecting code that no longer exists, so the names are asserted here. Prose is
not testable and is not tested. Also runs gotcha 2's self-containment grep,
which CONTRIBUTING documented but nothing executed.
"""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def test_one_path_injection_barrier():
    """589f0b9 — the barrier lives in exactly one place; both stores call it."""
    assert "def guarded_path(" in read("renderers", "html", "_guard.py")
    for mod in ("store.py", "widget_store.py"):
        src = read("renderers", "html", mod)
        assert "from _guard import guarded_path" in src, mod
        assert "def guarded_path(" not in src, f"{mod} re-inlined the barrier"


def test_identity_owns_link_resolution():
    """238f737 — endpoints resolve through the index, not by raw identifier."""
    src = read("core", "identity.py")
    for fn in ("def node_id(", "def build_index(", "def resolve_links("):
        assert fn in src, fn


def test_ingest_projects_cards():
    """79d8e61 — foreign cards are projected at the one place they enter."""
    assert "def project(" in read("renderers", "card.py")
    assert "card.project(" in read("renderers", "html", "topo_server.py")


def test_widget_fetch_is_ssrf_guarded():
    """238f737 — every collector-backed fetcher checks net.allowed() first."""
    src = read("widgets", "fetchers.py")
    assert "def _guarded(" in src and "net.allowed(" in src
    for fn in ("proxmox", "unifi"):
        body = src.split(f"\ndef {fn}(", 1)[1].split("\ndef ", 1)[0]
        assert "_guarded(" in body, f"{fn}() no longer passes the SSRF guard"


def test_widget_secret_policy_is_one_module():
    """238f737 — mask/whitelist/inherit in one place, applied on restore too."""
    assert "def clean(" in read("widgets", "policy.py")
    # the call site is `wpolicy.clean(` — match the alias, not a substring of it
    assert "wpolicy.clean(" in read("renderers", "html", "topo_server.py")


def test_export_id_resolves_against_the_store():
    """879b12e — the id in the header comes from os.listdir, not the query."""
    src = read("renderers", "html", "topo_server.py")
    assert "store.ids()" in src
    assert "quote(" in src, "the second layer was removed"


def test_linux_scanner_is_self_contained():
    """Gotcha 2 — scan_host pipes this file alone over SSH. Stdlib only."""
    bad = re.findall(
        r"^(?:from|import) (?:core|renderers|collectors|scanners|make_)\S*",
        read("scanners", "make_linux_topo.py"),
        re.M,
    )
    assert not bad, f"repo imports in make_linux_topo.py: {bad}"


def test_perf_iface_rejects_the_cleaned_label():
    """8b2effa — clean() strips '(R)', the perf counter keeps it as '[r]'."""
    src = read("scanners", "make_pc_topo.py")
    assert "def perf_iface(" in src
    assert "perf_iface(clean(" in src, "the raw-vs-cleaned regression guard is gone"


def test_uninstaller_go_script_check_exists():
    """a094297 — the sed that edits the Unraid boot config stays tested."""
    src = read("tests", "test_uninstall_unraid.sh")
    assert "TOPO_BOOT" in src, "the test could touch a real /boot/config"


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(vars().copy().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except AssertionError as e:
                fails += 1
                print(f"FAIL {name}: {e}")
    print("review-policy pins ok" if not fails else f"{fails} failed")
    sys.exit(1 if fails else 0)
