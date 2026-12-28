# 镜头复刻闭环（Replication Loop）

> 目的：让「复刻参考图」从凭感觉反复试，变成**每一轮都有分数、有排序好的修复清单、有退步拦截**的自循环。
> 适用：任何在 `scene_manifest.json` 里给相机写了 `shot_spec` 的镜头。决策记录见 [DECISIONS.md](DECISIONS.md) ADR-020。

## 1. 一轮迭代长什么样

```text
shot_spec（这一镜必须有什么）
      │
      ▼
replicate run ──► Blender: 自动重建过期资产 → 总装 → 相机射线探针 → 低清 EEVEE 粘土渲染
      │                                         (tools/blender_shot_probe.py)
      ▼
shot_fidelity.score_shot ──► 分项分数 + 是否达标 + 排好序的修复清单
      │
      ▼
台账 <cam>.ledger.jsonl ──► 与历史最佳比：baseline / improved / flat / regressed；连续 3 轮不动 = 停滞
      │
      ▼
按修复清单第 1 条改 build.py / 清单 / 灯光 → 下一轮
      │
      ▼
逐阶段过线（白模 → … → 光影，见第 5 节）+ P0/P1 元素全 ok → 状态 ready_for_human_review → 用户终审（replicate review）
```

规则只有四条：

1. **一轮只改修复清单最前面的一两条。** 清单已经按回报排序：缺资产 > 白模代理 > 元素缺失/被挡 > 位置不对 > 数量不足 > 机位 > 细节不足 > 光影 > 颜色。机位没对上之前，细节分不可信。
2. **退步就回退。** 当前轮比历史最佳低 0.02 以上判 `regressed`，工具会给出 `git diff` / `git restore --source` 命令，但**不会自动执行**，由人确认。
3. **量具变了就重设基线。** 台账每轮记录 `instrument`（评分器 `shot_fidelity.py` 与探针 `blender_shot_probe.py` 的内容哈希），只和同一量具测出的轮次比较；改了评分或探针后的第一轮自动成为新基线，不会被误判为模型退步。
4. **停滞就换策略。** 连续 3 轮分差 < 0.01 判 `stalled`：看诊断图重排顺序，或给卡住的元素补一张单视角特写参考（调用 gpt-image 前先列任务单给用户确认）。

## 2. 命令

```bash
# 检查 shot_spec 写得对不对（缺参考图、重复元素、坐标越界、无资产 = 设计缺口）
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json

# 按参考图反求相机（纯 numpy，不跑 Blender）：先干跑看残差和叠图，再 --write 写回清单
uv run python -m tools.replicate match-camera scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --overlay match.png
uv run python -m tools.replicate match-camera scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --write

# 跑一轮：重建过期资产 + 总装 + 探针 + 粘土渲染 + 打分 + 记台账
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --note "加密课桌到 12 张"

# 自动驱动（D6）：跑一轮 → 打分 → 能自动修的自动修（相机反求）→ 再跑；需要改模型时停下并列出修改单
uv run python -m tools.replicate auto scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --max-iter 6 [--rollback] [--stop-before-lookdev]

# 全机位看板（D7）：每个机位的阶段、最好分数和下一步卡在哪里；--md 另存成表格
uv run python -m tools.replicate board scenes/vintage_old_school/scene_manifest.json scenes/demo_cozy_corner_v4/scene_manifest.json scenes/hillside_approach/scene_manifest.json
# 批量：对每个有 shot_spec + 参考图的机位依次跑 auto；某个机位要改模型不影响其他机位
uv run python -m tools.replicate auto-all scenes/vintage_old_school/scene_manifest.json --max-iter 6 --stop-before-lookdev

# 给已有成片打分（不跑 Blender，只看图；元素项会标为 unverified）
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/cam04.png --mode lookdev

# 看各镜头的最近几轮
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json

# 人工终审
uv run python -m tools.replicate review scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --iter 7 --verdict approve --note "OK"
```

Blender 查找顺序：`--blender` → 环境变量 `BLENDER_BIN` → macOS `/Applications/Blender.app/...` → Windows `D:\Blender 5.1\blender.exe` → `PATH` 上的 `blender`。

每轮产物在 `scenes/<scene>/qa/replication/<cam>/iter_NNN/`（不进 git）：`render.png`、`probe.json`、`scorecard.json`、`report.md`、`diagnostic.png`（参考图 | 渲染图+元素框 | 细节热力图）、`element_crops.png`（逐元素：参考裁切 | 渲染裁切 + 四项指标）、`fixes.json`（结构化修复单）、`blender.log`。

材质、光影两个阶段不必再先手工做一个 lookdev `.blend`：不传 `--blend` 时，探针用 `--mode preview` 渲染——总装后按 `lookdev.json` 套上材质、贴图、指派规则、倒角和场景钩子（与成片共用 `lookdev_runtime.dress_scene`；雾体积和 `before_mood` 钩子除外），灯光与粘土图相同（天光 + 太阳灯 + 自动曝光），用 EEVEE 出图。没有套上材质的预览不能过线，`lookdev.json` 有错误时探针直接失败。传了 `--blend` 时，照旧按原样渲染该文件。台账 `scenes/<scene>/replication/<cam>.ledger.jsonl` **要提交**，它记录每轮的分数、改了哪些文件、git 版本和判定。

## 3. 分项指标（`blender_lib/shot_fidelity.py`，纯 numpy）

| 指标 | 看什么 | 能抓到的问题 | 权重 |
| --- | --- | --- | --- |
| `layout` | 眯眼图（模糊对数亮度）的相关系数（**仅 lookdev**） | 机位错、大体块缺失、明暗分布不同 | 0.18 |
| `structure` | 按 4 个方向拆开的模糊边缘图的相关系数 | 透视/构图漂移、屋顶形态不对（坡顶 vs 四坡顶） | 0.17 |
| `detail` | 参考图「忙」的格子里，渲染图的边缘能量够不够 | **方块世界**：平板墙、无线脚、无杂物；不足的格子映射回覆盖它的元素 | 0.20 |
| `elements` | 探针：每个 P0/P1/P2 元素是否可见、在不在指定区域、实例数够不够、是不是白模代理 | 缺门廊、缺课桌、`_MISSING_PROXY` 占位 | 0.15 |
| `match` | 每个元素的裁切图和参考有多像（见下文元素级裁切比对），按离达标线多近给部分分 | 东西在对的位置，但不是那个东西 | 0.25 |
| `tone` | `tone_stats.compare_lighting_stats` 的问题数（仅 lookdev） | 灰平光、暗部不够深、色温错 | 0.10 |
| `color` | 去掉整体亮度偏移后的格子 CIELAB ΔE 中位数（仅 lookdev） | 墙色、屋顶色不对 | 0.05 |

`clay` 模式没有固有色，所以不算 `layout` / `tone` / `color`，只算 `structure` / `detail` / `elements` / `match`，总分按在场指标的权重重新归一；`layout` 只作为 `info.layout` 参考。原因：粘土会把深色木课桌、地板变成浅灰，明暗关系反过来——同一台相机，Cam_01 粘土图与参考图的眯眼相关系数是 −0.41，成片是 +0.40。

元素状态：`ok` / `misplaced`（在画面里但不在指定区域）/ `too_few`（实例数不够 `min_count`）/ `occluded`（在视锥内但被挡）/ `missing` / `blockout_proxy`（只有白模占位）/ `asset_missing`（清单里没有这个资产 = 设计缺口）/ `unverified`（没有探针）。

### 达标线（v2，2026-12 提高）

| 模式 | layout | structure | detail | color | element_match | overall |
| --- | --- | --- | --- | --- | --- | --- |
| clay | – | 0.50 | 0.70 | – | 0.75 | 0.75 |
| lookdev | 0.80 | 0.60 | 0.80 | 0.70 | 0.80 | 0.82 |

另外要求：

- 所有 P0/P1 元素状态为 `ok`；
- `element_match`（和参考相像的元素占比，按 P0/P1/P2 = 3/2/1 加权）达标，且没有不像参考的 P0 元素；
- P2 元素中 `ok` 的比例 ≥ 80%（`p2_ok_rate`，报告里单列一行；没有 P2 元素或没有探针时不判）。

v1 线（clay 0.40 / 0.60 / 0.65，lookdev 0.70 / 0.50 / 0.70 / 0.60 / 0.72）只能把"大块体位置差不多"的镜头放过去，细节被省略也能过，所以整体上调。同图上限仍是 0.94–0.96，留有余量。单个镜头可以在 `shot_spec.acceptance.<mode>` 覆盖阈值（含 `p2_ok_rate`），必须写明原因。

### 标定（vintage_old_school，2026-12）

| 对比 | overall | 说明 |
| --- | --- | --- |
| 参考图 vs 自身裁切/缩放/提亮的副本 | 0.94–0.96 | 上限：同一张图 |
| Cam_01 参考 vs v10 成片 | 0.51（clay）/ 0.54（lookdev） | 当前最好的交付物 |
| Cam_04 参考 vs v10 成片 | 0.43 | 不是同一栋楼（坡顶、无门廊、无壁柱） |
| Cam_01 参考 vs 旧粘土渲染 | 0.21 | 方块世界 |
| 两张无关参考图互比 | 0.36–0.53 | 下限：随便两张图 |

`structure` 是区分度最高的一项：同图 0.85–0.88，现有成片 0.08–0.11，无关图 ≤ 0.07。也就是说，现有成片在线条布局上和随便一张图差不多，这正是要修的东西。

### 元素级裁切比对（D6，`blender_lib/element_compare.py`）

整帧分数只能说明"画面不像"。元素比对要回答的是"哪个元素不像、哪里不像"。

做法：每个在画面里且位置正确（`ok` / `too_few`）、写了 `region` 的元素，按两个框各裁一块：
- 从参考图按 `region` 裁，也就是它**应在**的位置；
- 从渲染图按探针 bbox 裁，也就是它**实际**的位置；再按同一个 `region` 裁一次，两者取更像的那次（`align` 记录用了哪一种）。只用 bbox 会冤枉被遮挡、被画框切掉一半的元素。

两块缩放到同一尺寸后比较以下几项：

| 指标 | 看什么 | 线 |
| --- | --- | --- |
| `edges` | 4 方向模糊边缘图的相关系数，按整体均值归一（粘土对纹理也成立） | 0.40 |
| `orient` | 8 档边缘方向直方图的重合度（坡顶 vs 平顶、竖条 vs 面板） | 粘土 0.80 / lookdev 0.85 |
| `detail` | 裁切内 渲染/参考 的边缘能量比 ÷ 整帧的同一比值（这个元素是否和画面其他部分一样"忙"；原始比值记为 `detail_abs`） | 粘土 0.45 / lookdev 0.60 |
| `color` | 去掉亮度偏移后的 CIELAB ΔE 中位数（仅 lookdev） | 0.60 |

标定（2026-12，三个场景共 93 个带 region 的元素）：
- 参考裁切与"模糊 + 提亮 + 平移 0.6%"副本比：`edges` p5 0.50，`orient` p5 0.93，`detail` p5 0.84；
- 两个**不同**元素的裁切比：`edges` p95 0.34，中位 0.07。

不在画面里、被挡、错位、白模占位的元素不做比对，因为它们已有更靠前的修复：先把元素放到位，再评它的外形。

元素比对的结果用法：
- 写进 scorecard 的 `element_match`（逐元素）和 `element_match_score`（达标占比）。**从 `primary` 起卡线，并以 `match` 计入 overall**（2026-12-21 起，ADR-028）。写了 `region` 却缺失、被挡、错位或只有白模的元素按"不像"计。
- 森林、灌木、地形等有机元素（`shape: "organic"`，资产全属 `04_Foliage` / `07_Horizon` 时自动判定）不卡 `edges`：两棵树的枝叶轮廓本来就不会重合。
- 不达标的指标会变成修复：
  - `detail` 不达标 → `element_detail`。这一条优先：没有边缘的裁切无法比外形，`edges` 必然接近 0。
  - 否则 `edges` / `orient` 不达标 → `element_shape`；`color` 不达标 → `element_color`。
  - 出了 `framing` 修复（相机确实偏了，见下节）时，不出 `element_shape`：相机不对，裁切对不上，外形无从判断。结构分低但相机没偏时照常出。
- `detail` 用相对值的原因：Cam_01 首轮实跑（2026-12，EEVEE 粘土，iter 7）时，粘土图整体发灰（D5 处理这个问题），所有元素的原始比值都在 0.04–0.35。改成相对整帧后，只剩黑板和墙上地图被标出。这两样在粘土图里确实是平板，参考图里却有画框、粉笔字和印刷内容。
- 白模阶段不出外形、细节修复；中形之前不出整帧细节修复（元素自己的 `element_detail` 从大形起就出，因为它会卡线）。

### 结构分低：怪相机还是怪模型

结构分（或 lookdev 的 layout）不过线，以前一律出 `framing → camera`。但相机对了、模型不对时，主线同样对不上（hillside Cam_01：标注点 RMS 4.7 px，结构分仍 0.21），于是修复单永远把「改机位」排第一，真正该改的几何排不上来。现在先判断相机是不是真的偏了：

1. **有 `camera_match` 标注点时，以标注点为准**（`camera_match.camera_check`）：用当前清单里的相机把标注点投回参考图，RMS > 12 px（与 `--write` 拒绝线相同）才算相机偏了。命名未知量取自一次新的求解，因为它们由标注定，而不是由相机定。scorecard 的 `framing` 段同时记下 `fit_rms_px`（任何相机能做到的最好值）。
2. **没有标注点时，用平移/缩放搜索**（`shot_fidelity.framing_search`）：把渲染图的结构图在 ±8% 平移、0.86–1.17 倍缩放内挪动，只比两帧重叠的部分。最高分比原分高 ≥ 0.10 且至少是原分的 1.3 倍，才算相机偏了。相机偏差会让整组线一起移动，挪一挪就能找回大半；几何不对，挪不回来。标定：合成场景上下偏 6% 时从 0.11 挪回 0.97；hillside Cam_01 iter 7 只从 0.205 挪到 0.286。

判定结果：
- 相机偏了 → `framing`（P0，可自动重解），evidence 写明依据，`metrics` 带搜索结果（`dx`/`dy` = 渲染内容该往右/下挪的画幅比例，`zoom` = 该放大的倍数）。
- 相机没偏 → `structure_mismatch`（P0，排在原 `framing` 的位置，不能自动修）：列出最差的至多 6 个画面格（相关 < 0.25），每格只记在**包含它的最小元素**上（地面、山林背景这类铺满画面的元素只认领别人都不覆盖的格子），按认领格数取前 3 个元素，其资产列为 `target`，`handoff` 指向第一个资产的资产闭环（hillside Cam_01 iter 8：从 6 个元素 19 个资产收窄到山林树冠 + 左侧町屋）。没有任何元素覆盖这些格子时 `target` 为 `shot_spec`，意思是先把这些格子里的东西登记为元素。
- `replicate auto` 遇到 `structure_mismatch` 会停在「需要改模型」，不会反复重解相机。

### 结构化修复单

每条修复在原有 `kind` / `priority` / `target` / `action` 之外，增加以下字段（`structured_fix`）：

| 字段 | 含义 |
| --- | --- |
| `fix_target` | `{type, ids}`，`type` 为 asset / manifest / camera / light / material / shot_spec |
| `param` | 要改的东西，例如 `build.py geometry`、`instances[].location`、`location / rotation / lens` |
| `direction` | 改的方向，例如 `shift on screen right/up`、`add structure parts` |
| `amount` | 幅度，例如错位给 `{dx, dy, scale}`（画面比例），数量不够给 `{instances: n}`，外形和细节给裁切指标 |
| `auto` | 可以自动执行的求解器：`camera`（`camera_match` 反求）或 `lighting`（探针每次渲染都会重新求曝光）。为 `null` 时需要人改 |
| `handoff` | 几何修复单独验收用的命令，即 D4 资产闭环：`tools.asset_loop run <manifest> --asset <id>` |

### 自动驱动：`replicate auto`

每轮先跑 `run`（预检 → 渲染 → 打分 → 台账），然后按下表处理：

| 情况 | 动作 | 退出码 |
| --- | --- | --- |
| 全部阶段过线 | 交用户终审 | 0 |
| 本阶段过线 | 进入下一阶段继续跑（加 `--stop-before-lookdev` 则在材质阶段前停下） | — |
| 有 `auto=camera` 的修复，且本次还没解过 | 用 `camera_match` 反求相机，rms ≤ 12 px 才写回清单，然后再跑一轮 | — |
| 只剩需要人改的修复 | 按目标分组打印修改单，每组附 `handoff` 命令 | 4 |
| 退步（比最佳轮低 0.02 以上） | 把差异存成 `regressed.patch`；加 `--rollback` 且最佳轮是在干净 commit 上测的，才 `git restore` 场景文件，否则只提示 | 6 |
| 连续 3 轮不动 | 升级处理：补特写参考（R 任务）、拆资产（D3 `split_of`），或报告用户 | 5 |
| 跑满 `--max-iter` | 停下 | 3 |

预检不过时退出码为 1。

## 4. 怎么写 `shot_spec`

写在 `cameras[].shot_spec`，结构由 [scene_manifest.schema.json](../schemas/scene_manifest.schema.json) 约束：

```json
{
  "environment": "exterior_facade",
  "summary": "一句话说这一镜卖什么",
  "design_notes": ["参考图是四坡顶，不是双坡顶", "..."],
  "elements": [
    {
      "id": "portico", "label": "入口门廊", "priority": "P0", "kind": "object",
      "assets": ["ext_entrance_portico"],
      "region": [0.38, 0.42, 0.62, 0.86],
      "min_count": 1, "distance": "mid", "material": "plaster_stone",
      "craft": ["4 根带柱础柱头的方柱", "门楣线脚", "三级石台阶带磨损倒角"]
    }
  ],
  "lighting_targets": ["低角度暖阳从画左打来，门廊内侧有深阴影"],
  "acceptance": {"clay": {"overall": 0.6}}
}
```

- **优先级**：P0 = 构图锚点，缺了就不是这一镜（主楼、门廊、黑板）；P1 = 一眼能看出少了（课桌数、窗帘、壁柱）；P2 = 生活感细节（书包、粉笔槽）。
- **region**：参考图里元素的归一化框 `[x0, y0, x1, y1]`，左上为原点。框要包住元素在参考图中的实际范围，不要画整个画面。
- **craft**：给建模者的工艺清单，写可以检查的构造（「窗洞进深 ≥ 0.2m、有窗台」），不要写形容词。P0/P1 的 object 必填。
- **assets 为空**表示参考图里有、清单里还没有的东西，`spec-check` 报 `DESIGN_GAP`，先补资产再迭代。
- 从参考图里**数**出来的数量写进 `min_count`（课桌、壁柱、窗）。数量是最容易被偷偷省掉的细节。

### 相机反求（`camera_match`）

布局分 / 结构分低的头号原因是机位没对上。手调相机不可复现，所以在 `shot_spec.camera_match` 里写**标注点**，由 `match-camera` 解出位置、朝向和（可选）焦距（`blender_lib/camera_match.py`，Levenberg–Marquardt）：

```json
"camera_match": {
  "fix_lens": true,
  "points": [
    {"label": "黑板右上角", "world": ["x_board_r", 4.55, 2.4], "image": [0.952, 0.270]},
    {"label": "前墙与窗墙交角（顶）", "world": [-3.48, 4.68, 3.3], "image": [0.480, 0.155]}
  ]
}
```

- `image` 是参考图里的归一化坐标（左上为原点）；`world` 是米制世界坐标。
- **未知坐标用名字代替**：参考图里黑板多宽、窗在哪一格常常和清单对不上，写成字符串（如 `"x_board_r"`）就和相机一起求解，同名共享。每个点至少要有一个已知坐标。
- 至少 4 个点；点数不够约束焦距时自动固定焦距。AI 参考图常常没有单一的针孔透视，自由焦距会退化成「相机退到房间外 + 长焦」，这时写 `"fix_lens": true` 并先把 `lens_mm` 设成合理值（室内 28–35mm）。
- 透视同样约束不住**机位高度**时（例如所有已知点都在地面或同一高度，解出的机位贴地或高得离谱），写 `"fix_height_m": 3.0` 把相机钉在该世界 z，只解水平位置、朝向和未知量；先固定高度、放开可疑尺寸（如平台高 `z_terrace`）看误差，往往能把参考图里真正的比例解出来（hillside Cam_01：3 m 眼高 + 平台放开 → RMS 4.7 px，平台约 5.1 m）。
- 参考图的比例会把机位推到场景里站不住的地方时（例如推到平台上、被平台边挡住整段石阶），再写 `"fix_y_m"` 把相机钉在该世界 y，和 `fix_height_m` 一起把相机定在一个站位上，只解朝向、焦距和未知量（hillside Cam_02：站在石阶中段 y 13.2、眼高 1.6 m）。
- 残差 RMS > 12px 时 `--write` 会拒绝，除非加 `--force`；加了要在台账 `--note` 里写清原因（例如 Cam_01：参考图黑板右缘和远窗过梁互相矛盾，RMS 16px）。
- 解出的命名未知量（黑板实际宽度、窗的位置）是**改场景的依据**：能挪道具就挪道具；改动建筑模数（窗间距 2.4m）会牵动别的镜头和立面，宁可留偏差也不要为一个镜头改模数。
- `--overlay` 输出叠图：绿 = 标注、蓝 = 初值投影、红 = 解后投影。

### 太阳方向从参考图反求（E2，`blender_lib/sun_from_ref.py`）

镜头偷光原来只在 `sun_search_deg`（默认 ±90°）里找「能照到建筑的方向」，和参考图的光向无关，所以暖阳经常从错误的一侧打来。现在在 `shot_spec.lighting_targets.sun_cues` 写线索，由 `replicate sun-from-ref` 解出太阳方向：

```json
"sun_cues": [
  {"kind": "dapple", "label": "前景铺地光斑", "box": [0.3, 0.86, 0.6, 0.99]},
  {"kind": "shadow", "label": "门柱顶阴影", "caster": [-3.6, -9.1, 4.2], "shadow": [0.52, 0.88]},
  {"kind": "shading", "label": "门柱西面", "group": "stone", "box": [0.41, 0.52, 0.45, 0.74], "normal": [-1, 0, 0]}
]
```

- **shadow**（最准）：已知投影点（世界坐标）+ 它的影子在参考图里落在哪（归一化坐标，落在 `plane`，默认地面 z=0）。多条取平均，互相差多少就是误差范围。
- **dapple**（树影地面最好用）：框一块被树叶打碎的受光地面。每个光斑都是太阳圆盘的小孔成像，投回地面后是椭圆：长轴沿太阳方位，短/长比 = sin(高度角)。只能定方位到 ±180°，另一半由 shading 线索或当前计划太阳决定（输出里的 `side from`）。
- **shading**（最弱）：同一材质、朝向已知的几块区域，按朗伯模型比亮度。AI 参考图的明暗常常不物理（Cam_04 偏差约 60°），只用来选边或在没有其他线索时兜底。
- `sun-from-ref --write` 把结果写成该镜头的计划太阳：`sun_rotation_override_deg`、`sun_elevation_deg`，并把 `sun_search_deg` 收窄到 2×误差（15–45°，不会放宽）；`sun_from_ref` 记录来源。之后偷光搜索只在参考图允许的范围里找能照到建筑的方向。
- **挡光的房子怎么办**（hillside Cam_01 / Cam_03）：参考图的太阳方向若被街边房屋整排挡住，在该镜头写 `shadow_cheat_no_cast`（实例 id 前缀）让它们不投影，再用 `lighting.rig.gobos` 挂只投影、不入画的树打出路面光斑。受光检查的射线会穿过这些不投影的房子，和渲染一致；同一模型的其他摆放照常算遮挡。太阳角度已经选定时把该镜头的 `sun_search_deg` 设为 0，免得被搜索挪走。
- Cam_04：两块铺地光斑（87 个光斑）→ 方位 315.8°、高度 27.3°、误差 14.7°；原手调 314.3° 方位基本对，但高度 16.5° 偏低，搜索窗从 ±90° 收到 ±29°。

**影调：光斑指数与色温护栏。** `tone_stats` 新增 `dapple`（受光区边缘像素 / 受光像素）：树影碎光的参考图约 0.32–0.40（Cam_04 参考 0.379），一整块平光约 0.1–0.17（Cam_04 上一版 Cycles 成片 0.168）。参考 ≥ 0.3 而成片不到参考的 65% 时，`compare-lighting` 报 `DAPPLE_MISSING`。调色求解（`solve_camera_tone`）的色温现在锁在 `key_color` 写的色温 ±1000K 内；粘土渲染或太阳被挡（`SUN_BLOCKED`）时不再用色温去追暖色，避免把 Nishita 天光一路压到 2000K 的下限。

### 粘土渲染约定（探针）

- 粘土替换按**材质槽**逐个做（含集合实例库里的物体），玻璃、透射、Alpha 镂空（叶片）与贴花保留原材质，否则窗玻璃变成不透明粘土，教室里就没有阳光。
- 判定透明只看 `surface_render_method == "BLENDED"`（4.2+）或旧版 `blend_method == "BLEND"`；4.2+ 普通不透明材质的 `blend_method` 也会报 `HASHED`，不能拿来判断。
- 灯光与成片脚本一致：`build_lighting_rig` → `apply_shot_sun`（镜头偷光角度）→ `auto_expose_camera` 按参考图中位亮度求曝光。不做曝光的粘土图会整体发白，细节分与布局分都会失真。

### 机位目标图：候选 → 初筛 → 选定（`tools/ref_targets.py`）

旧参考图（01–05）是概念图，构图与我们的 3D 场景对不齐，拿它打分会把「构图差」算到建模头上。所以每个机位改用**粘土图生成的目标图**打分：粘土图定构图（相机、地平线、每个物体的位置与轮廓），旧参考图只当风格锚点（色调、材质、光感）。最终成片仍是纯 3D 渲染，目标图只用来打分和指导建模。

1. **渲染机出粘土图**：`blender_shot_probe.py ... --render refs/_layout/<Cam>_clay.png --mode clay --res 1536`。
2. **起草任务单**（任意电脑，纯 Python）：`replicate target-jobs <manifest>` 先干跑，打印每个机位的候选数、已有张数、提示词来源和总调用上限；确认后加 `--write` 写 `refs/target_jobs.json`。
   - 没有粘土图的机位跳过并列出来；已选定的机位跳过，要重出用 `--new-version`（生成 `t<v+1>`，旧版保留）。
   - 提示词优先级：任务单里已有（手改过的）→ 其他 `refs/*_jobs.json` 里以同一张粘土图为首图的手写提示词（连同它的风格图）→ 按清单 `style`、`shot_spec` 摘要、P0/P1 元素与 `lighting_targets` 拼的模板。
   - 风格图：`style_reference_image` → 复用提示词时它原来的风格图 → 不是目标图的 `reference_image` → `master_concept`。
3. **渲染机生图**：`batch_image_gen run refs/target_jobs.json`（可先 `--dry-run`）。每条任务按 `variants`（默认 6）展开成 `refs/targets/<Cam>__t<v>__v<i>.png`，每张独立缓存，重跑只补缺的。
4. **自动初筛**：`replicate candidates <manifest> --camera <Cam>`。每张候选先居中裁成机位画幅，再和粘土图比：
   - 结构分 `structure_similarity`，以及结构分 < 0.25 的弱格占比；
   - 与风格图的影调问题数（`compare_lighting_stats`）；
   - 直接淘汰：画幅不符（`ASPECT`）、几乎无彩色（`GREY`）、中心区域发糊（`BLURRY`）；
   - 排序分 = 结构分 − 0.25 × 弱格占比 − 0.05 × 影调问题数，保留前 `--keep`（默认一半）。
   - 输出 `refs/targets/_review/<Cam>__t<v>_candidates.png`（粘土图 + 风格图 + 保留的候选，标签含排名和结构分）和同名 `_prescreen.json`。对比卡、JSON 和**保留下来的候选**一起提交带回开发机；被淘汰的候选不提交。
5. **用户选定**：用户只看对比卡，说「Cam_xx 选 v3」。然后 `replicate pick-ref <manifest> --camera <Cam> --variant 3`：
   - 把候选裁成机位画幅后存为 `refs/targets/<Cam>__t<v>.png`；该文件已存在时拒绝（除非 `--force`），所以选定的图不会被覆盖；
   - `reference_image` 改指目标图，原参考图记进 `style_reference_image`（已有则不动），`reference_pick` 记版本、候选号、候选数、结构分与原参考图；
   - `shot_spec.camera_match` 挪到 `camera_match_previous`（它的像素坐标属于旧参考图）。
6. **复核元素框**：选定后 `spec-check` 会报 `REGIONS_UNREVIEWED`，直到在新目标图上核对过 `shot_spec.elements[].region`，并把 `shot_spec.regions_reviewed_for` 设为新目标图路径。

## 5. 分阶段建模（P5）：白模 → 大形 → 中形 → 小形 → 材质 → 光影

真实建模不会一上来就追细节分。每个镜头按六个阶段推进，**每个阶段只看那一阶段该看的分数和修复项**，过线后自动升到下一阶段。

| 阶段 | 渲染模式 | 默认过线 | 卡住过线的元素 | 修复清单里不出现 |
|---|---|---|---|---|
| `blockout` 白模 | 粘土 | structure ≥ 0.30 | P0 全部 ok（白模代理也算 ok） | 白模代理、细节、光影、颜色 |
| `primary` 大形 | 粘土 | structure ≥ 0.40、element_match ≥ 0.40 | P0 / P1 全部 ok | 整帧细节、光影、颜色（元素细节照常出） |
| `secondary` 中形 | 粘土 | structure ≥ 0.45、detail ≥ 0.55、element_match ≥ 0.55 | P0 / P1 全部 ok | 光影、颜色 |
| `tertiary` 小形 | 粘土 | 粘土 v2 达标线（structure 0.50 / detail 0.70 / overall 0.75 / element_match 0.75），P0 元素全部像参考 | P0 / P1 全部 ok | 光影、颜色 |
| `material` 材质 | 成片 | color ≥ 0.70、detail ≥ 0.80、element_match ≥ 0.75，P0 元素全部像参考 | P0 / P1 全部 ok | 光影 |
| `light` 光影 | 成片 | 成片 v2 达标线（含影调门禁） | P0 / P1 全部 ok | — |

- **白模阶段不看 layout（布局）分**：粘土模式本来就不算布局分（粘土图和彩色参考图的亮度分布没法直接比），所以白模用「structure ≥ 0.30 + P0 元素全部到位（白模代理算到位）」代替最初设想的「layout ≥ 0.60」。机位对不对由相机反求（`match-camera`）和 P0 元素框负责。
- **单镜头改线**：在 `shot_spec.acceptance` 里按阶段名写，例如 `"acceptance": {"secondary": {"detail": 0.5}}`。`tertiary` 先继承 `acceptance.clay`，`light` 先继承 `acceptance.lookdev`，再叠加同名阶段的覆盖。
- **自动升级**：某阶段过线后，台账这一轮记 `advance_to: <下一阶段>`，下一次 `run` / `score` 不带 `--stage` 就从下一阶段开始。只有 `light` 过线才会进入 `ready_for_human_review`。
- **门禁升级**。白模和相机锁保留。主形和次形要求 `gate_version >= 2`，细节、材质和光影要求版本 3。旧记录保留，自动回到最早需要复核的阶段。
- **跳阶段诊断**。可以主动退回之前的阶段。用 `--force` 跳到后面的阶段时，台账记 `stage_forced: true`，只供诊断，不推进阶段、不加锁、不参与正式轮次的退步比较。
- **复用同次渲染**。一次 `auto` 中，过线后连续同模式的阶段可以复用刚生成的图和探针。每个阶段仍分别做预检、评分、锁检查并保留台账。换模式、重解机位或另一次启动会重新渲染。最后一轮没有复测机会时不写入新的相机解。
- **台账只和同阶段比**：baseline / improved / regressed / stalled 只在同一阶段、同一量具的轮次之间判定。老台账里没有 `stage` 的轮次不参与阶段判定，这些镜头从 `blockout` 开始。
- **一次性对比打分**：`score --mode <模式> --no-record` 的模式和当前阶段不一致时（例如镜头还在白模阶段，却要给两张成片对比打分），按该模式的最终达标线打分，不分阶段、不写台账、不升级；要记台账就必须和阶段一致。
- 本次改了 `shot_fidelity.py`，量具哈希变化，下一轮会自动成为新基线。

### 新镜头起步：`replicate init`

```bash
# 1. 按清单把每个资产投影到相机画面，生成 shot_spec 草稿（不改清单）
uv run python -m tools.replicate init scenes/<scene>/scene_manifest.json --camera <Cam_ID>
#    → scenes/<scene>/replication/<Cam_ID>.shot_spec.draft.json：手工改优先级、元素框、补 craft 和 reference_image
# 2. 确认后写进清单（读的是你改过的草稿文件；已有 shot_spec 时要加 --force 才会替换）
uv run python -m tools.replicate init scenes/<scene>/scene_manifest.json --camera <Cam_ID> --write
```

- 草稿规则：画面占比（包围框面积开方 / 画面高）< `--min-share`（默认 0.02）的资产丢弃；按占比排序，> 0.15 的前 5 个为 P0，> 0.03 的前 12 个为 P1，其余 P2；最多 `--max-elements`（默认 30）个元素。
- 地形、远景等背景（`NO_MISMATCH_COLLECTIONS` 集合，或元素框占满 90% 画面）固定为 P2、`kind: surface`；同一资产摆了多处的合成一个 `kind: cluster` 元素并写 `min_count`。
- 草稿**不考虑遮挡**，`craft` 留空，`notes` 里会列出被丢弃的资产和缺参考图提示，务必人工过一遍。已有草稿时再跑 `init` 不会覆盖，要重新生成加 `--regen`。

### 渲染前预检：`replicate preflight`

`run` 在启动 Blender 之前会自动跑一遍（`--skip-preflight` 跳过），有 `error` 就不渲染，直接退出 1；也可以单独跑：

```bash
uv run python -m tools.replicate preflight scenes/<scene>/scene_manifest.json --camera <Cam_ID> [--stage secondary]
```

检查是**累加**的：到了后面的阶段，前面阶段的检查仍然要过。

| 从哪个阶段起 | 代码 | 级别 | 含义 |
|---|---|---|---|
| blockout | `NO_SHOT_SPEC` | error | 相机没有 `shot_spec`（先跑 `init`） |
| blockout | `NO_REFERENCE` / `REFERENCE_NOT_FOUND` | error | 没写参考图或文件不存在 |
| blockout | `ELEMENT_NO_ASSET` | P0 error；P1 从 primary 起 error；P2 warn | 元素没有对应资产（设计缺口） |
| blockout | `BAD_REGION` | error | 元素框越界或面积为 0 |
| primary | `NOT_BUILT` | error | P0 / P1 资产既没有 `build.py` 也没有 `asset.blend` |
| secondary | `TIER_UNDER` | error | 资产声明的细节档低于按屏幕占比算出的档（P1 屏幕预算） |
| secondary | `TEXEL_DENSITY_LOW` | material 前 warn，之后 error | 贴图像素密度不足 |
| material | `LOOKDEV_<代码>` / `LOOKDEV_PLAN` | 随 lookdev 计划 | 材质计划的问题（未定义材质、缺图等） |
| light | `LIGHTING_PLAN` | error | 排光检查不过（正面平光、阳光照不到主体、外景太阳过高等），附建议的太阳偏转角 |

### v4 阶段锁、单项退步与多模式停滞（E6）

从 `replicate` v4 起，闭环新增三项防漂移/防反复踩坑机制：

1. **分阶段锁（`STAGE_LOCKS`）**：已通过的前序阶段成果自动上锁，防止在后期微调时把前面已经对齐的成果改坏：
   - `blockout` 通过后锁定**相机（`camera`）**：后续阶段自动记录 `camera_snapshot`；若 `location` / `target` / `lens_mm` 漂移触发 `LOCK_CAMERA_DRIFT`，且 `replicate auto` 禁止自动 `solve_camera_fix`。
   - `primary` 通过后锁定**元素占位（`elements`）**：后续若 P0/P1 元素变为 `missing` / `misplaced` / `occluded`，触发 `LOCK_ELEMENTS_BROKEN`。
   - `tertiary` 通过后锁定**几何轮廓（`geometry`）**：`material` / `light` 阶段若 `structure` 较通过轮掉分超过 `0.06`（`STAGE_LOCKS["tertiary"]["max_structure_drop"]`），触发 `LOCK_STRUCTURE_REGRESSED`。
   - 只要触发任一锁违规，本轮自动记 `passed = false`（不升级）。确需重算相机或改大形时，传 `--unlock`（`run` / `auto` / `score`）临时放行本轮。
2. **单项退步门禁与安全回退计划**：
   - `judge_iteration` 除总体分掉分（`REGRESSION_TOLERANCE = 0.02`）外，还逐项检查 `scores`（`METRIC_REGRESSION_TOLERANCE = 0.05`）：哪怕 `overall` 没掉，只要某一项（如 `structure`）比当前阶段最佳轮掉超过 `0.05`，即判 `verdict = "regressed"` 并记入 `regressed_metrics`。
   - `cmd_auto` 通过 `build_rollback_plan()` 生成结构化回退计划（始终先写 `regressed.patch`，仅当最佳轮在干净提交上测得且有可回退场景文件时 `--rollback` 才执行 `git restore`）。
3. **三种停滞模式（`stall_reason`）**：连续 `STALL_WINDOW`（3 轮）出现以下任一情况即停机升级：
   - `flat_score`：连续 3 轮总分极差 `< 0.01`（原地踏步）。
   - `oscillating`：相邻两轮分差正负交替且净进步 `< 0.02`（两个方向互相打架）。
   - `same_top_fix`：未过线且连续 3 轮首位修复目标 `top_fixes[0]` 相同（卡死在同一结构缺口，建议补单视角特写参考或 D3 拆小资产）。

## 6. 与其他闸门的关系

- **资产级闭环（D4）**：镜头里某个元素差，先把对应资产交给 [`tools.asset_loop`](ASSET_LOOP.md)，在单个资产上快速迭代过线，再回到镜头。

- Gate 3 细节预算（[DETAIL_BUDGET.md](DETAIL_BUDGET.md)）管**单个资产**够不够精细；复刻闭环管**这一镜**像不像参考图。两者都要过。
- 在渲染机上首次验证探针与建立基线的步骤见 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 的 R3（镜头复刻迭代）。
- 粘土模式（低清 EEVEE）可以在本机跑，用于形体与构图迭代；lookdev 成片（Cycles）仍在渲染机上出，再用 `score --mode lookdev` 打分。

## 细节、材质与分区受光验收

1. 从 `tertiary` 起，对镜头中可见的 P0/P1 套件部件重新计算几何指标。脚本与生成结果一致时按实际材质族和相机预算判定。过期或缺失的生成脚本需重新展开，手改脚本须走独立 Blender 审计。报告里的 `craft_targets` 给出所属环境、最近实例、所需 px/m、浮雕建模阈值和材质要求。测试中留存的旧缺陷不豁免生产验收。
2. 到 `material` 时，投影材质逐通道读 PNG 短边，用实际平铺尺度计算 px/m。`world` 投影跳过着色器未使用的法线图。若关键资产使用的贴图不够清晰，或因缺失贴图回退到纯色，预检会阻断。先查 `limiting_channel`，保留真实砖、瓦、木纹尺度，优先补齐该通道。
3. 在相机 `shot_spec.lighting_targets` 内填写 `sun_regions`。下例要求台阶受光、右侧店面留在阴影内。区域按画面左上角为原点归一化。区间是直射光命中比例，不等于图像亮度。需要按镜头重新圈选和判断。

```json
{
  "sun_search_deg": 45,
  "min_sun_lit_share": 0.12,
  "sun_regions": {
    "stairs": {"region": [0.40, 0.46, 0.60, 0.71], "lit_range": [0.42, 0.90]},
    "right_shop": {"region": [0.88, 0.12, 0.99, 0.64], "lit_range": [0.0, 0.18]}
  }
}
```

探针复用同一组可见表面采样，先检查全画面受光下限，再比较各区域超出区间的均方误差，误差相同时优先接近原计划的太阳方向。局部搜索受镜头声明的光向约束。调色时锁定已测太阳高度。
`probe.json` 中的 `render.sun_reach.planned` 和 `chosen` 分别记录初始和选定灯位。
到 `light` 时，缺少测量、区域已改、命中不足 4 个、比例越界或灯光装置失败都会阻断。须结合树影、色差、2× 局部对比和 Cycles 成片复核。

```sh
M=scenes/hillside_approach/scene_manifest.json
uv run python -m tools.replicate preflight "$M" --camera Cam_01_StairsUp --stage material
uv run python -m tools.replicate auto "$M" --camera Cam_01_StairsUp --max-iter 6
```

自动步骤包括相机反求、灯位搜索、曝光求解和逐阶段复核。遇到缺少参考、需要重建几何或无法解出的遮挡时，查看该轮的 `report.md`、`element_crops.png` 和 `fixes.json`，先改首要问题。套件部件应改环境参数或生成器，重新展开再跑。同一机位达到光影阶段门槛后仍须人工终审。
