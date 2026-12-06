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
分数全部过线 + P0/P1 元素全 ok → 状态 ready_for_human_review → 用户终审（replicate review）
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

# 给已有成片打分（不跑 Blender，只看图；元素项会标为 unverified）
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/cam04.png --mode lookdev

# 看各镜头的最近几轮
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json

# 人工终审
uv run python -m tools.replicate review scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --iter 7 --verdict approve --note "OK"
```

Blender 查找顺序：`--blender` → 环境变量 `BLENDER_BIN` → macOS `/Applications/Blender.app/...` → Windows `D:\Blender 5.1\blender.exe` → `PATH` 上的 `blender`。

每轮产物在 `scenes/<scene>/qa/replication/<cam>/iter_NNN/`（不进 git）：`render.png`、`probe.json`、`scorecard.json`、`report.md`、`diagnostic.png`（参考图 | 渲染图+元素框 | 细节热力图）、`blender.log`。台账 `scenes/<scene>/replication/<cam>.ledger.jsonl` **要提交**，它记录每轮的分数、改了哪些文件、git 版本和判定。

## 3. 分项指标（`blender_lib/shot_fidelity.py`，纯 numpy）

| 指标 | 看什么 | 能抓到的问题 | 权重 |
| --- | --- | --- | --- |
| `layout` | 眯眼图（模糊对数亮度）的相关系数（**仅 lookdev**） | 机位错、大体块缺失、明暗分布不同 | 0.18 |
| `structure` | 按 4 个方向拆开的模糊边缘图的相关系数 | 透视/构图漂移、屋顶形态不对（坡顶 vs 四坡顶） | 0.17 |
| `detail` | 参考图「忙」的格子里，渲染图的边缘能量够不够 | **方块世界**：平板墙、无线脚、无杂物；不足的格子映射回覆盖它的元素 | 0.20 |
| `elements` | 探针：每个 P0/P1/P2 元素是否可见、在不在指定区域、实例数够不够、是不是白模代理 | 缺门廊、缺课桌、`_MISSING_PROXY` 占位 | 0.30 |
| `tone` | `tone_stats.compare_lighting_stats` 的问题数（仅 lookdev） | 灰平光、暗部不够深、色温错 | 0.10 |
| `color` | 去掉整体亮度偏移后的格子 CIELAB ΔE 中位数（仅 lookdev） | 墙色、屋顶色不对 | 0.05 |

`clay` 模式没有固有色，所以不算 `layout` / `tone` / `color`，只算 `structure` / `detail` / `elements`，总分按在场指标的权重重新归一；`layout` 只作为 `info.layout` 参考。原因：粘土会把深色木课桌、地板变成浅灰，明暗关系反过来——同一台相机，Cam_01 粘土图与参考图的眯眼相关系数是 −0.41，成片是 +0.40。

元素状态：`ok` / `misplaced`（在画面里但不在指定区域）/ `too_few`（实例数不够 `min_count`）/ `occluded`（在视锥内但被挡）/ `missing` / `blockout_proxy`（只有白模占位）/ `asset_missing`（清单里没有这个资产 = 设计缺口）/ `unverified`（没有探针）。

### 达标线（v2，2026-12 提高）

| 模式 | layout | structure | detail | color | overall |
| --- | --- | --- | --- | --- | --- |
| clay | – | 0.50 | 0.70 | – | 0.75 |
| lookdev | 0.80 | 0.60 | 0.80 | 0.70 | 0.82 |

另外要求：

- 所有 P0/P1 元素状态为 `ok`；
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
- 残差 RMS > 12px 时 `--write` 会拒绝，除非加 `--force`；加了要在台账 `--note` 里写清原因（例如 Cam_01：参考图黑板右缘和远窗过梁互相矛盾，RMS 16px）。
- 解出的命名未知量（黑板实际宽度、窗的位置）是**改场景的依据**：能挪道具就挪道具；改动建筑模数（窗间距 2.4m）会牵动别的镜头和立面，宁可留偏差也不要为一个镜头改模数。
- `--overlay` 输出叠图：绿 = 标注、蓝 = 初值投影、红 = 解后投影。

### 粘土渲染约定（探针）

- 粘土替换按**材质槽**逐个做（含集合实例库里的物体），玻璃、透射、Alpha 镂空（叶片）与贴花保留原材质，否则窗玻璃变成不透明粘土，教室里就没有阳光。
- 判定透明只看 `surface_render_method == "BLENDED"`（4.2+）或旧版 `blend_method == "BLEND"`；4.2+ 普通不透明材质的 `blend_method` 也会报 `HASHED`，不能拿来判断。
- 灯光与成片脚本一致：`build_lighting_rig` → `apply_shot_sun`（镜头偷光角度）→ `auto_expose_camera` 按参考图中位亮度求曝光。不做曝光的粘土图会整体发白，细节分与布局分都会失真。

## 5. 与其他闸门的关系

- Gate 3 细节预算（[DETAIL_BUDGET.md](DETAIL_BUDGET.md)）管**单个资产**够不够精细；复刻闭环管**这一镜**像不像参考图。两者都要过。
- 在渲染机上首次验证探针与建立基线的步骤见 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 的 R3（镜头复刻迭代）。
- 粘土模式（低清 EEVEE）可以在本机跑，用于形体与构图迭代；lookdev 成片（Cycles）仍在渲染机上出，再用 `score --mode lookdev` 打分。
