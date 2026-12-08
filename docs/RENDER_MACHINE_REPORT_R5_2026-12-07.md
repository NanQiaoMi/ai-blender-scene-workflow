# 渲染机实测报告（Round 5：R12 / R13 / R14 全量验证与两项问题修复）

> 目标受众：开发机（Mac 端）AI / 维护者。本报告基于 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 16–18 节（R12、R13、R14）在 Windows 渲染机上对栈顶分支 `feat/vintage-shell-interior`（PR #59 / #60 / #61，基线 commit `63bc4e1`）及 R14a 基线 `feat/outdoor-scene`（`a53e6d6`）执行完整实机验收。

## 1. 环境与基线摘要

- **测试分支**：`chore/render-machine-verify-r5-2026-12-07`（基于 `feat/vintage-shell-interior` @ `63bc4e1`）
- **环境**：Blender 5.1.2 / Python 3.13.14 (`uv`) / Windows / NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB)
- **本分支顺带合入/修复**：
  1. `fix(compat)`（`a149d53`）：补回 PR #54 中尚未合入栈底的两项兼容性修复 —— `blender_lib/material_standards.py::image_stats` 捕获 `ImportError`（Blender 内置 Python 无 `PIL` 兜底，含 `tests/test_material_standards.py` 单测）与 `tools/replicate.py::portable_path` 处理 Windows 下 `/` 开头外置路径。
  2. `fix(lookdev)`（`7c83ace`）：修复在 R14 实测中暴露的真实引擎缺陷 —— `blender_lib/lookdev_plan.py::resolve_rebuild_ids` + `blender_lib/lookdev_runtime.py::run_lookdev` 在 `lookdev.json` 指定了 `rebuild_assets` 列表时，也一并重导列表外任何缺失或 `build.py` 更新的过期资产（含 `tests/test_lookdev.py` 单测）。

### 模板格式汇总（可直接对照第 7 / 16 / 17 / 18 节）

```text
环境：Blender 5.1.2 / Python 3.13.14 / Windows / RTX 4060 Laptop GPU / base 63bc4e1 (+compat a149d53 +fix 7c83ace)
R12：kit-expand 一致=是；build PASS 4/4；detail FAIL：14 套件/新资产 0 FAIL（7 个未写 build() 的旧手写资产在 blender_detail_audit 报 KeyError: 'build'）；Cam_01 blockout overall=0.409（未 ok P0：hanging_lantern_post_v4；aspect mismatch ref 3:2 vs render 16:9）；lookdev errors=0 none_slots=0 warnings=0；lookdev 分 旧=0.465 新=0.465
R13：基线 通过；生图 0/4 张（本机 127.0.0.1:18080 生图代理两次共计 6 次内部重试均返回 HTTP 503，其余离线/Blender 步骤全跑完）；草稿 3/3（元素数 17/30/30）；build PASS 6/6；detail FAIL：0/75；lookdev errors=0 none_slots=0 warnings=0；画面问题：石阶/挡土墙/牌坊/镇屋街区拼接准确、无树长进道路或平台；仅观察到台阶后侧山地坡面较陡光秃、町屋背面朝东南高视角侧墙无窗
R14：基准 Cam_01 clay=0.495 lookdev=0.666，Cam_04 clay=0.552 lookdev=0.456；迁移后 Cam_01 clay=0.491 lookdev=0.645 (Δ=-0.021)，Cam_04 clay=0.554 lookdev=0.455；compare 成片 OK 5/9（Cam_04..08 全 OK；Cam_01 layout=0.978/dusk 0.987、Cam_02 layout=0.956、Cam_03 layout=0.925 均 >=0.85）、粘土 OK 5/8（Cam_04..08 全 OK >=0.986；Cam_01..03 layout=0.910..0.958 均 >=0.85）；build PASS 8/8；detail FAIL（arch_/cor_）：17 项套件/外壳 0 FAIL（未迁移楼梯/南门 3 项为历史遗留）；画面问题：修复 lookdev_runtime 过期重导缺陷后，Cam_01/02/03 四项目检全通过
```

---

## 2. R12：`demo_cozy_corner_v4` 通用管线迁移验收（P6a）

### 2.1 纯 Python 与构建/审计

| 检查项 | 结果 | 关键实测数值 |
| --- | --- | --- |
| `pytest tests/test_v4_kit_migration.py -q` | PASS (`0`) | `22 passed in 4.30s` |
| `manifest_tool validate` / `kit-expand` | PASS (`0`) | `[OK]`；`environments=3 added=0 updated=0 orphans=0 pruned=0` |
| `screen-budget --strict` | PASS (`0`) | `cameras=1 assets=21 under=0 over=0 unseen=4`（远景树灌木未入主镜头属正常） |
| `lookdev plan --strict` | PASS (`0`) | `materials=30 errors=0 warnings=0` |
| `replicate spec-check` | PASS (`0`) | `errors=0 design_gaps=0 warnings=1`（`NO_CAMERA_MATCH`） |
| R12a 单资产独立建包 (`4/4`) | PASS (`0`) | `ceramic_tea_jar_hero`、`courtyard_tree_v4`、`land_ground`、`ave_bay` 全 `[detail] -> PASS`；茶罐实测包围盒 `0.2525 × 0.2488 × 0.3000 m`（`width_x` 略超 0.25 m 仅 2.5 mm，底心 XY 偏心 `0.21 cm`，`min_z=0.00 cm`） |
| R12b 全场景细节审计 (`detail_budget_r12.json`) | 部分报告 | 14 个可被 `build()` 调用的资产 **0 findings**（含 `courtyard_tree_v4`、`land_ground`、`land_conifer_1`）；其余 7 个未改写为 `build()` 函数的旧手写脚本（`cobble_base_v4`, `tea_kiosk_v4`, `wooden_bench_v4`, `hanging_lantern_post_v4`, `wooden_planter_shrub_v4`, `tea_story_props_v4`, `twilight_backdrop_v4`）在 `blender_detail_audit.py` 中报 `KeyError: 'build'` |

### 2.2 R12c–f 复刻闭环、新旧 Cycles 对照与目视检查

- **R12c `Cam_01_Kiosk` blockout（iter 1）**：`overall=0.409`、`structure=0.030`、`detail=0.108`、`elements=0.825`、`passed=False`（已写入 `scenes/demo_cozy_corner_v4/replication/Cam_01_Kiosk.ledger.jsonl`）。
  - 诊断图（`diagnostic.png`）可见手调相机明显偏左/偏斜，同时存在宽高比不匹配（`ref=[1536, 1024]` 3:2 vs `render=[768, 432]` 16:9），导致 `hanging_lantern_post_v4` 等 P0/P1 元素定位偏离参考框（待后续对参考图做相机反解）。
- **R12d 旧脚本 `assemble_and_render.py`**：耗时 `162.5 s`，退出码 `0`。
  - 注：其内部旧版大场景碰撞检查日志仍打出 `HARD_COLLISION: land_ground overlaps ParcelBlock_026..037`（街区包裹块与套件 `land_ground` 重叠）。
- **R12e 通用 `tools/lookdev.py`**：耗时 `51.4 s`，退出码 `0`，`assembled=21`、`slots=409`、`bevel=0`、`errors=0`、`warnings=0`、`none_slots=[]`、`hooks` 含 `after_assembly`、`after_lookdev`、`before_mood`。
- **R12f Lookdev 打分与看图对比**：
  - 旧脚本 `_p6a_old/04_final_cycles_v10.png`：`overall=0.465`（`layout=0.000 structure=0.051 detail=0.927 tone=1.000 color=0.630`）
  - 新入口 `05_final_cam01_kiosk_dusk.png`：`overall=0.465`（`layout=0.000 structure=0.051 detail=0.926 tone=1.000 color=0.631`），分差 **0.000**（远优於 `-0.03` 下限）。
  - 目视对比：暮色天光、灯笼暖光与窗内橱柜氛围、湿润石板路面反射、景深焦点以及文字贴花均完全一致；新程序化茶罐呈现青釉+木盖质感，明显优于旧版素白罐；右墙侧 `courtyard_tree_v4` 下部枝干略裸露、叶片偏靠顶部和底层墙根。

---

## 3. R13：新户外场景 `scenes/hillside_approach` 验证（P6b）

### 3.1 R13a / R13c / R13d / R13e 实测结果

- **R13a 纯 Python 基线**：`tests/test_hillside_kit.py` `21 passed in 12.98s`；`manifest_tool validate`、`kit-expand`（`environments=7 added=0 updated=0`）、`screen-budget --strict`（`cameras=3 assets=75 under=0 over=0`）、`lookdev plan --strict`（`materials=21 errors=0 warnings=0`）全部退出码 `0`。
- **R13b 参考图生图（BLOCKED — 外部本地代理 503）**：
  - 连续执行两次 `uv run python -m tools.batch_image_gen run scenes/hillside_approach/refs/visual_bible_jobs.json --workers 1`（含内部重试共 6 次请求），本机 `.env` 配置的本地生图代理（`127.0.0.1:18080/v1`，`gpt-image-2.6`）均在首张 `00_master_concept` 返回：
    `Error code: 503 - The image generation tool encountered an error. Please try again.`
  - 后续 3 张编辑任务因缺少主概念参考图未生成（总计 `0/4`）。需待生图代理服务恢复后在渲染机补跑 `batch_image_gen` 并把 4 张参考图追加入本分支或对应 PR。
- **R13c `shot_spec` 草稿**：已生成 3 份草稿（未改 `scene_manifest.json`）：
  - `scenes/hillside_approach/replication/Cam_01_StairsUp.shot_spec.draft.json`：`17` 元素（`P0=5, P1=11, P2=1`，含 `hill_stairs`、`hill_paifang`、`hill_wall`）
  - `scenes/hillside_approach/replication/Cam_02_LandingDown.shot_spec.draft.json`：`30` 元素（`P0=5, P1=12, P2=13`）
  - `scenes/hillside_approach/replication/Cam_03_Overview.shot_spec.draft.json`：`30` 元素（`P0=5, P1=12, P2=13`）
- **R13d 单构件构建与底心/尺寸审计**：6 个指定新构件全部 `asset.blend` + `[detail] -> PASS`；世界空间包围盒全数贴合清单且底心居中、最低点落地：

| 资产 ID | 实测耗时 | 实测尺寸 (m) | 最大尺寸误差 | 底心 XY 偏移 | `min_z` |
| --- | --- | --- | --- | --- | --- |
| `hill_stairs` | 0.11 s | `4.1918 × 7.9200 × 3.5084` | 0.04 cm | 0.75 cm | 0.00 cm |
| `hill_wall` | 0.11 s | `24.1800 × 1.1790 × 3.0198` | 0.02 cm | 0.20 cm | 0.00 cm |
| `hill_paifang` | 0.15 s | `9.8756 × 2.2595 × 6.2000` | 0.05 cm | 0.00 cm | 0.00 cm |
| `hill_lantern` | 0.02 s | `0.9599 × 0.8600 × 1.9100` | 0.01 cm | 0.00 cm | 0.00 cm |
| `hill_walk` | 0.06 s | `2.6000 × 13.0000 × 0.1498` | 0.02 cm | 0.00 cm | 0.00 cm |
| `land_ground` | 0.30 s | `140.0000 × 130.0000 × 26.9170` | 0.00 cm | 0.00 cm | 0.00 cm |

- **R13e 全场景细节审计（`detail_budget_r13.json`）**：`audited=75 with_findings=0 build_errors=0`，75 个资产全部 0 findings 通过！

### 3.2 R13f Cycles 成片渲染与目视检查

- 运行 `tools/lookdev.py` 耗时 `67.8 s` 一次出齐全部 3 个机位（`final_Cam_01_StairsUp.png`、`final_Cam_02_LandingDown.png`、`final_Cam_03_Overview.png`），`assembled=75`、`slots=222`、`bevel=90`、`errors=0`、`warnings=0`、`none_slots=[]`。
- 目视检查（因缺少 `refs/01_stairs_up.png`，未生成对照拼接卡，直接检查 3 张 Cycles 实出成片）：
  1. **石阶、挡土墙与牌坊（`Cam_01_StairsUp`）**：石阶顶部干净衔接平台，台阶无悬空或下陷；挡土墙前方路面与地面平整，墙背土方填平；三开间石牌坊精确居中位于石阶顶部平台与一对石灯笼后方。
  2. **参道街道与町屋（`Cam_02_LandingDown`）**：石阶中段平台回望整条参道，两侧 4 栋二层町屋（柱廊、平开窗、筒瓦屋面、檐沟落水管）与鹅颈路灯、花岗岩路缘及鼓石衔接整齐。
  3. **森林避让与山地观察（`Cam_03_Overview`）**：街道、町屋、石阶与顶部平台区域均无树木侵入；但从高空俯瞰可见两处可改进点：
     - 挡土墙后方的山体（`land_ground`）抬升较陡且呈大面积光秃灰岩壁，树群只分布于山脊顶部，同时绿草/灰岩坡度阈值边界在远坡呈现轻微锯齿状梯级；
     - `shop2` / `shop4` 面向东侧/背侧的外墙在 `Cam_03_Overview` 近景中为大面积素白空白山墙，无开窗打破立面单调感。

---

## 4. R14：老校园教室 / 走廊外壳迁移验收（P6c-1）

### 4.1 R14b / R14c 实测与发现的工程陷阱

1. **残留旧目录导致 `test_vintage_shell_kits.py` 失败**：
   - 切换分支前曾构建过旧资产 `arch_classroom_door_frame/asset.blend`（受 `.gitignore` 忽略），P6c-1 删掉受跟踪的 `build.py` 后，本地磁盘仍残留未跟踪的 `assets/arch_classroom_door_frame/`（仅含 `__pycache__` 和 `asset.blend`），导致 `test_vintage_keeps_its_old_ids_and_drops_the_per_bay_copies` 的 `assert not (assets / "arch_classroom_door_frame").exists()` 失败。删除残留未跟踪目录后测试 `16 passed`；建议单测改查 `(assets / "arch_classroom_door_frame" / "build.py").exists()` 或在手册补充清理提示。
2. **R14b 静态校验**：
   - `manifest_tool validate`、`kit-expand`（`environments=2 added=0 updated=0`）、`lookdev plan --strict`（`materials=85 errors=0 warnings=0`）全通过。
   - `screen-budget` 输出 `cameras=8 assets=116 under=28 over=17 unseen=0`，所有 `arch_*` 与 `cor_*` 均已不在 `under` 列表中。
3. **R14c 构件构建与细节审计（`detail_budget_r14.json`）**：
   - 指定 8 个外壳/套件单资产 `build.py` 全部退出码 `0` 且 `[detail] -> PASS`。
   - 全场景 `audited=116 build_errors=0 with_findings=51`；全部 17 项套件/外壳 `arch_*` / `cor_*` 资产均 **0 findings**（仅未涉及迁移的 `arch_staircase_flight`、`arch_stair_wood_handrail`、`arch_corridor_exit_double_door` 保留原有 findings）。

### 4.2 在 R14d 中暴露并修复的 `lookdev_runtime` 缺陷

- **现象**：首次跑 `tools/lookdev.py`（基线 `63bc4e1`）时，尽管 R14d **粘土探针**（`blender_shot_probe.py --assemble --rebuild-stale`）完全正常，但 **Cycles lookdev 成片** 出现严重几何错乱：`Cam_01` 右侧黑板与挂钟前突然多出一堵切穿教室的墙（`overall=0.638`，比 R14a 基准 `0.666` 掉 `0.028`），`Cam_03` 走廊中横亘着一堵带两扇窗的墙且高窗窗扇垂直插出走廊（`layout=0.646`），同时报告 `assembled=115`（缺 `cor_sash_1740x1740`）与 `assign 'cor_sash_1740x1740' replaced no material slot`。
- **根因**：`blender_lib/lookdev_runtime.py::run_lookdev` 在 `lookdev.json` 写明了 `rebuild_assets` 列表（老校园列了 77 项）时，只重导了这 77 个显式 ID，**完全跳过对其他资产执行 `find_stale_assets` 检查**。从 `feat/outdoor-scene`（R14a）切到 P6c-1 后，`arch_corridor_outer_window_wall`、`arch_transom_hopper_window`、`cor_sash_1740x1740` 等未在 77 项列表内也未在 R14c 单跑的资产仍沿用 R14a 时期旧坐标系 `asset.blend`，导致 11.88 m 长墙以 `-90°` 横贯整个教室与走廊。
- **修复与复验**：已在 `7c83ace` 中通过 `blender_lib/lookdev_plan.py::resolve_rebuild_ids` 将缺失/过期资产一并并入重建列表。修复后重跑 `Cam_01` / `Cam_02` / `Cam_03`（`440.6 s`），`assembled=116`、`slots=793`、`errors=0`、`none_slots=[]`、`cor_sash_1740x1740` 告警消失，错位墙体彻底解决。

### 4.3 R14a（迁移前）vs R14d（迁移后修复版）打分与逐镜对比

#### 复刻打分对比（`tools.replicate score --mode lookdev / clay --no-record`）

| 镜头与模式 | R14a 迁移前基准 | R14d 迁移后（修前 / 修后） | 差值 (修后 − 基准) | 核心分项变化 |
| --- | --- | --- | --- | --- |
| `Cam_01_ClassroomHero` clay | `0.495` | `0.491` | **`-0.004`** (通过 ≥ `-0.02`) | `structure 0.118→0.117`, `elements 0.868→0.865` |
| `Cam_04_ExteriorFacadeWide` clay | `0.552` | `0.554` | **`+0.002`** (通过) | `structure 0.126→0.127`, `elements 0.971→0.971` |
| `Cam_01_ClassroomHero` lookdev | `0.666` | `0.638` → **`0.645`** | **`-0.021`** (差 threshold 0.001) | `layout 0.669→0.633`, `structure 0.163→0.148`, `color 0.703→0.661` |
| `Cam_04_ExteriorFacadeWide` lookdev | `0.456` | `0.455` | **`-0.001`** (通过) | `layout 0.091→0.089`, `structure 0.264→0.262`, `color 0.077→0.077` |

> 说明：`Cam_01` lookdev `overall=0.645` 较基准 `0.666` 低 `0.021`（距 `-0.02` 线仅差 `0.001`），由迁移后教室梁板顶棚 UV 纹理与开窗/暖气片局部结构变化导致（可对照 `scenes/vintage_old_school/qa/r14_cam01_side_by_side.png` 查看）。

#### `R14e` 逐镜对比（`_p6c_base` vs `_p6c1`）

| 镜头 | Cycles 成片 (`layout / structure / color`) | 粘土预览 (`layout / structure / color`) | 说明 |
| --- | --- | --- | --- |
| `Cam_01_ClassroomHero` | `0.978 / 0.900 / 0.895` | `0.958 / 0.892 / 0.999` | 内部改用套件外壳，layout ≥ 0.85 达标 |
| `Cam_01_dusk_mood` | `0.987 / 0.955 / 0.959` | — | layout ≥ 0.85 达标 |
| `Cam_02_WindowToCourtyard` | `0.956 / 0.775 / 0.887` | `0.910 / 0.807 / 0.993` | 中窗推开 36° 导致 structure 变化，layout ≥ 0.85 达标 |
| `Cam_03_CorridorTracking` | `0.925 / 0.714 / 0.847` | `0.913 / 0.574 / 0.960` | 走廊迁入套件后 layout ≥ 0.85 达标 |
| `Cam_04_ExteriorFacadeWide` | **`1.000 / 0.996 / 0.998`** | `0.995 / 0.991 / 1.000` | 全项 `OK` |
| `Cam_05_CourtyardOrbit` | **`0.999 / 0.995 / 0.999`** | `0.995 / 0.986 / 1.000` | 全项 `OK` (`≥ 0.95`) |
| `Cam_06_NeighborhoodStreet` | **`0.999 / 0.997 / 0.998`** | `1.000 / 1.000 / 1.000` | 全项 `OK` (`≥ 0.95`) |
| `Cam_07_CountyBasinOverview` | **`1.000 / 0.999 / 0.998`** | `1.000 / 1.000 / 1.000` | 全项 `OK` (`≥ 0.95`) |
| `Cam_08_StreetDetailsCloseup` | **`1.000 / 0.997 / 0.998`** | `1.000 / 1.000 / 1.000` | 全项 `OK` (`≥ 0.95`) |

#### 4.4 `Cam_01` / `Cam_02` / `Cam_03` 画面目视检查（全部通过）

1. **西墙 4 扇窗**：内外洞口对齐严密，未见外墙墙皮遮挡窗洞；中间偏北一扇向外推开约 36°，其余关闭，统一为绿漆窗框。
2. **窗下暖气片**：两组四柱铸铁暖气片贴墙落于窗台下，带落地立管与角阀，无穿墙或悬空。
3. **走廊（`Cam_03`）**：东侧外墙 5 扇绿框窗、西侧隔墙 3 个高气窗与教室门、水磨石地面铜分隔条均清晰呈现。
4. **铸铁质感**：暖气片、窗五金与走廊细节均呈现哑光黑漆质感，不再呈灰亮金属反光。

---

## 5. 本地全仓门禁

- `uv run ruff check .`：All checks passed!
- `uv run ruff format --check .`：432 files already formatted!
- `uv run pytest -q`：**`492 passed in 58.36s`**（Windows 全仓 100% 全绿）。

---

## 6. 建议后续跟进事项

1. **P1 — 合入本 PR 修复 & 恢复 R13b 生图**：本 PR 已直接修复 `lookdev_runtime` 跳过过期资产重导与 PR #54 两处 Windows/无 PIL 兼容性问题；待本地 `127.0.0.1:18080` 生图代理恢复后，再补跑 R13b 4 张参考图。
2. **P2 — 修复 `test_vintage_shell_kits.py` 残留目录误报**：建议把 `assert not (VINTAGE.parent / "assets" / "arch_classroom_door_frame").exists()` 改为检查 `build.py`（或允许残留未跟踪 `asset.blend` 目录），并在 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) R14 补充旧目录清理提示。
3. **P2 — `Cam_01_ClassroomHero` lookdev 微小分差与 `demo_cozy_corner_v4` 旧资产 `build()`**：`Cam_01` lookdev `0.645` 较 `0.666` 差 `-0.021`（主要来自教室梁板顶棚替换与开窗），可评估是否放宽/微调顶棚材质 UV；另 `demo_cozy_corner_v4` 的 7 个旧手写道具脚本尚无 `build()` 入口（`blender_detail_audit.py` 报 `KeyError: 'build'`）。
4. **P3 — `hillside_approach` 地形观感与 `Cam_01_Kiosk` 相机**：可柔化 `hillside_approach` 挡土墙后陡坡坡度或增加坡面乔灌分布，为 `shop2`/`shop4` 侧墙增加辅助窗；并对 `demo_cozy_corner_v4` 对齐 3:2 相机视角与参考图比例。
