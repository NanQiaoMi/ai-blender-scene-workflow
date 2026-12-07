# Gate 3 细节预算（反"方块世界"门禁）

旧版 Gate 3 只检查最少 12 个面，几个长方体随手一拼就能过关，所以建筑、家具和环境最后看起来都像"方块世界"。这一门禁把"像不像一个标准模型"拆成几项**可量化指标**，按 **资产档位（tier）× 所在集合（collection）× 材质族** 分别设预算。

- 度量代码：[`blender_lib/detail_metrics.py`](../blender_lib/detail_metrics.py)。纯 numpy 实现，不依赖 Blender，离线即可单测。
- Blender 内批量审计：[`tools/blender_detail_audit.py`](../tools/blender_detail_audit.py)。它逐资产执行 `build()`，取修改器求值后的世界坐标网格。
- 汇总与贴图密度：[`tools/detail_budget.py`](../tools/detail_budget.py)，通过 `manifest_tool detail-budget` 调用。

```bash
# 1) 在 Blender 中审计所有 bpy_script 资产（112 个资产在 M 系列 Mac 上约 6 分钟）
blender -b --factory-startup --python tools/blender_detail_audit.py -- \
    scenes/<scene>/scene_manifest.json [--assets id1,id2] [--strict]
# 默认输出 scenes/<scene>/qa/detail_budget.json（已 gitignore）

# 2) 在 Blender 外汇总，并检查贴图像素密度
uv run python -m tools.manifest_tool detail-budget scenes/<scene>/scene_manifest.json --strict
```

单资产脚本也可以直接调用 `asset_qa.audit_standalone_asset(..., detail_budget=resolve_detail_budget(asset, manifest))`。

**构建即自检**：`scenes/vintage_old_school/assets/_geo_utils.run_build_and_save()` 存盘后会自动按清单预算度量本资产，打印一行结论和全部发现，例如：

```text
[detail] furn_teacher_lectern tier=hero polys=7395 parts=34 raw_box_area=0.00 cuboid_share=0.12 sharp=0.06 -> PASS
```

默认只提示、不阻断。设置 `DETAIL_AUDIT_STRICT=1` 后，未达标时以非零码退出；度量本身出错时只打印 `audit skipped`，不会丢掉已存盘的 `.blend`。

## 指标

| 指标 | 含义 | 发现代码 |
|---|---|---|
| `polys` | 求值后（含 Bevel / Array / GN）的总面数 | `DETAIL_LOW_POLY` |
| `subparts` | 面积 ≥ 1 cm² 的独立网格连通块数，即框、档、线脚、五金等构件数量 | `DETAIL_FEW_SUBPARTS` |
| `box_area_ratio` | **裸**长方体（未倒角）连通块的面积占总面积的比例。先判定"长方体"（见下一行），再要求该构件自身的特征边中 > 50% 是未倒角硬边 | `DETAIL_BOX_ASSEMBLY` |
| `cuboid_part_ratio` | 长方体构件（倒没倒角都算）占构件总数的比例。判定条件：≥ 4 个面；≥ 85% 的面积落在自身包围盒的 6 个面上（另用 PCA 主轴框检测旋转过的方块）；面积 ≥ 包围盒表面积的 50%；且**没有贯穿孔**（亏格 g = (2 − χ − 边界环数) / 2 = 0）。框、环、格栅有孔，不算长方体。"所有方块都倒个角"的做法会被这一项拦下 | `DETAIL_CUBOID_PARTS` |
| `sharp_edge_ratio` | 特征边（二面角 > 30°）中未倒角硬边（> 75°）所占的比例。真实物体的边缘都有倒角，会形成高光 | `DETAIL_HARD_EDGES` |
| 材质族 `faces_per_m2` | 砖、石、瓦、水磨石、勒脚等每平方米的面数。没有建出砌缝也没有置换时，看上去就像贴了一张平面壁纸 | `DETAIL_FLAT_MASONRY` |
| 材质族 `sharp_edge_ratio` | 木作（≤ 30%）和织物（≤ 15%）各自的硬边比例 | `DETAIL_HARD_EDGES_WOOD` / `_FABRIC` |
| 贴图 `px_per_m` | 贴图短边像素数 ÷ `real_world_tile_m`（或 `tile_size_m`），按使用该贴图的最严格资产档位判定 | `TEXEL_DENSITY_LOW` |

材质族（几何组）优先按场景 lookdev 计划里该槽位的材质族判定（`lookdev.json` 的 `family`、清单贴图的 `material_preset`，或槽位名关键字，见 [LOOKDEV.md](LOOKDEV.md) 第 4 节），例如声明为 `painted_wood` 的 `SLOT_DADO_GREEN` 按木作规则判；没有几何组的材质族（slate、沥青、陶瓷）和不在计划里的材质名，才退回材质名关键字（`brick`、`stone`、`tile`、`roof` → masonry，`wood` → wood，`fabric` / `cloth` → fabric，详见 `material_standards.GEOMETRY_GROUP_KEYWORDS`）。`blender_detail_audit.py` 和老校园的构建后检查会自动带上这张对照表；自己调用时给 `resolve_detail_budget(..., scene_dir=...)` 或 `family_map=...`。只要材质节点的 Displacement 输入已连接，或者物体带有 Displace / GN / Multires 修改器，就认为已有浮雕，满足砖石规则。metal / glass / plaster 三组目前没有几何规则，等渲染机上标定后再补（P6）。

## 默认预算

| tier | min_polys | min_subparts | max_box_area_ratio | max_cuboid_part_ratio | max_sharp_edge_ratio | 贴图 px/m |
|---|---|---|---|---|---|---|
| hero | 4000 | 12 | 0.35 | 0.50 | 0.25 | 1024 |
| mid | 1200 | 6 | 0.55 | 0.65 | 0.40 | 512 |
| small | 300 | 3 | 0.70 | 0.80 | 0.50 | 512 |
| foliage | 600 | — | 0.20 | — | — | 256 |

集合级调整在 tier 默认值和场景 `tiers` 之后生效：

- `01_Architecture`：`max_box_area_ratio` 放宽到 0.85，并关闭 `max_cuboid_part_ratio`。墙板、砖块本身就是长方体，改由砖石浮雕规则判定；但仍要求至少 15% 的面积是线脚、拱券、圆柱等非裸方块构件。
- `04_Foliage`：不论 tier，`min_polys` 都取 300，并取消子部件数、长方体占比和硬边检查，`max_box_area_ratio` 取 0.2。
- `07_Horizon`：从几十米外观看，只看剪影和贴图，因此取消子部件、方块、长方体占比、硬边检查和全部材质族规则。

## 相机驱动档位：`screen-budget`（P1）

手填的 tier 会漂：贴着镜头的"small"支架只配到一个方块，三百米外的"hero"烟囱却花了一天。`blender_lib/screen_budget.py`（纯 numpy，不需要 Blender）把每个资产的每一处摆放（自身 `transform`、`instances`、`override_instances`、`scatter_systems`）按渲染分辨率投影到每台相机，取最大值：

| 输出 | 含义 |
|---|---|
| 屏幕占比 `share` | 画面内投影框面积开方 ÷ 画面高度（封顶 1）。用面积开方，是为了让横贯画面的一条细边或一根细杆不被当成主角 |
| 派生档位 | `share` ≥ 25% → hero；5–25% → mid；1–5% → small；< 1% → silhouette（只做剪影） |
| `near_m` / `mm_per_px` | 资产在画面内最近一点的深度，以及该处 1 个像素对应多少毫米（取所有相机中最细的那台） |
| `min_bevel_m` | 1.5 像素对应的米数：比这更窄的倒角看不见，更锐的边会闪烁，所以外露边至少倒这么大 |
| `relief_geometry_min_m` | 2 像素对应的米数：比这更深的起伏会在轮廓和视差上显出来，必须建模；更浅的可以交给法线贴图 |
| `texel_px_per_m` / `max_tile_m` | 1 个贴图像素对 1 个屏幕像素所需的密度，以及在 1254 px（gpt-image 上限）贴图下一次平铺最多能覆盖几米 |

不考虑遮挡和景深，所以是上限；实际可见性以镜头探针为准。有 `cameras`（v2+）或单个 `camera`（v1/v3）的清单都能用。

```bash
uv run python -m tools.manifest_tool screen-budget scenes/<scene>/scene_manifest.json            # 只列档位不符
uv run python -m tools.manifest_tool screen-budget scenes/<scene>/scene_manifest.json --all      # 全部资产
uv run python -m tools.manifest_tool screen-budget scenes/<scene>/scene_manifest.json --json scenes/<scene>/qa/screen_budget.json --strict
```

- `UNDER`：手填档位低于派生档位（预算给少了），`--strict` 时返回 1。先处理这一类。
- `over`：手填档位高于派生档位，可以降档省工时。
- `07_Horizon` 和 `foliage` 不判档位不符，只给数值。
- 标了 `sprawl` 的资产占地超过 20 m（例如一整排电线杆），包围盒会高估单个部件的屏幕尺寸，应拆成实例。

**`"tier": "auto"`**：资产直接写 `auto`，细节审计、清单校验和生图任务单都改用派生档位（silhouette 或所有相机都看不到 → small；清单没有相机 → mid），并把贴图密度要求换成屏幕推算值（上限 2508 px/m），预算结果里附带 `min_bevel_m` 与 `relief_geometry_min_m`。新场景建议默认用 `auto`。

## 覆盖

优先级：tier 默认值 < 清单顶层 `detail_budget.tiers` < 集合调整 < 资产级 `detail_budget`。任一阈值设为 `null` 即关闭对应检查。豁免请写在清单里并注明理由，不要改默认值。

```json
{
  "detail_budget": {
    "tiers": { "hero": { "min_polys": 6000 } },
    "materials": { "masonry": { "min_faces_per_m2": 10, "displacement_satisfies": true } }
  },
  "assets": [
    { "id": "arch_blackboard_slab", "tier": "hero",
      "detail_budget": { "max_box_area_ratio": 0.6, "materials": { "wood": { "max_sharp_edge_ratio": 0.4 } } } }
  ]
}
```

## 标定数据（vintage_old_school，Blender 4.5.13，2026-12-05）

对现有 112 个 `bpy_script` 资产做基线审计（build_error 为 0）：

| tier × 集合 | 数量 | 面数中位数 | 子部件中位数 | 方块面积比中位数 | 硬边比中位数 |
|---|---|---|---|---|---|
| hero · 01_Architecture | 30 | 841 | 65 | 1.00 | 0.46 |
| hero · 02_Hero | 11 | 596 | 28 | 0.90 | 0.10 |
| hero · 03_Props | 8 | 632 | 20 | 0.89 | 0.28 |
| mid · 01_Architecture | 16 | 489 | 21 | 1.00 | 0.13 |
| mid · 03_Props | 17 | 752 | 36 | 0.97 | 0.39 |
| small · 03_Props | 13 | 447 | 20 | 0.46 | 0.14 |
| hero/mid · 04_Foliage | 7 | ~1600 | 300+ | 0.00 | ~0.0 |

- 主角课桌 `furn_student_desk_double` 只有 424 面，16/20 个构件是裸长方体；讲台、课椅同理。这正是"几个方块随便组合"的量化证据。
- 默认预算下 **96/112 不通过**（hero 49/52、mid 35/42、small 12/18）。发现代码计数：BOX_ASSEMBLY 83、LOW_POLY 74、HARD_EDGES 41、FLAT_MASONRY 21、FEW_SUBPARTS 16、HARD_EDGES_WOOD 16、HARD_EDGES_FABRIC 13。
- 通过的 16 个资产都由圆柱、扫掠或分枝构件组成：铸铁暖气片、笼罩灯、壁灯、垃圾桶、四棵树、绿篱、爬墙藤、远山和远林等。它们可以作为"合格"的参照。
- 贴图：`wall_plaster_aged` 为 1254 px / 2 m，即 627 px/m，低于 hero 档的 1024 px/m，需要 2048 px 的贴图。
  - 2026-12-06 更新：生图上限约 1k（1254 px），无法出 2048 px。改为把 hero 用到的大面积平铺贴图（墙面、墙裙、地板、水磨石、红砖、外墙、屋瓦、水泥）统一缩到 `tile_size_m: 1.2`（1254 / 1.2 ≈ 1045 px/m），并让 `lookdev_and_render.py` 的平铺缩放从清单 `tile_size_m` 读取（`detail_metrics.texture_tile_m`），审计数值即成片实际密度。重复感靠材质的大尺度污渍/风化打散，需在渲染机上看图确认。

## 建模工具包 `craft_kit` 与五个达标范例（Q2）

[`blender_lib/craft_kit.py`](../blender_lib/craft_kit.py) 把"细木工 / 砌筑"做法做成可复用函数。上半部分是纯 Python（[`tests/test_craft_kit.py`](../tests/test_craft_kit.py) 离线单测），下半部分是写入 bmesh 的薄封装：

| 需求 | 函数 | 代替的方块做法 |
|---|---|---|
| 线脚截面 | `molding_profile(kind)`：ogee / ovolo / cove / bead / drip_sill / astragal；`rounded_rect_profile`、`ease_polygon_corners` | 方条 |
| 沿路径扫掠 | `add_sweep`（斜接拐角，`end_ease` 倒角收头）、`add_profiled_frame`（45° 斜接的整框） | 四根方条拼框 |
| 旋转体 | `add_lathe_axis` + `turned_profile`（带珠线的车削件）/ `dome_profile`（圆头螺钉、把手） | 低段数圆柱 |
| 家具结构 | `tapered_leg_rings`（收分、可外撇的方腿）、`profiled_slab_rings`（拇指边桌面板） | 方腿、方板 |
| 砌体 | `add_brick_wall`：顺砖 / 英式 / 弗拉芒式砌法，每块砖单独倒角并带 ±1.5 mm 凹凸、±0.35° 偏转，灰缝床后退 8 mm，洞口在砖和灰缝里一并留出 | 一整块红色平板 |

范例前后对比（同一套度量，Blender 4.5.13）：

| 资产 | 档位·集合 | 面数 | 构件 | 裸方块面积比 | 长方体占比 | 硬边比 | 发现 |
|---|---|---|---|---|---|---|---|
| `furn_student_desk_double` 课桌 | hero · 02_Hero | 424 → 4171 | 20 → 40 | 1.00 → 0.00 | → 0.38 | 0.03 → 0.00 | 2 → 0 |
| `furn_student_chair_vintage` 课椅 | hero · 02_Hero | 468 → 4824 | 18 → 20 | 0.94 → 0.00 | → 0.35 | 0.00 → 0.00 | 2 → 0 |
| `arch_casement_window_sash` 窗扇 | hero · 01_Architecture | 214 → 4956 | 9 → 34 | 1.00 → 0.00 | → 0.06 | 0.12 → 0.25 | 3 → 0 |
| `ext_facade_wall_bay_l1` 立面墙段 | hero · 01_Architecture | 76 → 11265 | 6 → 435 | 1.00 → 0.39 | （不检查） | 0.55 → 0.06 | 5 → 0 |
| `furn_teacher_lectern` 讲台 | hero · 02_Hero | 406 → 7395 | 15 → 34 | 1.00 → 0.00 | → 0.12 | 0.00 → 0.06 | 2 → 0 |

- 范例原计划含行道树，但树已经通过 foliage 预算（分枝构件），重建的价值不大，因此换成了同为 hero 档、原本全是方块的讲台。
- 讲台抽屉的转轴按清单放在 `(0, -0.25, 0.86)`，抽屉面朝 −Y；旧脚本写成了 +0.25，与清单不符。
- 窗扇的六块玻璃是带亚毫米波纹的"手吹圆筒玻璃"，边缘做了 45° 倒棱，老窗反射的晃动感来自真实几何，而不是平板加凹凸贴图。

**用新度量重跑全场景**（同为 112 个资产，build_error 为 0）：不通过的资产从 96 个降到 86 个，降幅主要来自 5 个范例。发现计数：BOX_ASSEMBLY 83 → 20、CUBOID_PARTS 0 → 23、LOW_POLY 74 → 69、HARD_EDGES 41 → 40、FLAT_MASONRY 21 → 20、FEW_SUBPARTS 16 → 14。BOX_ASSEMBLY 大幅减少，是因为它现在只统计**未倒角**的方块；只倒了角的方块堆转由 CUBOID_PARTS 报告（mid · 03_Props 11 个、hero · 02_Hero 6 个……）。书堆这类本来就该是方块的物件（small 档，长方体占比 0.64 < 0.8）不会被误报。阈值暂不调整：范例在 hero 档留有充足余量，其余资产需要按上表的做法逐个重建。
