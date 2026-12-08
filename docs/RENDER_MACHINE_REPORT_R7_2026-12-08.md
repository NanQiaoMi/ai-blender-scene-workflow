# 渲染机实测报告 R7（R19：老校园全机位 shot_spec 基线与布局/参考图验收）

- **测试分支**：`chore/render-machine-verify-r7-2026-12-08`（基于 `origin/feat/vintage-shot-specs` @ `9fb2131`，并合入 `origin/feat/vintage-shell-interior` @ `e957f7f` / PR #63 修复：Blender 无 PIL 降级、Windows `portable_path` 适配与 `lookdev_runtime` 过期资产自动重建）
- **运行环境**：Windows 11 + NVIDIA GeForce RTX 4060 Laptop GPU (8 GB) + Blender 5.1.2 (`hash ec6e62d40fa9`) + Python 3.13 (`uv`)

## 一行回报摘要（R19）

```text
R19：基线 通过；Cam_02 overall=0.251 Cam_03 overall=0.416 Cam_05 overall=0.226（各自前 3 修复项见下）；布局图 3/3（无问题，三张构图均正常）；生图 3/3（整体可用，无人/车流/水印/可读现代文字；细微差异：10_county_basin_overview 实出宽度 1535×1024 少 1px，11_street_details_closeup 绿色报刊亭落到街道左侧，09/11 远端用校墙收口）
```

---

## 1. R19a — 纯 Python 离线检查

全部退出码 `0`：

| 检查项 | 命令 | 结果 |
| --- | --- | --- |
| 复刻与 shot_spec 测试 | `uv run pytest tests/test_vintage_shot_specs.py tests/test_replication_loop.py -q` | `29 passed in 17.34s` |
| 清单 Schema 校验 | `uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json` | `[OK] Valid scene manifest` |
| 规范与缺口检查 | `uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json` | `5 camera(s) with shot_spec`, `errors=0`, `design_gaps=0`, `warnings=3`（仅 `Cam_02`/`Cam_03`/`Cam_05` 预期的 `NO_CAMERA_MATCH`） |

---

## 2. R19b — Cam_02 / Cam_03 / Cam_05 首轮基线（`blockout / clay`）

三机位均在无 `Traceback` 情况下完整跑完 Blender 探针、粘土渲染、评分与台账追加（注：`passed=False` 时 `tools.replicate run` 按设计返回退出码 `3`，属基线预期；三份 `.ledger.jsonl` 均经检查仅含相对 POSIX 路径）。

### 2.1 分数汇总（instrument `44fc5d1730`）

| 机位 | stage / mode | overall | structure | detail | elements | P2 ok rate | passed | 失败项 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_02_WindowToCourtyard` | `blockout / clay` | `0.251` | `0.053` | `0.255` | `0.359` | `0.000` | `False` | `structure < 0.30`; P0: `courtyard_sycamore`, `red_brick_wing`, `flagpole` |
| `Cam_03_CorridorTracking` | `blockout / clay` | `0.416` | `0.060` | `0.299` | `0.695` | `0.000` | `False` | `structure < 0.30`; P0: `classroom_door`, `stairwell` |
| `Cam_05_CourtyardOrbit` | `blockout / clay` | `0.226` | `0.011` | `0.070` | `0.452` | `0.000` | `False` | `structure < 0.30`; P0: `flag_platform`, `main_gate`, `perimeter_wall`, `sycamore_canopy` |

### 2.2 各机位排前 3 修复项与目视评价

1. **`Cam_02_WindowToCourtyard`**
   - 前 3 修复项：
     1. `[P0] element_missing` → `yard_flagpole_and_flag`（升旗杆与红旗）
     2. `[P0] framing` → `camera`（`layout=0.0`, `structure=0.0528`）
     3. `[P0] element_occluded` → `tree_sycamore_hero_a, tree_sycamore_hero_b`（窗外法桐大树）
   - 目视粘土图：窗框、窗帘、暖气片与前景课桌可见，透过玻璃可见庭院法桐枝叶、灌木与红砖翼楼；当前机位在教室内偏后（同时框入两扇窗且课桌入镜），参考图则贴近单扇敞开窗洞，导致红砖翼楼近距偏大并遮挡了升旗杆与法桐主干视角。

2. **`Cam_03_CorridorTracking`**
   - 前 3 修复项：
     1. `[P0] framing` → `camera`（`layout=0.0`, `structure=0.0605`）
     2. `[P0] element_misplaced` → `arch_classroom_door_leaf, arch_transom_hopper_window`（`IoU=0.144`）
     3. `[P0] element_misplaced` → `arch_staircase_flight, arch_stair_wood_handrail`（`IoU=0.0`）
   - 目视粘土图：呈清晰走廊纵深透视，左侧内墙挂钩/书包/雨伞、木框展示柜与高窗、尽头上行楼梯、右侧洗手池与外廊长窗/吊灯均在画面内；与参考图 `03` 相比左右朝向/开门前景构图及机位深度存在偏差，导致教室门与楼梯 IoU 较低。

3. **`Cam_05_CourtyardOrbit`**
   - 前 3 修复项：
     1. `[P0] element_missing` → `site_main_iron_gate`（铁艺大门与砖门墩）
     2. `[P0] framing` → `camera`（`layout=0.0283`, `structure=0.0112`）
     3. `[P0] element_occluded` → `site_perimeter_brick_wall, yd_wall_north, yd_wall_east`（红砖围墙 + 铁栏杆）
   - 目视粘土图：教学楼立面、门厅雨棚、庭院铺地、花坛、宣传栏与大树完整入镜；因当前机位处于 `9.2 m` 高空俯视且朝向教学楼方向，未框入校外围墙与铁艺大门（与 `R19` 说明中“机位高度问题已知、首轮 layout 偏低属预期”完全吻合）。

---

## 3. R19c — Cam_06 / Cam_07 / Cam_08 粘土布局图与探针

全部输出为 `1536×1024`，探针 JSON 校验合法且无本地绝对路径泄漏：

| 机位 | 输出图尺寸 | 探针大小 (bytes) | 命中资产数 | `sky_fraction` | Top 占比资产 | 目视验收 |
| --- | --- | --- | --- | --- | --- | --- |
| `Cam_06_NeighborhoodStreet` | `1536×1024` | `15356` | `44` | `0.093` | `st_bay` (`0.189`), `env_vintage_apartment_block` (`0.177`), `tree_sycamore_hero_b` (`0.136`) | **通过**：校门外街道构图完整，左侧公寓楼/小卖部遮阳棚/推车、上方跨街电线杆与悬垂线缆、右侧校墙/报刊亭/电话亭/行道树、远处锅炉房烟囱与电视塔均可见，无空画或穿墙。 |
| `Cam_07_CountyBasinOverview` | `1536×1024` | `28250` | `147` | `0.1538` | `env_vintage_apartment_block` (`0.344`), `context_distant_treeline_3d` (`0.327`), `land_ground` (`0.040`) | **通过**：县城盆地高空鸟瞰正常，主校园与成片居民楼/院落居中铺展，天际线三座地标（八角红砖水塔、高烟囱、红白电视塔）在画面中上部清晰可辨；注：远山 `context_distant_treeline_3d` 叶卡在粘土模式下按面片显示略显块状，不影响作为构图参考输入。 |
| `Cam_08_StreetDetailsCloseup` | `1536×1024` | `14100` | `38` | `0.0491` | `st_bay` (`0.313`), `env_vintage_apartment_block` (`0.184`), `env_corner_tuck_shop` (`0.106`) | **通过**：低机位街边道具近景构图完整，左侧可见小卖部柜台玻璃罐与摊位、右侧可见货运三轮车/电话亭/报刊亭与行道树、远处烟囱与电视塔构成天际线；无穿墙或空画。 |

---

## 4. R19d — 3 张街景参考图生成与目视验收

R19c 三张布局图目视全部通过后，首次执行曾因本机生图服务返回 `HTTP 503` 受阻（`0/3`）；服务恢复后重跑同一条单并发命令，3 张全部一次性生成成功（`[SUMMARY] total=3, generated=3, cached=0, failed=0`）：

```powershell
uv run python -m tools.batch_image_gen run scenes/vintage_old_school/refs/shot_refs_jobs.json --workers 1
```

| 任务 ID | 输出文件 | 分辨率 / 大小 | 目视对比粘土图验收 |
| --- | --- | --- | --- |
| `09_neighborhood_street` | `refs/09_neighborhood_street.png` | `1536×1024` (`3,478,132` bytes) | **基本一致**：左侧公寓楼/小卖部遮阳棚/煤炉推车、跨街电线杆与悬垂线缆、右侧电话亭/红砖围墙栏杆/树、远处红白电视塔与锅炉烟囱位置吻合 `Cam_06_clay`，黄金时刻光影统一；无人、无车流、无可读现代文字与水印。（注：街道远端以红砖墙收口而非贯通远街。） |
| `10_county_basin_overview` | `refs/10_county_basin_overview.png` | `1535×1024` (`3,496,598` bytes) | **高度一致**：前景居民楼瓦顶与水箱、中景红砖两层校舍与庭院、左上方八角水塔/电视塔/带烟雾烟囱及环抱绿山均与 `Cam_07_clay` 1:1 对应，未凭空多出高楼/桥梁/河流；无人、无车流、无文字与水印。（注：接口实际返回宽 `1535` 像素，比 `1536` 少 `1px`。） |
| `11_street_details_closeup` | `refs/11_street_details_closeup.png` | `1536×1024` (`3,152,129` bytes) | **主体完整（有局部换位）**：左侧冷饮车与小卖部糖果罐柜台、右侧货运三轮车/电话亭/修车棚、中上方天际线电视塔与烟囱位置与 `Cam_08_clay` 一致；无人、无车流、无可读现代文字与水印。（注：对比 `Cam_08_clay`，绿色报刊亭+邮筒从街右侧移至左侧小卖部旁，供开发机收紧 `Cam_08` 元素框时知悉；未擅自改提示词重刷。） |

---

## 5. 全量本地质量门禁与提交物清单

- `uv run ruff check .`：通过
- `uv run ruff format --check .`：通过
- `uv run pytest -q`：`767 passed`（注：含 PR #63 合入的 2 项兼容单测）
- 本轮交付提交物（显式路径添加，已排除 `*.meta.json`、`.image_gen_log.jsonl`、`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`）：
  - `docs/RENDER_MACHINE_REPORT_R7_2026-12-08.md`
  - `scenes/vintage_old_school/replication/Cam_02_WindowToCourtyard.ledger.jsonl`
  - `scenes/vintage_old_school/replication/Cam_03_CorridorTracking.ledger.jsonl`
  - `scenes/vintage_old_school/replication/Cam_05_CourtyardOrbit.ledger.jsonl`
  - `scenes/vintage_old_school/refs/_layout/Cam_06_NeighborhoodStreet_clay.png`
  - `scenes/vintage_old_school/refs/_layout/Cam_06_NeighborhoodStreet.probe.json`
  - `scenes/vintage_old_school/refs/_layout/Cam_07_CountyBasinOverview_clay.png`
  - `scenes/vintage_old_school/refs/_layout/Cam_07_CountyBasinOverview.probe.json`
  - `scenes/vintage_old_school/refs/_layout/Cam_08_StreetDetailsCloseup_clay.png`
  - `scenes/vintage_old_school/refs/_layout/Cam_08_StreetDetailsCloseup.probe.json`
  - `scenes/vintage_old_school/refs/09_neighborhood_street.png`
  - `scenes/vintage_old_school/refs/10_county_basin_overview.png`
  - `scenes/vintage_old_school/refs/11_street_details_closeup.png`
