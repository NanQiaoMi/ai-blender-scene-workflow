# 环境套件（Environment Kits，P4a / P4b）

> 一句话：在 `scene_manifest.json` 里写一段 `environments[]`（"一间 7.2 × 9.6 m 的教室，西墙三扇窗，露明梁顶棚"），
> 运行 `manifest_tool kit-expand --write`。它会展开成一批普通资产（墙、地、顶、窗扇、门扇），每个都有自己的
> `build.py`。之后的细节审计（Gate 3）、总装、复刻闭环和 lookdev 都照常走，不需要为套件另开一条路。

相关文档：[DETAIL_BUDGET.md](DETAIL_BUDGET.md)（细节预算）、[REPLICATION_LOOP.md](REPLICATION_LOOP.md)（预检 `KIT_STALE`）、
[RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md)（R9 / R10 渲染机验收）。

## 1. 为什么要套件

以前每个场景的墙、窗、门都是一个个手写的 `build.py`。同一种"抹灰墙 + 绿墙裙 + 踢脚线 + 木窗"在每个场景里都要重写一遍，
尺寸改一次就要手动同步好几个文件和清单。套件把这层"建筑壳"做成参数化的：

- **一处改，处处跟着变**：改房间高度，墙、窗洞、顶棚、管线位置会一起重新规划。
- **细节有底线**：墙面抹灰微起伏、线脚截面扫掠、窗扇油灰、门五金、通风口 / 明线管 / 开关 / 插座都是构件自带的，
  开箱就能达到 hero 级细节预算（小气窗为 mid 级）。
- **和手写资产平等**：展开结果就是普通的 `assets[]` 和 `instances[]`，可以和手工资产混在同一个场景里。

## 2. 清单写法

```json
"environments": [
  {
    "id": "cls",                       // 2–25 字符，作为生成资产 id 的前缀
    "kit": "room",                     // room | corridor | facade | yard
    "zone": "zone_classroom",          // 可选，会写进每个生成资产
    "origin_m": [0, 0, 0],             // 地面中心在场景中的位置
    "rotation_deg_z": 0,
    "tier": "hero",                    // 生成资产的默认 tier（缺省 auto，见 2.6）
    "params": { ... },                 // 见下
    "slots": { "dado": "SLOT_DADO_GREEN" }   // 按"角色"覆盖材质槽
  }
]
```

### 2.1 room 参数（单位 m，墙体尺寸按墙中线计）

| 参数 | 含义 |
| --- | --- |
| `width` / `depth` / `height` / `wall_t` | 房间 X / Y 尺寸、层高、墙厚（默认 0.24） |
| `walls.<north\|south\|east\|west>` | 每面墙：`none`（不建，用于和邻居共用墙）、`windows: {count, width, sill, head, at}`、`openings: [{kind: window\|door\|opening, at, width, sill, head, hinge}]`、`back_finish: plain\|interior`（背面也做墙裙踢脚）、`fixtures`（本墙覆盖） |
| `fixtures` | `{vents, conduit, switch, sockets}` 或 `false`。默认：每 6 m 一个高位通风口、挂镜线上方一条明线管、第一扇门旁一个开关（从线管引下）、最长低位墙段一个插座 |
| `dado` | `{height}` 或 `false` |
| `trims` | `["skirting", "chair_rail", "picture_rail"]` 的子集 |
| `floor` | `{kind: plank\|terrazzo\|concrete\|tile, ...}` 或 `false` |
| `ceiling` | `{kind: flat\|beamed, spacing, beam_depth, beam_w, cornice}` 或 `false` |
| `joinery` | `{sashes: bool, doors: bool}`：是否生成窗扇 / 门扇 |

`at` 从墙中心量起，方向是"站在屋里面对这面墙时的左 → 右"。

### 2.2 corridor 参数（走廊沿 +Y）

`length`、`width`、`height`、`wall_t`；`outer_side: east|west`（外墙一侧，默认开窗）；
`outer: {bays, window} | {windows | openings} | {none: true}`；
`inner: {doors: [{at, width, head, hinge}], transoms: {...} | true, openings, back_finish}`（`at` 用走廊 Y 坐标）；
`ends: {north|south: <墙参数>}`（默认两端敞开）。其余同 room。

### 2.3 facade 参数（独栋楼的外壳，P4b）

| 参数 | 含义 |
| --- | --- |
| `length` / `depth` / `thickness` | 楼的 X / Y 外包尺寸（不含屋檐）、外墙厚（默认 0.40） |
| `floors` / `floor_h` / `floor_z` | 层数、层高（默认 3.5）、室内地坪高出室外地面多少（默认 0.45，决定台阶级数） |
| `sides.<north\|south\|east\|west>` | 每面外墙：`{bays, window: {width, sill, head}}`，或 `"blank"` / `false`（实墙）。缺省按每 3 m 一开间 |
| `window` | 全楼默认窗洞（宽 1.50、窗台 0.90、洞顶 2.70，相对每层地面） |
| `pilasters` | 开间壁柱（默认开）；楼角总有角柱 |
| `entrance` | `{side, at, width, head, risers, landing, portico: {width, depth} \| false}`。`at` 是**从楼外面向这面墙看**的左 → 右 |
| `roof` | `{kind: hip\|gable, pitch_deg: 15..50, overhang}` |
| `gutters` / `downspouts` | 檐沟和落水管（默认都开，落水管靠近楼角） |

外墙勒脚、腰线、檐口线脚、窗套是墙构件自带的；同尺寸的窗扇、壁柱、落水管只生成一个资产，其余位置写成实例。

### 2.4 yard 参数（院子，P4b）

坐标以院子中心为原点，`+Y` 朝院墙缺省不建的那一侧（通常是楼）。

| 参数 | 含义 |
| --- | --- |
| `width` / `depth` | 院子 X / Y 尺寸（≥ 3 m） |
| `wall` | `{height: 0.6..3.0, thickness, sides, gate: {side, at, width}}`，或 `false`。`sides` 默认 `["south", "east", "west"]`；墙带勒脚、压顶、腰带和每 ~3 m 一根方墩，开门处自动加门墩和球形墩顶 |
| `paths` | `[{from: [x, y], to: [x, y], width}]`：沿 X 或 Y 的石板路（错缝石板 + 路缘石） |
| `beds` | `[{at: [x, y], size: [w, d]}]`：花坛（石砌围边 + 土丘 + 植物团） |
| `drains` | `[[x, y], ...]`：铸铁排水篦子 |
| `ground` / `seed` | 是否生成草坪（默认是）、随机种子 |

院门的扇宽 = 开口宽 − 2 × 2 cm 缝；两扇对开，带矛头栏杆、卷草和门闩。同长度、方向相反的两面墙（如东、西墙）合成一个资产。

### 2.5 规划检查（展开前就报错，不会写文件）

| 代码 | 含义 |
| --- | --- |
| `KIT_UNKNOWN` / `KIT_DUPLICATE_ENV` | 未知套件 / environment id 重复 |
| `KIT_PARAM` | 参数非法（如洞口 kind 拼错） |
| `KIT_OPENING_SIZE` | 洞口宽或高 < 0.30 m |
| `KIT_OPENING_RANGE` | 窗台低于地面，或洞顶离顶棚不足 0.15 m |
| `KIT_DOOR_SILL` | 门洞没落地 |
| `KIT_PIER` / `KIT_OPENING_OVERLAP` | 洞口离墙角或彼此不足 0.20 m / 洞口重叠 |
| `KIT_ID_LENGTH` / `KIT_ID_INVALID` | 生成的资产 id 超长或不合法（缩短 environment id） |
| `KIT_ID_CONFLICT` | 已有同名的手工资产，套件不会覆盖它 |
| `KIT_STEP_RISE` | facade 入口台阶每级高度不在 0.12–0.20 m（改 `floor_z` 或 `entrance.risers`） |
| `KIT_PATH` | yard 的路不沿坐标轴、短于 0.9 m、出了院子、压到花坛，或在门洞以外穿墙 |
| `KIT_ENV_OVERLAP` | 两个环境的实体部分（楼身、台阶、院墙、花坛、篦子）在地面上重叠；草坪和路不算。改 `origin_m` 或缩小其中一个 |

facade 的 `KIT_PIER` 指窗洞放不进两根壁柱之间的开间；yard 的 `KIT_PARAM` 包括墙高越界、门开在没墙的一侧、门放不下、花坛太小或出了院子。

### 2.6 tier 和 `tier_cap`

生成资产的 tier 来自环境的 `tier`。檐沟、落水管、壁柱、台阶、花坛、草坪这类小构件带 `tier_cap`（如 `mid`），
环境是 `hero` 时它们会被降到 `mid`，免得为一根落水管堆 hero 级面数。
环境是 `auto` 时**不降级**：交给机位推算（`screen-budget`），离镜头近的落水管就该按 hero 做，构件也做到了。
tier 写进清单后归用户所有，`kit-expand` 不会改已有条目的 tier。

## 3. kit-expand

```powershell
uv run python -m tools.manifest_tool kit-expand scenes/<scene>/scene_manifest.json            # 预览（默认）
uv run python -m tools.manifest_tool kit-expand scenes/<scene>/scene_manifest.json --write    # 写入
uv run python -m tools.manifest_tool kit-expand scenes/<scene>/scene_manifest.json --write --prune
```

它会做这些事：

1. 每个构件在本机离线建一次网格（`blender_lib/kits/measure.py` 的记录式 bmesh，和 Blender 里调用的是同一份几何代码），
   用**真实包围盒**写 `dimensions_m`（精确到 mm），所以 Gate 3 的尺寸检查和清单天然一致。
2. 生成资产 id = `<environment>_<part>`，例如 `cls_wall_north`、`cor_sash_1740x1740`。相同尺寸的窗扇只生成一个资产，
   其余位置写进 `instances[]`（id = `<资产>_<n>`，n 从 2 开始）。
3. 每个生成资产带 `generated_by: {environment, kit, part, piece}`、`views_required: ["none"]`
   （纯程序化构件不需要参考图，也不会产生生图任务）和自动列出的 `subparts`。
4. 写 `assets/<id>/build.py`：一个很薄的入口，参数以字面量写在文件里，第一段注释后有一行 `# kit-hash:`。
5. 写入前先校验展开后的清单，校验不过就什么都不写。

### 3.1 谁拥有哪些字段

| 字段 | 归属 | 再次展开时 |
| --- | --- | --- |
| `name`、`collection`、`source`、`zone`、`dimensions_m`、`transform`、`material_slots`、`subparts`、`generated_by` | 套件 | 按规划重写 |
| `tier`、`status`、`detail_budget`、`views_required`、`description` 等其他字段 | 用户 | 保留 |

例如示范场景里把 `cor_sash_1140x540` 的 `tier` 手动改成了 `mid`，之后再展开也不会被改回去。

### 3.2 build.py 的三种状态

| 情况 | kit-expand 的处理 |
| --- | --- |
| `kit-hash` 和文件内容一致 | 套件拥有：需要时会重写 |
| `kit-hash` 和内容不一致 | 视为**已手改**：保留不覆盖，打印警告。想交回套件管理就删掉这个文件再展开 |
| 没有 `kit-hash` 行 | 视为手写：保留不覆盖 |

### 3.3 孤儿

规划里已经没有、但清单里仍带 `generated_by` 的条目（比如把 `ceiling` 改成 `false`）会报 `KIT_ORPHAN`。
默认只报告；加 `--prune` 才会从清单删除。对应的 `assets/<id>/` 目录需要手动删除。

## 4. 和其他环节的衔接

- **Gate 3 细节审计**：`blender_detail_audit.py` 照常对生成的 `build.py` 调 `build()`。单独运行某个 `build.py` 时，
  会存 `asset.blend` 并打印 `[detail] … PASS/FAIL`（`DETAIL_AUDIT_STRICT=1` 时不过即退出）。
- **复刻闭环预检**：只要清单里有 `environments[]`，`replicate` 的预检在 blockout 阶段就会检查展开是否最新。
  清单或 `build.py` 和规划不一致会报 `KIT_STALE`（error），提示先运行 `kit-expand --write`。
- **lookdev**：材质槽按角色取默认值（`SLOT_WALL_PLASTER`、`SLOT_DADO_PAINT`、`SLOT_WOOD_TRIM` …），也可以用 `slots` 覆盖，
  然后照常在 `lookdev.json` 里配材质。

## 5. 代码地图

| 文件 | 作用 |
| --- | --- |
| `blender_lib/kits/__init__.py` | 套件注册表、`plan_environments` |
| `blender_lib/kits/model.py` | 数据结构、默认材质槽、坐标换算 |
| `blender_lib/kits/enclosure.py` | room / corridor 规划器、洞口检查、墙面设备规划 |
| `blender_lib/kits/facade.py` / `exterior.py` | facade 规划器 / 外立面构件（外墙、壁柱、屋顶、檐沟、落水管、门廊、台阶） |
| `blender_lib/kits/yard.py` / `grounds.py` | yard 规划器 / 院子构件（草坪、石板路、花坛、院墙、院门、排水篦子） |
| `blender_lib/kits/pieces.py` | 构件几何（墙、地面、顶棚、窗扇、门扇），只用 `craft_kit` 的放样 / 扫掠 |
| `blender_lib/kits/plaster.py` | 抹灰墙语法（从老校园提炼） |
| `blender_lib/kits/measure.py` | 离线记录式 bmesh、`measure_piece` |
| `blender_lib/kits/expand.py` | 展开、合并、哈希、过期 / 孤儿检测 |
| `blender_lib/kits/harness.py` | Blender 内的构建入口（生成的 `build.py` 调它） |
| `scenes/kit_demo_classroom/` | 示范场景：教室 + 外廊共用一堵墙，3 个机位 |
| `scenes/kit_demo_schoolyard/` | 示范场景：两层教学楼 + 前院（23 个资产、63 个实例，tier 全部 auto），3 个机位 |

## 6. 已知限制（P4b / P6 再做）

- 街道、地形 / 森林套件在 P4b-2。facade 只做矩形平面的独栋楼（没有 L 形、没有女儿墙平屋顶）。
- 老校园场景还没有切到套件（P6）。
- 小气窗（1140 × 540）面数达不到 hero 预算，设计上就是 mid 级：在清单里把它的 `tier` 设为 `mid`。
