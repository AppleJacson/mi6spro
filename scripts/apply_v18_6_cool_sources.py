#!/usr/bin/env python3
"""Apply the sheng v18.4 16K source patches onto a UniXNU workspace.

Expected workspace layout (created by cloning UniXNU, UniXNU-sheng and submodules):
  WORKSPACE/UniXNU/
  WORKSPACE/UniXNU-sheng/          (or pass --unixnu / --sheng explicitly)

Patches live next to this repository's patches/v18.4/ directory and are generated
against exact public upstream commits (listed in docs/COMPONENT_VERSIONS.md).
Submodules that must be checked out at specific commits are listed in
patches/v18.4/submodule-pins.json.

Usage:
  python3 scripts/apply_v18_4_sources.py --workspace /path/to/unixnu-huanmeng --dry-run
  python3 scripts/apply_v18_4_sources.py --workspace /path/to/unixnu-huanmeng --apply
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

PATCH_BASE = Path(__file__).resolve().parents[1] / "patches" / "v18.6-cool"

PATCH_PLAN = [
    ("UniXNU", Path("UniXNU"), "ef97191f", "UniXNU-upstream-to-v18.6-cool.patch"),
    ("UniXNU-sheng", Path("UniXNU-sheng"), "82b9ecf", "UniXNU-sheng-upstream-to-v18.6-cool.patch"),
    ("NativeMetal", Path("UniXNU/drivers/NativeMetal"), "100be55", "NativeMetal-100be55-to-v18.6-cool.patch"),
    ("Adreno740", Path("UniXNU/drivers/Adreno740"), "f24b2ab", "Adreno740-main-to-v18.6-cool.patch"),
    ("GopFramebuffer", Path("UniXNU/drivers/GopFramebuffer"), "94af491", "GopFramebuffer-main-to-v18.6-cool.patch"),
    ("Ath12kWifi", Path("UniXNU-sheng/drivers/Ath12kWifi"), "aa9a1b0", "Ath12kWifi-main-to-v18.6-cool.patch"),
    ("QcomIris", Path("UniXNU-sheng/drivers/QcomIris"), "3944d59", "QcomIris-main-to-v18.6-cool.patch"),
    ("QcomCamera", Path("UniXNU-sheng/drivers/QcomCamera"), "e84684d", "QcomCamera-main-to-v18.6-cool.patch"),
]


def run(cmd, cwd=None, check=True):
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f"Command failed: {' '.join(str(x) for x in cmd)}\n{result.stdout}\n{result.stderr}")
    return result


def repo_head(repo: Path) -> str:
    return run(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()


def check_patch(repo: Path, patch: Path) -> tuple[bool, str]:
    result = run(["git", "apply", "--check", str(patch)], cwd=repo, check=False)
    return result.returncode == 0, result.stderr.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True,
                        help="Root containing UniXNU/ and UniXNU-sheng/ checkouts")
    parser.add_argument("--apply", action="store_true", help="Actually apply patches and check out pins")
    parser.add_argument("--dry-run", action="store_true", help="Check patch applicability only (default)")
    args = parser.parse_args()
    ws = args.workspace.expanduser().resolve()
    pins_all = json.loads((PATCH_BASE / "submodule-pins.json").read_text())
    # Local fallback: author pin a097c090 (RootLayout.h -> "macos") was never pushed.
    # Upstream d9cdb02c + patches/ShengUfs/0001-rootlayout-use-macos-partition.patch
    # yields the same working tree (see docs/COMPONENT_VERSIONS.md).
    pins_all["UniXNU-sheng"]["drivers/ShengUfs"] = "d9cdb02ce0f9a601224612cbbc791dc71c101801"

    failures = 0
    for label, rel_dir, expected_base, patch_name in PATCH_PLAN:
        repo = ws / rel_dir
        patch = PATCH_BASE / patch_name
        if not repo.is_dir():
            print(f"[MISS] {label}: {repo} does not exist (clone/fetch submodules first)")
            failures += 1
            continue
        head = repo_head(repo)
        ok, err = check_patch(repo, patch)
        status = "APPLIES" if ok else "ALREADY-APPLIED/CLEAN-CHECK-FAILED"
        if ok and not head.startswith(expected_base):
            print(f"[WARN] {label}: HEAD is {head[:12]}, patch expects base {expected_base} (still applies)")
        print(f"[{status}] {label} ({patch_name}): {err[:120]}")
        if not ok:
            # Check whether the patch is already applied (idempotency).
            rev_ok = run(["git", "apply", "--reverse", "--check", str(patch)], cwd=repo, check=False).returncode == 0
            if rev_ok:
                print(f"  -> Already applied cleanly in {label}")
            else:
                failures += 1

    # Map submodule relative path -> base commit for patched submodules.
    patched_sub_base = {
        ("UniXNU", "drivers/NativeMetal"): "100be55",
        ("UniXNU", "drivers/Adreno740"): "f24b2ab",
        ("UniXNU", "drivers/GopFramebuffer"): "94af491",
        ("UniXNU-sheng", "drivers/Ath12kWifi"): "aa9a1b0",
        ("UniXNU-sheng", "drivers/QcomIris"): "3944d59",
        ("UniXNU-sheng", "drivers/QcomCamera"): "e84684d",
    }

    # 1) Align submodule commits FIRST:
    #    - patched submodules -> checkout their *base* commit, then `git apply` below brings them to final content
    #    - unpatched submodules -> checkout their target pin commit directly.
    if args.apply and not args.dry_run:
        for parent, subpins in pins_all.items():
            parent_repo = ws / parent
            for sub_rel, sha in subpins.items():
                target_ref = patched_sub_base.get((parent, sub_rel), sha)
                sub_repo = ws / parent / sub_rel
                mode_desc = "base-for-patch" if (parent, sub_rel) in patched_sub_base else "pin"
                print(f"[PIN:{mode_desc}] {parent}/{sub_rel} -> {target_ref[:12]}")
                if not (sub_repo / ".git").exists():
                    run(["git", "submodule", "update", "--init", sub_rel], cwd=parent_repo, check=False)
                if not (sub_repo / ".git").exists():
                    run(["git", "clone", "https://github.com/UniXNU/" + Path(sub_rel).name + ".git", str(sub_repo)], check=False)
                # Ensure the commit object is present in this submodule (fetch from origin if missing).
                have = run(["git", "-C", str(sub_repo), "cat-file", "-e", target_ref], check=False)
                if have.returncode != 0:
                    run(["git", "-C", str(sub_repo), "fetch", "-q", "origin", target_ref])
                run(["git", "-C", str(sub_repo), "checkout", "--detach", target_ref])

    # 2) Apply source patches AFTER pins are set.
    if args.apply and not args.dry_run and failures == 0:
        for label, rel_dir, _, patch_name in PATCH_PLAN:
            run(["git", "-C", str(ws / rel_dir), "apply", str(PATCH_BASE / patch_name)])
        # ShengUfs fallback patch (macos partition binding), outside patches/v18.6-cool.
        sufs_patch = Path(__file__).resolve().parents[1] / "patches/ShengUfs/0001-rootlayout-use-macos-partition.patch"
        sufs_repo = ws / "UniXNU-sheng/drivers/ShengUfs"
        chk = run(["git", "-C", str(sufs_repo), "apply", "--check", str(sufs_patch)], check=False)
        if chk.returncode == 0:
            run(["git", "-C", str(sufs_repo), "apply", str(sufs_patch)])
            print("[APPLIED] ShengUfs 0001-rootlayout-use-macos-partition.patch")
        else:
            print("[SKIP] ShengUfs patch already applied or not applicable")
        print("\nAll v18.6-cool patches applied and submodule pins set.")
    elif not (args.apply and not args.dry_run):
        print("\nDry-run complete (use --apply to apply).")


if __name__ == "__main__":
    main()
