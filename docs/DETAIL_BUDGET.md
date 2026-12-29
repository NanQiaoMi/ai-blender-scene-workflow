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

**v3 起默认阻断**：未达标时先存盘，再以非零码退出。只想看结论不想被拦时，设置 `DETAIL_AUDIT_STRICT=0`（也接受 `false` / `no`）。度量本身出错时只打印 `audit skipped`，不会丢掉已存盘的 `.blend`。总装（`scene_assembler.rebuild_stale_assets`）直接调 `build()`，不受影响。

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
| `cuboid_area_ratio`（v3） | 长方体构件（倒没倒角都算）的**面积**占比。按个数算时，18 根轮辐就能把 3 个大方块稀释掉；按面积算，整栋方块楼是 0.98–1.00 | `DETAIL_CUBOID_AREA` |
| `bevel_profile`（v3） | 在 1/2/3/5/8/12/20/30/50 mm 各档下，"倒角宽度不足该档"的转折边长度占比。倒角宽度按相邻窄条面的实际宽度换算，不再只看角度，0.5 mm 的倒角不再算合格。比 2 倍档位还薄的板（4 mm 铁皮、玻璃）不要求倒角。叶片、织物面上的边不计入 | `DETAIL_THIN_BEVEL`（与 `min_bevel_m` 配合，见下） |
| `plain_area_ratio`（v3） | 竖直面里"大块无打断平板"的面积占比。共面（≤ 2°）的面连成一块，特征宽度 2×面积÷周长 > 0.6 m 且面积 ≥ 0.5 m² 才算平板。真正挖出的洞口、线脚、凹缝会打断平板；贴在墙面上的窗框薄片打断不了。缓曲面（地形、拱顶）和地面不算 | `DETAIL_PLAIN_PANELS` |
| `silhouette`（v3） | 正面（XZ）与侧面（YZ）轮廓复杂度 = 像素周长 ÷ 包围盒周长 + (1 − 填充率)。矩形 = 1.0，坡屋顶房子约 1.2，有出檐、山墙、烟囱、退台、阳台时更高 | `DETAIL_FLAT_OUTLINE` |
| `part_size_spread`（v3） | 构件面积 log10 的标准差。全是同尺寸的块说明缺少大小搭配（大板 + 细线脚 + 五金） | `DETAIL_UNIFORM_PARTS` |
| `non_orthogonal_ratio`（v3） | 法线不沿坐标轴（偏 > 10°）的面积占比：坡面、倾斜、下垂、车削件。默认不设门槛，可在覆盖里启用 | `DETAIL_ALL_RIGHT_ANGLES` |
| 材质族 `parts_per_m2` / `plain_area_ratio` / `max_part_area_m2` / `open_area_ratio`（v3） | 每个材质族各自的单元密度、平板占比、最大单块面积、单面薄片占比 | `DETAIL_MONOLITHIC_*` / `DETAIL_PLAIN_*` / `DETAIL_BLOB_*` / `DETAIL_PAPER_*` |
| 材质族 `exposed_parts_per_m2` / `exposed_area_m2` / `exposed_parts`（masonry、roof） | **单元密度门禁读这一项**：看得见的单元数 ÷ 看得见的面积，见下节 | `DETAIL_MONOLITHIC_*` |
| 贴图 `px_per_m` | 贴图短边像素数 ÷ `real_world_tile_m`（或 `tile_size_m`），按使用该贴图的最严格资产档位判定 | `TEXEL_DENSITY_LOW` |

材质族（几何组）优先按场景 lookdev 计划里该槽位的材质族判定（`lookdev.json` 的 `family`、清单贴图的 `material_preset`，或槽位名关键字，见 [LOOKDEV.md](LOOKDEV.md) 第 4 节），例如声明为 `painted_wood` 的 `SLOT_DADO_GREEN` 按木作规则判；没有几何组的材质族（slate、沥青、陶瓷）和不在计划里的材质名，才退回材质名关键字（`brick`、`stone`、`tile`、`roof` → masonry，`wood` → wood，`fabric` / `cloth` → fabric，详见 `material_standards.GEOMETRY_GROUP_KEYWORDS`）。`blender_detail_audit.py` 和老校园的构建后检查会自动带上这张对照表；自己调用时给 `resolve_detail_budget(..., scene_dir=...)` 或 `family_map=...`。只要材质节点的 Displacement 输入已连接，或者物体带有 Displace / GN / Multires 修改器，就认为已有浮雕，满足砖石规则。metal / glass / plaster 三组目前没有几何规则，等渲染机上标定后再补（P6）。

### 单元密度只算露出面（ADR-030）

石阶、挡土墙是实心建的，石块的背面、藏在缝里的侧面和里面的墙芯都看不见，以前却都算进面积。现在 `min_parts_per_m2` 只看露在外面的部分（[`blender_lib/exposure.py`](../blender_lib/exposure.py)，纯 numpy）：

- 从 25 个方向（8 个方位 × 3 个仰角，加正上方）看这个资产，至少有一个方向看得到的面才算露出；落地的底面不算。
- **分子也只算看得见的单元**：自身表面露出不到 5% 的石块不计数，往墙里塞石头刷不了分。
- 只考虑资产自己的遮挡。挡土墙背后的土属于另一个资产，所以墙背仍算露出，偏严格。
- 门槛没有变（hero 4.0、mid 2.0），其他指标（面密度、平板占比等）也仍按全部面积算。`parts_per_m2` 保留在报告里，**新旧两个数不能互相比**。
- 准确度：和 Blender 射线在同样方向下比，石阶 312 对 310.5 m²，挡土墙 430 对 423 m²。加密到 289 个方向、连几乎贴着面看的角度也算时，两者是 349 和 506 m²，多出来的主要是石缝里的窄条。
- 影响（2026-12-29，329 个套件资产）：没有一个资产因此改变过或不过的结论。

## 默认预算

| tier | min_polys | min_subparts | max_box_area_ratio | max_cuboid_part_ratio | max_sharp_edge_ratio | 贴图 px/m |
|---|---|---|---|---|---|---|
| hero | 4000 | 12 | 0.35 | 0.50 | 0.25 | 1024 |
| mid | 1200 | 6 | 0.55 | 0.65 | 0.40 | 512 |
| small | 300 | 3 | 0.70 | 0.80 | 0.50 | 512 |
| foliage | 600 | — | 0.20 | — | — | 256 |

v3 新增键（`—` 表示不检查）：

| tier | max_cuboid_area_ratio | max_crisp_edge_ratio | min_part_size_spread |
|---|---|---|---|
| hero | 0.85 | 0.50 | 0.15 |
| mid | 0.90 | 0.70 | — |
| small / foliage | — | — | — |

`max_plain_area_ratio`、`min_silhouette_complexity`、`min_non_orthogonal_ratio` 的 tier 默认值都是 `—`，只由集合调整或资产覆盖打开。

集合级调整在 tier 默认值和场景 `tiers` 之后生效：

- `01_Architecture`：`max_box_area_ratio` 放宽到 0.85，并关闭按**个数**的 `max_cuboid_part_ratio`（墙板、砖块本身就是长方体）。**v3 起不再豁免方块检查**：
  - `max_cuboid_area_ratio` 0.95：整栋楼几乎全是方块面积时拦下；
  - `max_plain_area_ratio` 0.6：大块空白墙板必须用洞口、勒脚、腰线、壁柱或建模浮雕打断。物体带置换时跳过；
  - `min_silhouette_complexity` 1.8：只对高 ≥ 5 m 且宽 ≥ 3 m 的资产生效（`silhouette_min_height_m` / `silhouette_min_width_m`），即整栋建筑；壁柱、落水管、墙角柱不受影响。
  - 已拆分并重做的建筑（`breakdown.sub_assets` 里有状态不是 `planned` 的子资产）：母资产只剩墙壳，它的轮廓由「墙壳 + 屋顶、雨篷、阳台等子资产」组装后的整栋楼决定，所以逐资产审计跳过母资产的轮廓检查（预算里标 `silhouette_source: assembly`），改由 `tests/test_town_buildings.py` 离线组装整栋楼，要求正面或侧面轮廓 ≥ 1.4。组装后洞口被窗门填满，轮廓比带洞的墙壳更紧凑，所以不沿用单资产的 1.8：方盒子 = 1.0，素坡顶房约 1.2（测试里有一栋同尺寸素坡顶房作校准，必须低于 1.4），重做后的 5 栋楼靠出檐、烟囱、雨篷、阳台、山花达到 1.45–1.65。
  - 从建筑拆出的杂物组（`split_kind: props`，如门前桌凳、晾晒、花盆）横跨整个立面但不是建筑体量，同样跳过轮廓检查（`silhouette_source: props`）。
  - 石阶（`stair_flight`）和挡土墙（`retaining_wall`）是实心体，不是楼，跳过轮廓检查（`silhouette_source: solid_mass`，ADR-031）：毫无细节的实心台阶块得 1.46，做好的石阶只有 1.44，这个指标分不出好坏。清单里单独写了 `min_silhouette_complexity` 的仍然照查。
- `04_Foliage`：不论 tier，`min_polys` 都取 300，并取消子部件数、长方体占比、硬边、倒角宽度、平板与构件尺寸检查，`max_box_area_ratio` 取 0.2。树冠由材质族规则 `DETAIL_BLOB_FOLIAGE`（单块叶团 ≤ 1.5 m²）把关。
- `07_Horizon`：从几十米外观看，只看剪影和贴图，因此取消子部件、方块、长方体占比（含面积）、硬边、倒角宽度、平板、构件尺寸检查和全部材质族规则。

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

## v3 细节矩阵：材质族 × 屏幕解析度（D1）

清单有相机、资产有 `dimensions_m` 时，**所有 tier**（不只 `auto`）都按最近机位的每米像素数得到两条具体要求（`blender_lib/screen_budget.py`）：

- `min_bevel_m` = 1.5 px 对应的米数。`max_crisp_edge_ratio` 限制"倒角比它窄"的转折边占比。`min_bevel_m` 超过 12 mm（`BEVEL_FAR_M`）时说明资产离镜头很远，硬边会被抗锯齿抹掉，这条规则跳过。
- `relief_geometry_min_m` = 2 px 对应的米数。材质族规则的 `relief_m`（该材质真实浮雕深度）**小于**它时，浮雕在镜头里不足 2 px，交给法线贴图即可；建模单元、平板、面密度三条规则不再约束。

材质族规则（`blender_lib/material_standards.GEOMETRY_RULES`），发现时会附上 `requirement` 提示：

| 几何组 | relief_m | 规则 | 要求 |
|---|---|---|---|
| masonry（砖、石、水磨石） | 6 mm | 面密度 ≥ 6/m²、单元 ≥ 4/m²、平板 ≤ 30%；置换可代替 | 逐块砖，灰缝 ≥ 5 mm |
| roof（瓦、屋面） | 15 mm | 面密度 ≥ 6/m²、单元 ≥ 4/m²；置换可代替 | 逐片瓦、错缝、缺瓦 |
| wood | 3 mm | 硬边 ≤ 30%、平板 ≤ 50% | 拆板、留缝、倒圆、端面 |
| metal | — | — | 倒边、接缝、螺栓/焊缝 |
| fabric | 20 mm | 硬边 ≤ 15%、平板 ≤ 20% | 下垂与褶皱 |
| glass | — | 单面薄片 ≤ 50% | 有厚度、有框 |
| plaster | 4 mm | — | 裂缝、补丁 |
| bark | — | — | 锥形、分叉枝干 |
| foliage | 50 mm | 单块叶团 ≤ 1.5 m² | 叶簇，不许整团一颗球 |

`roof` / `bark` 是 v3 新拆出来的组：瓦屋面不再按 masonry 判，树皮不再按 foliage 判。

### v3 标定（三个场景 238 个 bpy_script 资产，Blender 4.5.13 headless，2026-12-08）

- 13 个 `add_box` 方块楼：`cuboid_area_ratio` 0.98–1.00，轮廓 1.39–1.76。6 栋 env_town_* 和公寓楼同时触发 `DETAIL_CUBOID_AREA` + `DETAIL_FLAT_OUTLINE`；报刊亭、公交站亭触发 `DETAIL_CUBOID_AREA`。
- craft_kit 墙体、窗扇、门：`cuboid_area_ratio` 0.48–0.94，有洞口的立面轮廓 2.0–3.0。只有空白的北墙、东墙被 `DETAIL_PLAIN_PANELS` 拦下。
- 新默认下 238 个资产里 156 个全过。其余红灯主要是 `DETAIL_THIN_BEVEL`（36 个，近景倒角太窄）和 `DETAIL_BLOB_FOLIAGE`（17 个，球形树冠）。D2 已清掉全部球形树冠，倒角宽度由 D4 按资产逐个修。
- `07_Horizon` 的远景方块屋顶 `context_distant_town_roofs_3d` 因集合豁免仍然通过，留给 D3 拆分。

### 已知欠账清单（只减不增）

v3 之前已经通过的资产，在新门禁下的发现记录在 [`tests/detail_v3_debt.json`](../tests/detail_v3_debt.json)（按测试文件 → 资产 id → 发现代码）。各套件和资产的预算测试通过 `tests/detail_debt.check_debt` 比对：

- 出现清单里**没有**的发现代码 → 测试失败（不许新增欠账，也防退化）；
- 清单里的代码**不再出现** → 测试也失败，提示把那条删掉。所以清单只会越来越短，D2 / D4 / D7 修一个删一个。

有意改动规则或资产后，用 `DETAIL_DEBT_RECORD=1 uv run pytest <相关测试文件>` 重新记录，并在 PR 里说明增减。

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

**v2 新增（D2）**，同样全部是纯 Python，可离线度量，单测在 [`tests/test_craft_kit_v2.py`](../tests/test_craft_kit_v2.py)：

| 需求 | 函数 | 代替的方块做法 |
|---|---|---|
| 真实洞口 | `slab_with_holes(width, height, thickness, holes)` 一体闭合网格：`terrace=None` 的洞口贯穿，窗侧、窗头、窗台面都建出来；所有洞口共用一套网格，面与面边对边相接，没有 T 形接缝。`add_wall_with_openings` 再补出挑窗台和凸过梁；`wall_openings_grid` 用来均匀排窗 | 墙面贴 1.5 cm 窗框薄片 / `subtract_rects` 拼条 |
| 内凹与面板 | 同一个函数，洞口改用台阶环：`PANEL_TERRACE`（凹槽加凸起芯板）、`RECESS_TERRACE`（平凹板）；`add_inset_panel(grid=(列, 行))` 做门板、墙裙、柜门 | 一整块平板门 |
| 形变 | `sag_points`（梁、屋脊、檐口、电线按跨度下垂）、`lean_points`（门框、栅栏、老墙不铅直）、`noise_points`（平滑种子噪声，振幅以米计，建议取 ≥ `relief_geometry_min_m`，保证 2 px 可见） | 完美直线、完美平面 |
| 破损 | `chipped_box_rings`（崩角的砖、踏步、路缘石）、`drop_units`（缺瓦、掉砖、少板条，按种子确定）、`worn_tread_rings`（一体的牛鼻踏步：倒角收头，中间被踩出凹坑）、`stone_joints`（按变化长度把一条踏步拆成几块石头） | 崭新的方块 |
| 拆板 | `plank_layout` / `add_planks`：每块板宽度、缝隙、高差、厚度、微扭都各不相同 | 一整块木板 |
| 植被 | `leaf_cluster_mesh`（球壳上分开的 V 折叶片，每片约 0.01 m²）、`needle_spray_mesh`（沿下垂枝条排列的针叶扇片） | 每团约 60 面的光滑球、整圈实心裙边 |
| 截面内缩 | `offset_loop`：沿角平分线向内偏移。扁长截面向质心收缩时上下边会横向滑动，用这个代替 | — |

D2 已迁移的部分：
- **`kits/nature.py`**
  - 阔叶树和灌木改为叶簇：每团叶片数随球壳面积变化，单团 70–420 片。
  - 针叶树改为每层 6–12 根下垂枝，枝上挂针叶扇片；层距从 H/0.85 加密到 H/0.55。
  - 一棵 7 m 阔叶树约 2.6 万面，针叶树约 1.5 万面；离线量测和构建都在 1 秒内。
- **老校园 `tree_cypress_perimeter`**：实心树冠核改为密叶簇，高度 5.353 m → 5.329 m，清单已同步。
- **`kits/exterior.build_steps`**：每级踏步拆成 2–3 块磨损的牛鼻石，接缝 6 mm，不再是"圆角方块 + 圆棒"。
- **度量**：平铺的地被（草坪、苗床土面）不再算作叶团"球"，即单块面积统计排除面积加权 |n_z| > 0.85 的构件。

结果：欠账清单从 82 个资产降到 58 个，24 个资产的 `DETAIL_BLOB_FOLIAGE` 全部清零。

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

## v4 细节矩阵：材质 × 屏幕档位与平板墙标定（E3）

v3 对 `01_Architecture` 的 `max_plain_area_ratio` 一刀切放宽到 `0.60`，且 `GEOMETRY_RULES` 对 hero / mid / small 使用同一套阈值（foliage 单片叶团统一放行到 `1.5 m²`）。2026-12 复盘发现：`Cam_04` 的翼楼与山墙平板占比达 54–58%、法桐单张叶卡达 1.10–1.16 m²，却都能在 v3 下直接 `PASS`。v4 按**屏幕档位 × 材质组**收紧并标定（规则与单测见 `blender_lib/material_standards.py`、`tests/test_detail_budget_v4.py`）：

### `01_Architecture` 分档平板上限

| 档位 | `max_plain_area_ratio` | 说明 |
| --- | --- | --- |
| `hero` | `0.25` | 主角立面（含壁柱/门窗/勒脚）不得留大块空白墙板 |
| `mid` | `0.45` | 中景建筑允许适度留白 |
| `small` | `0.60` | 远/小体量沿用 v3 上限 |

### `GEOMETRY_RULES` 材质 × 档位矩阵（`geometry_rules_for_tier(tier)`）

| 几何组 | `hero` | `mid` | `small` |
| --- | --- | --- | --- |
| `masonry` | `plain ≤ 0.25`, `parts/m² ≥ 4.0`, `faces/m² ≥ 6.0` | `plain ≤ 0.40`, `parts/m² ≥ 2.0`, `faces/m² ≥ 4.0` | `plain ≤ 0.60`, `parts/m² —`, `faces/m² ≥ 4.0` |
| `roof` | `parts/m² ≥ 4.0`, `faces/m² ≥ 6.0` | `parts/m² ≥ 2.0`, `faces/m² ≥ 4.0` | `parts/m² —`, `faces/m² ≥ 4.0` |
| `wood` | `plain ≤ 0.35`, `sharp ≤ 0.25` | `plain ≤ 0.50`, `sharp ≤ 0.35` | `plain —`, `sharp ≤ 0.45` |
| `fabric` | `plain ≤ 0.20`, `sharp ≤ 0.15` | `plain ≤ 0.35`, `sharp ≤ 0.20` | `plain —`, `sharp —` |
| `plaster` | `plain ≤ 0.30` | `plain ≤ 0.50` | `plain —` |
| `foliage` | `max_part_area ≤ 0.25 m²` | `max_part_area ≤ 0.50 m²` | `max_part_area ≤ 1.50 m²` |

### `Cam_04` 标定实测（Blender 4.5.13 headless，`tools/blender_detail_audit.py`）

| 资产 | `plain_area_ratio` / 最大叶团 | v3 结果 | v4 结果 |
| --- | --- | --- | --- |
| `ext_adjacent_school_wing` | `0.54` | `PASS` | **`DETAIL_PLAIN_PANELS`** |
| `ext_facade_north_south_ends` | `0.58` | `PASS` | **`DETAIL_PLAIN_PANELS`** |
| `wing_wall_east` | `0.58` | `PASS` | **`DETAIL_PLAIN_PANELS`** |
| `ext_facade_wall_bay_l1` | `0.33` | 缺 `DETAIL_PLAIN_PANELS` | **`+ DETAIL_PLAIN_PANELS`** |
| `tree_sycamore_hero_a` / `b` | `1.16` / `1.10 m²` | `PASS` | **`DETAIL_BLOB_FOLIAGE`** |
| `ext_pitched_roof_main` / `ext_entrance_door` / `yard_notice_kiosk` | — | `PASS` | `PASS`（不误杀合格件） |
