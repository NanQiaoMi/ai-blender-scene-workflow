# 渲染机实测报告 R8（R20：老校园机位对齐 + 走廊/楼体北扩 4.8 m 验收）

- **测试分支**：`chore/render-machine-verify-r8-2026-12-08`（基于 `origin/feat/vintage-camera-align` @ `317dbbb`）
- **运行环境**：Windows 11 + NVIDIA GeForce RTX 4060 Laptop GPU (8 GB) + Blender 5.1.2 (`hash ec6e62d40fa9`) + Python 3.13 (`uv`)

## 一行回报摘要（R20）

```text
R20：检查 通过；build PASS 10/10；Cam_03 overall=0.507（R19 0.416）Cam_04 overall=0.542（R18 0.542）Cam_05 overall=0.449（R19 0.226）（各自前 3 修复项见下）；02b 生图 暂停（触发 R20c 门禁：窗框与两扇内开窗扇可见，但窗外红砖翼楼 visible=0.0、法桐仅 0.0044、左侧窗帘占 0.150+0.234）；穿墙 / 悬空 / 空房间问题：楼梯紧靠北端墙无悬空/穿墙，西侧与翼楼 0.8 m 窄缝无穿插，13 mm 广角两侧拉伸可见（已知风险），北扩窗内粘土玻璃后无家具（已知空房间风险）
```

---

## 1. R20a — 纯 Python 离线检查

全部退出码 `0`：

| 检查项 | 命令 | 结果 |
| --- | --- | --- |
| 复刻与 shot_spec 测试 | `uv run pytest tests/test_vintage_shot_specs.py tests/test_replication_loop.py -q` | `35 passed in 19.68s` |
| 清单 Schema 校验 | `uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json` | `[OK] Valid scene manifest` |
| 套件一致性预演 | `uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json` | `[KIT-EXPAND DRY-RUN] environments=8 added=0 updated=0 orphans=0 pruned=0` |
| 规范与缺口检查 | `uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json` | `5 camera(s) with shot_spec`, `errors=0`, `design_gaps=0`, `warnings=0`（无 `NO_CAMERA_MATCH`） |
| 排光平面光检查 | `uv run python -m tools.scene_qa plan-lighting scenes/vintage_old_school/scene_manifest.json` | `[LIGHTING PLAN] PASS`（无 `FLAT_FRONT_LIGHT`） |
| 机位反求复现（×3） | `uv run python -m tools.replicate match-camera ... --camera <Cam>` | `Cam_02` (`rms=5.6px`), `Cam_03` (`rms=8.7px`), `Cam_05` (`rms=25.9px` 已知警告)，`location_m`/`target_m`/`lens_mm` 与清单一致 |

---

## 2. R20b — 10 个改尺寸资产重建与全场景细节审计

10 个重建资产全部退出码 `0`、无 `Traceback`，且在全场景审计 `detail_budget_r20.json`（`audited=149, with_findings=8, build_errors=0`）中全部为 **`0 finding(s)` / `PASS`**：

| 资产 ID | 分级 (tier) | 面数 (polys) | 部件数 (parts) | 重建结果 | 全场景审计 findings |
| --- | --- | --- | --- | --- | --- |
| `arch_corridor_ceiling_slab` | `hero` | `5180` | `20` | `PASS` | `0` |
| `arch_corridor_floor_terrazzo` | `hero` | `5458` | `48` | `PASS` | `0` |
| `arch_corridor_outer_window_wall` | `hero` | `23950` | `115` | `PASS` | `0` |
| `arch_corridor_transom_wall` | `hero` | `29034` | `111` | `PASS` | `0` |
| `ext_facade_east_l2_wall` | `hero` | `16936` | `222` | `PASS` | `0` |
| `ext_facade_wall_bay_l1` | `hero` | `16812` | `222` | `PASS` | `0` |
| `ext_gutter_long` | `hero` | `12998` | `35` | `PASS` | `0` |
| `ext_pitched_roof_main` | `hero` | `123742` | `323` | `PASS` | `0` |
| `land_ground` | `hero` | `9625` | `1` | `PASS` | `0` |
| `ext_balcony_railing_l2` | `mid` | `35230` | `310` | `PASS` | `0` |

---

## 3. R20c — `Cam_02` 粘土布局图与生图门禁拦截（未生成 `02b`）

已渲染 `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard_clay.png`（`1536×1024`）与探针 `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard.probe.json`（`48 assets hit`）：

- **门禁判定：不通过，按规范暂停 `02b` 生图 API 调用**：
  1. 画面确实露出窗框（`arch_wall_window_bay_frame = 0.291`）、两扇内开的窗扇（`arch_casement_window_sash_open = 0.130`）、窗下暖气片（`0.039`）及前景课桌（`0.051`）；
  2. 但由于机位位于 `x=0.216`（仍距西外墙窗洞约 `3.8 m`），左侧双层窗帘（`furn_curtain_rod_sheer = 0.150` + `__unmapped__` / `furn_curtain_rod_sheer.002 = 0.234`）与窗侧墙柱遮挡了大片窗外视野，窗中心真正透空宽度仅约 `u≈0.52..0.59`；
  3. 探针实测窗外关键目标可见率：**`ext_adjacent_school_wing = 0.0`、`wing_wall_west = 0.0`、`wing_roof = 0.0`、`yard_notice_kiosk = 0.0`、`yard_bicycle_shed = 0.0`、`tree_sycamore_hero_b = 0.0`**，正前方的 `tree_sycamore_hero_a` 仅 `0.0044`（只在气窗上方露零星绿叶，树干不可见），窗缝中景主要露出远处公寓楼（`env_vintage_apartment_block = 0.0106`）与东围墙（`0.0087`）。
  4. 若用该粘土图生成 `02b`，无法保住 prompt 中要求的“右侧红砖翼楼 + 窗外正面法桐树干/树冠 + 宣传栏/车棚”，因此**暂不生图**，保留粘土图与探针交由开发机调前 `Cam_02` 机位或收拢窗帘后再出 `02b`。
- **附注工具小问题**：`tools/blender_shot_probe.py` 会将 `render.exposure.target_source` 写成运行机本地绝对路径；提交前已手工脱敏为相对 POSIX 路径 `scenes/vintage_old_school/refs/02_window_to_courtyard.png`，建议开发机后续在 `blender_shot_probe.py` 统一改写相对路径。

---

## 4. R20d — `Cam_03` / `Cam_04` / `Cam_05` 复刻打分与画面检查

三机位均零 `Traceback` 完成运行并追加台账（均仅含相对 POSIX 路径）：

### 4.1 分数对比汇总（instrument `44fc5d1730`）

| 机位 | R19/前轮 overall | 本轮 (R20) overall | structure | detail | elements | P2 ok rate | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_03_CorridorTracking` (`#2`) | `0.416` (`elements=0.695`) | **`0.507`** (`+0.091`) | `0.134` | `0.178` | **`0.938`** | `0.333` | `improved`（全部 P0 `ok`） |
| `Cam_04_ExteriorFacadeWide` (`#8`) | `0.542` (R18) | **`0.542`** (`-0.000`) | `0.161` | `0.258` | **`0.947`** | `0.667` | `baseline`（全部 P0 `ok`） |
| `Cam_05_CourtyardOrbit` (`#2`) | `0.226` (`elements=0.452`) | **`0.449`** (`+0.223`) | `0.028` | `0.243` | **`0.825`** | `0.500` | `improved`（全部 P0 `ok`） |

### 4.2 各机位排前 3 修复项

- **`Cam_03_CorridorTracking`**：
  1. `[P0] framing` → `camera`（`layout=0.2544`, `structure=0.1339`）
  2. `[P1] element_misplaced` → `prop_vintage_school_bell`（挂墙电铃 `IoU=0.127`）
  3. `[P2] element_occluded` → `prop_window_couplet`（红色竖幅 `visible=0.0`）
- **`Cam_04_ExteriorFacadeWide`**：
  1. `[P0] framing` → `camera`（`layout=0.0`, `structure=0.1606`）
  2. `[P1] element_misplaced` → `ext_facade_wall_bay_l1, ext_facade_north_south_ends`（块石勒脚 `IoU=0.153`）
  3. `[P1] element_misplaced` → `ext_school_nameplate_sign`（竖挂木校名牌 `IoU=0.0`）
- **`Cam_05_CourtyardOrbit`**：
  1. `[P0] framing` → `camera`（`layout=0.132`, `structure=0.0282`）
  2. `[P1] element_occluded` → `yard_bicycle_shed, yard_vintage_bicycle`（自行车棚与二八自行车 `visible=0.00045`）
  3. `[P1] element_misplaced` → `yard_basketball_hoop`（木篮板篮球架 `IoU=0.0`）

### 4.3 逐机位粘土图与北扩结构目视检查

- **`Cam_03` 走廊纵深**：画面清晰无穿墙/全黑；近处左侧为教室门（`classroom_door` `ok`, `IoU=0.777`），门右上方可见挂墙电铃，往里依次为木框展示柜、白瓷洗手槽（含下方水桶）与挂钩书包，尽头楼梯紧靠北端墙且未悬空或穿出外墙，天花两盏笼罩灯及梁柱完整。受 13 mm 广角影响，画面近端左右边缘透视拉伸明显（已知风险）。
- **`Cam_04` & `Cam_05` 外观与走廊北段**：
  - `Cam_04` 中教学楼向北延伸至画面左侧翼楼附近，屋顶、檐沟、落水管、转角柱及北端新窗均连续完整，主楼西侧与 `ext_adjacent_school_wing` 之间约 `0.8 m` 窄缝无明显穿模；二层走廊栏杆延续至北端。
  - `Cam_05` 新人眼机位正面收入升旗台/红旗（`IoU=0.839`）、铁艺大门（`IoU=0.503`）、红砖围墙（`IoU=0.647`）与法桐树冠，所有 P0 元素转为 `ok`；由于此前北扩段室内留空（已知风险），`Cam_04`/`Cam_05` 中北段新窗玻璃后在粘土渲染下可见磨砂灰玻璃与空室背影（未摆室内家具），属已知项。

---

## 5. 全量本地门禁与提交物清单

- `uv run ruff check .`：通过
- `uv run ruff format --check .`：通过
- `uv run pytest -q`：`773 passed`
- 显式提交文件（已排除 `.env`、`*.meta.json`、`.image_gen_log.jsonl`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`）：
  - `docs/RENDER_MACHINE_REPORT_R8_2026-12-08.md`
  - `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard_clay.png`
  - `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard.probe.json`
  - `scenes/vintage_old_school/replication/Cam_03_CorridorTracking.ledger.jsonl`
  - `scenes/vintage_old_school/replication/Cam_04_ExteriorFacadeWide.ledger.jsonl`
  - `scenes/vintage_old_school/replication/Cam_05_CourtyardOrbit.ledger.jsonl`
