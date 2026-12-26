# Changelog

## 2026-12-27 — `v18.4`（原生 16 KiB 全量上游同步 + 热压力服务）

- **内核与平台源码同步**：`UniXNU` 合并 `upstream/main`（39 个落后提交）并保留 `#438/#441/#442/#444`；`UniXNU-sheng` 合并 `upstream/main`（80 个落后提交）及 PR `#260/#261/#262/#294/#323/#325/#326`；新增 `ShengChargeAuth` 结构体兼容字段使 `#323` 编译通过。
- **驱动版本升级**：
  - `Adreno740` 升至 `372f906`（`#41`–`#46` + `#35`）
  - `GopFramebuffer` 升至 `68d383b`（上游 `#22`–`#30` + `#21`）
  - `NativeMetal` 重编为 `635fdae`（v15 基底 + `#122` barrier 保护 + `#134` VALU FMA + `#136` scratch 延迟分配，16 KiB 页签名，332 着色器，CDHash `18c4cff16f8675e1837b52935b526391556975d9`）
  - `Ath12kWifi` 加入 `#24/#25/#26/#27`，`QcomIris` 加入 `#4/#5`。
- **关键根因修复**：查明此前 `v16` 全系列静默回 fastboot 的真正原因是构建时**漏替换完整 395 字节 `VROOTKEY`**（而非补丁本身不兼容），并新增端到端脚本 `scripts/build_v18_4_images.py` 强制核验 VROOTKEY、UUID 与 `UNIXNU_XNU_ARCH=arm64e` POST HMAC。
- **热压力服务开启**：启动参数新增 `thermal=1 thermal-level=1`，激活内核内建 `ThermalLevel.cpp` 的 `AppleSMCSensorDispatcher` / `mTPL` 与 IOPMrootDomain 热压力上报，macOS `thermalmonitord` 正式接管系统级热压力。
- **ADT 与配置更新**：`text-fixups` 从 4 条扩充为 6 条；新增 `configs/unixnu-v18.4-16k.toml`（`awdl=1` 开启，`dpu-ubwc=2` / `als=2` / `aks-keybag=1` / `aks-refkey=1` 默认关闭）。
- **脚本与文档**：新增 `scripts/apply_v18_4_sources.py`、`scripts/build_v18_4_images.py` 与 `patches/v18.4/` 全套差分补丁（已过干净基线 `git apply --check` 验证）；全面更新 README、BUILD_GUIDE、COMPONENT_VERSIONS、FLASH_AND_RECOVERY、UPSTREAM_TRACKING，新增 `docs/v18.4-verification.md`。
