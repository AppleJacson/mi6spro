# v18.4 16K 源码补丁说明

本目录内的 6 个 patch 文件与 `submodule-pins.json` 完整还原本仓库当前实机在跑的 **v18.4（原生 16 KiB）** 内核与驱动源码。

## 1. 精确上游基线（全部为官方公开仓库已推送 commit）

| 仓库 | 上游基线 commit | 对应 patch |
| :--- | :--- | :--- |
| `UniXNU/UniXNU` | `ef97191f` | `UniXNU-upstream-to-v18.4.patch` |
| `UniXNU/UniXNU-sheng` | `82b9ecf` | `UniXNU-sheng-upstream-to-v18.4.patch` |
| `UniXNU/NativeMetal` | `349bfcf` | `NativeMetal-349bfcf-to-v18.4.patch` |
| `UniXNU/Adreno740` | `f24b2ab`（含 #41–#45） | `Adreno740-main-to-v18.4.patch` |
| `UniXNU/GopFramebuffer` | `94af491`（含 #22–#30） | `GopFramebuffer-main-to-v18.4.patch` |
| `UniXNU/Ath12kWifi` | `aa9a1b0`（含 #26） | `Ath12kWifi-main-to-v18.4.patch` |

## 2. 一键检查 / 应用

把 `UniXNU` 与 `UniXNU-sheng` 两个 clone 放在同一父目录下（`UniXNU-sheng` 的子模块已 `git submodule update --init`）：

```bash
# 只做应用前检查（不修改任何文件）
python3 scripts/apply_v18_4_sources.py --workspace /path/to/workspace --dry-run

# 实际打补丁 + checkout 指定的子模块 commit
python3 scripts/apply_v18_4_sources.py --workspace /path/to/workspace --apply
```

所有 patch 均已做过干净 clone `git apply --check` 测试。导出时排除了 `gitlink` 指针 diff（子模块由 `submodule-pins.json` 单独对齐），所以不会因为子模块未拉取而报错。

## 3. 主要合入内容

- **`UniXNU`**：`upstream/main`（含 #435 的 8 个 arm64e 内核补丁、SMBFS prelink、`__NATIVE_RODATA` 修复、#444 icon-cache）+ `#438`（IOServicePM active/thunk）+ `#441`（TouchCoalesce）+ `#442`（`sched-daemon-ecore` E 核后台调度）+ 子模块指向新版 Adreno740 / GopFramebuffer / NativeMetal。
- **`UniXNU-sheng`**：`upstream/main`（80 个提交，含 QcomCamera/Virtual UVC、QcomDwc3 USB-C/DP、AKS keybag 支持、`dpu-vblank`、#291 MMIO 排空、#279 DPU VBlank、#273 麦克风 2ms）+ `#260`（蓝牙 sleep-quiesced）+ `#261`（Wi-Fi 802.1X）+ `#262`（awdl dp_mode sysctl）+ `#294`（WillSleep 充电温控）+ `#325`（PCIe0 GCC sleep vote）+ `#323`（快充/电池/refkey 改动）+ `#326`（显示旋转 + 虚拟键盘 + ShengAls 加速度计）+ Ath12kWifi `#24/#25/#26/#27` + QcomIris `#4/#5`。
- **`NativeMetal`**：v15 稳版基线（含 `#129` YCbCr GPU CSC、并行着色器编译等）+ `#122`（barrier 不退出，缓存 tag `v122-barrier1`）+ `#134`（FMA 走 VALU `ir3_nosalu`）+ `#136`（scratch 延迟分配）。
- **保留的设备私有项**：`ShengUfs/RootLayout.h` 目标分区为 `"macos"`（双系统分区）、`CONFIG_XNU_OWNER_DATA_VOLUME_UUID="C1A1BED5-0202-4E01-9131-99CA91627DA5"`（本机 UUID，换机必须改）、`-fmacro-prefix-map` 防止 `__PRELINK_TEXT` 溢出。
