# 渲染机实测报告（Round 4：R9 / R10 / R11 环境套件全量验证）

> 目标受众：开发机（Mac 端）AI / 维护者。本报告基于 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 13–15 节（R9、R10、R11）在 Windows 渲染机上对栈顶分支 `feat/env-kits-street-terrain`（PR #55 / #56 / #57，commit `6f9ac98`）执行完整实机验收。

## 1. 环境与基线摘要

- **测试分支**：`chore/render-machine-verify-r4-2026-12-07`（基于 `feat/env-kits-street-terrain` @ `6f9ac98`）
- **环境**：Blender 5.1.2 / Python 3.13.14 (`uv`) / Windows / NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB) / commit `6f9ac98`

### 模板格式汇总（可直接对照第 7 / 13 / 14 / 15 节）

```text
环境：Blender 5.1.2 / Python 3.13.14 / Windows / RTX 4060 Laptop GPU / commit 6f9ac98
R9：kit-expand 一致=是；建出 13/13；detail FAIL：cor_floor (3358 < 4000, hero)、cor_ceiling (3172 < 4000, hero)；尺寸超差：无（最大 0.05 cm ≤ 1 cm，XY 偏心最大 1.92 cm < 5 cm，min_z=0.00 cm）；粘土预览问题：tools.replicate run 因缺少 shot_spec/reference_image 预检失败（改用 blender_shot_probe.py 实出 Cam_01~Cam_03 正常，无接缝/悬空）
R10：kit-expand 一致=是；screen-budget under=0；建出 23/23（总 40/40）；detail FAIL：无（0/23）；尺寸超差：无（最大 0.05 cm ≤ 2 cm，XY 偏心最大 3.50 cm < 5 cm，min_z=0.00 cm）；最慢构件 sch_roof 1.02 秒；粘土预览问题：几何/贴合无异常（仅 Cam_02_Gate 右前景门墩略遮挡右扇门叶）
R11：kit-expand 一致=是；screen-budget under=0；建出 40/40；detail FAIL：无（0/40）；尺寸超差：无（新增 17 项最大 0.05 cm ≤ 2 cm，XY 偏心 0.00 cm，min_z=0.00 cm）；最慢构件 sch_roof 1.02 秒（land_ground 0.16 秒 ≤ 60 秒，其余 ≤ 0.23 秒 ≤ 30 秒）；粘土预览问题（Cam_04 / Cam_05）：几何/地形挖低/斑马线/树池/坡面落位均正常；仅 Cam_05_HillForest 前景右侧行道树与近山坡面占幅较满
```

---

## 2. 纯 Python 测试与静态检查

| 检查命令 | 结果 | 关键输出 |
| --- | --- | --- |
| `uv run pytest tests/test_env_kits.py tests/test_env_kits_outdoor.py tests/test_env_kits_street_terrain.py -q` | PASS (`0`) | `70 passed in 78.97s` |
| `uv run pytest -q` | FAIL (`1`) | `430 passed, 1 failed`；唯一失败为 `tests/test_replication_loop.py::test_portable_path_never_leaks_absolute_paths`（已知 PR #54 Windows 修复尚未合入 `#55–#57` 分支栈） |
| `manifest_tool kit-expand scenes/kit_demo_classroom/scene_manifest.json` | PASS (`0`) | `environments=2 added=0 updated=0 orphans=0 pruned=0` |
| `manifest_tool kit-expand scenes/kit_demo_schoolyard/scene_manifest.json` | PASS (`0`) | `environments=4 added=0 updated=0 orphans=0 pruned=0` |
| `manifest_tool screen-budget scenes/kit_demo_classroom/scene_manifest.json --strict` | PASS (`0`) | `cameras=3 assets=13 under=0 over=1 unseen=0`（`over`: `cls_sash_1740x1740` `hero -> mid`） |
| `manifest_tool screen-budget scenes/kit_demo_schoolyard/scene_manifest.json --strict` | PASS (`0`) | `cameras=5 assets=40 under=0 over=0 unseen=0` |
| `tools.lookdev plan scenes/kit_demo_classroom/scene_manifest.json` | PASS (`0`) | `materials=10 errors=0 warnings=0` |
| `tools.lookdev plan scenes/kit_demo_schoolyard/scene_manifest.json` | PASS (`0`) | `materials=19 errors=0 warnings=0` |

---

## 3. Blender 单构件独立建包验收（R9 / R10 / R11 指定脚本）

7 个指定 `build.py` 全部在 Blender 5.1.2 `--factory-startup --python-exit-code 1` 下退出码 `0`、保存 `asset.blend` 且 `[detail] -> PASS`：

| 归属 | 脚本 | 耗时 | `[detail]` 实测结果 |
| --- | --- | --- | --- |
| R9 | `scenes/kit_demo_classroom/assets/cls_wall_north/build.py` | 1.01 s | `tier=hero polys=11388 parts=29 raw_box_area=0.00 cuboid_share=0.34 sharp=0.12 -> PASS` |
| R10 | `scenes/kit_demo_schoolyard/assets/sch_wall_south/build.py` | 0.88 s | `tier=hero polys=15430 parts=195 raw_box_area=0.45 cuboid_share=0.58 sharp=0.12 -> PASS` |
| R10 | `scenes/kit_demo_schoolyard/assets/yard_gate/build.py` | 0.80 s | `tier=hero polys=14686 parts=79 raw_box_area=0.00 cuboid_share=0.05 sharp=0.04 -> PASS` |
| R11 | `scenes/kit_demo_schoolyard/assets/street_bay_x1/build.py` | 0.94 s | `tier=hero polys=24502 parts=663 raw_box_area=0.00 cuboid_share=0.27 sharp=0.12 -> PASS` |
| R11 | `scenes/kit_demo_schoolyard/assets/street_lamp/build.py` | 0.69 s | `tier=hero polys=4530 parts=33 raw_box_area=0.00 cuboid_share=0.00 sharp=0.11 -> PASS` |
| R11 | `scenes/kit_demo_schoolyard/assets/land_ground/build.py` | 0.82 s | `tier=hero polys=12339 parts=1 raw_box_area=0.00 cuboid_share=0.00 sharp=0.96 -> PASS` |
| R11 | `scenes/kit_demo_schoolyard/assets/land_conifer_2/build.py` | 0.65 s | `tier=hero polys=1168 parts=14 raw_box_area=0.00 cuboid_share=0.00 sharp=0.22 -> PASS` |

---

## 4. 全量 Gate 3 细节审计 + 包围盒 / 底心 / 耗时实测

### 4.1 细节审计（`tools/blender_detail_audit.py`）

- **R9 `scenes/kit_demo_classroom`（`qa/detail_budget_r9.json`）**：`audited=13, build_errors=0, with_findings=2`
  - **PASS (11/13)**：`cls_wall_north`, `cls_wall_south`, `cls_wall_west`, `cls_sash_1740x1740`, `cls_floor`, `cls_ceiling`, `cor_wall_east`, `cor_wall_west`, `cor_sash_1740x1740`, `cor_sash_1140x540` (`tier=mid`), `cor_door_892x2082_l` 全部 0 findings。
  - **FAIL (2/13)**：
    - `cor_floor`（清单 `tier="hero"`）：`polys=3358 < 4000 (hero budget)` → `DETAIL_LOW_POLY[cor_floor]`
    - `cor_ceiling`（清单 `tier="hero"`）：`polys=3172 < 4000 (hero budget)` → `DETAIL_LOW_POLY[cor_ceiling]`
- **R10 + R11 `scenes/kit_demo_schoolyard`（`qa/detail_budget_r11.json`）**：`audited=40, build_errors=0, with_findings=0`
  - 清单全部 40 个资产（含 R10 的 23 个 `sch_*`/`yard_*` 与 R11 新增的 17 个 `street_*`/`land_*`）均使用 `tier="auto"`，按机位推算预算后 **40/40 零 findings 全通过**。

### 4.2 真实 Blender 包围盒、底面中心原点与构建耗时

对两套场景共 53 个 `bpy_script` 资产逐一在 Blender `--factory-startup` 下执行 `build()` 并对 `depsgraph` 评估网格统计世界空间包围盒与耗时：

| 范围 | 资产数 | 尺寸误差最大值 (vs `dimensions_m`) | 底心 XY 偏移最大值 | 最低点 `min_z` 最大绝对值 | 最慢单构件耗时 |
| --- | --- | --- | --- | --- | --- |
| R9 (`kit_demo_classroom`) | 13 | `0.05 cm` (`cor_sash_1740x1740`, 标准 ≤ 1 cm) | `1.92 cm` (`cls_wall_north`, 标准 < 5 cm) | `0.00 cm` | `cls_floor` **0.43 s** |
| R10 (`sch_*` + `yard_*`) | 23 | `0.05 cm` (`sch_sash_1440x1740`, 标准 ≤ 2 cm) | `3.50 cm` (`sch_portico` / `sch_pilaster`, 标准 < 5 cm) | `0.002 cm` | `sch_roof` **1.02 s** (≤ 30 s) |
| R11 新增 (`street_*` + `land_*`) | 17 | `0.05 cm` (`land_broadleaf_2`, 标准 ≤ 2 cm) | `0.00 cm` (标准 < 5 cm) | `0.00 cm` | `street_bay_x1` **0.23 s**；`land_ground` **0.16 s** (≤ 60 s) |

---

## 5. 粘土总装预览与逐项看图检查

### 5.1 `tools.replicate run` 在 kit 示例场景上的预期外行为

按手册直接执行：

```powershell
uv run python -m tools.replicate run scenes/kit_demo_classroom/scene_manifest.json --camera Cam_01_ClassroomWide --note "R9 kit smoke"
```

退出码 `1`，在预检阶段拦截：

```text
[Cam_01_ClassroomWide] preflight blockout: errors=2 warnings=0
  [error] (blockout) NO_SHOT_SPEC: camera has no shot_spec.elements: run `replicate init` and edit the draft
  [error] (blockout) NO_REFERENCE: camera.reference_image is not set
```

**原因**：两个套件示范场景没有参考图（`reference_image`）与 `shot_spec`，因此 R9/R10/R11 手册中直接写 `tools.replicate run ...` 会触发 P5 preflight 拦截。本次使用底层总装探针 `tools/blender_shot_probe.py --assemble --mode clay --res 1024 --samples 16` 完成全部 8 个机位的 Blender 粘土预览；所有 8 份 `probe.json` 均未发现缺失代理物体（`proxies=[]`）。

### 5.2 逐镜头检查结果

1. **R9 `Cam_01_ClassroomWide` / `Cam_02_Corridor` / `Cam_03_WestWindows`**：
   - 教室与外廊共享隔墙（`cor_wall_west`）两侧对接严密，无穿帮缝隙或重叠；高窗（`cor_sash_1140x540`）、外廊大窗（`cor_sash_1740x1740`）、教室西窗（`cls_sash_1740x1740`）与镶板门扇（`cor_door_892x2082_l`）均准确落入墙洞口内，日光穿过窗棂投射到地面与踢脚线上层次清晰。
2. **R10 `Cam_01_FacadeWide` / `Cam_02_Gate` / `Cam_03_Eaves`**：
   - 教学楼南/东立面壁柱、转角隅石、门廊（`sch_portico`）与台阶（`sch_steps`）贴合紧凑；院墙不压楼身也不侵入台阶；双开铁艺大门（`yard_gate`）准确落在两座带球顶饰的门墩之间；檐沟（`sch_gutter_long`）与带弯脖的落水管（`sch_downspout`）贴附墙面和隅石垂下，未悬空；院内石板路与花坛排布完整。
   - **构图微瑕**：`Cam_02_Gate` 机位右侧门墩距离相机很近，略微遮挡右侧门扇。
3. **R11 `Cam_04_StreetGate` / `Cam_05_HillForest`**：
   - **路面与路缘**：人行道砖面与校门外侧/院外地坪齐平，车行道低一个花岗岩路缘及排水边沟，衔接干净；斑马线完整落在单段路面内，无跨段接缝。
   - **街道家具**：双头鹅颈路灯、人行道护柱、行道树（`street_tree`）及树池箅子（`street_tree_grate`）均避开斑马线；行道树树干居中落在树池箅子与树围护栏中心（`Cam_05_HillForest` 右下与 `Cam_04_StreetGate` 中右清晰可见）。
   - **地形挖低与森林落位**：`Cam_04_StreetGate` 与 `Cam_05_HillForest` 中道路、人行道、院子及教学楼底部均未见地形穿出路面；坡面与山脊线上的针叶树、阔叶树及灌木（含缩放实例）树干底部均与地形起伏贴合，未见悬空或整棵埋入地下的情况；远山树群大小与间距自然，无明显机械成排感。
   - **构图观察**：`Cam_05_HillForest` 相机位于北侧人行道近坡面处，镜头正前方大面积是背光近山陡坡面、右上角被近处行道树（`street_tree`）树冠占据较多画面，山坡上分散的树群大多位于山脊线以上或画面边缘，远不如 `Cam_04_StreetGate` 直观展示森林坡面分布。

---

## 6. 建议开发机跟进的问题清单

1. **P1 — 修复 R9 `kit_demo_classroom` 中 `cor_floor` / `cor_ceiling` 的 `DETAIL_LOW_POLY` 失败**：
   - 原因：`kit_demo_classroom` 仍保留 P4a 时期的硬编码 `"tier": "hero"`，而 `cor_floor`（3358 面）和 `cor_ceiling`（3172 面）低于 `hero` 的 4000 面下限。建议在 `kit_demo_classroom` 中将它们切换为 `"tier": "auto"`（或增加走廊地面/吊顶细分），与 `kit_demo_schoolyard` 对齐。
2. **P1 — 更新 `docs/RENDER_MACHINE_TESTING.md` R9/R10/R11 的粘土预览命令**：
   - 没有 `reference_image` / `shot_spec` 的套件示范场景执行 `tools.replicate run` 会因 preflight 报错而中止。建议手册改为直接调用 `blender -b --factory-startup --python-exit-code 1 --python tools/blender_shot_probe.py -- --manifest ... --camera ... --assemble --rebuild-stale --mode clay ...`，或为 `tools.replicate run` 增加独立预览选项（如仅渲染组装探针而不走参考图预检）。
3. **P2 — 尽早将 PR #54 中的两项 Windows / Blender 兼容性修复合入栈底**：
   - `tools/replicate.py::portable_path` 对 Windows 下 POSIX 根路径的判断（否则 `tests/test_replication_loop.py::test_portable_path_never_leaks_absolute_paths` 在 Windows 失败）。
   - `blender_lib/material_standards.py::image_stats` 捕获 `ImportError`（当前 `#55–#57` 分支上若对带纹理的场景在 Blender 内运行 `tools/lookdev.py`，Blender 内置 Python 无 `PIL` 仍会触发 `ModuleNotFoundError`）。
4. **P3（可选体验优化）**：
   - 调整 `Cam_02_Gate` 机位使右门墩不过度遮挡大门；微调 `Cam_05_HillForest` 机位角度/高度，避免近处 `street_tree` 树冠遮挡并更好地展示整片山坡林带。
