# 渲染机实测报告与细节审查清单（2026-12-06）

> 依据 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 在 Windows + RTX 4060 渲染机上按 **T0 → T4** 顺序完成全流程验证。本文档记录实测环境、量化结果、图像核查结论及待审查修复的细节问题，供开发机侧审查与迭代。

## 1. 测试环境

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows |
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB) |
| Blender | 5.1.2 |
| Python | 3.13.14 (`uv`) |
| 基准 Commit | `5d574fc` (`main` @ PR #43) |
| 验证分支 | `chore/render-machine-verify-2026-12-06` |

## 2. T0–T4 验证汇总

| 阶段 | 执行命令 / 范围 | 结论 | 核心数据与说明 |
| --- | --- | --- | --- |
| **T0** | `ruff` + `pytest` + `manifest_tool validate` + `replicate spec-check` | **通过** | 初跑 `pytest` 为 217/218（`test_portable_path_never_leaks_absolute_paths` 在 Windows 下因 `"/somewhere/..."` 无盘符返回 `is_absolute() == False` 失败）；修复 [tools/replicate.py](../tools/replicate.py) `portable_path()` 后 **218 passed**；`ruff check` 与 `ruff format --check`（239 文件）通过；`manifest validate` `[OK]`；`spec-check` `errors=0, design_gaps=2`（已知缺口 `window_couplet`、`entrance_door`） |
| **T1** | `blender_detail_audit.py`（B1 25 资产）+ `manifest_tool detail-budget --strict` | **几何通过 / 贴图密度失败** | 25/25 B1 资产在 Blender 5.1.2 中几何审计 0 findings、`build_errors=0`（`hero` 14/14、`mid` 9/9、`small` 2/2）；但 `detail-budget --strict` 退出码 1：`TEXEL_DENSITY_LOW[wall_plaster_aged]`（627 px/m < 1024 px/m），且 `checked=2, low=1, missing_image=28` |
| **T2** | `scenes/vintage_old_school/build_zone1.py` | **通过** | 重建 33 件 Zone 1 资产，产出 8 张 Hero 粘土 3/4 视图及 `Cam_01` / `Cam_02` 教室总装粘土预览；黑板框与粉笔槽、深窗洞（≥ 0.2 m）与气窗分格、墙裙腰线/踢脚线、小物车削/倒角及贴地均达标（门框/门扇不在 `Cam_01`/`Cam_02` 视野及 `HERO_QA_ASSETS` 中未单独出图） |
| **T3** | `tools.replicate run`（`Cam_01_ClassroomHero`、`Cam_04_ExteriorFacadeWide`） | **探针跑通 / 太阳灯效果未显影** | 两镜均正常触发 `lighting="rig+sun_lamp"`（未降级 `fallback_sun`）；`Cam_01` iter 7 `overall=0.461`（旧粘土 0.448）；`Cam_04` iter 4 `overall=0.485`（旧粘土 0.498）；但粘土图未见阳光斑与投影（见问题 #2） |
| **T4** | `lookdev_and_render.py`（`ONLY_CAMS=Cam_01_ClassroomHero,Cam_04_ExteriorFacadeWide`）+ `replicate score` + `scene_qa` | **已出成片并打分** | 112 资产加载完毕，`NONE_SLOTS: []`；`Cam_01` iter 8 `overall=0.544`（旧 0.537），`tone=1.000`，`compare-lighting` **PASS**；`Cam_04` iter 5 `overall=0.404`（旧 0.417），`compare-lighting` **FAIL**（见问题 #1） |

### T3 / T4 量化明细

| 镜头 | 轮次 / 模式 | overall | layout | structure | detail | elements | tone | color | `sun_rotation_deg` / EV (`p50`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_01_ClassroomHero` | iter 7 / `clay` | `0.4609` | *(info-only)* | `0.0112` | `0.4880` | `0.6977` | — | — | `228.0°` / EV `-3.213` (`0.13191`, target `0.12476`) |
| `Cam_01_ClassroomHero` | iter 8 / `lookdev` | `0.5438` | `0.4006` | `0.0593` | `0.8471` | `null` | `1.0000` | `0.5813` | `228.0°` / EV `+0.480` (`0.12261`, target `0.12476`) |
| `Cam_04_ExteriorFacadeWide` | iter 4 / `clay` | `0.4854` | *(info-only)* | `0.0655` | `0.6702` | `0.6002` | — | — | `314.3°` / EV `-3.062` (`0.13858`, target `0.13079`) |
| `Cam_04_ExteriorFacadeWide` | iter 5 / `lookdev` | `0.4036` | `0.0000` | `0.1194` | `0.9796` | `null` | `0.5714` | `0.1828` | `314.3°` / EV `-0.032` (`0.12795`, target `0.13079`) |

- `check-render --check-sharpness`：
  - `Cam_01`：`PASS | mean=100.89 std=41.94 blown=0.001% crushed=0.0% lap_var=241.3`
  - `Cam_04`：`PASS | mean=99.12 std=39.13 blown=0.0% crushed=0.01% lap_var=325.37`
- `compare-lighting`：
  - `Cam_01`：**PASS**（`exposure=-0.05st shadows=-0.45st lit=-0.05 warm=-0.03 localC×0.69`）
  - `Cam_04`：**FAIL**（`exposure=-0.08st shadows=+1.02st lit=+0.02 warm=-0.22 localC×1.18`，触发 `SHADOWS_CRUSHED`、`SATURATION_MISMATCH`、`COLOR_TEMPERATURE_MISMATCH`）

> 台账新增行已提交至 [Cam_01_ClassroomHero.ledger.jsonl](../scenes/vintage_old_school/replication/Cam_01_ClassroomHero.ledger.jsonl) 与 [Cam_04_ExteriorFacadeWide.ledger.jsonl](../scenes/vintage_old_school/replication/Cam_04_ExteriorFacadeWide.ledger.jsonl)。渲染产物与诊断图按规范保留在渲染机本地 `scenes/vintage_old_school/qa/replication/` 下（gitignored）。

---

## 3. 供审查与修复的细节问题清单

### 问题 #1（T4 / P0）：`Cam_04_ExteriorFacadeWide` 光影背阴、机位遮挡、屋顶形式与树冠退化

- **实测依据**：`Cam_04_ExteriorFacadeWide` `iter_005`（`overall=0.4036`, `layout=0.000`, `structure=0.1194`, `tone=0.5714`, `color=0.1828`）与 `compare-lighting` FAIL。
- **具体表现与细节问题**：
  1. **缺直射金光与树叶光斑**：`sun_rotation_deg=314.3` 令面向镜头的主砖墙立面与庭院基本处于背光漫射阴影中，成片呈阴天冷灰蓝色调，与参考图暖金夕阳+地面树斑反差极大（`shadows=+1.02st`, `warm=-0.22`, `sat=-0.19`）。
  2. **机位偏斜与前景遮挡**：相机偏在建筑右前侧，前景左下角被 `yard_bicycle_shed` 屋顶大面积遮挡；入口门廊 `ext_entrance_portico_canopy` 被挤到画面最右边缘（探针 `bbox=[0.849, 0.5234, 0.9948, 0.7812]`），入口三级台阶（`ext_entrance_stone_steps`）被部分遮挡，参考图左侧连廊翼楼、通知栏（`yard_notice_kiosk`）和入口绿色双开门（`entrance_door`）均错位或缺失。
  3. **屋顶形式不匹配**：参考图为四坡瓦屋顶（`hip_roof`），实机模型仍为双坡山墙顶（`ext_pitched_roof_main`）。
  4. **前景树冠呈现球团状**：`tree_sycamore_hero_a` 树冠仍呈三个明显的圆球团外轮廓，枝叶层间负空间通透度不足。

### 问题 #2（T3 / P0）：粘土探针太阳灯 `_ProbeClaySun` 在 Nishita 天空曝光下被淹没

- **代码位置**：[tools/blender_shot_probe.py](../tools/blender_shot_probe.py) `_add_clay_sun()` 与 `_light_and_expose()`
- **实测依据**：`Cam_01` `iter_007` 与 `Cam_04` `iter_004` 的 `probe.json` 均记录 `lighting="rig+sun_lamp"`、`sun_lamp.energy=4.0`，但 `auto_expose_camera` 为压住 Nishita 天空亮度将 `EV` 调至 `-3.213` / `-3.062`。在该曝光下 `energy=4.0` 的太阳灯相对天空漫射光弱了一个数量级以上，导致 **Cam_01 与 Cam_04 粘土图几乎完全呈均匀冷灰，未出现阳光斑与清晰投影**（而 `build_zone1.py` 渲染的 `02_gate3_zone1_classroom_clay.png` 可打出明显入窗光斑与课桌影子）。
- **审查建议**：在 `_add_clay_sun` 中将太阳灯能量按 Nishita 天空辐照度标定（或暂压低 EEVEE 探针天空权重），确保粘土图中阳光斑与阴影边缘清晰可读，从而真实参与 `structure` 结构线评分。

### 问题 #3（T4 / P1）：`Cam_01_ClassroomHero` Q4 光影达标，但机位、数量与局部色彩仍未过线

- **实测依据**：`Cam_01_ClassroomHero` `iter_008`（`overall=0.5438` vs 旧 `0.5369`）。
- **正向确认**：B1 新建 25 件资产 + Q4 灯光装置下，入窗金光与空间层次明显改善，`tone` 从旧基线 `0.7143` 提升到 **`1.0000`**，`compare-lighting` 通过（`exposure=-0.05st shadows=-0.45st lit=-0.05 warm=-0.03 localC×0.69`），`check-render` 通过（`lap_var=241.3`）。
  - *注*：由于本次新生成的 `05_final_cam01_classroom_golden.png` 已经通过 `analyze_lighting_match`，若覆盖提交仓库中原有 `renders/` 文件会触发 [tests/test_q4_lighting.py](../tests/test_q4_lighting.py) 中 `test_v1_finals_fail_lighting_gate` 断言失败；因此验证时通过 `git restore` 保持仓库基线图未改动，新成片保留在本地 `qa/replication/Cam_01_ClassroomHero/iter_008/render.png`。后续更新成片时需同步调整或替换该回归测试。
- **待修细节**：
  1. `layout=0.4006`、`structure=0.0593`：机位比参考图更靠前且略偏右，前景仅见 `6` 张双人课桌（参考图约 `10` 张），需优先校准 `Cam_01` 焦距与相机位置，并补齐清单设计缺口 `window_couplet`（窗间红字竖幅）。
  2. `color=0.5813 < 0.60`：墙面与天花整体色调偏暖橙，相比参考图缺少冷青暗部对比，绿墙裙与黑板绿度略暗闷。

### 问题 #4（T1 / 门禁阻断）：`wall_plaster_aged` 贴图像素密度不足及 `missing_image=28`

- **代码/清单位置**：[scenes/vintage_old_school/scene_manifest.json](../scenes/vintage_old_school/scene_manifest.json)、[tools/detail_budget.py](../tools/detail_budget.py)
- **实测输出**：
  ```text
  TEXEL_DENSITY_LOW[wall_plaster_aged]: 627 px/m (1254 px over 2 m) < 1024 px/m required by `arch_ceiling_beam_bay`; regenerate at >= 2048 px or shrink tile_size_m
  Texel density: checked=2 low=1 missing_image=28
  ```
- **审查建议**：
  1. 决策是将 `wall_plaster_aged` 重生成 `>= 2048 px` 贴图，还是核实并将 `tile_size_m` 从 `2.0` 调小至满足 `>= 1024 px/m`（按 `1254 px` 算 `tile_size_m <= 1.22`）。
  2. 核查 `audit_texel_density` 统计的 `missing_image=28`：确认清单 `textures` 中路径/命名与 `scenes/vintage_old_school/refs/textures/` 实际文件的映射是否一致。

### 问题 #5（T0 / 已随 PR #44 修复）：Windows 下 `portable_path` 绝对路径脱敏兼容

- **代码位置**：[tools/replicate.py](../tools/replicate.py) `portable_path()`
- **已修复**：Windows 上 `Path("/somewhere/else/render.png").is_absolute()` 返回 `False`，导致 `test_portable_path_never_leaks_absolute_paths` 失败且 POSIX 风格外部路径未脱敏；已在 `portable_path()` 中补充 `posix.startswith("/")` 判断，修复后全量 218 条 `pytest` 用例在 Windows Python 3.13.14 下 100% 通过。
