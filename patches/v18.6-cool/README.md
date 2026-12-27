# v18.6-cool 16K 源码补丁说明

本目录内的 8 个 patch 文件与 `submodule-pins.json` 完整还原本仓库当前实机在跑的 **`v18.6-cool`（原生 16 KiB，120W 快充修复 + 2026-12-27 上游全量同步 + 紧缩温控曲线 + `lite=1`）** 内核与驱动源码。

## 1. 精确上游基线

| 仓库 | 上游基线 commit | 对应 patch |
| :--- | :--- | :--- |
| `UniXNU/UniXNU` | `ef97191f` | `UniXNU-upstream-to-v18.6-cool.patch` |
| `UniXNU/UniXNU-sheng` | `82b9ecf` | `UniXNU-sheng-upstream-to-v18.6-cool.patch` |
| `UniXNU/NativeMetal` | `100be55`（含 `#137`） | `NativeMetal-100be55-to-v18.6-cool.patch` |
| `UniXNU/Adreno740` | `f24b2ab`（含 `#41`–`#45`） | `Adreno740-main-to-v18.6-cool.patch` |
| `UniXNU/GopFramebuffer` | `94af491`（含 `#22`–`#30`） | `GopFramebuffer-main-to-v18.6-cool.patch` |
| `UniXNU/Ath12kWifi` | `aa9a1b0`（含 `#26`） | `Ath12kWifi-main-to-v18.6-cool.patch` |
| `UniXNU/QcomIris` | `3944d59`（含 `#4`） | `QcomIris-main-to-v18.6-cool.patch` |
| `UniXNU/QcomCamera` | `e84684d` | `QcomCamera-main-to-v18.6-cool.patch` |

## 2. 相对 `v18.4` 的核心变更

1. **修复 120W 小米私有快充（`v18.5`）**：
   - 恢复 `ShengBattmgr.{c,h}` 与 `ShengChargeAuth.{c,h}` 的 `sheng` 原生 ADSP 属性 ID 表（解决上游 `4596929` 属性左移导致 `svid=0`/`adapter=0`/双电荷泵不工作、退化为 11W 慢充的问题），同时保留 `ShengBattery.cpp` 的 USB-C/DP 检测优化与 PD `limit_due = 0` 保护。
   - 宿主机三套充电单测（`check-battery-host.py`、`check-charger-auth-host.py`、`check-charge-thermal-host.py`）全部通过。
2. **合入 2026-12-27 上游一二档更新（`v18.6`）**：
   - `Adreno740 #47`：recovery replay 切 CPU TTBR0 前先确认 ring 0 空闲。
   - `NativeMetal #137` + `#138`（`driver_rev = 59b5b02`，16 KiB 页签名，339 条缓存，CDHash `f1ec777b37d34e6928a1af2ce86eee791cd19979`）：正式合入 Turnip YCbCr CSC + UBWC4 unpair + 统一持久化 `air-v3 + pso-v1` 缓存 + Adreno 740 片上 GMEM 提升，保留 `#134`/`#136`/`#117`/`#100`。
   - `QcomIris #8`：向 VideoToolbox 汇报 HEVC Main / Main 10 硬解能力。
   - `Ath12kWifi #28` + `UniXNU-sheng #328`：扫描完成主动上报扫描成功与 `APPLE80211_M_SCAN_CACHE_UPDATED`。
   - `UniXNU #450` + `#452`：上游 XNU 12377 通用内核补丁、跨容器 APFS 卷暴露与解锁后重启 PowerLog。
   - `UniXNU-sheng #332`：`dp=3` 延迟注册外接 DP 与 `dispext0` 直到热插拔。
   - `UniXNU-sheng #329` + `GopFramebuffer #31` + `QcomCamera #1`：QRTR 方向发布（`orient=1`）、旋转能力声明、音频 HAL 拆分、摄像头隐私灯、`system_profiler` 隐藏 VMM、电池健康汇报及 ISP BT.709 色彩管线。
3. **深度降温与控温优化（`v18.6-cool`）**：
   - 收紧 `package/ThermalLevel.h` 温控曲线至 **CPU `82/88/93°C`**、**GPU `78/84/90°C`**（原上游默认为 `90/95/110°C` 与 `85/90/110°C`）。
   - 启动配置 `configs/unixnu-v18.6-cool-16k.toml` 开启 **`lite=1`**，配合 `#296` 屏蔽高耗电无用 Apple 后台服务（保留 SSH、iCloud 设置、AWDL、`sched-daemon-ecore=1`）。
