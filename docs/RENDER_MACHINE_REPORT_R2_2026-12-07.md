# 渲染机第 2 轮实测报告与细节审查清单（R0–R4, 2026-12-07）

> 依据 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md)（第 2 轮清单）在 Windows + RTX 4060 渲染机上验证 `feat/cam04-facade-remass`（PR #47，叠合 PR #45 + PR #46）。按计划依次跑通 **R0 → R4**，现将实测量化结果、视觉检查与待修细节回传开发机侧审查。

## 1. 测试环境与标准回报

```text
环境：Blender 5.1.2 / Python 3.13.14 / Windows / NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB) / commit 279a4fa
R0：通过（修复 tools/replicate.py::portable_path 后 pytest 270 passed；ruff check & format 248 files 通过；manifest validate [OK]；spec-check 0 error/0 design_gap/0 warning；plan-lighting PASS；match-camera rms=17.0px，location=[-17.116, -17.858, 1.884]）
R1：9/13 通过，4 件几何预算未过（build_errors=0）；失败资产：ext_window_green_casement（DETAIL_HARD_EDGES_FABRIC 22%>15%）、ext_facade_corner_pilaster（DETAIL_LOW_POLY 1168<1200）、ext_pitched_roof_main（DETAIL_HARD_EDGES 80%>25%）、ext_entrance_portico_canopy（DETAIL_LOW_POLY 2408<4000）；贴图密度 checked=13 low=0 missing_image=18；ext_entrance_door 包围盒中心偏移=(-0.0450, 0.0000) m
R2：构建通过（31/31），总装视图符合长条楼+四坡顶+西侧门廊+左下无车棚要求；细节观察：ext_entrance_door / ext_window_green_casement 的 3/4 单体粘土相机拍到背面，右下角略见旗杆台阶边缘
R3：Cam_01 iter_009 overall=0.495 structure=0.118 detail=0.256 elements=0.868（未 ok P1：ivy_pot, ceiling_fans, pendant_lamps，P0 全 ok）；Cam_04 iter_006 overall=0.552 structure=0.126 detail=0.286 elements=0.971（未 ok P1：nameplate, canopy_top，P0 全 ok）；probe.json 为 rig+clay_dome+sun_lamp（ev=+0.654/+0.755），但粘土图整体呈低反差灰雾且 Cam_04 立面仍缺大片直照光斑
R4：Cam_01 iter_010 lookdev=0.665（layout=0.669, structure=0.163, detail=0.912, tone=1.000, color=0.705）；Cam_04 iter_007 lookdev=0.456（layout=0.091, structure=0.264, detail=0.985, tone=0.571, color=0.077）；compare-lighting：Cam_01 PASS，Cam_04 FAIL（SHADOWS_CRUSHED +1.54st, SATURATION_MISMATCH -0.25, COLOR_TEMPERATURE_MISMATCH -0.25）；Cam_02 / Cam_05 复看：Cam_02 构图成立无旗帜探入；Cam_05 整体无穿模/挡镜头，但右上见红旗布与右树轻微重叠且庭院与立面同样全片背阴
```

---

## 2. R0–R4 实测明细（对比第 1 轮基线）

### 2.1 R1 细节预算审计明细（13 件 R2 资产）

| 资产 ID | Tier | 结果 | 实测指标 / 失败原因 |
| --- | --- | --- | --- |
| `furn_teacher_lectern` | hero | 通过 | 8441 polys, 38 subparts, 0 findings |
| `prop_window_couplet` | small | 通过 | 2938 polys, 19 subparts, 0 findings |
| `ext_brick_foundation_plinth` | hero | 通过 | 10511 polys, 276 subparts, 0 findings |
| `ext_facade_wall_bay_l2` | hero | 通过 | 11243 polys, 434 subparts, 0 findings |
| `ext_entrance_door` | hero | 通过 | 12970 polys, 444 subparts, 0 findings；世界包围盒中心 `(-0.0450, 0.0000)` m、`min_z=0.0000` |
| `ext_facade_north_south_ends` | hero | 通过 | 89600 polys, 3450 subparts, 0 findings |
| `ext_roof_ridge_and_eaves` | mid | 通过 | 5913 polys, 140 subparts, 0 findings |
| `ext_rain_gutter_downspout` | mid | 通过 | 2022 polys, 35 subparts, 0 findings |
| `ext_entrance_stone_steps` | mid | 通过 | 1848 polys, 48 subparts, 0 findings |
| **`ext_window_green_casement`** | mid | **失败** | `DETAIL_HARD_EDGES_FABRIC[ext_window_green_casement]: 22% of fabric feature edges are unbevelled > 15%` |
| **`ext_facade_corner_pilaster`** | mid | **失败** | `DETAIL_LOW_POLY[ext_facade_corner_pilaster]: 1168 polys < 1200 (mid budget)` |
| **`ext_pitched_roof_main`** | hero | **失败** | `DETAIL_HARD_EDGES[ext_pitched_roof_main]: 80% of feature edges are raw 90 deg corners > 25%` |
| **`ext_entrance_portico_canopy`** | hero | **失败** | `DETAIL_LOW_POLY[ext_entrance_portico_canopy]: 2408 polys < 4000 (hero budget)` |

- 贴图像素密度（`manifest_tool detail-budget --strict`）：`checked=13 low=0 missing_image=18`（第 1 轮阻断项 `TEXEL_DENSITY_LOW[wall_plaster_aged]` 已消除）。

### 2.2 R3 / R4 复刻评分对比（第 1 轮 → 第 2 轮）

| 镜头 / 模式 | 第 1 轮 overall | 第 2 轮 overall | layout | structure | detail | elements | tone | color | EV (`p50` / target) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_01` (`clay`) | `0.4609` (iter 7) | **`0.4951`** (iter 9) | *(info: 0.0813)* | `0.0112 → 0.1183` | `0.4880 → 0.2564` | `0.6977 → 0.8682` | — | — | `+0.654` (`0.1230` / `0.1248`) |
| `Cam_01` (`lookdev`) | `0.5438` (iter 8) | **`0.6655`** (iter 10) | `0.4006 → 0.6687` | `0.0593 → 0.1631` | `0.8471 → 0.9116` | `null` | `1.0000` | `0.5813 → 0.7051` | `+1.394` (`0.1210` / `0.1248`) |
| `Cam_04` (`clay`) | `0.4854` (iter 4) | **`0.5522`** (iter 6) | *(info: 0.0000)* | `0.0655 → 0.1259` | `0.6702 → 0.2856` | `0.6002 → 0.9711` | — | — | `+0.755` (`0.1275` / `0.1308`) |
| `Cam_04` (`lookdev`) | `0.4036` (iter 5) | **`0.4561`** (iter 7) | `0.0000 → 0.0910` | `0.1194 → 0.2644` | `0.9796 → 0.9845` | `null` | `0.5714` | `0.1828 → 0.0774` | `-0.480` (`0.1281` / `0.1308`) |

- `check-render --check-sharpness`：
  - `Cam_01`：`PASS | mean=100.29 std=45.31 blown=0.101% crushed=0.0% lap_var=582.18`
  - `Cam_04`：`PASS | mean=96.65 std=44.07 blown=0.0% crushed=0.02% lap_var=444.82`
- `compare-lighting`：
  - `Cam_01`：**PASS**（`exposure=-0.17st shadows=-0.41st lit=-0.02 warm=-0.06 localC×0.71`）
  - `Cam_04`：**FAIL**（`exposure=-0.11st shadows=+1.54st lit=+0.07 warm=-0.25 localC×1.38`，触发 `SHADOWS_CRUSHED`、`SATURATION_MISMATCH`、`COLOR_TEMPERATURE_MISMATCH`）

---

## 3. 供开发机侧审查与修复的细节问题清单

### 问题 #1（R4 / P0）：`Cam_04` 成片立面与庭院仍全片背阴，导致 `color=0.077` 与 `compare-lighting` 恶化
- **现象对比**：R2 粘土总装图 `03_gate3_zone3_exterior_clay.png` 中西立面、门廊与庭院地面均有清晰直射阳光与投影；但 R4 Cycles 成片 `05_final_cam04_exterior_facade.png`（`sun=314.3°`, `ev=-0.48`）与 `05_final_cam05_courtyard_orbit.png`（`sun=305.7°`, `ev=-0.89`）中，**主楼西立面、门廊、公告栏与庭院地面完全无直射阳光**（仅顶部远山与树梢有光），导致 `SHADOWS_CRUSHED` 从上轮 `+1.02st` 恶化到 `+1.54st`、`warm=-0.25`、`color=0.077`。
- **排查方向**：`shadow_cheat_no_cast` 仅关闭了配楼投影，但 `Gobo_Facade_PlaneTree_Dapple`（新增 gobo）或前景/西侧树木与远景地形在 `elevation=16.5°, rotation=314.3°` 射线路径上可能整片遮挡了直射太阳光。建议核查 `Gobo_Facade_PlaneTree_Dapple` 的遮光率/尺寸/位置以及 `314.3°` 光路上是否存在 `tree_*` 或 `env_*` 遮挡。

### 问题 #2（R1 / P0 门禁）：4 件新建/重做资产未通过 `blender_detail_audit.py`
1. [scenes/vintage_old_school/assets/ext_pitched_roof_main/build.py](../scenes/vintage_old_school/assets/ext_pitched_roof_main/build.py)：`DETAIL_HARD_EDGES`（80% 特征边为未倒角 90° 硬边，超过 hero 上限 25%）。
2. [scenes/vintage_old_school/assets/ext_window_green_casement/build.py](../scenes/vintage_old_school/assets/ext_window_green_casement/build.py)：`DETAIL_HARD_EDGES_FABRIC`（窗帘 fabric 族 22% 未倒角，超过 15% 上限）。
3. [scenes/vintage_old_school/assets/ext_facade_corner_pilaster/build.py](../scenes/vintage_old_school/assets/ext_facade_corner_pilaster/build.py)：`DETAIL_LOW_POLY`（`1168 polys < 1200` mid 预算下限，仅差 32 面）。
4. [scenes/vintage_old_school/assets/ext_entrance_portico_canopy/build.py](../scenes/vintage_old_school/assets/ext_entrance_portico_canopy/build.py)：`DETAIL_LOW_POLY`（`2408 polys < 4000` hero 预算下限）。

### 问题 #3（R3 / P0）：粘土探针 `_clay_world` + `EV +0.65/+0.75` 导致粘土图整体呈低反差灰雾
- **实测依据**：`Cam_01` `iter_009`（`ev=+0.654`）与 `Cam_04` `iter_006`（`ev=+0.755`）虽已把 `elements` 提升至 `0.868` / `0.971`、`structure` 提升至 `0.118` / `0.126`，但整帧画面反差被明显拉平（暗部发灰、缺少实黑与高光分离），使 `detail` 分数从上轮 `0.488` / `0.670` 反而回落到 `0.256` / `0.286`。
- **可能根因**：`clay_dome`（strength `0.22`）与 `_clay_material()` 配合 `EV ~ +0.7` 时把所有阴影面垫得过高；且 `Cam_04` 粘土图同样受 gobo/树冠遮挡影响，立面缺乏明暗对比。

### 问题 #4（R4 / P1）：`Cam_04` 构图与元素细节残余项
- **视觉观察**：
  1. `Cam_04` 几何与透视已大幅靠近参考图（P0 元素全 `ok`），但参考图左翼转角与前景大树干在 `Cam_04` 中整体偏向左侧、`layout=0.091`（仍未达到 `0.70`）；
  2. 右下角仍能看到旗杆台阶边缘与绿色垃圾桶（`yard_trash_bin_vintage`）；
  3. 校牌 `ext_school_nameplate_sign` 挂在门廊左侧（文本为“红星小学”），参考图位于门廊右侧方柱正面（“东风小学”），导致 `nameplate` `IoU=0.0`；
  4. `tree_sycamore_hero_a` 主树冠仍带明显球团轮廓，且在 `Cam_05` 右上角红旗布（`yard_flagpole_and_flag`）与右侧树冠轻微重叠。

### 问题 #5（R4 / P1）：`Cam_01` 已非常接近过线，仅余 4 处细节收尾
- **正向结论**：`Cam_01` 第 2 轮 `overall=0.665`、`layout=0.669`（距 `0.70` 仅差 `0.031`）、`detail=0.912`、`tone=1.000`、`color=0.705`（已达标），视觉构图、3×5 课桌网格与阳光氛围显著提升。
- **待收尾项**：
  1. 教室黑板上方与天花、及 `Cam_02` 窗帘上方存在少量白色噪点/萤火虫亮点（dust motes 或玻璃反射采样噪点）；
  2. `prop_window_couplet` 当前为素纸占位（待用户确认生成贴图）；
  3. `R3` 中 `ivy_pot`（`IoU=0.206`）、`ceiling_fans`（画面仅见 1 扇）、`pendant_lamps`（画面仅见 1 盏）为仅剩的 3 个未 `ok` P1 元素；
  4. `Cam_01` / `Cam_02` 的 `clay_three_quarter.png` 与 `ext_entrance_door` / `ext_window_green_casement` 单体粘土相机朝向仍可检查（后两者单体图拍到了背面）。

### 问题 #6（R0 / 已在本验证分支修复）：Windows 下 `portable_path` 绝对路径脱敏
- 本分支已同步修复 [tools/replicate.py](../tools/replicate.py) `portable_path()` 对 `/` 开头路径在 Windows 上的判断，使 `pytest` 270/270 在 Windows Python 3.13.14 下全部通过（PR #44 中的同类修复可随合入统一）。
