# 资产级闭环（D4）：每个资产先对自己的参考包过线，再进镜头

镜头闭环一轮要总装、探针、渲染整个机位，几分钟才出一个分数，而且分数低时很难看出是哪个资产拖了后腿。资产级闭环把单位缩小到**一个资产**：用 Blender 跑 EEVEE 预览，一轮约 10 秒。每个资产先对着自己的 D3 参考包 `refs/assets/<id>/` 过线，再进总装，从而减少无效试错。

```bash
# 一轮：构建 → 4 个粘土视图 + 量测（Blender，EEVEE 预览）→ 打分 → 台账 → 结构化修复单
uv run python -m tools.asset_loop run scenes/<scene>/scene_manifest.json --asset <id> --note "<本轮改了什么>"

# 队列总览（拆出来的子资产排最前，然后 hero、mid），或某个资产的台账
uv run python -m tools.asset_loop status scenes/<scene>/scene_manifest.json [--asset <id>]

# 对已有的迭代目录重新打分（可指定别的参考图）
uv run python -m tools.asset_loop score scenes/<scene>/scene_manifest.json --asset <id> --iter-dir <dir> [--reference <sheet.png>]

# E1：镜头元素 → 资产，各自有没有闭环靶子（参考包 / 构件清单），最近一轮哪些构件没过
uv run python -m tools.asset_loop targets scenes/<scene>/scene_manifest.json [--camera <Cam_ID>] [--strict]
```

Blender 查找顺序和镜头闭环相同：`--blender` → 环境变量 `BLENDER_BIN` → 默认安装位置 → `PATH`（见 [REPLICATION_LOOP.md](REPLICATION_LOOP.md)）。旧变量 `BLENDER` 不再读取。

## 一轮做什么

1. **Blender 端**（[`tools/blender_asset_views.py`](../tools/blender_asset_views.py)）：执行资产的 `build()`。
   - 用 `clay_turntable` 渲染前、右侧、背、3/4 四个粘土视图，布局和参考包的四视图转台（提示词 01 B）一致。背景透明，所以剪影是精确的。
   - 同时写出 `measure.json`：Gate 3 v3 细节度量与发现、每个连通构件的包围盒、整体包围盒，以及 E1 构件清单逐项实测结果（`features`，见下一节）。
   - 出现 `DETAIL_THIN_BEVEL` 时，额外列出倒角最窄的几个构件，含尺寸和位置。
2. **打分**（[`tools/asset_loop.py`](../tools/asset_loop.py)，纯 Python）：
   - **剪影**：把选定的 `clay_turnaround__t<v>.png` 切成四格。宽高比 ≥ 2.2 按 1×4 横条切，否则按 2×2 切。逐视图算剪影 IoU：两边各自裁到包围盒，再拉伸到同一方框，只比形状。
   - **差异定位**：参考有而模型没有的部分算"缺"，反之算"多"。定位时两边按同一宽度缩放、底边对齐，所以缺屋顶会落在"上部"，缺腿或台阶会落在"底部"。
   - **比例**：每个正交视图的宽高比，参考与模型分别对比清单 `dimensions_m`。
   - **构件**：`breakdown.parts[]` 中写了 `dims_m` 的构件，需要有 `count` 个尺寸相近的连通构件。尺寸按方向无关比较，±25%，薄的那一轴放宽到 ±10 mm。写了 `asset_id` 的构件已经拆成单独资产，到那边去查。`must_have` 是文字描述，没法自动判定，会逐条列出来交给人看。
   - **构件清单（E1）**：`breakdown.features[]` 每一项在 Blender 里对完整网格实测（见下一节），不在量程内就出一条修复。清单在实测之后改过（`features_hash` 对不上）时判为过期，要求重跑。
   - **细节**：D1 的 v3 矩阵发现。
3. **结构化修复单**：每条都是 `{target, metric, view, direction, amount, hint, severity}`，例如：

   ```text
   fix shop_roof [front]: silhouette_iou: add mass at the top (roof line, eaves, cornice, crown) - 9% of the silhouette box
   fix kiosk:baluster: breakdown_part: model this part - 2/4 found at ~[0.03, 0.03, 0.9] m
   fix furn_teacher_lectern: DETAIL_THIN_BEVEL: 72% of turning edges have a bevel under 7.7 mm ...
       round over first: part [1.948, 0.628, 0.075] m at [0.0, 0.0, 0.117] (SLOT_WOOD_DESK, 100% crisp, ...)
   ```

   每个视图另出一张叠图 `overlay_<view>.png`：红色是参考有而模型缺的，蓝色是模型多出来的，白色是重合部分。
4. **台账** `scenes/<scene>/asset_loop/<id>.ledger.jsonl` 入库，只写仓库相对路径。每条记录：
   - 判定、各视图 IoU、构件比例、发现代码、前 5 条修复；
   - 当时的 commit，以及 `build.py` 有没有未提交的修改。

   平均正交 IoU 比历史最好一轮低 0.02 以上时，会报 `REGRESSED`，并指出该从哪一轮、哪个 commit 恢复 `build.py`。

   每轮的渲染与报告放在 `scenes/<scene>/qa/asset_loop/<id>/iter_NNN/`，已 gitignore。

## 构件清单 `breakdown.features`（E1）

参考包要等渲染机生图；在那之前，资产闭环过去是"空跑"：78 个资产台账全部 `reference: null`，构件检查在 0 项上判通过。E1 把"参考图里能看出来的构件"写成**可实测**的清单，直接从镜头参考图读，不等生图：

```json
"breakdown": {
  "features": [
    {"name": "square_piers", "kind": "count", "priority": "P0", "shape": "square",
     "dims_m": {"x": [0.45, 1.0], "y": [0.45, 1.0], "z": [2.6, 4.0]},
     "expect": {"min": 2, "max": 2},
     "source_ref": "refs/04_exterior_facade_wide.png", "notes": "门廊两根方形石墩"}
  ]
}
```

| `kind` | 量什么 | `expect` |
| --- | --- | --- |
| `count` | 尺寸落在 `dims_m` 量程内的连通构件个数。`free_xy` 允许 X/Y 对调（侧墙上的壁柱）；`shape: square / round` 区分方墩和圆柱（竖直面朝 ±X/±Y 的面积占比）；`size_m` 只限最长边、不管朝向（树叶） | `min` / `max` |
| `levels` | 朝上水平面的层数（踏步、平台、楼面），面积 ≥ `min_area_m2`、跨度 ≥ `min_span_m`，高差 ≤ `merge_m` 的合并 | `min` / `max` |
| `roof_planes` | 坡面朝向数（+x/-x/+y/-y 各自占坡面积 ≥ `min_share`）：四坡 = 4，双坡 = 2 | `min` / `max` |
| `relief` | 朝 `side` 的立面：进深范围（面积加权 p5–p95）和不在主墙面上的面积占比。平墙开洞两项都接近 0 | `depth_min_m` / `off_plane_min` |
| `bbox` | 所选面的外包尺寸 | `x` / `y` / `z` 量程 |

每项都可以加 `where`（面中心的 `x_m` / `y_m` / `z_m` 范围、材质族 `family`、槽位名子串 `slot`），例如石阶只数中间 `x_m: [-1.4, 1.4]` 的踏步，免得把颊墙顶也数进去。`manifest_tool validate` 会检查种类、量程和重名。

写清单的规矩：

- 只写参考图里**确实看得出来**的东西，量程放宽到读图误差（透视、遮挡）以内，`notes` 里写读图依据，`source_ref` 写图；
- 已经对上的构件也写进去，作为回退保护；
- 场景级的东西（山林覆盖率、两侧有没有楼）不属于单个资产，留给镜头闭环（E5 / E6）。

## 过线

- 必须有**靶子**：参考包或构件清单至少一样。两样都没有的资产永远不会判过线（`target=none`）；
- 有参考包时：前、侧、背三个正交视图的 IoU 都 ≥ **0.80**；
- 可检查的 `breakdown` 构件 100% 到位；
- 构件清单每一项都在量程内（`features=n/n`）；
- 细节矩阵没有发现。

3/4 视图只打分不卡线，因为 AI 生成的转台板里，3/4 的透视角度并不确定。只有构件清单、没有参考包的资产判过线时 `target=features`；参考包到了以后剪影也要过，过线会变严，不会变松。

## 顺序

`targets` 按镜头列出 P0/P1/P2 元素用到的资产、有没有靶子、最近一轮哪些构件没过；`--strict` 时只要有 P0/P1 资产没有靶子就返回 1。样板机位（vintage Cam_04、hillside Cam_01）的清单在 E1 写入，其余机位在 E7 铺开。

`status` 的队列顺序：先是 D3 拆出来的子资产（`split_of`，即原来 13 栋纯方块楼的窗、门、屋顶、招牌……），再按 tier 排 hero、mid。参考包要等渲染机跑完 R23（[RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md)）才有。在此之前，资产闭环只能推进细节和构件两项，剪影一项要等参考包。

## 与其他环节的关系

- **D1 细节矩阵**：单独跑 `build.py` 时只打印结论；资产闭环把同一组发现变成修复单，并记入台账。
- **D6 镜头闭环**：镜头元素比对出问题时，会把资产 id 交回这里，由资产闭环修好再回到镜头。
