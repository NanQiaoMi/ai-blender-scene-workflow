# 环境套件（Environment Kits，P4a / P4b）

> 一句话：在 `scene_manifest.json` 里写一段 `environments[]`（"一间 7.2 × 9.6 m 的教室，西墙三扇窗，露明梁顶棚"），
> 运行 `manifest_tool kit-expand --write`。它会展开成一批普通资产（墙、地、顶、窗扇、门扇），每个都有自己的
> `build.py`。之后的细节审计（Gate 3）、总装、复刻闭环和 lookdev 都照常走，不需要为套件另开一条路。

相关文档：[DETAIL_BUDGET.md](DETAIL_BUDGET.md)（细节预算）、[REPLICATION_LOOP.md](REPLICATION_LOOP.md)（预检 `KIT_STALE`）、
[RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md)（R9 / R10 / R11 渲染机验收）。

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
    "kit": "room",                     // room | corridor | facade | yard | street | terrain | planting
    "zone": "zone_classroom",          // 可选，会写进每个生成资产
    "origin_m": [0, 0, 0],             // 地面中心在场景中的位置
    "rotation_deg_z": 0,
    "tier": "hero",                    // 生成资产的默认 tier（缺省 auto，见 2.8）
    "params": { ... },                 // 见下
    "slots": { "dado": "SLOT_DADO_GREEN" },  // 按"角色"覆盖材质槽
    "asset_ids": { "tree": "courtyard_tree_v4" }  // 可选：构件 → 已有资产 id（见 3.4）
  }
]
```

### 2.1 room 参数（单位 m，墙体尺寸按墙中线计）

| 参数 | 含义 |
| --- | --- |
| `width` / `depth` / `height` / `wall_t` | 房间 X / Y 尺寸、层高、墙厚（默认 0.24） |
| `walls.<north\|south\|east\|west>` | 每面墙：`none`（不建，用于和邻居共用墙）、`windows: {count, width, sill, head, at}`、`openings: [{kind: window\|door\|opening, at, width, sill, head, hinge}]`、`back_finish: plain\|interior`（背面也做墙裙踢脚）、`fixtures`（本墙覆盖） |
| `walls.<side>.radiators` | 窗下铸铁暖气片（P6c-1）：`true` = 本墙每扇窗下一组；`{at: [..], length, height}` 指定位置（默认长 1.35、高 0.80）。暖气片贴墙放在屋内一侧，顶面要比窗台低 3 cm 以上，也不能挡门（否则 `KIT_OPENING_OVERLAP`） |
| `openings[].open_deg` | 窗扇开启角（0–120°，P6c-1）。开着的窗扇是单独的构件 `sash_<宽>x<高>_o<角度>`，默认向屋外推开；加 `swing: "in"` 改为向屋里开（构件名 `_i<角度>`，最大 90°，再大就撞窗洞侧壁）；上亮子保持关闭 |
| `min_pier` | 洞口到墙角、洞口之间的最小墙垛（默认 0.20，可设 0.10–1.0）。老教室的窗贴着墙角，用 0.15 |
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
| `sides.<north\|south\|east\|west>` | 每面外墙：`{bays, window: {width, sill, head}, inner_sash}`，或 `"blank"` / `false`（实墙）。缺省按每 3 m 一开间 |
| `sides.<side>.inner_sash` | `[{floor: 1, at: [...]}]`：这些开间的窗扇由紧贴在后面的室内套件墙提供（老校园教室 / 走廊），外立面只留窗洞、不再装第二层窗扇。`at` 和 `entrance.at` 一样从楼外看；对不上任何窗洞报 `KIT_PARAM` |
| `window` | 全楼默认窗洞（宽 1.50、窗台 0.90、洞顶 2.70，相对每层地面） |
| `pilasters` | 开间壁柱：`true`（默认）/ `false` / `{width: 0.20..0.60}`（改壁柱宽，默认 0.40）；楼角总有角柱 |
| `plinth_h` | （E4 可选）通长灰色石勒脚高度（0.15–1.80 m，如 `0.90`）；启用后沿墙生成错台压顶的整体勒脚 loft |
| `bay_piers` | （E4 可选）`{width, depth, project}`：开间通高石壁柱（如 `{width: 0.50, depth: 0.34, project: 0.22}`），直接嵌于外墙并满足 E1/E3 进深 |
| `masonry_relief` | （E4 可选）`true` 时采用水平沟槽背衬 + 逐块倒角错缝砌块面板，消除 Hero 平板墙与 `DETAIL_MONOLITHIC_MASONRY` |
| `entrance` | `{side, at, width, head, risers, landing, portico: {width, depth, ceiling, pier_style, pier_width, slab_h} \| false}`；`ceiling: "stone"` 让门廊顶棚用石材槽；`pier_style: "square"` 生成方形砌块石墩与厚檐板雨棚（否则为 Tuscan 圆柱）；写明 `risers` 时允许 ≥ 0.07 m 小步高（启用雕刻防方块踏面）。`at` 是**从楼外面向这面墙看**的左 → 右 |
| `entrance.portico.roof` | `"tile"` = 瓦面门廊：方墩柱础 + 收分石柱 + 叠涩柱头、石梁挑头、三坡筒瓦披檐（瓦当、戗脊、檐椽望板）；可配 `column_d` 0.24–0.80（默认 0.46）、`overhang` 0.2–1.0（默认 0.45）、`pitch_deg` 12–40（默认 24）。不写 = 原来的平顶石檐 |
| `entrance.footing` | `true` 时台阶（需有 `flight_width`）向地面以下多做 0.10 m，避免与铺地之间露缝 |
| `entrance.flight_width` | 不写 = 踏步与平台同宽并带斜颊墙；写 1.0 m 到平台宽之间的值时，踏步收窄到该宽度、平台做实、不做颊墙，踏步两侧的铺地保留 |
| `entrance.planters` | `true` 或 `{length 0.6–6, depth 0.6–2, height 0.15–1.5, gap, shrub 0.4–2.5 \| 0}`（默认 2.2 × 1.0 × 0.75 m，离台阶 0.3 m，灌木 1.1 m）；可选 `shrubs` 1–8（每池丛数，默认 1）、`ashlar`（错缝条石墙 + 压顶）、`flush`（从墙根一直填到门廊平台前沿，外沿与平台齐平，忽略 `depth`）：入口台阶两侧各一个贴墙的花岗岩花池（复用 yard 的 `flowerbed` 构件）并各种一丛灌木；花池算进 KIT_ENV_OVERLAP 的实体占地；参数越界报 `KIT_PARAM` |
| `entrance.planters.project` | `{left \| right: 0–1.5}`：从楼外看左 / 右侧花池再向街面外凸多少米 |
| `sides.<side>.at` | 显式窗位列表（从楼外看，左 → 右），代替按 `bays` 均分 |
| `pier_course_h` | 楼角石柱每皮高度 0.25–3.0（默认约 0.45 的错缝隅石；写 2.4 左右即光面大块石） |
| `roof` | `{kind: hip\|gable, pitch_deg: 15..50, overhang}`；可选 `eaves: "rafters"`（露明圆椽 + 望板，代替封檐板底）、`tiles: "barrel"`（深瓦垄 + 檐口瓦当，面数约为默认的 2 倍，只给近景楼用） |
| `gutters` / `downspouts` | 檐沟和落水管（默认都开，落水管靠近楼角） |

外墙勒脚、腰线、檐口线脚、窗套是墙构件自带的；同尺寸的窗扇、壁柱、落水管只生成一个资产，其余位置写成实例。

### 2.4 yard 参数（院子，P4b）

坐标以院子中心为原点，`+Y` 朝院墙缺省不建的那一侧（通常是楼）。

| 参数 | 含义 |
| --- | --- |
| `width` / `depth` | 院子 X / Y 尺寸（≥ 3 m） |
| `wall` | `{height: 0.6..3.0, thickness, sides, gate: {side, at, width, sign}}`，或 `false`。`gate.sign` 可选：`{width, height, rise}`（或 `true` 用默认 0.62 × 开口宽、0.62 m 高、拱高 0.45 m）在门洞上方加铁艺拱架、校牌框和矛尖顶饰，另出两个子物体 `<id>_Sign`（朝外，套件局部 +Y）和 `<id>_SignBack` 挂校牌贴花。`sides` 默认 `["south", "east", "west"]`；墙带勒脚、压顶、腰带和每 ~3 m 一根方墩，开门处自动加门墩和球形墩顶 |
| `paths` | `[{from: [x, y], to: [x, y], width}]`：沿 X 或 Y 的石板路（错缝石板 + 路缘石） |
| `beds` | `[{at: [x, y], size: [w, d], height, plant_spacing}]`：花坛（石砌围边 + 土丘 + 植物团）；可选 `height`（0.15–1.50 m，如 `0.72`）建多层砌石高花池与挑檐压顶；`plant_spacing` 0.25..0.80 m（默认 0.45），近景花坛调密 |
| `drains` | `[[x, y], ...]`：铸铁排水篦子 |
| `ground` / `seed` | 是否生成草坪（默认是）、随机种子 |

院门的扇宽 = 开口宽 − 2 × 2 cm 缝；两扇对开，带矛头栏杆、卷草和门闩。同长度、方向相反的两面墙（如东、西墙）合成一个资产。

### 2.5 street 参数（街道，P4b-2）

坐标以街道中心为原点，街道沿 X 轴；**人行道面是 z = 0**（和院子、楼外地面同高），车行道低一个路缘（约 15 cm）。
每段街道（bay）是一个资产，网格整体下沉 0.35 m，所以资产原点比人行道低 0.35 m。

| 参数 | 含义 |
| --- | --- |
| `length` / `carriageway` | 街道长 6–200 m、车行道宽 3–14 m |
| `sidewalks` | `{north, south}`：每侧人行道宽 1.2–6 m，或 `false`（不建） |
| `verges` | `{north, south}`：人行道外侧到店面墙脚再铺 0–1.5 m 同样的石板，盖住露出的草地。只是铺面，不算街道占地，可以伸到店铺台阶和花池下面；默认 0 |
| `markings` | `{centre_line, crossings: [{at, width}]}`：中心虚线和斑马线（`at` 是沿 X 的中心位置，宽 2.4–8 m） |
| `clear` | `[{at, width}]`：路灯 / 行道树 / 护柱都要让开的区段（如院门正对的那段） |
| `lamps` | `{spacing ≥ 3, side: north\|south\|both\|stagger, height, phase, set, arms}`：鹅颈路灯，默认立在人行道外缘内 0.45 m，`set` 改这个距离（≥ 0.45，灯杆后至少留 0.3 m 人行道）；`arms: 1` 为单臂，灯臂朝路中，默认 2（双臂）；`phase` 是第一根灯离街道起点（本地 −X 端）的距离，默认 `spacing / 2`，用来把一对灯对准镜头要的位置 |
| `trees` | `{spacing ≥ 3, side, height, range, form}`（`form: "natural"` 换自然树形，默认 `"plain"`）：行道树 + 树池篦子，需要 ≥ 2 m 宽的人行道；`range: [from, to]` 只在这一段种（与 `phase` 同样从本地 −X 端量起），例如让开参考图里没有树的街头 |
| `bollards` / `drains` | 斑马线两头的护柱（每侧有人行道就放一对）/ 路边雨水篦子 `{spacing}` |
| `seed` | 随机种子（树的朝向、大小） |

分段规则：每条斑马线单独占一段（向两边各延伸 2 m），其余部分等分成不超过 12 m 的段；长度相同、斑马线位置相同的段只生成一个资产，
其余写成实例。路灯和行道树彼此至少隔 1.5 m，并让开斑马线和 `clear` 区段 1 m。

### 2.6 terrain 参数（地形 + 森林，P4b-2）

一张高度场垫在整个场地下：中间是放其他户外环境的平台（pad），向选定的方向起伏成山，再撒上一片森林。

| 参数 | 含义 |
| --- | --- |
| `width` / `depth` / `step` | 高度场 X / Y 尺寸 20–400 m、网格步长 0.5–4 m |
| `pad` | `[x0, y0, x1, y1]`（地形坐标）平台范围；缺省 = 其他户外环境的外包框向外扩 3 m |
| `hills` | `{amplitude, transition, rise: [north, east, …], ridge_freq, peaks}`：山高、平台到山坡的过渡距离、哪几面起山（缺省四面）、山脊频率；`peaks: [{at: [x, y], height, radius}]` 在山上再叠一座圆丘（余弦钟形，平台内不受影响），用来做镜头里牌坊/山门背后那座陡峭的林山 |
| `scatter` | `{max_instances, count, min_spacing, min_altitude, max_slope, mix: {broadleaf, conifer, shrub, boulder}, broadleaf_levels, strata, exclude, seed}`，或 `false`（只要地形）；E5 可选 `broadleaf_levels: 4` 与 `strata: true`（层理岩石） |
| `scatter.tree_form` | 默认 `"plain"`；`"natural"` 时针叶树改为螺旋错落的浓密塔形、阔叶树改为分团叶簇填满的树冠（`tree_forms.py`），其他值报 `KIT_PARAM` |
| `scatter.dense` | `[{rect: [x0, y0, x1, y1], count, min_spacing, mix, max_slope, boulder_slope, min_altitude, scale, seed}, …]`（地形坐标）在镜头看得到的山坡上额外加密的林块：原有稀疏林一棵不动，林块只往里加树；默认可种到 48° 坡（稀疏林 34°），超过 `boulder_slope` 的点才换成岩石；`scale: [lo, hi]`（0.3–2.0，缺省 0.85–1.2）定这一块树的大小，远坡用小树才能长得又密又细。`count` 与 `scatter.count` 合计不超过 `max_instances`，超了按 `KIT_SCATTER_LIMIT` 截掉林块；`rect` 不合法报 `KIT_PARAM` |
| `scatter.exclude` | `[[x0, y0, x1, y1], …]`（地形坐标）额外的禁种矩形，比如手工搭的街区、钩子里建的院墙所在的地方；格式不对报 `KIT_PARAM` |
| `seed` | 随机种子 |

和其他环境的衔接：同一清单里的 `facade`、`yard`、`street` 会被换算到地形坐标（"覆盖区"）。高度场在覆盖区下面**挖低**，
不会和楼、院子、路面打架（z-fighting）；森林离覆盖区至少 1 m。坡度超过 27° 的撒点改放石头。

每个树种有两个变体（不同高度 / 大小），每个变体一个资产；其余的树是实例，带随机朝向和 0.85–1.2 的整体缩放（`transform.scale`
三个分量相同；`screen-budget` 会按缩放后的尺寸算屏占比）。树干按缩放后的位置精确落在地面上，略微下沉。
实例总数默认上限 80，最多可调到 1000（树都是 8 个共享网格的实例，上限约束的是摆放数而不是几何量）；超过会报 `KIT_SCATTER_LIMIT` 并截断。

### 2.6.1 planting 参数（单独摆放的植物，P6a）

庭院主树、门边一对灌木、路边一块石头这类**点名摆放**的植物，用和 terrain 森林同一套自然构件生成。环境原点就是植物所站的地面。

| 参数 | 含义 |
| --- | --- |
| `items` | 必填，每项 `{piece, at: [x, y], height \| size, seed, yaw_deg, scale, sink, id, name}` |
| `piece` | `tree_broadleaf`（`height` 2.5–20 m）、`tree_conifer`（2.5–25 m）、`shrub`（`size` 0.4–4 m）、`boulder`（0.3–5 m） |
| `scale` | 0.3–3；构件和参数都相同的植物只生成一个资产，后面的写成实例，**只有实例可以缩放**（第一棵要变大就改 `height` / `size`） |
| `id` / `name` | 构件名（缺省 `<piece>_<n>`，小写字母开头 ≤ 24 字符）/ 资产显示名 |

树干按 `grown_placement` 精确落在 `at` 上并略微下沉（`sink`，缺省树 0.05 m、石头 0.12 m）。

### 2.6.2 hillside 参数（山脚石阶 + 挡土墙 + 牌坊，P6b）

街道尽头爬上山的参道入口。环境原点在**第一级踏步前沿的地面、石阶中线**，石阶朝环境 **+Y** 上升；`rotation_deg_z` 只能是 90° 的倍数。

| 参数 | 缺省 | 含义 |
| --- | --- | --- |
| `stairs` | 宽 3.2 m、18 级、每级高 0.16 / 深 0.36 m、每 9 级一个 1.4 m 平台、两侧颊墙 0.45 × 0.55 m | 石阶（`stair_flight`）：花岗岩踏步、平台、颊墙、端头鼓石 |
| `walls` | 左右各 10 m、厚 0.9 m、收分 0.08、扶壁间距 4 m | 挡土墙（`retaining_wall`）：收分面层的错缝条石、压顶、扶壁、泄水管；墙顶外沿正好接最后一级踏步，洞口宽等于石阶总宽；`false` 不做墙 |
| `terrace` | 深 14 m、过渡带 7 m | 墙后平台，不是本套件的几何，见下面的 `raise` |
| `paifang` | 离墙顶 4.5 m、3 开间、明间 3.6 m、次间 2.5 m、高 6.2 m | 石牌坊：柱础、额枋雀替、匾额（`plaque` 角色）、每开间一个小屋顶；`false` 不做 |
| `walk` | 宽 2.4 m | 平台上的参道石板路（`sando_walk`）：错缝花岗岩板 + 两侧路缘石 |
| `lanterns` | 离墙顶 `at: [2.0]`、偏离中线 2.3 m、高 1.9 m | 石灯笼（成对，`stone_lantern`） |
| `foot_planters` | 不做；给了时 3.6 × 1.6 × 0.95 m、离颊墙外皮 0.3 m、离第一级前沿 0.3 m、每池 2 丛 1.4 m 灌木、`ashlar: true` | 石阶脚两侧各一段花池矮墙（复用 `flowerbed` 构件，`ashlar` 时为大块错缝条石 + 外挑压顶），`length` 横跨街道方向、`depth` 沿街道方向（0.6–12 m），灌木沿较长的一边排；两池都算进 KIT_ENV_OVERLAP 的实体占地；`set + depth` 须离挡土墙 0.3 m 以上，参数越界报 `KIT_PARAM` |
| `stairs.drum` | 不做；给 `true` 时半径 0.47、座台宽 0.98 × 高 0.6 m | 石阶脚换成圆面朝街的大抱鼓石（凸边、内环、鼓心、花瓣浮雕），侧墙从座台后面起；需 `masonry_v2` |
| `stairs.cheek_posts` | 0 | 每侧侧墙中间插入 1–4 个带帽石的方墩；需 `masonry_v2` |
| `walls.buttress` | 不做；给 `true` 时离侧墙 `inset` 1.8、顶宽 `width` 1.3、墙脚外放 `flare` 0.5、墙脚前伸 `proud` 1.1 m | 石阶两侧各一座宽斜扶壁：内侧边垂直、外侧边向下放宽、正面后倾；代替该处的普通扶壁柱，花池须避开它的前伸 |
| `stonework` | `"ashlar"` | `"rustic"` 时石阶、挡土墙、扶壁和石阶脚花池换成粗面毛石（`stonework.py`）：小块错缝、石面鼓起、深缝；踏步改为 1.05–1.85 m 长条石，侧墙有分块压顶、成对错落的方墩和顶端墩柱。未设时几何不变 |
| `forecourt` | 不做；给 `true` 时第一级前沿往外 `front` 0.6 m、中线两侧各 `side` 6.0 m：石阶脚的错缝旧石板，代替草地；含石阶正前一条和侧墙两旁通到挡土墙的两块，自动避开石阶 |
| `paifang.style` | `"plain"` | `"carved"` 时牌坊换成粗方柱、夹柱石、浮雕额枋、三层出挑斗栱和翘角坡顶；柱宽固定 0.56 m |
| `walls.greenery` | 不做；给 `true` 时丛高 `size` 0.5 m、墙顶间距 `spacing` 0.6 m、墙面 `face` 8 丛 | 墙顶一排草丛（避开石阶口）和墙缝里的小灌木（复用 `shrub`）；越界报 `KIT_PARAM` |
| `masonry_v2` | `false` | （E5 可选）`true` 时石阶与颊墙改用小块花岗岩错缝砌石（清偿 `DETAIL_MONOLITHIC_MASONRY`）、抱鼓石直径扩至 `0.76 m`，挡土墙背面改为水平沟槽背衬消除平板墙 |
| `seed` | 3 | 随机种子 |

**地形 `raise`**：同一清单里有 terrain 时，hillside 把平台交给地形抬起来——在平台矩形内高度恒等于石阶顶高 `H`，
矩形外在 `band` 内缓降并与原地形取高；**墙面前方整段墙长不抬**，所以墙脚的地面保持在平台（pad）高度，墙两端外侧是自然的护坡。
`carve`（挖低）仍然优先。平台、石阶和墙所在的矩形也会进地形的禁种区，森林不会长上去。

**摆放规则**：
- hillside 自身要落在 terrain 的 `pad` 上（否则 `KIT_TERRAIN_PAD`）；
- 和街道首尾相接时，让街道的端点停在第一级踏步前，不要和石阶重叠（`KIT_ENV_OVERLAP`）；
- 两侧 facade 的入口台阶会伸出墙面约 3 m，算进占地。

规划检查：每级高度不在 0.12–0.20 m 报 `KIT_STEP_RISE`；以下情况报 `KIT_PARAM`：
- 踏步深不在 0.26–0.60 m、级数不在 2–60、宽不在 1–12 m；
- 墙厚放不下收分后至少 0.25 m 的墙顶；
- 收分 > 0.25；
- 转角不是直角。

### 2.7 规划检查（展开前就报错，不会写文件）

| 代码 | 含义 |
| --- | --- |
| `KIT_UNKNOWN` / `KIT_DUPLICATE_ENV` | 未知套件 / environment id 重复 |
| `KIT_PARAM` | 参数非法（如洞口 kind 拼错） |
| `KIT_OPENING_SIZE` | 洞口宽或高 < 0.30 m |
| `KIT_OPENING_RANGE` | 窗台低于地面，或洞顶离顶棚不足 0.15 m |
| `KIT_DOOR_SILL` | 门洞没落地 |
| `KIT_PIER` / `KIT_OPENING_OVERLAP` | 洞口离墙角或彼此不足 `min_pier`（默认 0.20 m）/ 洞口重叠，或暖气片顶到窗台、挡住门 |
| `KIT_ID_LENGTH` / `KIT_ID_INVALID` | 生成的资产 id 超长或不合法（缩短 environment id）；`asset_ids` 里写了套件没有的构件，或两个构件映射到同一个 id |
| `KIT_ID_CONFLICT` | 已有同名的手工资产，套件不会覆盖它 |
| `KIT_STEP_RISE` | facade 入口台阶每级高度不在 0.12–0.20 m（改 `floor_z` 或 `entrance.risers`） |
| `KIT_PATH` | yard 的路不沿坐标轴、短于 0.9 m、出了院子、压到花坛，或在门洞以外穿墙 |
| `KIT_STREET_CLEAR` | street 的斑马线或 `clear` 区段超出了街道两端 |
| `KIT_SCATTER_LIMIT` | terrain 的 `scatter.count` 超过 `max_instances`，或 `max_instances` 超过 1000（都会截断，属警告） |
| `KIT_TERRAIN_PAD` | terrain 的平台超出高度场，或某个户外环境没落在平台上（加大 `params.pad`） |
| `KIT_ENV_OVERLAP` | 两个环境的实体部分（楼身、台阶、院墙、花坛、篦子）在地面上重叠；草坪和路不算。改 `origin_m` 或缩小其中一个 |

street 的 `KIT_PARAM` 包括长度 / 宽度越界、有路灯或行道树但那一侧没有人行道；terrain 的 `KIT_PARAM` 包括尺寸、步长越界和 `mix` 里没有已知树种。

facade 的 `KIT_PIER` 指窗洞放不进两根壁柱之间的开间；yard 的 `KIT_PARAM` 包括墙高越界、门开在没墙的一侧、门放不下、花坛太小或出了院子。

### 2.8 tier 和 `tier_cap`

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

### 3.4 `asset_ids`：让套件接管已有的手工资产

老场景迁移到套件时，镜头的 `shot_spec`、`lookdev.json`、台账都引用着旧资产 id。在环境上写
`"asset_ids": {"<构件>": "<旧 id>"}`，生成的资产就沿用旧 id，而不是 `<environment>_<part>`：

- 清单里那条手工条目会被套件**接管**：套件字段（见 3.1）按规划重写，`tier`、`status`、`description` 等用户字段保留，打印一条接管警告；
- 它的 `build.py` 没有 `kit-hash` 行也会在 `--write` 时被替换成套件入口（只有映射过的 id 会这样，其他手写 `build.py` 照旧不碰）；
- 没写进 `asset_ids` 的同名手工资产仍然报 `KIT_ID_CONFLICT`。

注意接管后 `tier` 仍是旧值；想让机位推算，就改成 `auto`（`screen-budget --strict` 会把不够的报出来）。

老校园（P6c-1）就是这样迁的：教室 `cls`（room）和走廊 `cor`（corridor）两个环境接管了 13 个旧 id，例如整面西墙 `wall_west → arch_wall_window_bay_frame`、窗扇 `sash_1740x1740 → arch_casement_window_sash`、开着的中间窗 `sash_1740x1740_o36 → arch_casement_window_sash_open`（新 id）。原来按开间复制的实例（4 段窗墙、2 组暖气片、上亮子等）都删掉了，由套件自己的 `instances[]`（带 `generated_by`）摆放。黑板、讲台和走廊尽头的双开门仍是手工道具，套件只留洞口（`kind: opening`）。

## 4. 和其他环节的衔接

**新场景从套件预设起步（D7）**：

```bash
uv run python -m tools.manifest_tool new-scene <scene_id> --title "<标题>" --preset schoolyard|classroom|hillside_street
```

这条命令依次完成：
1. 复制预设场景的 `environments` / `zones` / `lighting` / `style` / 机位。预设自己的参考图、`shot_spec` 和太阳角覆盖都不复制。
2. 跑 `kit-expand`，生成全部资产和 build.py。
3. 给每个机位起草 `shot_spec`，写到 `replication/<cam>.shot_spec.draft.json`。
4. 写出 `NEXT_STEPS.md`，按顺序列出后续步骤：改布局、渲染机生概念图和风格图、机位目标图、定稿 shot_spec、资产参考包与拆解表、D4 资产闭环、D6 镜头闭环、终审。

目标文件夹已存在、id 不合法、套件报错时都会拒绝，半成品文件夹会被删掉。

- **Gate 3 细节审计**：`blender_detail_audit.py` 照常对生成的 `build.py` 调 `build()`。单独运行某个 `build.py` 时，
  会存 `asset.blend` 并打印 `[detail] … PASS/FAIL`，不过时以非零码退出（v3 起默认严格；设 `DETAIL_AUDIT_STRICT=0` 只打印）。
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
| `blender_lib/kits/street.py` / `streetscape.py` | street 规划器 / 街道构件（路段、鹅颈路灯、树池篦子、护柱） |
| `blender_lib/kits/terrain.py` / `nature.py` | terrain 规划器 / 自然构件（高度场、阔叶树、针叶树、灌木、石头）和落地换算 |
| `blender_lib/kits/planting.py` | planting 规划器（单独摆放的树、灌木、石头） |
| `blender_lib/kits/hillside.py` / `approach.py` / `stonework.py` | hillside 规划器和地形 `raise` / 参道构件（石阶、挡土墙、牌坊、石灯笼、参道石板路） |
| `blender_lib/kits/pieces.py` | 构件几何（墙、地面、顶棚、窗扇、门扇），只用 `craft_kit` 的放样 / 扫掠 |
| `blender_lib/kits/plaster.py` | 抹灰墙语法（从老校园提炼） |
| `blender_lib/kits/measure.py` | 离线记录式 bmesh、`measure_piece` |
| `blender_lib/kits/expand.py` | 展开、合并、哈希、过期 / 孤儿检测 |
| `blender_lib/kits/harness.py` | Blender 内的构建入口（生成的 `build.py` 调它） |
| `scenes/kit_demo_classroom/` | 示范场景：教室 + 外廊共用一堵墙，3 个机位 |
| `scenes/demo_cozy_corner_v4/` | 迁移示例：地形山林、北向大道、庭院主树换成套件（`asset_ids` 保留旧 id），其余街区和特殊材质在 `lookdev_hooks.py` |
| `scenes/hillside_approach/` | 新户外场景「山脚石阶参道小镇」：参道街道 + 4 栋町屋 + hillside + 山林（75 个资产、134 个实例，tier 全部 auto），3 个机位；参考图由渲染机按 `refs/visual_bible_jobs.json` 生成 |
| `scenes/kit_demo_schoolyard/` | 示范场景：两层教学楼 + 前院 + 门前街道 + 山地森林（40 个资产、161 个实例，tier 全部 auto），5 个机位 |

## 6. 已知限制（P6 再做）

- 街道只做直线段（没有路口、弯道）。hillside 只做一段直上的石阶（不拐弯）。facade 只做矩形平面的独栋楼（没有 L 形、没有女儿墙平屋顶）。
- 老校园场景还没有切到套件（P6）。
- 小气窗（1140 × 540）面数达不到 hero 预算，设计上就是 mid 级：在清单里把它的 `tier` 设为 `mid`。

## 按环境和镜头分配细节

先确定每个环境的入口、开间、层高、路缘和植被遮挡，再调材质与圆角。以下参数只影响写入它们的环境。山道场景的 `shop2`、`shop2b`、`shop4` 分别用了 16、14、18 cm 的临街窗深，其他立面保持原设计。

| 位置 | 作用 | 约束 |
| --- | --- | --- |
| `facade.params.sides.south.window_recess_m` | 窗扇和止口一起内退，深窗加斜窗台、滴水槽和两侧托石。可换为其他朝向 | 旧设计默认 0.02 m，深窗从 0.08 m 起，墙内须留出窗扇厚度和 0.05 m 内衬 |
| `facade.params.sides.south.render_course_m` | 灰泥面按统一标高刻缝，窗间墙和窗上部接缝对齐 | 0.25 到 0.55 m，不能叠加在 `masonry_relief` 砖面上 |
| `street.params.worn_flags` | 以种子控制铺石错缝、缺角、边缘磨损和轻微沉降 | 布尔值，默认关闭，保留过街坡道和路缘 |
| `params.curve_error_px` | 根据可见实例中最精细的局部米每像素，计算圆截面和筒瓦曲线的弦高容差 | 0.05 到 1.0 px，试点采用 0.25 px。未填写或无可见机位时沿用原分段 |

曲面细分用于筒瓦屋面和门廊、路灯圆杆与自然树形枝干。保留设计中的八边灯笼、瓦距和枝杈拓扑。
圆截面最多 64 段，瓦面最多细分三轮，相邻采样间隔下限为 4 mm。极近镜头受这些上限约束，仍须检查轮廓。
共享树网格改变外包尺寸时按每个实例的旋转和缩放补偿树根位置。

调整相机、分辨率或环境后，先看展开差异，再写入并复核最靠近镜头的实例。

```sh
M=scenes/hillside_approach/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand "$M"
uv run python -m tools.manifest_tool kit-expand "$M" --write
uv run python -m tools.manifest_tool screen-budget "$M"
uv run python -m tools.lookdev plan "$M" --strict
```

展开阶段只量取几何包围盒。运行 `--rebuild-stale` 时按源码内容判断模型是否过期，库代码改了、资产脚本没变也会重建（见 [LOOKDEV.md](LOOKDEV.md) 的「模型过期怎么判断」）。单件验收仍需 Blender 实测、正交剪影、参考构件和材质检查。
