#!/usr/bin/env python3
"""End-to-end packaging helper for sheng v18.4 16K (boot_a dual-boot + boot_b direct).

Unlike ad-hoc pack steps that caused every v16 build to silently drop back to
Fastboot, this wrapper *forces* and verifies every identity/seal step:
  1. kernel.macho -> replace FULL 395-byte VROOTKEY from --vroot-ref kernel
  2. verify CONFIG_XNU_OWNER_DATA_VOLUME_UUID / --data-uuid is present in kernel
  3. run seal-source-crypto-kernel.py with UNIXNU_XNU_ARCH=arm64e and verify:
       embedded HMAC == json hmac_sha256 AND sha256(kernel) == json kernel_sha256
  4. patch ADT /chosen/text-fixups (6 v18.4 entries) while preserving 16 GB window
  5. (optional) build --metal-bundle into gpuaddon & append CDHash to trustcache
  6. pack boot_a (kShimC4 + KPMF) and boot_b (v0 direct) with UNXNFAT1
  7. run verify_boot_images.py and round-trip FAT decode check

Example (on Mac with tools on PATH):
  python3 scripts/build_v18_4_images.py \
    --unixnu /path/to/UniXNU \
    --uefi /path/to/uefi-sheng/Mu_Basecore \
    --base-fat /path/to/v15-fat.img \
    --kernel out/.../kernel.macho \
    --vroot-from /path/to/v15/kernel.macho \
    --data-uuid C1A1BED5-0202-4E01-9131-99CA91627DA5 \
    --adt-in /path/to/v15/kernel.macho.adt \
    --gpuaddon /path/to/huanmeng-gpuaddon-v15.bin \
    --trustcache /path/to/huanmeng-trustcache-v15.bin \
    --metal-bundle /path/to/v18-native-metal \
    --metal-cdhash 18c4cff16f8675e1837b52935b526391556975d9 \
    --toml configs/unixnu-v18.4-16k.toml \
    --boot-ref /path/to/sheng-huanmeng-16g-455g-v15.img \
    --dualboot-ref /path/to/boot_a-dualboot-huanmeng-16g-455g-v15.img \
    --out-dir ./dist/v18.4
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO_SCRIPTS = Path(__file__).resolve().parent
V18_4_TEXT_FIXUPS = [
    "dyld_shared_cache_arm64e.03,5de1134,08060037,1f2003d5",
    "dyld_shared_cache_arm64e.03,6fcd28c,3f270071,3f230071",
    "dyld_shared_cache_arm64e.03,6fcd7b4,400900b4,4a000014",
    "dyld_shared_cache_arm64e.03,5dfde50,c332082a,e303162a",
    "appstoreagent,6d3388,412a009021801f91,c12a009021803391",
    "dyld_shared_cache_arm64e.11,7389ac4,cbce2794,7bd32294",
]


def run(cmd, env=None, cwd=None):
    print("+", " ".join(str(x) for x in cmd))
    subprocess.run([str(x) for x in cmd], env=env, cwd=cwd, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--unixnu", type=Path, required=True)
    ap.add_argument("--uefi", type=Path, required=True)
    ap.add_argument("--base-fat", type=Path, required=True)
    ap.add_argument("--kernel", type=Path, required=True, help="Freshly built raw kernel.macho")
    ap.add_argument("--vroot-from", type=Path, required=True, help="Known-good kernel.macho to copy 395B VROOTKEY from")
    ap.add_argument("--data-uuid", required=True, help="Target Data volume UUID already built into --kernel")
    ap.add_argument("--adt-in", type=Path, required=True, help="Input ADT carrying 16GB darwinboot-memory-size")
    ap.add_argument("--gpuaddon", type=Path, required=True, help="Base NGPUADD2 gpuaddon")
    ap.add_argument("--trustcache", type=Path, required=True, help="Base trustcache")
    ap.add_argument("--metal-bundle", type=Path, default=None, help="Optional rebuilt NativeAdrenoMetal.bundle")
    ap.add_argument("--metal-cdhash", default=None, help="CDHash to append to trustcache when using --metal-bundle")
    ap.add_argument("--toml", type=Path, required=True)
    ap.add_argument("--boot-ref", type=Path, required=True)
    ap.add_argument("--dualboot-ref", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()

    py = sys.executable
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    kernel_out = out_dir / "kernel.macho"
    adt_out = out_dir / "kernel.macho.adt"
    gpu_out = out_dir / "kernel.macho.gpuaddon"
    trust_out = out_dir / "kernel.macho.trustcache"

    # 1 & 2: VROOTKEY + UUID
    run([py, REPO_SCRIPTS / "patch_kernel_vroot_uuid.py",
         "--kernel", args.kernel,
         "--vroot-from", args.vroot_from,
         "--old-data-uuid", args.data_uuid,
         "--new-data-uuid", args.data_uuid,
         "--output", kernel_out])

    # 3: seal HMAC
    env = os.environ.copy()
    env["UNIXNU_XNU_ARCH"] = "arm64e"
    run([py, args.unixnu / "scripts/seal-source-crypto-kernel.py", kernel_out], env=env)
    hmac_json = kernel_out.with_suffix(".macho.crypto-hmac.json")
    if not hmac_json.is_file():
        hmac_json = Path(str(kernel_out) + ".crypto-hmac.json")
    data = kernel_out.read_bytes()
    meta = json.loads(hmac_json.read_text())
    assert hashlib.sha256(data).hexdigest() == meta["kernel_sha256"], "kernel sha mismatch after seal"
    hoff = int(meta["hmac_file_offset"], 16)
    assert data[hoff:hoff + 32].hex() == meta["hmac_sha256"], "embedded HMAC mismatch"
    # VROOTKEY cross-check
    ref_bytes = args.vroot_from.read_bytes()
    ri, ki = ref_bytes.find(b"VROOTKEY"), data.find(b"VROOTKEY")
    assert ri > 0 and ki > 0 and data[ki:ki + 395] == ref_bytes[ri:ri + 395], "395B VROOTKEY mismatch"
    print("[OK] VROOTKEY 395B, Data UUID, SHA256 and corecrypto HMAC verified")

    # 4: ADT text-fixups
    cmd = [py, REPO_SCRIPTS / "patch_chosen_text_fixups.py", args.adt_in, adt_out]
    for entry in V18_4_TEXT_FIXUPS:
        cmd += ["--text-fixup", entry]
    run(cmd)

    # 5: gpuaddon / trustcache
    if args.metal_bundle:
        run([py, REPO_SCRIPTS / "repack_gpuaddon_audio.py", args.gpuaddon, gpu_out,
             "--metal-bundle", args.metal_bundle])
        if args.metal_cdhash:
            # Append module using UniXNU's trust-append-module.py if available, else patch_trustcache.py
            append_script = args.unixnu / "scripts" / "trust-append-module.py"
            if append_script.is_file():
                run([py, append_script, args.trustcache, trust_out, args.metal_cdhash])
            else:
                run([py, REPO_SCRIPTS / "patch_trustcache.py", args.trustcache, trust_out,
                     "--cdhash", args.metal_cdhash])
        else:
            shutil.copy2(args.trustcache, trust_out)
    else:
        shutil.copy2(args.gpuaddon, gpu_out)
        shutil.copy2(args.trustcache, trust_out)

    # 6 & 7: pack & verify
    boot_b = out_dir / "sheng-huanmeng-16g-455g-v18.4.img"
    boot_a = out_dir / "boot_a-dualboot-huanmeng-16g-455g-v18.4.img"
    run([py, REPO_SCRIPTS / "pack_boot_images.py",
         "--unixnu", args.unixnu, "--uefi", args.uefi,
         "--base-fat", args.base_fat, "--toml", args.toml,
         "--adt", adt_out, "--kernel", kernel_out, "--hmac-json", hmac_json,
         "--gpuaddon", gpu_out, "--trustcache", trust_out,
         "--boot-ref", args.boot_ref, "--dualboot-ref", args.dualboot_ref,
         "--out-boot-b", boot_b, "--out-boot-a", boot_a])
    run([py, REPO_SCRIPTS / "verify_boot_images.py", "--boot-a", boot_a, "--boot-b", boot_b])
    print(f"\nDone:\n  {boot_a}\n  {boot_b}")


if __name__ == "__main__":
    main()
