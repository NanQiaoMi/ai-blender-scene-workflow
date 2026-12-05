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

## 指标

| 指标 | 含义 | 发现代码 |
|---|---|---|
| `polys` | 求值后（含 Bevel / Array / GN）的总面数 | `DETAIL_LOW_POLY` |
| `subparts` | 面积 ≥ 1 cm² 的独立网格连通块数，即框、档、线脚、五金等构件数量 | `DETAIL_FEW_SUBPARTS` |
| `box_area_ratio` | "裸长方体"连通块的面积占总面积的比例。判定条件：≥ 4 个面，且 ≥ 85% 的面积落在自身包围盒的 6 个面上（另用 PCA 主轴框检测旋转过的方块） | `DETAIL_BOX_ASSEMBLY` |
| `sharp_edge_ratio` | 特征边（二面角 > 30°）中未倒角硬边（> 75°）所占的比例。真实物体的边缘都有倒角，会形成高光 | `DETAIL_HARD_EDGES` |
| 材质族 `faces_per_m2` | 砖、石、瓦、水磨石、勒脚等每平方米的面数。没有建出砌缝也没有置换时，看上去就像贴了一张平面壁纸 | `DETAIL_FLAT_MASONRY` |
| 材质族 `sharp_edge_ratio` | 木作（≤ 30%）和织物（≤ 15%）各自的硬边比例 | `DETAIL_HARD_EDGES_WOOD` / `_FABRIC` |
| 贴图 `px_per_m` | 贴图短边像素数 ÷ `real_world_tile_m`（或 `tile_size_m`），按使用该贴图的最严格资产档位判定 | `TEXEL_DENSITY_LOW` |

材质族由材质名或槽名中的关键字判定，例如 `brick`、`stone`、`tile`、`roof` 归为 masonry，`wood` 归为 wood，`fabric` / `cloth` 归为 fabric，详见 `MATERIAL_FAMILY_KEYWORDS`。只要材质节点的 Displacement 输入已连接，或者物体带有 Displace / GN / Multires 修改器，就认为已有浮雕，满足砖石规则。

## 默认预算

| tier | min_polys | min_subparts | max_box_area_ratio | max_sharp_edge_ratio | 贴图 px/m |
|---|---|---|---|---|---|
| hero | 4000 | 12 | 0.35 | 0.25 | 1024 |
| mid | 1200 | 6 | 0.55 | 0.40 | 512 |
| small | 300 | 3 | 0.70 | 0.50 | 512 |
| foliage | 600 | — | 0.20 | — | 256 |

集合级调整在 tier 默认值和场景 `tiers` 之后生效：

- `01_Architecture`：`max_box_area_ratio` 放宽到 0.85。墙板本身就是平板，但仍要求至少 15% 的面积是线脚、拱券、圆柱等非方块构件。
- `04_Foliage`：不论 tier，`min_polys` 都取 300，并取消子部件数和硬边检查，`max_box_area_ratio` 取 0.2。
- `07_Horizon`：从几十米外观看，只看剪影和贴图，因此取消子部件、方块、硬边检查和全部材质族规则。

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

这些阈值是第一版。Q2 用工具链重建范例资产（立面墙段、窗、课桌、课椅、行道树）后，会用"达标"样本再标定一次。
