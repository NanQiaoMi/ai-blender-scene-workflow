# 渲染机测试清单（Render Machine Testing）

> 用途：在高配渲染机上，把开发机（Mac）上**没法验证或没跑完**的东西逐项验证掉。
> 每一项都写了：**测什么、怎么跑、看什么算通过、失败了记什么**。按 R0 → R4 的顺序做，前一项不过不要往后走。
> 相关文档：[DETAIL_BUDGET.md](DETAIL_BUDGET.md)（Gate 3 细节预算）、[REPLICATION_LOOP.md](REPLICATION_LOOP.md)（镜头复刻闭环）、[WORKFLOW_SOP.md](WORKFLOW_SOP.md)（全流程闸门）。
> 上一轮（T0–T4，2026-12-06）的结果在 PR #44 的报告里；其中的问题 #1（贴图像素密度）和 #2（粘土太阳灯被天光淹没）已在 #45 修复，#3 / #4（Cam_04 / Cam_01 机位与构图）就是本轮要验证的改动。

## 0. 第 2 轮待验证项一览（2026-12，分支 `feat/cam04-facade-remass`）

这一轮验证 PR #46（相机反解 + Cam_01 复刻）和 PR #47（Cam_04 长条楼重做 + 场地重排）。#47 叠在 #46 上，**只要检出 `feat/cam04-facade-remass` 一个分支就包含全部改动**。

| 编号 | 测什么 | 开发机上的状态 | 预计耗时 |
| --- | --- | --- | --- |
| R0 | 纯 Python：lint、单元测试、清单校验、shot_spec 检查、排光检查、相机反解复核 | 已通过 | 5 分钟 |
| R1 | 13 个新建 / 重做资产的 Blender 细节审计（Gate 3） | **未跑** | 10–20 分钟 |
| R2 | 外立面资产粘土四视图 + Cam_04 总装粘土预览 | **未跑** | 20–40 分钟 |
| R3 | 复刻闭环：Cam_01 / Cam_04 用反解相机各跑一轮并打分 | **未跑** | 每镜 5–15 分钟 |
| R4 | Cycles 成片 + lookdev 打分 + 受影响镜头（Cam_02 / Cam_05）复看 | **未跑** | 1–3 小时 |
| R9 | 环境套件：示范场景 13 个生成资产的 Blender 构建与细节审计（见第 13 节） | **未跑** | 10–20 分钟 |
| R10 | 户外套件（facade + yard）：示范校园 23 个生成资产的 Blender 构建与细节审计（见第 14 节） | **未跑** | 15–30 分钟 |
| R11 | 户外套件（street + terrain）：示范校园 40 个资产构建、细节审计与粘土预览（见第 15 节） | **未跑** | 30–60 分钟 |
| R12 | v4 茶亭迁到通用管线：套件资产 + 程序化茶罐构建、lookdev 钩子出图、Cam_01 复刻打分（见第 16 节） | **未跑** | 1–2 小时 |
| R13 | 新户外场景「山脚石阶参道小镇」：**在渲染机上生 4 张参考图**、起草 3 个 shot_spec、新构件构建与细节审计、lookdev 出图（见第 17 节） | **未跑** | 1–2 小时 |

本轮改了什么（看图时心里有数）：

- **Cam_01 教室**：相机改为反解结果（30 mm）；3×5 课桌网格（14 桌 28 椅，镜头所在过道留空）；讲台加宽到 2 m；窗边新增对联 `prop_window_couplet`。
- **Cam_04 外立面**：教学楼改为 8 开间、19.7 m 长的长条楼（壁柱网格、腰线、勒脚、绿色平开窗、四坡筒瓦屋顶 + 屋脊斜脊、铸铁落水管）；入口门廊、台阶、校牌、门灯移到西立面；新增入口门 `ext_entrance_door`、平开窗 `ext_window_green_casement`；删除旧混凝土窗台资产。相机改为反解结果（35 mm）。
- **场地**：车棚和自行车移出 Cam_04 画面；配楼、报刊亭、长椅、花坛、旗杆、路灯、篮球架重新摆放；新增一棵梧桐打碎树冠轮廓。
- **光影**：Cam_04 新增镜头级 `shadow_cheat_no_cast`（配楼只在这一镜不投影，免得压暗立面）和立面梧桐树影 gobo。

## 1. 环境准备

```bash
git fetch origin
git checkout feat/cam04-facade-remass
git pull --ff-only
uv sync --extra dev
```

- 参考图（`scenes/*/refs/`）已经在仓库里，**不要重新生图**。
- 本轮用 Blender 5.1.2（与上一轮相同）。让工具找到 Blender：命令行加 `--blender "D:\Blender 5.1\blender.exe"`，或设置环境变量 `BLENDER_BIN`。下文的 `blender` 指你机器上的 Blender 完整路径。
- **过期的 `asset.blend` 会自动重建**：`replicate run` 会先重建与源码对不上的资产（判断方法见 [LOOKDEV.md](LOOKDEV.md)）；R2 的 `build_zone23.py` 会把 Zone 2/3 全部重建一遍。
- 旧资产 `ext_window_concrete_sill` 已从清单删除；本地若还留着它的目录（只剩 `asset.blend`），可以直接删掉。
- 本轮的检查报告统一写到 `scenes/vintage_old_school/qa/replication/r2_checks/`（已被 `.gitignore` 忽略），先建好目录：

```bash
mkdir scenes/vintage_old_school/qa/replication/r2_checks
```

开始前记下环境（贴进最后的回报里）：

```bash
blender --version
uv run python --version
git rev-parse --short HEAD
```

## 2. R0 纯 Python 基线

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.scene_qa plan-lighting scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate match-camera scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --fix-lens --overlay scenes/vintage_old_school/qa/replication/r2_checks/cam04_match_overlay.png
```

**通过标准**

- ruff 两项无报错；pytest 全部通过（Mac 上为 270 passed）；清单 `[OK]`。
- `spec-check`：`errors=0 design_gaps=0 warnings=0`（上一轮的两个设计缺口 `entrance_door`、`window_couplet` 已补上资产）。
- `plan-lighting`：`PASS`，Cam_04 一行为 `side (91°, rot 314°)`。
- `match-camera`（空跑，**不要加 `--write`**）：`rms≈17px`，`location_m` 前后一致 `[-17.116, -17.858, 1.884]`。末尾的 `[warn] rms > 12.0px` 是**已知情况**（AI 参考图透视本身不自洽，固定 35 mm 后误差以此为下限），不算失败。打开叠图，标注点与楼体角点、窗洞大致重合即可。

**失败时记录**：失败的测试名 + 最后 30 行输出。

## 3. R1 新建 / 重做资产的 Blender 细节审计（Gate 3）

本轮涉及的 13 个资产：

```text
ext_brick_foundation_plinth,ext_entrance_door,ext_entrance_portico_canopy,ext_entrance_stone_steps,ext_facade_corner_pilaster,ext_facade_north_south_ends,ext_facade_wall_bay_l2,ext_pitched_roof_main,ext_rain_gutter_downspout,ext_roof_ridge_and_eaves,ext_window_green_casement,furn_teacher_lectern,prop_window_couplet
```

```bash
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/replication/r2_checks/detail_budget_r2.json --assets <上面那一行> --strict
uv run python -m tools.manifest_tool detail-budget scenes/vintage_old_school/scene_manifest.json --strict
```

**通过标准**

- 审计命令退出码 0，末行 `build_errors=0`，13 个资产均无 findings。
- 构建时 asset_qa 要求包围盒中心在 ±0.05 m 内、底面 z = 0。`ext_entrance_door` 的中心偏移约 0.045 m，贴近上限；若报包围盒类问题，**记下实际数值**回报，不要自己改尺寸。
- `detail-budget --strict`：上一轮的 `TEXEL_DENSITY_LOW[wall_plaster_aged]` 应已消失。若仍报 B2–B5 还没重建批次的资产（走廊、操场、街道），属预期。

**失败时记录**：`detail_budget_r2.json` 里失败资产的 id 与 findings（或 `build_errors` 的报错栈）。不要为了过线加豁免。

## 4. R2 外立面粘土四视图与 Cam_04 总装预览

```bash
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/build_zone23.py
```

脚本重建 Zone 2/3 全部 31 个资产，为 11 个 Hero 资产出粘土四视图（`assets/<id>/clay_renders/`），并出 Cam_03 / Cam_04 总装粘土预览（`renders/03_gate3_zone2_corridor_clay.png` 等）。

**逐张核对**

- `ext_pitched_roof_main`：**四坡顶**（不是双坡），筒瓦逐行错缝、檐下有托石、四周半圆檐沟。
- `ext_entrance_door`：门套、门扇分格、上方亮子，门洞有进深。
- `ext_window_green_casement`：绿色窗框分格、窗洞有进深（≥ 0.2 m）、石窗台。
- `ext_facade_wall_bay_l2`：墙面有构造，不是一张平板。
- `ext_entrance_portico_canopy`：门廊立柱和檐口线脚清晰。
- Cam_04 总装预览：
  - 画面里是**一栋长条楼**，从左前方斜看，西立面两层窗整齐排列；
  - **左下角没有车棚和自行车**；配楼退到远处，不挡立面；
  - 无悬空、无穿模（常春藤贴着壁柱、花坛与灌木重叠是有意的）。

**失败时记录**：哪张图、哪个资产、哪一条不符合（截图圈出来）。

## 5. R3 复刻闭环：Cam_01 / Cam_04 打分

```bash
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --note "R2: solved camera 30mm + desk grid + couplet"
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --note "R2: long block re-mass + site relayout + solved camera"
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json
```

产物在 `scenes/vintage_old_school/qa/replication/<cam>/iter_NNN/`：`render.png`、`diagnostic.png`（参考图 | 渲染图 + 元素框 | 细节热力图）、`probe.json`、`scorecard.json`、`report.md`、`blender.log`。

**达标线（粘土模式）**：`structure ≥ 0.40`、`detail ≥ 0.60`、`overall ≥ 0.65`，且 P0 / P1 元素全部 `ok`。

**和上一轮比**（上一轮基线：Cam_01 overall 0.461 / structure 0.011；Cam_04 overall 0.485 / structure 0.066 / elements 0.600）：

- 两镜的 `structure` 应**明显上升**——上一轮头号问题是机位，这一轮相机已按参考图反解。
- Cam_04 的 `elements` 应上升：入口门、窗户元素不再是 `asset_missing`。
- `probe.json` 里 `render.lighting` 应为 `"rig+clay_dome+sun_lamp"`；Cam_04 的粘土图上立面应有屋檐、门廊投影和斑驳树影，**配楼不应在立面上投下大块阴影**（镜头级阴影作弊生效）。

**没过线怎么办**：不要在渲染机上改模型。把 `report.md`（里面有按优先级排好的修复清单）和 `diagnostic.png` 带回来，开发机改完再跑下一轮。

**失败时记录**：`report.md` 全文、`diagnostic.png`、`probe.json` 的 `render` 段；如果 run 本身报错，加 `blender.log` 末 50 行。

## 6. R4 Cycles 成片、lookdev 打分与受影响镜头

```bash
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/lookdev_and_render.py
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --render scenes/vintage_old_school/renders/05_final_cam01_classroom_golden.png --mode lookdev --note "R2 final: camera + desk grid"
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png --mode lookdev --note "R2 final: long block + relayout"
uv run python -m tools.scene_qa check-render scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png --check-sharpness
uv run python -m tools.scene_qa compare-lighting scenes/vintage_old_school/refs/01_classroom_golden_hour.png scenes/vintage_old_school/renders/05_final_cam01_classroom_golden.png scenes/vintage_old_school/refs/04_exterior_facade_wide.png scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png --json scenes/vintage_old_school/qa/replication/r2_checks/lighting_qa_r2.json
```

**达标线（lookdev 模式）**：`layout ≥ 0.70`、`structure ≥ 0.50`、`detail ≥ 0.70`、`color ≥ 0.60`、`overall ≥ 0.72`。

**看什么**

- 和上一轮成片比（Cam_01 lookdev 0.544；Cam_04 lookdev 0.404、layout 0.000）：Cam_04 的 `layout` 应从 0 明显回升。
- `compare-lighting`：上一轮 Cam_04 FAIL（暗部过深 1.02 档、偏冷、饱和度低）；本轮立面有直射光和树影后应改善，记下每项数值。
- `check-render` 曝光与清晰度通过。
- 对联贴图 `window_couplet_decal.png` 还没生成，成片里对联是**素纸**，属预期；**不要自行调用生图 API**（要花钱，需用户另行确认）。
- **受影响镜头人工复看**（没有 shot_spec，无法自动打分）：
  - `05_final_cam02_window_courtyard.png`：窗外背景里的配楼位置变了，看构图是否还成立；
  - `05_final_cam05_courtyard_orbit.png`：场地重排后，看有无物体挡镜头、穿模或空场；
  - 两张都留意右边缘有没有探进旗帜布。

**失败时记录**：分数表、`lighting_qa_r2.json`、有问题的成片截图。

## 7. 测完回传什么

> ⚠️ `renders/` 下有一部分图片**是被 git 跟踪的**（历史成片，测试会读它们）。R2 / R4 会覆盖其中几张，`git status` 里会显示为已修改。**不要提交它们**：看完、截完图后，用 `git restore scenes/vintage_old_school/renders/` 还原。

**要提交的**（新开分支，例如 `chore/render-machine-verify-r2-<日期>`，走 PR；目标分支为 `feat/cam04-facade-remass`，若那时 #47 已合并则为 `main`）：

- `scenes/vintage_old_school/replication/*.ledger.jsonl`：R3 / R4 新增的台账行（只含相对路径，可以公开）。
- 测试中发现并修复的代码问题（每个问题单独说明）。
- 提交时**按路径逐个 `git add`**，不要用 `git add -A` / `git add .`。

**不要提交的**：`renders/` 下的任何改动、`qa/`、`clay_renders/`、`asset.blend`、`scene_master.blend`。

**回报模板**（贴到 PR 描述或对话里）：

```text
环境：Blender x.y / Python x.y / Windows / GPU / commit abc1234
R0：通过 | 失败（测试名…）；match-camera rms=…
R1：13/13 通过 | 失败资产：…（findings…）；ext_entrance_door 包围盒中心偏移=…
R2：通过 | 问题：资产 + 哪一条 + 截图
R3：Cam_01 overall=… structure=… elements=…；Cam_04 overall=… structure=… elements=…；未 ok 的 P0/P1 元素：…
R4：Cam_01 lookdev=…，Cam_04 lookdev=…（layout=…）；compare-lighting：…；Cam_02 / Cam_05 复看：…
R5：v4 errors=… warnings=… none_slots=…；vintage Cam_01 errors=… none_slots=…；成片问题：…
```

## 8. 已知问题（不算本次测试失败）

- Cam_04 相机反解误差约 17 px（AI 参考图透视不自洽），`match-camera` 的 rms 警告是预期的。
- Cam_01 窗间距保持 2.4 m 模数，与参考图的窗框大约差一个窗间墙。
- Cam_04：门廊比参考图浅、略偏离中线；门厅地坪抬高 0.40 m；东立面没有落水管。
- 对联贴图未生成（见 R4）。
- 复刻闭环的元素检查只看"在不在、在哪、数量够不够"，不看形状；形状差异要从 `structure` 分和人工看图发现。

## 9. R5 通用 lookdev 冒烟（P3a，分支 `feat/generic-lookdev`）

> 只验证新执行器能在真实 Blender 里跑通，**不比较画面好坏**：此时还没有任何场景写 `lookdev.json`，用的全是默认值（vintage 的等效迁移和 ±0.02 分数验收在 P3b）。说明见 [LOOKDEV.md](LOOKDEV.md)。

```powershell
uv run pytest tests/test_lookdev.py -q
uv run python -m tools.lookdev plan scenes/demo_cozy_corner_v4/scene_manifest.json
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json

# R5a：v4 只总装不渲染
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/demo_cozy_corner_v4/scene_manifest.json --no-render
# R5b：v4 默认镜头出图（renders/final_camera.png）
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/demo_cozy_corner_v4/scene_manifest.json
# R5c：vintage 用默认配置只渲 Cam_01（renders/final_Cam_01_ClassroomHero.png）
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/vintage_old_school/scene_manifest.json --cams Cam_01_ClassroomHero
```

**通过标准**：

- 三条 Blender 命令退出码都是 0，日志里没有 Python 报错（`Traceback`）。
- `renders/lookdev_report.json` 中 `errors` 为空；记下 `none_slots` 个数、`slots_bound`、`bevel_objects`、`warnings`。
- v4 成片：有 4 个材质（陶罐、门帘布、路面漆、铁件）贴图文件还没有，显示为纯色，属预期；其余材质应有贴图纹理、方向正确、不拉伸。
- vintage Cam_01：没有配置时黑板、标语、挂钟等贴花不会出现，叶片和玻璃为默认材质，**画面和旧脚本不同属预期**；只看有没有大面积粉色（贴图丢失）、全黑或全白。

**回传**：三份 `lookdev_report.json` 的 `errors` / `warnings` / `none_slots` 数量，两张成片截图。新生成的 `final_*.png` 和 `lookdev_report.json` **不要提交**。

## 10. R6 老校园 lookdev 等效迁移验收（P3b，分支 `feat/vintage-lookdev-migration`）

> 验证老校园从手写脚本 `lookdev_and_render.py` 迁到通用入口（`lookdev.json` + `lookdev_hooks.py`）后**画面不变**。逐段对照和已知差异见 [LOOKDEV_VINTAGE_MIGRATION.md](LOOKDEV_VINTAGE_MIGRATION.md)。两条渲染命令都会出全部 8 个白天镜头、4 帧动画小样和黄昏镜头，各需 1–3 小时。

```powershell
uv run pytest tests/test_lookdev.py -q
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict

# R6a：旧脚本出图，结果挪到 _p3b_old
blender -b --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/lookdev_and_render.py
New-Item -ItemType Directory -Force scenes/vintage_old_school/renders/_p3b_old | Out-Null
Copy-Item scenes/vintage_old_school/renders/05_final_cam*.png, scenes/vintage_old_school/renders/05_anim_f*.png scenes/vintage_old_school/renders/_p3b_old/

# R6b：新入口出图（同样的输出文件名），结果挪到 _p3b_new
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/vintage_old_school/scene_manifest.json
New-Item -ItemType Directory -Force scenes/vintage_old_school/renders/_p3b_new | Out-Null
Copy-Item scenes/vintage_old_school/renders/05_final_cam*.png, scenes/vintage_old_school/renders/05_anim_f*.png scenes/vintage_old_school/renders/_p3b_new/

# R6c：逐镜对比（layout / structure / color 三项都 >= 0.98 才算 OK）
uv run python -m tools.lookdev compare scenes/vintage_old_school/renders/_p3b_old scenes/vintage_old_school/renders/_p3b_new --json scenes/vintage_old_school/renders/_p3b_compare.json

# R6d：有 shot_spec 的两个镜头，新旧各打一次 lookdev 分（--no-record 不写台账）
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --render scenes/vintage_old_school/renders/_p3b_old/05_final_cam01_classroom_golden.png --mode lookdev --no-record
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --render scenes/vintage_old_school/renders/_p3b_new/05_final_cam01_classroom_golden.png --mode lookdev --no-record
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/_p3b_old/05_final_cam04_exterior_facade.png --mode lookdev --no-record
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/_p3b_new/05_final_cam04_exterior_facade.png --mode lookdev --no-record
```

**通过标准**：

- 两条 Blender 命令退出码都是 0，日志里没有 `Traceback`。
- `renders/lookdev_report.json`：`errors` 为空、`none_slots` 为空（旧脚本日志里的 `NONE_SLOTS:` 也应为空列表）；记下 `slots_bound`、`bevel_objects`、`hooks`、`anim_strip`。
- R6c：13 张图（8 白天 + 4 帧动画 + 黄昏）全部 `OK`，没有 `MISS`。
- R6d：同一镜头新旧两次的 `overall` 相差不超过 **0.02**，各分项相差不超过 0.02。
- 允许的差异：吊扇叶片角度略有不同（枢轴覆盖现在生效）、对联仍是素纸；其余见迁移对照表第 2 节。

**失败时**：贴出 `_p3b_compare.json`，以及 FAIL 镜头新旧两张图的 `compare_sheet side-by-side` 对比图；先别改配置，回传后在开发机上定位是哪条规则不等效。

**收尾**：`_p3b_old/`、`_p3b_new/`、`_p3b_compare.json`、`lookdev_report.json`、`scene_master.blend` 都**不要提交**；用 `git restore scenes/vintage_old_school/renders/` 还原被覆盖的已跟踪成片。回报时在第 7 节模板末尾加一行：

```text
R6：plan errors=… warnings=…；none_slots=…；compare OK …/13（FAIL：…）；Cam_01 overall 旧=… 新=…；Cam_04 overall 旧=… 新=…
```

## 11. R7 分阶段复刻闭环冒烟（P5，分支 `feat/staged-replication-loop`）

> 验证六阶段（白模 → 大形 → 中形 → 小形 → 材质 → 光影）、渲染前预检和 `replicate init` 在渲染机上能跑通。阶段与预检代码的含义见 [REPLICATION_LOOP.md](REPLICATION_LOOP.md) 第 5 节。本分支叠在 P3b 上，先做完 R6 再做 R7。

```powershell
uv run pytest tests/test_staged_replication.py tests/test_replication_loop.py -q

# R7a：两个已有 shot_spec 的镜头，逐阶段预检（只看输出，不改文件）
foreach ($st in "blockout","primary","secondary","tertiary","material","light") {
  uv run python -m tools.replicate preflight scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --stage $st
  uv run python -m tools.replicate preflight scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --stage $st
}

# R7b：给还没有 shot_spec 的镜头出草稿（只写 replication/<cam>.shot_spec.draft.json，不改清单）
uv run python -m tools.replicate init scenes/vintage_old_school/scene_manifest.json --camera Cam_02_WindowToCourtyard

# R7c：Cam_01 从白模阶段跑一轮粘土（老台账没有阶段，自动从 blockout 开始）
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --note "P5 blockout smoke"
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json
```

**通过标准**：

- R7a：blockout / primary 两个阶段 `errors=0`。开发机上已知 Cam_01 从 secondary 起有 2 条 `TIER_UNDER`（`arch_cast_iron_radiator` 声明 mid、按屏幕占比应为 hero；`prop_window_couplet` 声明 small、应为 mid），这是真实的资产问题，不算本次失败；记下其余新增的 error。
- R7b：草稿元素 5–30 个、P0 不超过 5 个，`notes` 里有遮挡未考虑的提示；清单 `git diff` 为空。
- R7c：Blender 退出码 0；`report.md` 标题里有 `blockout`；若过线，台账最后一行有 `"advance_to": "primary"`，`status` 显示当前阶段为 `primary`。因为评分器改过，这一轮判为新基线（`instrument_changed`）属正常。

**收尾**：`replication/Cam_02_*.shot_spec.draft.json` 和 `qa/` 不要提交；Cam_01 台账新增的一行**要提交**（台账本来就进 git）。回报时在第 7 节模板末尾加一行：

```text
R7：preflight Cam_01 errors（各阶段）=…；Cam_04=…；init Cam_02 元素数=… P0=…；Cam_01 blockout overall=… passed=… advance_to=…
```

## 12. R8 材质族标准（P2，分支 `feat/material-standards`）

> 叠在 P5 上，先做完 R6 / R7 再做 R8。开发机上已跑过纯 Python 部分；渲染机上要确认的是 Gate 3 分组变化的实际影响。

```powershell
uv run pytest tests/test_material_standards.py tests/test_lookdev.py tests/test_detail_budget.py -q
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict
uv run python -m tools.lookdev plan scenes/demo_cozy_corner_v4/scene_manifest.json
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r8.json
```

**通过标准**：

- 老校园 `plan --strict` 退出码 0，`errors=0 warnings=0`，唯一一条 `std_metallic` 是 `SLOT_METAL_IRON` 的豁免（info）。v4 没有 `std_*` 的 error。
- 细节审计：和上一次的 `qa/detail_budget.json` 比，只应多出用了 `SLOT_DADO_GREEN` 的资产按木作规则（硬边 ≤ 30%）判定的结果（这是有意收紧：护墙板原本不归任何组）。其他资产的 findings 不应变化。
- R6 成片不受影响（老校园所有 SLOT 材质都写全了参数，铸铁的金属度仍是 0.55）。

**回报**：在第 7 节模板末尾加一行：

```text
R8：vintage plan errors=… warnings=…；新增 DADO 相关 findings：资产…/硬边比…；其他变化：…
```


## 13. R9 环境套件（P4a，分支 `feat/env-kits`）

> 叠在 P2 上，先做完 R8 再做 R9。开发机上已跑过纯 Python 部分（规划、离线测量、展开、幂等、`KIT_STALE` 预检）；
> 渲染机上要确认的是：生成的 `build.py` 在真 Blender 里能建出来、尺寸和清单一致、细节预算达标。说明见 [ENV_KITS.md](ENV_KITS.md)。

```powershell
uv run pytest tests/test_env_kits.py -q
uv run python -m tools.manifest_tool kit-expand scenes/kit_demo_classroom/scene_manifest.json
blender -b --factory-startup --python scenes/kit_demo_classroom/assets/cls_wall_north/build.py
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/kit_demo_classroom/scene_manifest.json --out scenes/kit_demo_classroom/qa/detail_budget_r9.json
# 可选：总装粘土预览
uv run python -m tools.replicate run scenes/kit_demo_classroom/scene_manifest.json --camera Cam_01_ClassroomWide --note "R9 kit smoke"
```

**通过标准**：

- `kit-expand` 预览输出说清单和 `build.py` 已与套件一致（没有 added / updated / 已手改警告）。
- 单独跑 `cls_wall_north/build.py`：生成 `asset.blend`，打印 `[kit] cls_wall_north (wall) -> …` 和 `[detail] … -> PASS`。
- 细节审计：13 个资产全部能建出来；hero 资产全部 PASS，`cor_sash_1140x540` 按 mid 判定 PASS。
- 尺寸：每个资产的 Blender 包围盒与清单 `dimensions_m` 相差不超过 1 cm；几何原点在底面中心（包围盒 XY 中心偏离原点 < 5 cm，最低点 z ≈ 0）。
- 可选的粘土预览：教室和外廊共用的那堵墙没有缝或重叠，窗扇 / 门扇落在洞口里。

**回报**：在第 7 节模板末尾加一行：

```text
R9：kit-expand 一致=是/否；建出 …/13；detail FAIL：…；尺寸超差：…；粘土预览问题：…
```

## 14. R10 户外套件：外立面 + 院子（P4b-1，分支 `feat/env-kits-outdoor`）

> 叠在 P4a 上，先做完 R9 再做 R10。开发机上已跑过纯 Python 部分（规划、离线测量、按机位推算的 tier 预算、
> 展开幂等、`screen-budget` 无欠账、`lookdev plan` 无错误）；渲染机上要确认的是：生成的 `build.py`
> 在真 Blender 里能建出来、尺寸和清单一致、细节预算达标。说明见 [ENV_KITS.md](ENV_KITS.md) 第 2.3、2.4、2.7、2.8 节。

```powershell
uv run pytest tests/test_env_kits_outdoor.py -q
uv run python -m tools.manifest_tool kit-expand scenes/kit_demo_schoolyard/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/kit_demo_schoolyard/scene_manifest.json --strict
blender -b --factory-startup --python scenes/kit_demo_schoolyard/assets/sch_wall_south/build.py
blender -b --factory-startup --python scenes/kit_demo_schoolyard/assets/yard_gate/build.py
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/kit_demo_schoolyard/scene_manifest.json --out scenes/kit_demo_schoolyard/qa/detail_budget_r10.json
# 可选：总装粘土预览
uv run python -m tools.replicate run scenes/kit_demo_schoolyard/scene_manifest.json --camera Cam_01_FacadeWide --note "R10 outdoor kit smoke"
```

**通过标准**：

- `kit-expand` 预览输出说清单和 `build.py` 已与套件一致；`screen-budget --strict` 退出码 0（under=0）。
- 单独跑 `sch_wall_south/build.py`、`yard_gate/build.py`：各生成 `asset.blend`，打印 `[kit] …` 和 `[detail] … -> PASS`。
- 细节审计：23 个资产全部能建出来并 PASS（tier 全是 `auto`，审计按机位推算出的 tier 判定）。
- 尺寸：每个资产的 Blender 包围盒与清单 `dimensions_m` 相差不超过 2 cm；几何原点在底面中心（包围盒 XY 中心偏离原点 < 5 cm，最低点 z ≈ 0）。
- 单个构件耗时：最慢的（南外墙、屋顶）建模不超过 30 秒。
- 可选的粘土预览：院墙不压进台阶和楼身；院门落在门墩之间；落水管贴着檐沟和墙面；石板路从院门直通入口台阶。

**回报**：在第 7 节模板末尾加一行：

```text
R10：kit-expand 一致=是/否；screen-budget under=…；建出 …/23；detail FAIL：…；尺寸超差：…；最慢构件 … 秒；粘土预览问题：…
```

## 15. R11 户外套件：街道 + 地形森林（P4b-2，分支 `feat/env-kits-street-terrain`）

> 叠在 P4b-1 上，先做完 R10 再做 R11。开发机上已跑过纯 Python 部分（规划、离线测量、底心、按机位推算的 tier 预算、
> 展开幂等、`screen-budget` 无欠账、`lookdev plan` 无错误、树不压楼 / 院子 / 街道）；渲染机上要确认的是：
> 街道和自然构件在真 Blender 里能建出来、尺寸和清单一致、带缩放的实例落地正确。说明见 [ENV_KITS.md](ENV_KITS.md) 第 2.5–2.6 节。

```powershell
uv run pytest tests/test_env_kits_street_terrain.py -q
uv run python -m tools.manifest_tool kit-expand scenes/kit_demo_schoolyard/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/kit_demo_schoolyard/scene_manifest.json --strict
blender -b --factory-startup --python scenes/kit_demo_schoolyard/assets/street_bay_x1/build.py
blender -b --factory-startup --python scenes/kit_demo_schoolyard/assets/street_lamp/build.py
blender -b --factory-startup --python scenes/kit_demo_schoolyard/assets/land_ground/build.py
blender -b --factory-startup --python scenes/kit_demo_schoolyard/assets/land_conifer_2/build.py
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/kit_demo_schoolyard/scene_manifest.json --out scenes/kit_demo_schoolyard/qa/detail_budget_r11.json
# 总装粘土预览（两个新机位）
uv run python -m tools.replicate run scenes/kit_demo_schoolyard/scene_manifest.json --camera Cam_04_StreetGate --note "R11 street smoke"
uv run python -m tools.replicate run scenes/kit_demo_schoolyard/scene_manifest.json --camera Cam_05_HillForest --note "R11 forest smoke"
```

**通过标准**：

- `kit-expand` 预览说清单和 `build.py` 已与套件一致；`screen-budget --strict` 退出码 0（under=0）。
- 单独跑上面 4 个 `build.py`：各生成 `asset.blend`，打印 `[kit] …` 和 `[detail] … -> PASS`。
- 细节审计：40 个资产全部能建出来并 PASS。
- 尺寸：每个资产的包围盒与清单 `dimensions_m` 相差不超过 2 cm；原点在底面中心（XY 偏离 < 5 cm，最低点 z ≈ 0）。
- 单个构件耗时：`land_ground`（130 × 110 m 高度场）不超过 60 秒，其余不超过 30 秒。
- 粘土预览：人行道和院子、楼外地面齐平，车行道低一个路缘；斑马线完整落在一段路里，没有接缝；路灯、行道树、护柱都不站在斑马线上；
  行道树的树干在树池中间；地形在楼、院子、街道下面挖低，看不到地面穿出路面或院子；森林里的树（包括缩放过的实例）都落在坡面上，没有悬空或整棵埋进地里；
  远山的树没有明显重复成排。

**回报**：在第 7 节模板末尾加一行：

```text
R11：kit-expand 一致=是/否；screen-budget under=…；建出 …/40；detail FAIL：…；尺寸超差：…；最慢构件 … 秒；粘土预览问题（Cam_04 / Cam_05）：…
```

## 16. R12 v4 茶亭迁到通用管线（P6a，分支 `feat/v4-validation`）

> 叠在 P4b-2 上，先做完 R11 再做 R12。v4 场景的地形山林、北向大道和庭院主树换成了套件（庭院树通过 `asset_ids` 保留旧 id
> `courtyard_tree_v4`），茶罐改为纯程序化（不再需要 AI 网格和投影贴图），街区、院墙、山脚牌坊、藤蔓、落叶、贴花和特殊材质
> 都搬进了 `lookdev_hooks.py`，由通用入口 `tools/lookdev.py` 驱动。旧脚本 `assemble_and_render.py` 保留作对照。
> **画面允许和旧版不同**（山林、大道换了构件），按复刻分数判断好坏。参考图 `refs/00_master_concept.png` 和全部贴图已在 git 里，不用另外拷贝。
> 开发机上已过：清单校验、kit-expand 幂等、`screen-budget --strict`（under=0）、全部套件资产按机位 tier 的离线细节预算、
> 茶罐离线尺寸与细节预算、`lookdev plan`（0 错误 0 警告）、`replicate spec-check` / `preflight`（0 错误）。

```powershell
uv run pytest tests/test_v4_kit_migration.py -q
uv run python -m tools.manifest_tool validate scenes/demo_cozy_corner_v4/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/demo_cozy_corner_v4/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/demo_cozy_corner_v4/scene_manifest.json --strict
uv run python -m tools.lookdev plan scenes/demo_cozy_corner_v4/scene_manifest.json --strict
uv run python -m tools.replicate spec-check scenes/demo_cozy_corner_v4/scene_manifest.json

# R12a：新构件单独构建
blender -b --factory-startup --python scenes/demo_cozy_corner_v4/assets/ceramic_tea_jar_hero/build.py
blender -b --factory-startup --python scenes/demo_cozy_corner_v4/assets/courtyard_tree_v4/build.py
blender -b --factory-startup --python scenes/demo_cozy_corner_v4/assets/land_ground/build.py
blender -b --factory-startup --python scenes/demo_cozy_corner_v4/assets/ave_bay/build.py
# R12b：全场景细节审计
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/demo_cozy_corner_v4/scene_manifest.json --out scenes/demo_cozy_corner_v4/qa/detail_budget_r12.json
# R12c：复刻闭环 blockout 一轮（粘土）
uv run python -m tools.replicate run scenes/demo_cozy_corner_v4/scene_manifest.json --camera Cam_01_Kiosk --note "R12 P6a migration blockout"
# R12d：旧脚本出图（对照），结果挪到 _p6a_old
blender -b --factory-startup --python-exit-code 1 --python scenes/demo_cozy_corner_v4/assemble_and_render.py
New-Item -ItemType Directory -Force scenes/demo_cozy_corner_v4/renders/_p6a_old | Out-Null
Copy-Item scenes/demo_cozy_corner_v4/renders/04_final_cycles_v10.png scenes/demo_cozy_corner_v4/renders/_p6a_old/
# R12e：通用入口出图（renders/05_final_cam01_kiosk_dusk.png）
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/demo_cozy_corner_v4/scene_manifest.json
# R12f：新旧两张各打一次 lookdev 分（--no-record 不写台账）
uv run python -m tools.replicate score scenes/demo_cozy_corner_v4/scene_manifest.json --camera Cam_01_Kiosk --render scenes/demo_cozy_corner_v4/renders/_p6a_old/04_final_cycles_v10.png --mode lookdev --no-record
uv run python -m tools.replicate score scenes/demo_cozy_corner_v4/scene_manifest.json --camera Cam_01_Kiosk --render scenes/demo_cozy_corner_v4/renders/05_final_cam01_kiosk_dusk.png --mode lookdev --no-record
```

**通过标准**：

- 上面的纯 Python 命令都退出码 0；`kit-expand` 预览说清单和 `build.py` 已与套件一致。
- R12a：4 个 `build.py` 各生成 `asset.blend`，打印 `[detail] … -> PASS`；茶罐包围盒不超过 0.25 × 0.25 × 0.30 m，原点在底面中心。
- R12b：全部资产能建出来；`courtyard_tree_v4`、`land_ground`、`land_conifer_1`（机位推算为 hero）PASS。
- R12c：粘土图里茶亭、灯笼、庭院树、石板地都在，树和山林没有悬空或埋进地里，森林没长进街区和山脚牌坊；记下 `overall` 和未 ok 的 P0/P1 元素。
- R12e：退出码 0、无 `Traceback`；`renders/lookdev_report.json` 中 `errors` 为空、`none_slots` 为空；`hooks` 里有 `after_assembly`、`after_lookdev`、`before_mood`；
  `warnings` 里若有“贴花文件缺失”，记下文件名。画面：暮色天光、灯笼与窗内暖光、湿地面倒影、景深对焦在吧台。
- R12f：新入口的 `overall` 比旧脚本低不超过 **0.03**；低得更多时贴出两张图的 `compare_sheet side-by-side`。

**收尾**：`_p6a_old/`、新成片、`lookdev_report.json`、`scene_master.blend`、`qa/` 都**不要提交**；R12c 新增的台账行可以提交。回报时在第 7 节模板末尾加一行：

```text
R12：kit-expand 一致=是/否；build PASS …/4；detail FAIL：…；Cam_01 blockout overall=…（未 ok：…）；lookdev errors=… none_slots=… warnings=…；lookdev 分 旧=… 新=…
```

## 17. R13 新户外场景「山脚石阶参道小镇」（P6b，分支 `feat/outdoor-scene`）

> 叠在 P6a 上，先做完 R12 再做 R13。新场景 `scenes/hillside_approach` 几乎全由套件拼成：参道街道、两侧 4 栋町屋、
> 新的 `hillside` 套件（石阶 18 级、两侧挡土墙、牌坊、石灯笼、参道石板路），以及山林地形（地形按石阶顶自动抬出平台）。
> 共 75 个生成资产、134 个实例、3 台相机，全部 `tier: auto`。
> **参考图由渲染机生成**：开发机不调用生图接口，`refs/` 里目前只有任务单 `visual_bible_jobs.json`（4 张：1 张主概念 + 3 张按机位改图，
> 1536×1024，quality high）。生图要用你自己的 API Key，**只写在本机 `.env` 里，不要提交，不要贴进回报**。
> 开发机上已过：清单校验、kit-expand 幂等、`screen-budget --strict`（under=0）、75 个资产按机位 tier 的离线细节预算、
> `lookdev plan --strict`（0 错误 0 警告）、`tests/test_hillside_kit.py`（21 项）。

```powershell
# R13a：纯 Python 基线
uv run pytest tests/test_hillside_kit.py -q
uv run python -m tools.manifest_tool validate scenes/hillside_approach/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/hillside_approach/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/hillside_approach/scene_manifest.json --strict
uv run python -m tools.lookdev plan scenes/hillside_approach/scene_manifest.json --strict

# R13b：生成参考图（共 4 次接口调用；先确认 .env 里有 OPENAI_API_KEY，需要时再设 OPENAI_BASE_URL / OPENAI_IMAGE_MODEL）
#   单并发按顺序跑：先出主概念 00，再以它为参考改出 01/02/03。中途失败重跑同一命令即可，已出的图会命中缓存，不会重复计费。
uv run python -m tools.batch_image_gen run scenes/hillside_approach/refs/visual_bible_jobs.json --workers 1
Get-ChildItem scenes/hillside_approach/refs/*.png | Select-Object Name, Length

# R13c：按机位起草 shot_spec（只写草稿文件 replication/<相机>.shot_spec.draft.json，不加 --write，不改清单）
uv run python -m tools.replicate init scenes/hillside_approach/scene_manifest.json --camera Cam_01_StairsUp
uv run python -m tools.replicate init scenes/hillside_approach/scene_manifest.json --camera Cam_02_LandingDown
uv run python -m tools.replicate init scenes/hillside_approach/scene_manifest.json --camera Cam_03_Overview

# R13d：新构件单独构建
blender -b --factory-startup --python scenes/hillside_approach/assets/hill_stairs/build.py
blender -b --factory-startup --python scenes/hillside_approach/assets/hill_wall/build.py
blender -b --factory-startup --python scenes/hillside_approach/assets/hill_paifang/build.py
blender -b --factory-startup --python scenes/hillside_approach/assets/hill_lantern/build.py
blender -b --factory-startup --python scenes/hillside_approach/assets/hill_walk/build.py
blender -b --factory-startup --python scenes/hillside_approach/assets/land_ground/build.py

# R13e：全场景细节审计
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/hillside_approach/scene_manifest.json --out scenes/hillside_approach/qa/detail_budget_r13.json

# R13f：通用入口出图（Cycles，按 lookdev.json；渲染 active 相机 Cam_01_StairsUp）
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/hillside_approach/scene_manifest.json
```

**通过标准**：

- R13a：全部退出码 0；`kit-expand` 预览说清单和 `build.py` 已与套件一致。
- R13b：`refs/` 下出现 `00_master_concept.png`、`01_stairs_up.png`、`02_landing_down.png`、`03_overview.png`，都是 1536×1024。
  逐张目视：
  - 00：街道尽头一段石阶通向牌坊，两侧挡土墙，背后山林，傍晚西南侧阳光；
  - 01：站在街道上仰看石阶和牌坊；
  - 02：站在石阶上半段平台往回俯看整条街道；
  - 03：从东南方高处俯瞰全镇和山脚。
  - 四张都不能有人、车、可读文字或水印。哪张明显不对（机位方向反了、多出套件做不出的大件，比如宝塔或桥），记下来，**不要自己改提示词重刷**，回报给开发机处理。
- R13c：3 个草稿文件都生成，每个至少有 4 个元素，且包含 `hill_stairs`、`hill_paifang` 之一。草稿不用手改，开发机会对照参考图审改后再 `--write`。
- R13d：6 个 `build.py` 各生成 `asset.blend`，打印 `[detail] … -> PASS`；石阶、挡土墙、牌坊原点在底面中心，没有悬空。
- R13e：75 个资产全部能建出来；记下所有 `FAIL` 的资产 id 和原因。
- R13f：退出码 0、无 `Traceback`；`renders/lookdev_report.json` 中 `errors` 为空、`none_slots` 为空。画面检查：
  - 石阶顶接平台，没有台阶陷进地形或悬在半空；
  - 挡土墙前的地面平整，墙背后被填平；
  - 森林没有长进街道、町屋、石阶和平台；
  - 牌坊在石阶顶正中。
  另用 `tools.compare_sheet side-by-side` 把成片和 `refs/01_stairs_up.png` 拼一张对照图。

**收尾**：

- **要提交**：4 张参考图 `scenes/hillside_approach/refs/*.png`，以及 3 个草稿 `scenes/hillside_approach/replication/*.shot_spec.draft.json`。按路径逐个 `git add`，提交到 `feat/outdoor-scene` 并推送。
- **不要提交**：`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`、对照图。
- 回报时在第 7 节模板末尾加一行：

```text
R13：基线 通过/失败；生图 4/4 张（不对的：…）；草稿 3/3（元素数 …/…/…）；build PASS …/6；detail FAIL：…；lookdev errors=… none_slots=…；画面问题：…
```

## 18. R14 老校园外壳迁到教室 / 走廊套件（P6c-1，分支 `feat/vintage-shell-interior`）

> 叠在 P6b 上（基分支 `feat/outdoor-scene`）。教室和走廊的外壳（墙、窗扇、暖气片、地面、天花、教室门扇）改由 `room` / `corridor` 套件生成，
> **沿用旧资产 id**，原来按开间复制的实例删掉了；`arch_classroom_door_frame` 已退役（门框由套件墙洞自带）。
> 另外 `SLOT_METAL_IRON` 改成不导电的漆面铸铁（metallic 0.55 → 0），新增 `SLOT_METAL_BRASS`（水磨石铜分隔条）。
> 画面会有变化，所以 R14 先在**迁移前**的代码上测一次 8 个镜头的基准（R14a），以后 P6c-2 ~ P6c-5 每个 PR 都拿它对比。
> 开发机上已过：清单校验、kit-expand 幂等、`lookdev plan --strict`（0 错误 0 警告）、套件资产按机位 tier 的离线细节预算、
> `tests/test_vintage_shell_kits.py`（16 项）和全部 pytest；`screen-budget` 的 under 从 32 降到 28（暖气片已修好，对联留到后面的道具 PR）。
> 每次完整出图 1–3 小时，R14a 和 R14c 各一次。

```powershell
# R14a：迁移前基准（切到基分支；只出图打分，不提交任何东西）
git switch feat/outdoor-scene
git pull
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/vintage_old_school/scene_manifest.json
New-Item -ItemType Directory -Force scenes/vintage_old_school/renders/_p6c_base/clay | Out-Null
Copy-Item scenes/vintage_old_school/renders/05_final_cam*.png scenes/vintage_old_school/renders/_p6c_base/
$cams = "Cam_01_ClassroomHero","Cam_02_WindowToCourtyard","Cam_03_CorridorTracking","Cam_04_ExteriorFacadeWide","Cam_05_CourtyardOrbit","Cam_06_NeighborhoodStreet","Cam_07_CountyBasinOverview","Cam_08_StreetDetailsCloseup"
foreach ($c in $cams) {
  blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest scenes/vintage_old_school/scene_manifest.json --camera $c --out scenes/vintage_old_school/renders/_p6c_base/clay/$c.probe.json --assemble --render scenes/vintage_old_school/renders/_p6c_base/clay/$c.png --mode clay --res 768
}
# 有 shot_spec 的两个镜头：clay 与 lookdev 各打一次（--no-record 不写台账）
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --render scenes/vintage_old_school/renders/_p6c_base/clay/Cam_01_ClassroomHero.png --probe scenes/vintage_old_school/renders/_p6c_base/clay/Cam_01_ClassroomHero.probe.json --mode clay --no-record
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/_p6c_base/clay/Cam_04_ExteriorFacadeWide.png --probe scenes/vintage_old_school/renders/_p6c_base/clay/Cam_04_ExteriorFacadeWide.probe.json --mode clay --no-record
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --render scenes/vintage_old_school/renders/_p6c_base/05_final_cam01_classroom_golden.png --mode lookdev --no-record
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/_p6c_base/05_final_cam04_exterior_facade.png --mode lookdev --no-record
git restore scenes/vintage_old_school/renders/

# R14b：切到 P6c-1，纯 Python 检查
git switch feat/vintage-shell-interior
git pull
uv run pytest tests/test_vintage_shell_kits.py tests/test_lookdev.py tests/test_material_standards.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict

# R14c：套件构件单独构建 + 全场景细节审计
foreach ($a in "arch_wall_window_bay_frame","arch_casement_window_sash","arch_casement_window_sash_open","arch_cast_iron_radiator","arch_corridor_transom_wall","arch_classroom_door_leaf","arch_corridor_floor_terrazzo","cor_wall_south") {
  blender -b --factory-startup --python scenes/vintage_old_school/assets/$a/build.py
}
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r14.json

# R14d：迁移后出图，和 R14a 同样的步骤，目录换成 _p6c1
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/vintage_old_school/scene_manifest.json
New-Item -ItemType Directory -Force scenes/vintage_old_school/renders/_p6c1/clay | Out-Null
Copy-Item scenes/vintage_old_school/renders/05_final_cam*.png scenes/vintage_old_school/renders/_p6c1/
foreach ($c in $cams) {
  blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest scenes/vintage_old_school/scene_manifest.json --camera $c --out scenes/vintage_old_school/renders/_p6c1/clay/$c.probe.json --assemble --render scenes/vintage_old_school/renders/_p6c1/clay/$c.png --mode clay --res 768
}
# 四条 score 命令同 R14a，把路径里的 _p6c_base 换成 _p6c1

# R14e：逐镜对比
uv run python -m tools.lookdev compare scenes/vintage_old_school/renders/_p6c_base scenes/vintage_old_school/renders/_p6c1 --json scenes/vintage_old_school/renders/_p6c1_compare.json
uv run python -m tools.lookdev compare scenes/vintage_old_school/renders/_p6c_base/clay scenes/vintage_old_school/renders/_p6c1/clay --json scenes/vintage_old_school/renders/_p6c1_clay_compare.json
```

**通过标准**：

- R14a / R14d：Blender 命令退出码 0、无 `Traceback`；`renders/lookdev_report.json` 的 `errors`、`none_slots` 为空。8 张白天成片 + 8 张粘土图都在。
- R14b：全部退出码 0；`kit-expand` 预览说已与套件一致；`screen-budget` 报 `under=28`，且列表里**没有** `arch_*` 和 `cor_*`；plan 0 错误 0 警告。
- R14c：8 个 `build.py` 都打印 `[detail] … -> PASS`；审计里 `arch_*` / `cor_*` 没有 `FAIL`（其他资产的 FAIL 照记，属于后续道具 PR）。
- R14d 分数：Cam_01、Cam_04 的 clay 和 lookdev `overall` 都**不低于 R14a 基准 − 0.02**，P0 元素仍然 ok。
- R14e：Cam_05 ~ Cam_08 看不到教室内部，`layout`、`structure` 应 ≥ 0.95；Cam_01 ~ Cam_04 允许变化，但 `layout` ≥ 0.85。
- 画面检查（Cam_01 / Cam_02 / Cam_03 的粘土图和成片）：
  - 西墙 4 扇窗：窗洞内外对齐，看不到外立面的墙皮挡在窗洞里；中间偏北那扇向外推开约 36°，其余关闭；窗框是绿漆（不是棕色）。
  - 两组暖气片在窗下贴墙，不穿墙、不悬空，接一根落地立管和角阀。
  - 走廊：外墙 5 扇窗、隔墙 3 个高气窗和教室门；南端墙的洞口里是原来的双开门，门和洞口之间没有缝也没有重叠；水磨石地面有铜分隔条。
  - 铸铁件（暖气片、窗把手）看起来是哑光漆面，不再发灰发亮。

**失败时**：贴出两份 compare json，以及 FAIL 镜头基准 / 迁移后两张图的 `compare_sheet side-by-side`；不要在渲染机上改清单。

**收尾**：`_p6c_base/` **保留在本机**（后面 P6c-2 ~ P6c-5 都要对比它），但和 `_p6c1/`、compare json、`qa/`、`asset.blend`、`scene_master.blend` 一样都**不要提交**；
用 `git restore scenes/vintage_old_school/renders/` 还原被覆盖的已跟踪成片。回报时在第 7 节模板末尾加一行：

```text
R14：基准 Cam_01 clay=… lookdev=…，Cam_04 clay=… lookdev=…；迁移后 Cam_01 clay=… lookdev=…，Cam_04 clay=… lookdev=…；compare 成片 OK …/8、粘土 OK …/8（低于线的：…）；build PASS …/8；detail FAIL（arch_/cor_）：…；画面问题：…
```

## 19. R15 老校园室外迁到外立面 / 院子 / 街道 / 地形套件（P6c-2，分支 `feat/vintage-exterior-kits`）

> 叠在 P6c-1 上（基分支 `feat/vintage-shell-interior`）。主楼、侧翼楼、北侧附楼改由 `facade` 套件生成，院子（院墙、院门、石板路、花坛、排水篦）用 `yard`，
> 南侧马路用 `street`（只建路面、路缘、人行道和雨水口，不开路灯 / 路桩 / 中线），外围大地用 `terrain`（只铺地面，不散树）。**沿用旧资产 id**（17 个），
> 手放的复制实例删掉了（242 → 171 条手放实例）；`ext_facade_wall_bay_l2`、`ext_brick_foundation_plinth`、`ext_roof_ridge_and_eaves` 已退役（勒脚、檐口由套件墙和屋顶自带）。
> **室外地面整体下降 0.25 m 到 z = −0.30**（楼的 `floor_z` 0.30，教室地面仍在 0），院里、街上 129 个手放道具一起下移；手种的树、远山和远处林带不变，
> 几处街边道具挪了几十厘米避开新路缘。外立面紧贴教室 / 走廊外墙，那 9 扇一层窗只留窗洞、窗扇由室内套件提供（`inner_sash`）。
> 开发机上已过：清单校验、kit-expand 幂等、`lookdev plan --strict`（0 错误 0 警告）、套件资产按机位 tier 的离线细节预算、
> `tests/test_vintage_exterior_kits.py`（15 项）、`tests/test_vintage_shell_kits.py` 和全部 pytest；`screen-budget` 的 under 从 28 降到 21（剩下的全是道具，后面的 PR 处理）。
> 对比基准用 R14a 留在本机的 `_p6c_base/`。完整出图 1–3 小时。

```powershell
# R15a：纯 Python 检查
git switch feat/vintage-exterior-kits
git pull
uv run pytest tests/test_vintage_exterior_kits.py tests/test_vintage_shell_kits.py tests/test_lookdev.py tests/test_material_standards.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json

# R15b：套件构件单独构建 + 全场景细节审计
foreach ($a in "ext_facade_wall_bay_l1","ext_window_green_casement","ext_pitched_roof_main","ext_entrance_portico_canopy","ext_adjacent_school_wing","site_courtyard_terrain","site_perimeter_brick_wall","site_main_iron_gate","site_flowerbed_border","st_bay","land_ground") {
  blender -b --factory-startup --python scenes/vintage_old_school/assets/$a/build.py
}
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r15.json

# R15c：迁移后出图，步骤同 R14d，目录换成 _p6c2
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/vintage_old_school/scene_manifest.json
New-Item -ItemType Directory -Force scenes/vintage_old_school/renders/_p6c2/clay | Out-Null
Copy-Item scenes/vintage_old_school/renders/05_final_cam*.png scenes/vintage_old_school/renders/_p6c2/
$cams = "Cam_01_ClassroomHero","Cam_02_WindowToCourtyard","Cam_03_CorridorTracking","Cam_04_ExteriorFacadeWide","Cam_05_CourtyardOrbit","Cam_06_NeighborhoodStreet","Cam_07_CountyBasinOverview","Cam_08_StreetDetailsCloseup"
foreach ($c in $cams) {
  blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest scenes/vintage_old_school/scene_manifest.json --camera $c --out scenes/vintage_old_school/renders/_p6c2/clay/$c.probe.json --assemble --render scenes/vintage_old_school/renders/_p6c2/clay/$c.png --mode clay --res 768
}
# 四条 score 命令同 R14a，把路径里的 _p6c_base 换成 _p6c2

# R15d：逐镜对比（都对比迁移前基准）
uv run python -m tools.lookdev compare scenes/vintage_old_school/renders/_p6c_base scenes/vintage_old_school/renders/_p6c2 --json scenes/vintage_old_school/renders/_p6c2_compare.json
uv run python -m tools.lookdev compare scenes/vintage_old_school/renders/_p6c_base/clay scenes/vintage_old_school/renders/_p6c2/clay --json scenes/vintage_old_school/renders/_p6c2_clay_compare.json
```

**通过标准**：

- R15a：全部退出码 0；`kit-expand` 预览说已与套件一致；`screen-budget` 报 `under=21`，列表里**没有** `ext_*`（`ext_balcony_railing_l2` 是道具，除外）、`site_*`、`wing_*`、`annex_*`、`yd_*`、`st_*`、`land_*`；plan 0 错误 0 警告；spec-check 0 错误。
- R15b：11 个 `build.py` 都打印 `[detail] … -> PASS`；审计里套件资产没有 `FAIL`（道具的 FAIL 照记）。
- R15c：Blender 命令退出码 0、无 `Traceback`；`lookdev_report.json` 的 `errors`、`none_slots` 为空；8 张成片 + 8 张粘土图都在。
  Cam_01、Cam_04 的 clay 和 lookdev `overall` 都**不低于 R14a 基准 − 0.02**，P0 元素仍然 ok（Cam_04 的 `main_facade` / `windows` / `plinth` / `left_wing` 已改指新 id）。
- R15d：这轮室外整体重建，所有镜头都允许变化，但 `layout` ≥ 0.85；Cam_01 ~ Cam_03（主要是室内）`structure` 应 ≥ 0.90。
- 画面检查（重点 Cam_02、Cam_04、Cam_05、Cam_06、Cam_07 的粘土图和成片）：
  - 主楼西立面：8 开间红砖墙、浅色壁柱、门廊（两根圆柱 + 石材顶棚）、三级台阶；一层窗洞里只有一层窗扇（教室 / 走廊的），没有两层玻璃叠在一起，也看不到墙皮挡窗。
  - 四坡瓦屋顶带檐沟和落水管；侧翼楼、北侧附楼同样是红砖 + 坡屋顶，和主楼风格一致。
  - 院子：四面院墙、南侧铁院门、两条石板路、两个花坛（植物团比较密）、两个排水篦子；草坪 / 道具都**贴地**，没有悬空或埋进地里（地面降了 0.25 m，重点看）。
  - 南侧马路：路面、两侧路缘和人行道连续；行道树、电线杆、推车、小卖部都在路缘外，不压在车道上。
  - Cam_07 远景：大地是草地颜色（不是灰水泥），远山、林带还在，地面边缘看不到断崖。
- **已知风险，出现了请截图回报，不算失败**：
  - 院门上原来的门楣校牌（`site_main_iron_gate` 的 `Sign` / `SignBack` 贴花）随旧院门一起没了，P6c-3 道具 PR 再加回。
  - 门廊旁的木校名牌 `ext_school_nameplate_sign` 没动位置，可能和新门廊柱子有缝或穿插。
  - 北侧附楼和背景公寓 `inst_apt_north_bg` 原来就有重叠；`inst_apt_east_street_north` 有约 2 m 伸进北侧人行道（藏在楼里，镜头里应看不到）。
  - 主楼南半部室内是空的，从某些角度透过窗能看到里面的草坪。

**失败时**：贴出两份 compare json，以及 FAIL 镜头基准 / 迁移后两张图的 `compare_sheet side-by-side`；不要在渲染机上改清单。

**收尾**：`_p6c_base/` 继续**保留在本机**；`_p6c2/`、compare json、`qa/`、`asset.blend`、`scene_master.blend` 都**不要提交**；
用 `git restore scenes/vintage_old_school/renders/` 还原被覆盖的已跟踪成片。回报时在第 7 节模板末尾加一行：

```text
R15：迁移后 Cam_01 clay=… lookdev=…，Cam_04 clay=… lookdev=…（基准见 R14）；compare 成片 OK …/8、粘土 OK …/8（低于线的：…）；build PASS …/11；detail FAIL（套件）：…；贴地 / 穿插问题：…；已知风险出现了哪些：…
```

## 20. R16 老校园走廊 / 外立面 / 院子道具重建（P6c-3，分支 `feat/vintage-props-corridor-yard`）

> 叠在 P6c-2 上（基分支 `feat/vintage-exterior-kits`）。25 个道具改为纯 `craft_kit` 构建（共用 `scenes/vintage_old_school/assets/_craft_prop.py`），
> 全部 `tier: auto`，**沿用旧 id、子物体名、`PIVOT_*` 和材质槽顺序**（`lookdev.json` 按槽序号和子物体名挂材质 / 贴花）：
> 走廊 10 个（楼梯、扶手、尽头双开门、水磨石洗手槽、奖状柜、电铃、挂衣钩、灭火器箱、笼罩灯、候课长椅），
> 外立面 3 个（木校名牌、壁灯、二楼阳台栏杆），院子 12 个（旗杆、车棚、自行车、长椅、公告亭、路灯、篮球架、秋千、水龙头桩、垃圾桶、水泥乒乓台、门卫亭）。
> `prop_corridor_coat_hooks` 加了一把挂着的伞，`height_z` 改为 0.575（挂杆在 z = 1.09）。
> **院门校牌加回来了**：`yard` 套件院门新增 `sign` 参数（门头铁艺拱架 + 校牌框 + 矛尖顶饰），子物体 `site_main_iron_gate_Sign`（朝街，套件局部 +Y）和 `_SignBack`，
> 两条贴花规则恢复；因为套件院门转了 180°，`flip_x` 从 `_SignBack` 改到了 `_Sign`。
> 开发机上已过：清单校验、kit-expand 幂等、`lookdev plan --strict`（0 错误 0 警告）、25 个道具按机位 tier 的离线尺寸 / 原点 / 细节预算、
> `tests/test_vintage_props_corridor_yard.py` 和全部 pytest；`screen-budget` 的 under 从 21 降到 11（剩下的是街道道具和植物，P6c-4 / P6c-5 处理）。
> 对比基准仍用 R14a 留在本机的 `_p6c_base/`。完整出图 1–3 小时。

```powershell
# R16a：纯 Python 检查
git switch feat/vintage-props-corridor-yard
git pull
uv run pytest tests/test_vintage_props_corridor_yard.py tests/test_vintage_exterior_kits.py tests/test_lookdev.py tests/test_env_kits_outdoor.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict

# R16b：26 个资产单独构建 + 全场景细节审计
$props = "arch_staircase_flight","arch_stair_wood_handrail","arch_corridor_exit_double_door","prop_ceramic_wash_trough","prop_trophy_notice_cabinet","prop_vintage_school_bell","prop_corridor_coat_hooks","prop_fire_extinguisher_box","prop_corridor_cage_lamp","prop_corridor_bench_wait","ext_school_nameplate_sign","ext_wall_lantern_vintage","ext_balcony_railing_l2","yard_flagpole_and_flag","yard_bicycle_shed","yard_vintage_bicycle","yard_wooden_bench","yard_notice_kiosk","yard_vintage_lamppost","yard_basketball_hoop","yard_playground_swing","yard_outdoor_faucet_post","yard_trash_bin_vintage","yard_pingpong_table_concrete","yard_guard_booth_small","site_main_iron_gate"
foreach ($a in $props) {
  blender -b --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/assets/$a/build.py
}
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r16.json

# R16c：出图，步骤同 R15c，目录换成 _p6c3
# R16d：逐镜对比，同 R15d，把 _p6c2 换成 _p6c3（仍对比 _p6c_base）
```

**通过标准**：

- R16a：全部退出码 0；`kit-expand` 预览说已与套件一致；`screen-budget` 报 `under=11`，列表里**没有**上面 25 个 id；plan 0 错误 0 警告。
- R16b：26 个 `build.py` 都打印 `[detail] … -> PASS`，无 `Traceback`；`site_main_iron_gate.blend` 里有 `site_main_iron_gate_Sign` 和 `site_main_iron_gate_SignBack` 两个子物体；审计里这 26 个没有 `FAIL`。
- R16c：同 R15c；Cam_01、Cam_04 的 clay 和 lookdev `overall` 都**不低于 R14a 基准 − 0.02**，P0 元素仍然 ok。
- R16d：所有镜头 `layout` ≥ 0.85；Cam_03（走廊）、Cam_05（院子）`structure` 不低于 R15 结果 − 0.03。
- 画面检查（重点 Cam_03、Cam_05、Cam_06 的粘土图和成片）：
  - 走廊：楼梯踏步、扶手栏杆、尽头双开门、洗手槽、奖状柜、电铃、挂衣钩（带伞）、灭火器箱、笼罩灯、长椅都在原位，没有悬空 / 埋墙；挂衣钩贴着墙上挂杆。
  - 院子：旗杆、车棚和自行车、长椅、公告亭、路灯、篮球架、秋千、水龙头桩、垃圾桶、乒乓台、门卫亭都**贴地**（地面在 z = −0.30）。
  - 院门：门头铁艺拱架在门洞正上方，校牌贴花从**街道一侧**读是正字（不是镜像），院内一侧是背面贴花。
- **已知风险，出现了请截图回报，不算失败**：
  - 校牌从街上看是镜像字：把 `lookdev.json` 里 `site_main_iron_gate_Sign` 的 `flip_x` 挪回 `_SignBack`，`lookdev_and_render.py` 的 `flip_x_prefixes` 同步改，回报给开发机，不要在渲染机提交。
  - 木校名牌 `ext_school_nameplate_sign` 仍可能和门廊柱子有缝或穿插（R15 已知）。
  - 门卫亭窗帘槽 `SLOT_CURTAIN_FABRIC` 的材质族是 lookdev 猜的（plan 里是 INFO），颜色可能偏。

**失败时**：贴出两份 compare json，以及 FAIL 镜头基准 / 新图的 `compare_sheet side-by-side`；不要在渲染机上改清单。

**收尾**：同 R15；`_p6c3/`、compare json、`qa/`、`asset.blend`、`scene_master.blend` 都**不要提交**。回报行：

```text
R16：Cam_01 clay=… lookdev=…，Cam_04 clay=… lookdev=…（基准见 R14）；compare 成片 OK …/8、粘土 OK …/8（低于线的：…）；build PASS …/26；detail FAIL：…；院门校牌朝向：正 / 镜像；贴地 / 穿插问题：…；已知风险出现了哪些：…
```

## 21. R17 老校园街道 / 小镇道具重建 + 电线杆拆分（P6c-4，分支 `feat/vintage-props-street`）

> 叠在 P6c-3 上（基分支 `feat/vintage-props-corridor-yard`）。11 个道具改为纯 `craft_kit` 构建（共用 `_craft_prop.py`，新增 `spoked_wheel` 辐条轮），
> 全部 `tier: auto`，**沿用旧 id、子物体名、`PIVOT_FAN_BLADES_STAND` 和材质槽顺序**：
> 小卖部、报刊亭、电话亭、修车摊、宣传栏路牌、蜂窝煤炉一角、落地扇、冰棍推车、三轮板车、教室清洁角，外加电线杆。
> **电线杆拆了**：旧 `env_street_utility_poles` 是一整块 36 m 长、4 根杆带电线的网格，现在是**单根杆**（原点在杆脚），
> 由清单 `instances` 摆出 7 排 × 4 根；电线单独成新资产 `env_street_power_lines_span`（一跨 11 m，4 根垂线 + 绑扎 + 防振锤），每排 3 跨，共 21 跨。
> 新资产已加进 `lookdev.json` 的 `rebuild_assets` 和 `lookdev_and_render.py` 的 `REBUILD_ASSETS`（共 75 个）。
> 尺寸按新几何同步进清单（变化较大的：小卖部 5.8×4.6 → 6.27×5.86，报刊亭 2.95×2.05 → 3.24×2.47，宣传栏进深 0.9 → 1.36，多了杆前的铸铁井盖）。
> 开发机上已过：清单校验、`lookdev plan` 计数、12 个资产按机位 tier 的离线尺寸 / 原点 / 细节预算、
> 杆与线的摆位一致性（每跨两端正好落在两根杆上）、`tests/test_vintage_props_street.py` 和全部 pytest；`screen-budget` 的 under 从 11 降到 7（剩下的是植物和两栋远景楼，P6c-5 处理）。
> 对比基准仍用 `_p6c_base/`。完整出图 1–3 小时。

```powershell
# R17a：纯 Python 检查
git switch feat/vintage-props-street
git pull
uv run pytest tests/test_vintage_props_street.py tests/test_vintage_props_corridor_yard.py tests/test_lookdev.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict

# R17b：12 个资产单独构建 + 全场景细节审计
$props = "env_corner_tuck_shop","env_street_utility_poles","env_street_power_lines_span","env_street_newspaper_kiosk","prop_vintage_standing_fan","prop_street_vendor_pushcart","prop_vintage_cargo_tricycle","env_vintage_payphone_booth","env_street_repair_stall","prop_street_bulletin_signpost","prop_street_coal_stove_set","prop_cleaning_corner_set"
foreach ($a in $props) {
  blender -b --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/assets/$a/build.py
}
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r17.json

# R17c：出图，步骤同 R15c，目录换成 _p6c4
# R17d：逐镜对比，同 R15d，把 _p6c2 换成 _p6c4（仍对比 _p6c_base）
```

**通过标准**：

- R17a：全部退出码 0；`screen-budget` 报 `under=7`，列表里**没有**上面 12 个 id；plan 0 错误 0 警告。
- R17b：12 个 `build.py` 都打印 `[detail] … -> PASS`，无 `Traceback`；`prop_vintage_standing_fan.blend` 里 `_Rotor` 挂在 `PIVOT_FAN_BLADES_STAND` 下；审计里这 12 个没有 `FAIL`。
- R17c：同 R15c；Cam_01、Cam_04 的 clay 和 lookdev `overall` 都**不低于 R14a 基准 − 0.02**，P0 元素仍然 ok。
- R17d：所有镜头 `layout` ≥ 0.85；Cam_06、Cam_08（老街）`structure` 不低于 R16 结果 − 0.03。
- 画面检查（重点 Cam_06、Cam_07、Cam_08 的粘土图和成片）：
  - **电线杆**：每排 4 根杆间距 11 m、都**贴地**、朝向和旧图一致；电线两端正好搭在横担瓷瓶上（没有断头、没有悬在杆外、没有穿过杆身）；路灯朝街（杆的 −Y）。
  - 老街道具：小卖部、报刊亭、电话亭、修车摊、宣传栏、煤炉、推车、三轮车都贴地，彼此和墙不穿插；小卖部和报刊亭变大了，重点看它们和邻近墙 / 路沿有没有穿插。
  - 贴花：小卖部招牌和菜单板、报刊亭招牌、电话亭顶牌、修车摊牌、宣传栏黑板、路名牌、推车牌都在正面，正字。
  - 实用灯：电线杆路灯、修车摊吊灯亮暖光（槽 3 / 槽 6）；煤炉炉口有暖光。
- **已知风险，出现了请截图回报，不算失败**：
  - 宣传栏前的铸铁井盖（新加）若落在路沿或台阶上：回报位置，开发机挪。
  - 电线跨中下垂 0.52 m，若在 Cam_06 里挡住招牌：回报，开发机调垂度。
  - 修车摊面数约 1.3 万，若审计报超出预算上限，回报数值。

**失败时**：贴出两份 compare json，以及 FAIL 镜头基准 / 新图的 `compare_sheet side-by-side`；不要在渲染机上改清单。

**收尾**：同 R15；`_p6c4/`、compare json、`qa/`、`asset.blend`、`scene_master.blend` 都**不要提交**。回报行：

```text
R17：Cam_01 clay=… lookdev=…，Cam_04 clay=… lookdev=…（基准见 R14）；compare 成片 OK …/8、粘土 OK …/8（低于线的：…）；build PASS …/12；detail FAIL：…；电线搭杆：正常 / 问题（…）；贴地 / 穿插问题：…；已知风险出现了哪些：…
```

## 22. R18 老校园植物 / 小院 / 县城地标重建 + 地标拆分（P6c-5，分支 `feat/vintage-foliage-landmarks`）

> 叠在 P6c-4 上（基分支 `feat/vintage-props-street`）。`screen-budget` 剩下的 7 个低于机位 tier 的资产全部改为纯 `craft_kit` 构建，全部 `tier: auto`：
> 围墙柏树、院内绿篱、墙面爬山虎、花坛灌木、草丛（叶片仍是带 alpha 的叶卡），巷子里的红砖瓦房小院（**保留旧的 19 个材质槽顺序**，lookdev 按槽号上色的规则不用改），以及县城地标。
> **地标拆了**：旧 `env_county_landmarks_tower` 是一整块 48 m 宽、三座地标拼在一起的网格，现在只剩**自来水塔**（原 id，原点在塔轴线）；
> 烟囱 + 锅炉房成新资产 `env_county_smokestack_boiler`（原点在烟囱轴线），电视转播铁塔成新资产 `env_county_tv_relay_tower`。
> 三者都按它们在旧网格里的位置摆放（旋转 90°、z = −0.35 不变），`render_demo_clips.py` 的烟从新烟囱顶 `(0, 0, 28.85)` 冒出。
> 新资产已加进 `lookdev.json` 的 `rebuild_assets`、倒角排除列表和 `lookdev_and_render.py`（共 77 个）；水塔槽 4 是远景玻璃，烟囱槽 4 / 5 是瓦和玻璃。
> 尺寸按新几何同步进清单（变化较大的：小院 12×9.4×5.65 → 13.0×10.3×6.9，因为加了门廊、煤棚、晾衣杆和烟囱、天线）。
> 开发机上已过：清单校验、kit-expand、`lookdev plan --strict`（0 错误 0 警告）、9 个资产按机位 tier 的离线尺寸 / 原点 / 细节预算、
> 地标拆分后的摆位（等于旧网格里的位置）、`tests/test_vintage_foliage_landmarks.py` 和全部 pytest；**`screen-budget` 的 under 从 7 降到 0**。
> 对比基准仍用 `_p6c_base/`。完整出图 1–3 小时。

```powershell
# R18a：纯 Python 检查
git switch feat/vintage-foliage-landmarks
git pull
uv run pytest tests/test_vintage_foliage_landmarks.py tests/test_vintage_props_street.py tests/test_lookdev.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool screen-budget scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict

# R18b：9 个资产单独构建 + 全场景细节审计
$assets = "tree_cypress_perimeter","foliage_courtyard_hedge","foliage_climbing_wall_ivy","foliage_flowerbed_shrubs","foliage_grass_tuft_cluster","env_alley_courtyard_house","env_county_landmarks_tower","env_county_smokestack_boiler","env_county_tv_relay_tower"
foreach ($a in $assets) {
  blender -b --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/assets/$a/build.py
}
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r18.json

# R18c：出图，步骤同 R15c，目录换成 _p6c5
# R18d：逐镜对比，同 R15d，把 _p6c2 换成 _p6c5（仍对比 _p6c_base）
```

**通过标准**：

- R18a：全部退出码 0；`screen-budget` 报 **`under=0`**；plan 0 错误 0 警告。
- R18b：9 个 `build.py` 都打印 `[detail] … -> PASS`，无 `Traceback`；审计里这 9 个没有 `FAIL`。
- R18c：同 R15c；Cam_01、Cam_04 的 clay 和 lookdev `overall` 都**不低于 R14a 基准 − 0.02**，P0 元素仍然 ok。
- R18d：所有镜头 `layout` ≥ 0.85；Cam_02、Cam_06、Cam_07、Cam_08 的 `structure` 不低于 R17 结果 − 0.03。
- 画面检查（重点 Cam_01、Cam_02、Cam_06、Cam_07、Cam_08 的粘土图和成片）：
  - **植物**：柏树、绿篱、花坛、草丛的叶片在成片里是镂空叶形（alpha 正常），不是方片；都贴地，不悬空、不陷进花坛沿。
  - **爬山虎**：贴在墙面上（叶片在墙前 0–0.2 m），没有穿进墙里或飘在墙外；藤根落在地上。
  - **地标**（Cam_07 远景）：水塔、烟囱 + 锅炉房、电视铁塔三者分开站，位置和旧图一致，彼此不穿插、都不悬空；烟从烟囱顶冒出（不是从空中或塔身中间）；铁塔红白分段，塔顶警示灯红色。
  - **小院**：红砖墙、瓦屋顶、门廊、对联、晾晒的被子和衣服都在；小院变大了约 1 m，重点看它和巷子两边的墙 / 路沿有没有穿插；门朝巷子（+Y）。
- **已知风险，出现了请截图回报，不算失败**：
  - 小院加大后若压到邻近道具或院墙：回报位置，开发机挪。
  - 爬山虎若和它攀附的墙之间有缝或穿插：回报镜头和位置，开发机调摆放。
  - 铁塔面数约 5.4 万、小院约 6.5 万，若审计报超出预算上限，回报数值。

**失败时**：贴出两份 compare json，以及 FAIL 镜头基准 / 新图的 `compare_sheet side-by-side`；不要在渲染机上改清单。

**收尾**：同 R15；`_p6c5/`、compare json、`qa/`、`asset.blend`、`scene_master.blend` 都**不要提交**。回报行：

```text
R18：Cam_01 clay=… lookdev=…，Cam_04 clay=… lookdev=…（基准见 R14）；compare 成片 OK …/8、粘土 OK …/8（低于线的：…）；build PASS …/9；detail FAIL：…；screen-budget under=…；地标位置 / 烟：正常 / 问题（…）；植物 alpha：正常 / 问题（…）；贴地 / 穿插问题：…；已知风险出现了哪些：…
```

## 23. R19 老校园 6 个机位补 shot_spec + 3 张街景参考图（分支 `feat/vintage-shot-specs`）

> 叠在 P6c-5 上（基分支 `feat/vintage-foliage-landmarks`），先做完 R18 再做 R19。复刻闭环原来只覆盖 Cam_01、Cam_04，现在补齐：
> - **Cam_02 / Cam_03 / Cam_05**：开发机已对照参考图 02 / 03 / 05 手工审定 shot_spec，写进清单（每个 12–13 个元素、4–5 个 P0、灯光目标）。
>   `spec-check` 0 错误 0 设计缺口；`preflight` 从 blockout 到 light 各阶段 0 错误。R19 第一次给它们跑 `replicate run`，记下基线分。
>   注意 Cam_05：参考图是人眼高度平视，当前机位高 9.2 m 俯视，**第一轮 layout 分低是预期的**，开发机看了结果再调机位。
> - **Cam_06 / Cam_07 / Cam_08**：还没有参考图，所以 shot_spec 只放草稿 `replication/<相机>.shot_spec.draft.json`（已按镜头主题审定优先级和工艺清单）。
>   R19 先从这 3 个机位各渲一张粘土布局图，再用它做改图输入生成参考图（任务单 `refs/shot_refs_jobs.json`，3 次接口调用，1536×1024，quality high，
>   input_fidelity high），这样参考图的构图和我们的 3D 布局对得上。生图用你自己的 API Key，**只写在本机 `.env` 里，不要提交，不要贴进回报**。
> 开发机上已过：清单校验、`spec-check`、`preflight`、任务单解析、`tests/test_vintage_shot_specs.py`（12 项）和全部 pytest。粘土图 + 3 个机位 `run` 约 30–60 分钟。

```powershell
# R19a：纯 Python 检查
git switch feat/vintage-shot-specs
git pull
uv run pytest tests/test_vintage_shot_specs.py tests/test_replication_loop.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json

# R19b：Cam_02 / 03 / 05 第一轮复刻（blockout 阶段，粘土）
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_02_WindowToCourtyard --note "R19 first baseline"
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_03_CorridorTracking --note "R19 first baseline"
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_05_CourtyardOrbit --note "R19 first baseline"
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json

# R19c：Cam_06 / 07 / 08 粘土布局图（1536 宽，生图的构图输入）+ 探针
New-Item -ItemType Directory -Force scenes/vintage_old_school/refs/_layout | Out-Null
foreach ($c in "Cam_06_NeighborhoodStreet","Cam_07_CountyBasinOverview","Cam_08_StreetDetailsCloseup") {
  blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest scenes/vintage_old_school/scene_manifest.json --camera $c --out scenes/vintage_old_school/refs/_layout/$c.probe.json --assemble --render scenes/vintage_old_school/refs/_layout/${c}_clay.png --mode clay --res 1536
}

# R19d：生成 3 张参考图（先确认 .env 里有 OPENAI_API_KEY；单并发，失败重跑同一命令，已出的图命中缓存不重复计费）
uv run python -m tools.batch_image_gen run scenes/vintage_old_school/refs/shot_refs_jobs.json --workers 1
Get-ChildItem scenes/vintage_old_school/refs/09_*.png, scenes/vintage_old_school/refs/10_*.png, scenes/vintage_old_school/refs/11_*.png | Select-Object Name, Length
```

**通过标准**：

- R19a：全部退出码 0；`spec-check` 报 `errors=0 design_gaps=0`（只允许 3 条 `NO_CAMERA_MATCH` 警告）。
- R19b：3 个机位都跑完、没有 `Traceback`，各自在 `replication/<相机>.ledger.jsonl` 里多一行。**分数不设门槛**，这是第一轮基线；记下 `overall` 和各分项，以及报告里排前 3 的修复项。
  目视粘土图：Cam_02 要能看到窗框和窗外；Cam_03 要是走廊纵深；Cam_05 只要场景在画面里就行（机位高度问题已知）。
- R19c：3 张 `_clay.png` 和 3 个 `.probe.json` 都生成，图片宽 1536。目视：Cam_06 是校门外街道，Cam_07 是县城鸟瞰（三座地标可见），Cam_08 是街边道具近景。
  如果某张粘土图里几乎什么都没有（机位对着空地或穿进墙里），**先不要生图**，回报给开发机调机位。
- R19d：`refs/` 下出现 `09_neighborhood_street.png`、`10_county_basin_overview.png`、`11_street_details_closeup.png`，都是 1536×1024。逐张目视：
  - 构图和对应粘土图一致（楼、杆、树、道具大致在同样位置），没有多出 3D 里没有的大件（比如高楼、桥、河）；
  - 不能有人、车流、可读文字或水印。
  哪张明显不对，记下来，**不要自己改提示词重刷**，回报给开发机处理。

**收尾**：

- **要提交**（按路径逐个 `git add`，提交到 `feat/vintage-shot-specs` 并推送）：
  - 3 张参考图 `refs/09_*.png`、`refs/10_*.png`、`refs/11_*.png`；
  - 3 张布局图和探针 `refs/_layout/*_clay.png`、`refs/_layout/*.probe.json`（开发机要用探针收紧草稿里的元素框）；
  - `replication/Cam_02_*.ledger.jsonl`、`Cam_03_*`、`Cam_05_*` 的台账（只含相对路径）。
- **不要提交**：`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`。
- 回报行：

```text
R19：基线 通过/失败；Cam_02 overall=… Cam_03 overall=… Cam_05 overall=…（各自前 3 修复项：…）；布局图 3/3（有问题的：…）；生图 3/3（不对的：…）
```

开发机拿到参考图后：给 Cam_06/07/08 设 `reference_image`，按新图收紧草稿元素框，`replicate init --camera <相机> --write` 写进清单，下一轮再跑它们的 `replicate run`。

## 24. R20 老校园机位对齐：Cam_02 / 03 / 05 解算 + 走廊挪门、楼体北扩 4.8 m（分支 `feat/vintage-camera-align`）

> 叠在 R19 上（基分支 `feat/vintage-shot-specs`，已含 R19 结果）。R19 基线 Cam_02 0.251、Cam_03 0.416、Cam_05 0.226，主要扣在机位。这一轮：
> - **Cam_05**：按参考图 05 的 4 个标注点解算机位（32 mm，人眼高 1.25 m），残差约 26 px（参考图不是严格透视，已知）。
>   太阳改为画面后方偏右的半逆光（`sun_rotation_override_deg` 305.7 → 198.7），`plan-lighting` 判为 back 45°。
> - **Cam_02**：按开着的窗扇解算（35 mm，站在第 2、3 列课桌之间），残差 5.6 px。从这个机位看出去，院里实际是右侧红砖翼楼、正前方法桐、
>   左侧公告亭和车棚，和参考图 02 不一致，所以**新增一张参考图 `refs/02b_window_to_courtyard_scene.png`**：
>   用 Cam_02 粘土图做构图，参考图 02 做风格，1 次接口调用。**不覆盖 02**；生成后开发机看过再把 Cam_02 的 `reference_image` 切到 02b。
> - **Cam_03**：参考图 03 是门在近处、楼梯在约 12 m 外的长走廊，原来的走廊只有 12 m，门在楼梯旁边。所以做了较大的改动：
>   - 教室门从 y = 3.6 挪到 y = −3.6（和那扇高窗对调）；
>   - 走廊、外立面、屋顶、二层栏杆向北延长 4.8 m（多 2 个 2.4 m 开间，楼体北端 y 7.6 → 12.4）。原有窗洞和入口的世界坐标不变，只多出北端新窗；
>   - 楼梯和扶手移到新的北端（y 5.65 → 10.45）。左墙从门往里依次是电铃、奖状柜、洗手槽（洗手槽从外墙挪到内墙），挂衣钩让到 y 2.4，候课长椅挪到对面外墙下（y −0.5 → 2.4，否则离 13 mm 机位太近会升成 hero 级）；
>   - 走廊北段加一盏笼罩灯（实例 `inst_cor_cage_lamp_n` + 灯光 `Practical_Corridor_CageLamp_N`）。楼梯灯、奖状柜辉光跟着各自的物体移动；
>   - 机位按 6 个标注点解算：13 mm，相机贴外墙内侧（x = 5.65），残差 8.7 px。参考图里相机离左墙约 2.1–2.4 m，比走廊净宽还大，
>     所以只能用很广的镜头把相机留在走廊里，这是有意为之。
> - **Cam_04 会变**：楼体北端在画面左侧从 u≈0.19 推到 u≈0.11，左侧翼楼被挡住一部分，这是用户已接受的代价。Cam_04 这轮的分数只做记录。
> 开发机上已过的检查（**都不是 Blender 验证**）：清单校验、`kit-expand` 幂等（9 个套件 build.py 重写，地形平台跟着楼体加长）、`spec-check` 0 错误 0 警告、
> `plan-lighting`、`match-camera` 复现 3 个机位、`tests/test_vintage_shot_specs.py`（18 项）和全部 pytest。资产重建 + 4 个机位 run 约 40–80 分钟。

```powershell
# R20a：纯 Python 检查
git switch feat/vintage-camera-align
git pull
uv run pytest tests/test_vintage_shot_specs.py tests/test_replication_loop.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.scene_qa plan-lighting scenes/vintage_old_school/scene_manifest.json
foreach ($c in "Cam_02_WindowToCourtyard","Cam_03_CorridorTracking","Cam_05_CourtyardOrbit") {
  uv run python -m tools.replicate match-camera scenes/vintage_old_school/scene_manifest.json --camera $c
}

# R20b：改了尺寸的 10 个资产重建（9 个套件生成 + 手写的二层栏杆 16.8 m）+ 全场景细节审计
$rebuild = "arch_corridor_ceiling_slab","arch_corridor_floor_terrazzo","arch_corridor_outer_window_wall","arch_corridor_transom_wall","ext_facade_east_l2_wall","ext_facade_wall_bay_l1","ext_gutter_long","ext_pitched_roof_main","land_ground","ext_balcony_railing_l2"
foreach ($a in $rebuild) {
  blender -b --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/assets/$a/build.py
}
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_r20.json

# R20c：Cam_02 粘土布局图 + 探针，再生成参考图 02b（只有 02b 是新调用；09–11 命中缓存，不重复计费）
blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest scenes/vintage_old_school/scene_manifest.json --camera Cam_02_WindowToCourtyard --out scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard.probe.json --assemble --render scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard_clay.png --mode clay --res 1536
uv run python -m tools.batch_image_gen run scenes/vintage_old_school/refs/shot_refs_jobs.json --workers 1
Get-ChildItem scenes/vintage_old_school/refs/02b_*.png | Select-Object Name, Length

# R20d：Cam_03 / 04 / 05 复刻打分（Cam_02 等切到 02b 后下一轮再打分）
foreach ($c in "Cam_03_CorridorTracking","Cam_04_ExteriorFacadeWide","Cam_05_CourtyardOrbit") {
  uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera $c --note "R20 camera align + corridor re-layout"
}
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json
```

**通过标准**：

- R20a：全部退出码 0；`kit-expand` 预览说已与套件一致；`spec-check` 报 `errors=0 design_gaps=0`，没有 `NO_CAMERA_MATCH`；
  `plan-lighting` 没有 `FLAT_FRONT_LIGHT` 错误；3 个 `match-camera` 预览的机位和清单一致（Cam_05 会有残差 > 12 px 的警告，已知）。
- R20b：10 个 `build.py` 都打印 `[detail] … -> PASS`，无 `Traceback`；审计里这 10 个没有 `FAIL`。
- R20c：`_clay.png` 宽 1536，能看到窗框、两扇开着的窗扇、窗外右侧翼楼和正前方的树；如果粘土图里窗口被墙或窗帘挡住，**先不要生图**，回报开发机。
  `refs/02b_window_to_courtyard_scene.png` 为 1536×1024，构图和粘土图一致（窗框位置、右侧红砖翼楼、树），风格接近 02，没有人、可读文字或水印。
  不对的话记下来，**不要自己改提示词重刷**。
- R20d：3 个机位都跑完、没有 `Traceback`，台账各多一行。目标：Cam_03 `overall` 高于 R19 的 0.416，Cam_05 高于 0.226；Cam_04 只记录（楼体变长，预计略降）。
- 画面检查（Cam_03、Cam_04、Cam_05 粘土图）：
  - Cam_03：近处左侧是教室门，往里依次是电铃（门右上方）、奖状柜、白瓷洗手槽，尽头是上行楼梯；两盏笼罩灯在天花上；
    相机没有穿进外墙（画面不应整片黑或被墙面挡住）；
  - 走廊北段：楼梯靠在楼体北端墙上，不悬空、不穿出外墙；二层栏杆通长到北端；
  - 外观：北扩后的屋顶、檐沟、落水管、转角柱连续，北端新窗正常；楼体西侧和翼楼之间约 0.8 m 的窄缝里没有穿插。
- **已知风险，出现了请截图回报，不算失败**：
  - 楼体北扩那一段（教室以北）室内是空的，从 Cam_04 / Cam_05 透过新窗可能看到空房间；
  - 13 mm 广角在 Cam_03 两侧会有明显拉伸；
  - Cam_05 残差约 26 px，`layout` 可能仍偏低。

**失败时**：贴出失败机位的 `replication/<相机>/` 报告和粘土图；不要在渲染机上改清单。

**收尾**：

- **要提交**（按路径逐个 `git add`，提交到 `feat/vintage-camera-align` 并推送）：
  - `refs/02b_window_to_courtyard_scene.png`；
  - `refs/_layout/Cam_02_WindowToCourtyard_clay.png` 和 `.probe.json`；
  - `replication/Cam_03_*`、`Cam_04_*`、`Cam_05_*` 的台账（只含相对路径）。
- **不要提交**：`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`。
- 回报行：

```text
R20：检查 通过/失败；build PASS …/10；Cam_03 overall=…（R19 0.416）Cam_04 overall=… Cam_05 overall=…（R19 0.226）（各自前 3 修复项：…）；02b 生图 OK/不对（…）；穿墙 / 悬空 / 空房间问题：…
```

开发机拿到结果后：看过 02b，把 Cam_02 的 `reference_image` 切过去，按新图重审 Cam_02 的元素框，再跑 Cam_02。

## 25. R21 老校园 Cam_02 重做：窗扇向内开 85°、22 mm 广角解算、窗帘 A/B（分支 `feat/vintage-camera-align`）

> 接 R20c 的回报：粘土图里看不到翼楼和法桐，所以**02b 没有生成**。开发机查到 4 个原因，这一轮的改法：
> - **窗扇**：参考图 02 里两扇窗是向屋里开的，原来是向外推 36°。现在西墙 y = 1.2 那扇窗改成 `open_deg: 85, swing: "in"`，
>   构件名 `sash_1740x1740_o36` → `sash_1740x1740_i85`（`kit-expand` 已重写 `arch_casement_window_sash_open`、`arch_wall_window_bay_frame` 两个 build.py）。
> - **机位**：原来 35 mm 加上所有标注点都在窗台一个平面里，解算没法区分相机远近和焦距，结果把相机推到离窗 3.7 m，
>   翼楼被右侧窗框挡住，公告亭和车棚被左侧墙垛挡住。现在固定 22 mm，用 4 个窗扇底角重新解算：
>   相机在 (−1.44, 1.04, 1.16)，离窗约 2 m，残差 19.5 px（参考图是 AI 生成的，和模型的几何关系本来就对不上；
>   02b 用粘土图定构图，所以接受这个残差，`--write --force` 写入）。
>   开发机投影预测：窗洞 u 0.30–0.86，法桐 A 树干 u≈0.50，翼楼 u 0.73–0.87，法桐 B、公告亭、车棚贴着左侧窗框（u≈0.28–0.32，可能只露一部分）。
> - **窗帘**：这扇窗本身挂着窗帘 `ovr_curtain_north`（y = 1.2），每片向窗洞里伸进约 0.46 m，新机位下右片正好挡住翼楼；
>   而且窗扇向内开 85° 后，左扇会扫过左片窗帘（开发机按尺寸算是穿插的）。往两边挪都会撞到邻窗的窗帘杆。
>   **这扇窗的窗帘留不留由这一轮的检查决定**：A 原样渲染，B 用探针新加的 `--hide ovr_curtain_north` 去掉这一个实例（只在探针里去掉，清单不变）。
> - **路径**：探针 JSON 里的 `exposure.target_source` 原来是渲染机的绝对路径，现在写成仓库内相对路径。
> - 旗杆在 (−5.6, −14.9)，在窗的南边很远，**向西看的 Cam_02 怎么都拍不到**；参考图 02 里的旗杆不算缺失项。
> 开发机上已过的检查（**都不是 Blender 验证**）：清单校验、`kit-expand` 幂等、`spec-check`、`plan-lighting`、`match-camera` 复现、全部 pytest（含窗扇向内开的新测试）。

```powershell
# R21a：纯 Python 检查
git switch feat/vintage-camera-align
git pull
uv run pytest tests/test_vintage_shell_kits.py tests/test_lookdev.py tests/test_vintage_shot_specs.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate match-camera scenes/vintage_old_school/scene_manifest.json --camera Cam_02_WindowToCourtyard

# R21b：重建窗扇和窗墙
foreach ($a in "arch_casement_window_sash_open","arch_wall_window_bay_frame") {
  blender -b --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/assets/$a/build.py
}

# R21c：Cam_02 粘土图 + 探针，A（原样）/ B（去掉这扇窗的窗帘）
$m = "scenes/vintage_old_school/scene_manifest.json"
$L = "scenes/vintage_old_school/refs/_layout"
blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest $m --camera Cam_02_WindowToCourtyard --out $L/Cam_02_WindowToCourtyard.probe.json --assemble --render $L/Cam_02_WindowToCourtyard_clay.png --mode clay --res 1536
blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest $m --camera Cam_02_WindowToCourtyard --out $L/Cam_02_WindowToCourtyard_nocurtain.probe.json --assemble --render $L/Cam_02_WindowToCourtyard_nocurtain_clay.png --mode clay --res 1536 --hide ovr_curtain_north
uv run python -m tools.compare_sheet side-by-side $L/Cam_02_WindowToCourtyard_clay.png $L/Cam_02_WindowToCourtyard_nocurtain_clay.png scenes/vintage_old_school/qa/r21_cam02_ab.png
uv run python -m tools.compare_sheet roi-zoom $L/Cam_02_WindowToCourtyard_clay.png $L/Cam_02_WindowToCourtyard_nocurtain_clay.png scenes/vintage_old_school/qa/r21_cam02_ab_roi2x.png --zoom 2.0
foreach ($f in "Cam_02_WindowToCourtyard","Cam_02_WindowToCourtyard_nocurtain") {
  uv run python -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); a=d['assets']; print(sys.argv[1], 'sky', d['sky_fraction'], 'hidden', d['assembly'].get('hidden'), 'target_source', d.get('render',{}).get('exposure',{}).get('target_source')); [print(' ', k, a.get(k,{}).get('visible_fraction',0)) for k in ('ext_adjacent_school_wing','tree_sycamore_hero_a','tree_sycamore_hero_b','yard_notice_kiosk','yard_bicycle_shed','furn_curtain_rod_sheer','arch_casement_window_sash_open')]" "$L/$f.probe.json"
}

# R21d：已被 R22 取代，不要跑。Cam_02 改为在 R22 里出 6 张候选，由用户选定（见第 26 节）
# 原命令（保留作记录）：只有 A 通过时才生图（02b 用的是 A 的粘土图；09–11 命中缓存不重复计费）
uv run python -m tools.batch_image_gen run scenes/vintage_old_school/refs/shot_refs_jobs.json --workers 1
```

**判定（窗帘留不留）**：

- 一张粘土图算**通过**，要同时满足：
  1. 两扇窗扇都向屋里开着，窗洞里能看到右侧红砖翼楼（探针 `ext_adjacent_school_wing` 的 `visible_fraction` > 0.01）和正前方法桐的树干、树冠（`tree_sycamore_hero_a` > 0.01）；
  2. 窗扇和窗帘没有互相穿插（看 2× 放大图里左扇和左片窗帘交界处）；
  3. 相机没有穿墙，画面不是整片墙面或整片黑。
- **A 通过** → 保留窗帘。**不跑 R21d**，直接做 R22（第 26 节），Cam_02 的目标图在 R22 里生成。
- **A 不通过、B 通过** → **不要生图**，回报开发机。开发机去掉或改掉这扇窗的窗帘后，下一轮再生成 02b（02b 必须和清单一致）。
- **A、B 都不通过** → 不要生图，回报两张粘土图和两份探针数据。
- 开发机预测：A 大概率因为第 2 条（穿插）或翼楼被挡不通过，B 应该通过。预测不算数，以渲染结果为准。
- 法桐 B、公告亭、车棚只露一部分或看不到都**不算失败**，只记录。旗杆看不到也不算失败（见上）。
- 探针 JSON 里的 `target_source` 必须是 `scenes/vintage_old_school/refs/…` 这样的相对路径或纯文件名，不能有盘符。
- Cam_01 也会看到这扇窗：窗扇改成向内开以后，Cam_01 里这扇窗的样子会变。这一轮不打分，下一轮复刻再看。

**收尾**：

- **要提交**（按路径逐个 `git add`，提交到 `feat/vintage-camera-align` 并推送）：
  - `refs/_layout/Cam_02_WindowToCourtyard_clay.png`、`.probe.json`，以及 `_nocurtain_clay.png`、`_nocurtain.probe.json`；
  - A 通过时再加 `refs/02b_window_to_courtyard_scene.png`。
- **不要提交**：`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`（A/B 对比图贴在回报里即可）。
- 回报行：

```text
R21：检查 通过/失败；build PASS …/2；A：翼楼 vf=… 法桐 vf=… 窗帘 vf=… 穿插 有/无 → 通过/不通过；B：翼楼 vf=… 法桐 vf=… → 通过/不通过；02b 生图 OK/未生成/不对（…）；target_source=…
```

## 26. R22 质量优先 Q1：12 个机位的粘土目标图候选（分支 `feat/image-candidates`）

> 2026-12-08 起**不再限制生图数量，一切以最终质量为准**。最终成片仍是纯 3D 渲染，生图只用来做打分目标和建模参考。这一轮给所有场景的 12 个机位各生成一张新的打分目标：
> - 每个机位先渲一张**粘土图**定构图。目标图的相机、地平线和每个物体的位置都跟粘土图走，所以和我们的 3D 场景对得上。
> - 旧参考图只当**风格锚点**（色调、材质、光感），不再拿来比构图。
> - 每个机位出 **6 张候选**，由 `replicate candidates` 自动初筛：画幅不符、还是灰色粘土、发糊的直接淘汰，剩下的按和粘土图的结构吻合度排序，保留前一半，拼成一张对比卡。
> - **用户只看对比卡，从中选一张**。选图和写回清单（`pick-ref`）在开发机上做，渲染机不用选。
> 机位清单：
> - `vintage_old_school` 8 个：Cam_01–08。R21 判定 A 不通过时，这一轮去掉 Cam_02。
>   所有机位都重渲粘土图：切到本分支后，仓库里的 Cam_02 粘土图会回到 R21 之前的旧版；Cam_06/07/08 是 R19 渲的，之后 #71 改了楼体和走廊。
> - `demo_cozy_corner_v4` 1 个：Cam_01_Kiosk。
> - `hillside_approach` 3 个：Cam_01–03。这个场景的风格图（R13 生成的 `refs/00_master_concept.png` 和 `refs/01–03_*.png`）**没有提交进仓库**。渲染机上有就直接用；没有就先跑 R22c 补出来（4 次调用，提示词是 P6b 定稿的）。
> 提示词：
> - Cam_02/06/07/08 自动沿用 02b/09/10/11 的手写提示词，连同它们各自的风格图。
> - 其余 8 个机位用清单拼的模板：画风、时段、`shot_spec` 摘要、P0/P1 元素、灯光目标，外加「不增删物体、无人、无文字、无水印」。
> 调用量：最多 12 × 6 = 72 次，hillside 补风格图再加 4 次。每张候选独立缓存，中断后重跑同一条命令只补缺的，已出的不重复计费。
> 开发机上已过：`tests/test_ref_targets.py`（24 项）、全部 pytest（800 项）、3 个场景清单校验、vintage 的 `target-jobs` 干跑（4 个有粘土图的机位 → 24 次）和 `batch_image_gen --dry-run` 加载。
> **没有在 Blender 里验证过**：探针此前只在老校园上跑过，cozy_v4 和 hillside 是第一次用它渲粘土图。
> 前置：R21a–c 已做完并有判定。粘土图约 30–60 分钟，生图约 1–2 小时（单并发）。

```powershell
# R22a：纯 Python 检查
git switch feat/image-candidates
git pull
uv run pytest tests/test_ref_targets.py tests/test_vintage_shot_specs.py -q
foreach ($s in "vintage_old_school","demo_cozy_corner_v4","hillside_approach") {
  uv run python -m tools.manifest_tool validate scenes/$s/scene_manifest.json
}

# 机位清单（R21 判定 A 不通过时，删掉 Cam_02 那一行）
$cams = @(
  "vintage_old_school|Cam_01_ClassroomHero",
  "vintage_old_school|Cam_02_WindowToCourtyard",
  "vintage_old_school|Cam_03_CorridorTracking",
  "vintage_old_school|Cam_04_ExteriorFacadeWide",
  "vintage_old_school|Cam_05_CourtyardOrbit",
  "vintage_old_school|Cam_06_NeighborhoodStreet",
  "vintage_old_school|Cam_07_CountyBasinOverview",
  "vintage_old_school|Cam_08_StreetDetailsCloseup",
  "demo_cozy_corner_v4|Cam_01_Kiosk",
  "hillside_approach|Cam_01_StairsUp",
  "hillside_approach|Cam_02_LandingDown",
  "hillside_approach|Cam_03_Overview"
)

# R22b：粘土图 + 探针（1536 宽），12 个机位全部重渲
foreach ($j in $cams) {
  $s, $c = $j.Split("|")
  $m = "scenes/$s/scene_manifest.json"
  $L = "scenes/$s/refs/_layout"
  New-Item -ItemType Directory -Force $L | Out-Null
  blender -b --factory-startup --python tools/blender_shot_probe.py -- --manifest $m --camera $c --out $L/$c.probe.json --assemble --render $L/${c}_clay.png --mode clay --res 1536
  if ($LASTEXITCODE -ne 0) { Write-Host "PROBE FAILED: $s $c" }
}

# R22c：hillside 风格图，只在缺图时跑（先确认 .env 里有 OPENAI_API_KEY）
Get-ChildItem scenes/hillside_approach/refs/*.png -ErrorAction SilentlyContinue | Select-Object Name, Length
uv run python -m tools.batch_image_gen run scenes/hillside_approach/refs/visual_bible_jobs.json --workers 1

# 注意（2026-12-12，#88）：hillside 三个机位已按参考图反求改了位置，refs/_layout 下旧粘土图作废；
# 若 R22b 在 #88 合并前跑过，先对 hillside 三个机位重跑上面的粘土图命令，再做 R22d
# R22d：起草目标任务单（先干跑看汇总，再 --write），然后生图
foreach ($s in "vintage_old_school","demo_cozy_corner_v4","hillside_approach") {
  $m = "scenes/$s/scene_manifest.json"
  uv run python -m tools.replicate target-jobs $m
  uv run python -m tools.replicate target-jobs $m --write
  uv run python -m tools.batch_image_gen run scenes/$s/refs/target_jobs.json --dry-run
}
foreach ($s in "vintage_old_school","demo_cozy_corner_v4","hillside_approach") {
  uv run python -m tools.batch_image_gen run scenes/$s/refs/target_jobs.json --workers 1
}

# R22e：自动初筛 + 对比卡（每个机位一张 refs/targets/_review/<机位>__t1_candidates.png）
foreach ($j in $cams) {
  $s, $c = $j.Split("|")
  uv run python -m tools.replicate candidates scenes/$s/scene_manifest.json --camera $c
}
```

**通过标准**：

- R22a：全部退出码 0。
- R22b：12 张 `_clay.png` 和 12 个 `.probe.json` 都生成，没有 `PROBE FAILED`，图片宽 1536。逐张目视：
  - 画面是这个机位该拍的东西：教室、窗外、走廊、外立面、院子、街道、县城鸟瞰、街边道具、茶亭、上台阶、平台回望、山脚全景；
  - 相机没有穿墙，画面不是整片墙、整片黑或整片天空。
  - 哪张不对，**这个机位就不要生图**：从 `$cams` 里删掉它再跑 R22d/R22e，并在回报里写明是哪张、怎么不对。
- R22c：缺图时补齐 `00_master_concept.png`、`01_stairs_up.png`、`02_landing_down.png`、`03_overview.png`，都是 1536×1024。
- R22d：
  - 干跑汇总里，每个要出图的机位都是 `variants=6`，`style=` 后面不能是 `-`。是 `-` 说明风格图不在磁盘上，先回到 R22c 补图，**不要在没有风格图的情况下生图**。
  - `[skip] clay frame missing` 的机位要和 R22b 里删掉的机位一致。
  - 生图失败或中断就重跑同一条命令，已出的命中缓存，不重复计费。
- R22e：每个机位打印 `kept [...]`，退出码 0。退出码 1 表示 6 张全被淘汰：记下 `rejected` 的原因，**不要改提示词重刷**，回报给开发机。
  打开每张对比卡大致看一眼：保留的候选构图要和左上角的粘土图一致，不能多出 3D 里没有的大件（高楼、桥、河、车），不能有人或可读文字。**不用选图**，选图由用户在开发机上做。

**收尾**：

- **要提交**（提交到 `feat/image-candidates` 并推送）：
  - 3 个任务单 `scenes/*/refs/target_jobs.json`；
  - 12 张粘土图和 12 个探针 `refs/_layout/<机位>_clay.png`、`.probe.json`；
  - 对比卡、初筛 JSON，以及**只**保留下来的候选（被淘汰的不提交）。用下面这段按初筛 JSON 逐个加：

```powershell
Get-ChildItem scenes/*/refs/targets/_review/*_prescreen.json | ForEach-Object {
  $d = Get-Content $_.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
  $scene = $_.Directory.Parent.Parent.Parent.FullName
  git add $_.FullName (Join-Path $scene $d.sheet)
  foreach ($r in $d.candidates) { if ($d.kept -contains $r.variant) { git add (Join-Path $scene $r.path) } }
}
git status --short
```

  - R22c 补了图的话，再加 `scenes/hillside_approach/refs/` 下那 4 张 png。
- **不要提交**：`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`、被淘汰的候选。
- 回报行（每个机位一段）：

```text
R22：检查 通过/失败；粘土图 …/12（不对的：…）；hillside 风格图 已有/补生成 4 张；生图 …/… 张；
  <机位>：kept=[…] 第 1 名 v… struct=… ｜ 淘汰 v…(GREY/BLURRY/ASPECT) ｜ 目视问题：…
```

开发机拿到对比卡后，逐个场景发给用户选。选定后在开发机上：
- `replicate pick-ref --camera <机位> --variant <N>`；
- 在新目标图上复核元素框，并设 `shot_spec.regions_reviewed_for`；
- 没有 `shot_spec` 的机位（Cam_06/07/08、hillside 三个）用 `replicate init` 按新目标图起草 `shot_spec`。
之后进入 Q2（单个资产的细节参考图）。

## 27. R24 D7 全机位：EEVEE 预览与 Cycles 分数差标定（分支 `feat/twelve-cameras`）

D6 / D7 之后，所有迭代都在 Mac 上用 EEVEE 预览跑，渲染机只做 Cycles 终审。R24 要回答的问题是：**同一个提交、同一个机位，EEVEE 预览和 Cycles 成片打出来的分数差多少？** 计划里的容差是 ±0.05。差得更多，就说明 Mac 上的过线判定不可信，需要调整预览设置或线。

前提：分支 `feat/twelve-cameras` 已拉取并 `uv sync --extra dev`；R22 已跑完（12 个机位的目标图已选定）更好，没跑完也可以先测。

- **R24a 看板**：

```powershell
uv run python -m tools.replicate board scenes/vintage_old_school/scene_manifest.json scenes/demo_cozy_corner_v4/scene_manifest.json scenes/hillside_approach/scene_manifest.json --md qa/board_r24.md
```

  回报 `qa/board_r24.md` 的内容（这个文件不提交）。

- **R24b 同一机位，两种渲染**：从看板里有台账的机位中任选 3 个，至少包括 1 个室内机位（如 Cam_01）和 1 个街景机位（如 Cam_06）。每个机位：
  1. EEVEE 预览：`uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera <机位> --stage material --force --skip-preflight --note "R24 EEVEE preview"`（不传 `--blend`，即走 preview 模式；记下打印的 iter 目录）；
  2. Cycles：先按 R6 的方式用 `lookdev_and_render.py` 出该机位成片，再 `uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera <机位> --render <成片.png> --probe <上一步 iter 目录>/probe.json --stage material --force --note "R24 Cycles"`（同一个探针，元素检查和裁切比对才可比）；
  3. 记下两轮各自的 overall、structure、detail、color 和 `element_match`。

- **判定**：
  - 每个机位 |overall(EEVEE) − overall(Cycles)| ≤ 0.05 记为通过，否则记为偏差，并回报差得最多的分项；
  - 对比两轮的 `element_crops.png`，看 EEVEE 预览是否有明显的材质缺失（粉色、全黑）或透明问题（玻璃、叶片）。

- **要提交**：这 6 轮的台账行（`scenes/*/replication/*.ledger.jsonl`）。
- **不要提交**：`qa/`、`renders/`、`.env`、`asset.blend`。

- 回报行：

```text
R24：看板 …/12 可跑；<机位>：EEVEE overall=… / Cycles overall=… Δ=…（structure Δ… detail Δ… color Δ…）通过/偏差；预览材质问题：无/…
```

## 28. R25 D5 光影：补光默认关、云天空、粘土天光、调色求解（分支 `feat/lighting-sky-tone-solver`）

> 用户反馈：光影发平，场景像粗糙的方块世界。开发机查到 4 个原因，本轮一起改：
> - 4 块反光板叠在 8 次漫反射反弹之上，阴影被抬了两次；
> - 32 盏实用灯白天也开着；
> - 粘土图用均匀天光罩，太阳又被挡住，背阴的粘土像蒙了一层雾；
> - 自动测光只对中间调。
> 改动：
> - 反光板默认关，机位要用必须在 `shot_spec` 里写名字和理由；
> - 实用灯白天自动关；
> - 天空加程序云；粘土图换成有方向的天光 + 按天光照度标定的 SUN 灯，并打开 EEVEE 光追；
> - 雾只在机位要求空气透视时才有；
> - 树影改用真树几何（找不到树时退回叶片卡）；
> - 新增多参数调色求解（曝光 / 天光 / 太阳强度与高度 / 色温 / Look）；
> - `hillside_approach` 补上灯光块和 lookdev 渲染设置。
> 开发机已过：ruff、全部 pytest、3 个清单校验、`tests/test_d5_lighting.py`。在 Blender 4.5 EEVEE 上用粘土预览跑了 Cam_01/04/05 的前后对比，数字见 PR。
> **没有验证过**：
> - Cycles 成片（云层、真树树影、Nishita 下的求解器）；
> - Blender 5.1；
> - 云层在 Cycles 里的噪点。
> 前置：R22 不依赖本轮。粘土图约 10 分钟，3 张 Cycles 成片约 30–60 分钟。

```powershell
# R25a：纯 Python 检查
git switch feat/lighting-sky-tone-solver
git pull
uv run pytest tests/test_d5_lighting.py tests/test_q4_lighting.py -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.manifest_tool validate scenes/hillside_approach/scene_manifest.json
uv run python -m tools.lookdev plan scenes/hillside_approach/scene_manifest.json --strict

# R25b：粘土探针（EEVEE），Cam_01 / 04 / 05，Blender 4.5 和 5.1 各跑一次
$cams = "Cam_01_ClassroomHero","Cam_04_ExteriorFacadeWide","Cam_05_CourtyardOrbit"
$m = "scenes/vintage_old_school/scene_manifest.json"
New-Item -ItemType Directory -Force qa/r25 | Out-Null
foreach ($c in $cams) {
  blender -b --factory-startup --python-exit-code 1 --python tools/blender_shot_probe.py -- --manifest $m --camera $c --out qa/r25/$c.probe.json --assemble --render qa/r25/${c}_clay.png --mode clay --res 1024
}

# R25c：Cycles 抽检（只渲 3 个机位，日景）
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- $m --cams Cam_01_ClassroomHero,Cam_04_ExteriorFacadeWide,Cam_05_CourtyardOrbit
uv run python -m tools.scene_qa compare-lighting `
  scenes/vintage_old_school/refs/01_classroom_golden_hour.png scenes/vintage_old_school/renders/05_final_cam01_classroom_golden.png `
  scenes/vintage_old_school/refs/04_exterior_facade_wide.png scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png `
  scenes/vintage_old_school/refs/05_courtyard_main_gate.png scenes/vintage_old_school/renders/05_final_cam05_courtyard_orbit.png `
  --json qa/r25/lighting_qa.json
```

**通过标准**：

- R25a：全部退出码 0。
- R25b：
  - 3 张粘土图都没有灰雾感，墙角、檐下、桌下有暗部。
  - Cam_04、Cam_05 画面上有清楚的太阳方向和投影。
  - 探针 JSON：
    - `render.lighting` 是 `rig+clay_skylight+sun_lamp`；
    - `render.exposure.mode` 是 `solve_tone`；
    - `render.sun_reach.chosen.lit_share` 在 Cam_04 上 ≥ 0.12。
  - Cam_01 打印 `SUN_BLOCKED` 是已知问题：窗帘、窗扇和窗外大树挡住了 16.5° 的太阳。照实回报，不算失败。
  - 4.5 和 5.1 的粘土图应基本一致；5.1 上报错或整张发黑就是失败。
- R25c：
  - 3 张成片都渲出来，日志里没有 Python 报错；
  - `lookdev_report.json` 里每张图的 `exposure.mode` 是 `solve_tone`，并有 `history`；
  - 天空能看到云，太阳周围没有云；
  - 树影来自真树（日志里没有 `using the ellipse gobo`）；
  - `compare-lighting` 和 v1 成片比，`shadows` 和 `localC` 两项明显更接近参考。不要求全部 PASS，把 3 行汇总原样回报。
  - 求解历史里如果某个参数一路撞到上下限（例如 `sun_strength` 每轮都 ×2），也照实回报。

**收尾**：

- **要提交**：`qa/r25/lighting_qa.json` 和 3 个 `.probe.json`。提交到 `feat/lighting-sky-tone-solver` 并推送。
- **不提交**：渲染图和 `.blend`。粘土图和成片发到群里给用户看。

## 29. R23 D3：分区风格图 + 逐资产参考图包（分支 `feat/d3-asset-ref-packs`）

> 用户嫌模型像「方块拼的」，根因之一是**每个资产都没有自己的参考图**：老校园 `refs/assets/` 是空的、`visual_bible` 一张都没有、也没有任何细节特写。这一轮在渲染机上把参考图补齐，D4 的逐资产建模闭环拿它们当剪影和细节的标准。
> - **提示词**全部由 `prompts/` 里的正式模板编译（00b 分区氛围图 / 材质风化板、01 去遮挡彩图与四视图粘土转台、02 细节特写），再拼上清单里的真实尺寸、材质槽、子部件、所在分区的画风与色板。不再是代码里的一句话。
> - **分区风格图** `refs/zones/<分区>/`：每个分区一张氛围图、一张材质风化板、1–3 张典型构件特写。
> - **逐资产参考图包** `refs/assets/<资产>/`：hero / mid 档（清单写的或按机位推算的）以及任一机位里屏幕占比 ≥ 5% 的资产，每个出去遮挡彩图（纯色背景）、四视图粘土转台、2–4 张细节特写、材质板。占地超过 20 m 的地形 / 街道 / 长墙不出（它的包围盒占比是虚高的），清单里明确写 hero / mid 的除外。
> - **13 栋方块楼已拆成小部件**：原 id 留作墙体外壳，窗 / 门单元、铺面、屋顶、天沟、招牌、阳台、雨棚等是新 id（`split_of` 指回原楼，`status: "planned"`，按原楼每个摆放位置用 `instances[]` 摆好）。拆出来的部件**每个都有自己的参考图包**。这些部件还没有几何（只有占位 `build.py`），总装和过期重建会跳过它们，所以**这一轮渲染画面不会变**；几何在 D4 / D7 重建。
> - 每条任务出 **4 张候选**。初筛（`ref_packs prescreen`）按图的类型打分：发糊、彩图变灰、粘土图带颜色、去遮挡彩图背景不干净的直接淘汰；剩下的**自动选分最高的一张**（用户 2026-12-08 定的：参考图包量大，不再逐张手选），每个分区拼一张对比卡给用户扫一眼，看不顺眼的在开发机上用 `ref_packs pick` 换。4 张全被淘汰的不自动选，对比卡上标 `REVIEW`。
> - 已选定的图（`<类型>__t<v>.png`）**永远不覆盖**：任务单会跳过它；要换就出新版本 `--new-version`（`t2`）。
>
> **调用量上限**（每张候选算一次，开发机起草的数字）：
>
> | 场景 | 分区风格图 | 资产参考图包 | 合计 |
> | --- | --- | --- | --- |
> | `vintage_old_school`（6 个分区，201 个资产，其中 67 个是拆出来的部件） | 108 | 5016 | 5124 |
> | `demo_cozy_corner_v4`（无分区 → 1 个整场景分区，19 个资产） | 20 | 508 | 528 |
> | `hillside_approach`（4 个分区，69 个资产）——**只在 R13 / R22c 的 4 张参考图在渲染机磁盘上时才跑** | 68 | 1752 | 1820 |
> | **合计上限** | | | **7472** |
>
> 渲染机上重新起草后，`--dry-run` 的 `to_call` **不得超过**上表对应的数（R23b 用 `--max-calls` 硬卡，超了直接退出码 2、一张都不生）。比上表少是正常的（已选定的图跳过）。
> 单并发约 20–40 秒一张，7472 张约 2–3 天；可以分几次跑，每张候选独立缓存，中断后重跑同一条命令只补缺的，不重复计费。建议顺序：先 cozy_v4 全部（最小，用来检查效果）→ 老校园分区风格图 → 老校园资产包 → hillside。
> 开发机上已过：`tests/test_ref_packs_d3.py`（18 项）、全部 pytest、3 个场景清单校验、`split-assets` 已是最新、两个场景任务单 `batch_image_gen --dry-run` 加载通过。**没有调过图像接口，也没有在 Blender 里跑过**。
> 前置：R22 做完（用户选过机位目标图更好，资产包会用选定后的目标图当风格锚点；不做也能跑，用旧参考图当锚点）。

```powershell
# R23a：纯 Python 检查
git switch feat/d3-asset-ref-packs
git pull
uv run pytest tests/test_ref_packs_d3.py tests/test_ref_targets.py -q
foreach ($s in "vintage_old_school","demo_cozy_corner_v4","hillside_approach") {
  uv run python -m tools.manifest_tool validate scenes/$s/scene_manifest.json
  uv run python -m tools.manifest_tool split-assets scenes/$s/scene_manifest.json   # 必须打印 [OK] up to date
}

# R23b：在渲染机上重新起草（锚点图以这台机器磁盘上的为准），再干跑卡上限
# 上限按 R23 表格：场景|分区风格图|资产参考图包
$caps = @("demo_cozy_corner_v4|20|508", "vintage_old_school|108|5016", "hillside_approach|68|1752")
foreach ($c in $caps) {
  $s, $zc, $ac = $c.Split("|")
  $m = "scenes/$s/scene_manifest.json"
  uv run python -m tools.ref_packs jobs $m --write
  uv run python -m tools.batch_image_gen run scenes/$s/refs/zone_plate_jobs.json --dry-run --max-calls $zc
  uv run python -m tools.batch_image_gen run scenes/$s/refs/asset_pack_jobs.json --dry-run --max-calls $ac
}

# R23c：生图（先确认 .env 里有 OPENAI_API_KEY）。每个场景先分区风格图、再资产包
foreach ($c in $caps) {
  $s, $zc, $ac = $c.Split("|")
  uv run python -m tools.batch_image_gen run scenes/$s/refs/zone_plate_jobs.json --workers 1 --max-calls $zc
  uv run python -m tools.batch_image_gen run scenes/$s/refs/asset_pack_jobs.json --workers 1 --max-calls $ac
}

# R23d：初筛 + 自动选图 + 每个分区一张对比卡（refs/_review/packs/<分区>_sheet.png）
foreach ($s in "demo_cozy_corner_v4","vintage_old_school","hillside_approach") {
  uv run python -m tools.ref_packs prescreen scenes/$s/scene_manifest.json
}
```

**通过标准**：

- R23a：全部退出码 0；三个场景的 `split-assets` 都打印 `[OK] up to date`。
- R23b：
  - 每条干跑退出码 0。退出码 **2** = 超过上限，**停下来不要生图**，把打印的 `to_call` 数回报给开发机。退出码 **1** = 有 `[MISSING-REF]`（锚点图不在磁盘上）：把缺的路径回报，不要生图。
  - `ref_packs jobs` 打印的 `no anchor image on disk (skipped)` 列表：老校园和 cozy_v4 应该为空；hillside 不为空说明 R13 / R22c 的参考图不在这台机器上，**跳过 hillside**（把它从 `$caps` 里删掉）并在回报里写明。
- R23c：中断或报错就重跑同一条命令，已出的命中缓存。某条任务反复失败（内容审核拒绝等），记下任务 id 回报，不要改提示词。
- R23d：打印 `[PRESCREEN] picked_auto=… needs_review=… no_candidates=…`，`no_candidates` 应为 0（R23c 跑完的场景）。逐张打开分区对比卡大致看：
  - 去遮挡彩图是**单个物体、纯色背景**，不是整栋楼或整条街（拆出来的窗 / 门 / 屋顶单元只画这一个单元）；
  - 粘土转台是灰色、四个视角、比例一致；
  - 细节特写是左粘土右彩色两栏，不是整体图；
  - 没有人、没有可读的现代文字和水印。
  - **不用换图**，换图由用户在开发机上做；看到明显不对的（比如把窗单元画成了整面墙），在回报里写任务 id。

**收尾**：

- **要提交**（提交到 `feat/d3-asset-ref-packs` 并推送）：
  - 每个场景的 `refs/zone_plate_jobs.json`、`refs/asset_pack_jobs.json`（渲染机重新起草的版本）；
  - 选中的图 `refs/zones/**/*__t*.png`、`refs/assets/**/*__t*.png`；
  - `refs/_review/packs/` 下的对比卡、`prescreen.json`、`picks.json`。
  - 候选 `*__t*__v*.png` 已被 `.gitignore` 挡住，**不会**被加进去，所以直接 `git add scenes/*/refs` 是安全的。加完用 `git status --short | Select-String "__v"` 再确认一遍，应为空。
- **不要提交**：`.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`、任何候选图。候选图留在渲染机上，用户要换图时开发机会来要。
- 回报行（每个场景一段）：

```text
R23：检查 通过/失败；<场景>：干跑 to_call 分区…/上限… 资产…/上限…；生图 …/… 张；
  自动选中 …，待人工 REVIEW …（任务 id：…）；对比卡 … 张；目视问题：…
```

开发机拿到对比卡后，按分区发给用户扫一遍；用户点名要换的，用
`uv run python -m tools.ref_packs pick <清单> --job <任务 id> --variant <N>`（换别的候选要渲染机先把那张候选传过来）。
之后（下一个 PR）按选定的参考图包写每个资产的 `breakdown`（部件尺寸 / 材质族 / 数量、必须有的特征、风化位置），D4 逐资产建模闭环用它验收。

## 30. R26 大批量生图：机位目标图 + 参考图包，试点优先、断网续跑（分支 `feat/image-gen-outage-queue`）

> R22d/e（机位目标图）和 R23c/d（分区风格图 + 资产参考图包）一直没跑完，原因是本机生图网关连续返回 503（上游报 "The image generation tool encountered an error"，见 R10 报告 §4.2）。旧的批量脚本每条只重试约 3 次、十几秒，服务一挂整批都记为失败。这一轮改了两件事：
> - **服务挂了就暂停等待**：遇到 503 / 429 / 5xx / 超时 / 断网，不再记失败，而是暂停 1 → 2 → 5 → 10 → 15 分钟（之后每 15 分钟）再试**同一张**。服务恢复后自动继续。连续失败超过 `--max-outage-hours`（默认 6 小时）才停下，退出码 **3**，没出的图不算失败。**重跑同一条命令即续跑**，已出的图在磁盘上，不重复计费。内容审核拒绝、参数错误这类不是服务问题，照旧立即记失败（退出码 1），不等待。
> - **试点优先的统一队列** `tools.image_queue`：把三个场景、三种任务单排成一条队列：
>
> | 档 | 内容 | 调用量（开发机起草） |
> | --- | --- | --- |
> | 1 | 12 个机位的目标图（每机位 6 张候选） | 66 |
> | 2 | 试点机位资产所在分区的分区风格图 | 128 |
> | 3 | 试点机位资产的参考图包（老校园 Cam_04 屏幕占比 ≥ 0.1% 的 34 个资产 + 拆出的部件，hillside Cam_01 的 11 个），占比大的先出 | 1096 |
> | 4 | 其余分区风格图 | 68 |
> | 5 | 其余资产参考图包 | 6104 |
> | | **合计** | **7462** |
>
> 单并发约 20–40 秒一张：档 1–3 约 7–14 小时，全部约 2–3.5 天。开发机拿到档 1–3 就能开始让用户选目标图、写试点资产的 `breakdown`，不用等全部跑完。
> `hillside_approach` 的分区风格图 / 资产包任务单是这一轮新起草的；它的锚点图 `refs/00–03_*.png` 已在仓库里。任何段落的锚点图不在磁盘上时，队列打印 `[SKIP] … anchor images not on disk` 跳过该段，其他照跑。缺 `OPENAI_API_KEY` 时队列开头就退出（退出码 1），不会逐条报错。
> 开发机上已过：`tests/test_image_queue.py`（13 项，全部用假接口，包括「连续 503 后恢复」「服务一直不恢复时干净停下」「400 不等待」）、全部 pytest、ruff。**没有调过图像接口**（按约定生图只在渲染机跑）。
> 前置：R22a/b 的粘土图和探针已在仓库里（#86）。**先确认 `.env` 里有 `OPENAI_API_KEY`，网关已启动。**

```powershell
# R26a：纯 Python 检查 + 在渲染机上重新起草任务单（锚点图以本机磁盘为准）
git switch feat/image-gen-outage-queue
git pull
uv run pytest tests/test_image_queue.py tests/test_ref_packs_d3.py tests/test_ref_targets.py -q
foreach ($s in "vintage_old_school","demo_cozy_corner_v4","hillside_approach") {
  $m = "scenes/$s/scene_manifest.json"
  uv run python -m tools.replicate target-jobs $m --write
  uv run python -m tools.ref_packs jobs $m --write
}

# R26b：排队（不调接口）+ 探测网关（调 1 次，低质量小图，不进缓存）
$Q = "qa/image_queue.json"
uv run python -m tools.image_queue plan --pilot vintage_old_school:Cam_04_ExteriorFacadeWide --pilot hillside_approach:Cam_01_StairsUp --write $Q
uv run python -m tools.batch_image_gen probe
# 退出码 0 = 网关正常；3 = 服务挂着（503 等），可以照样开跑，队列会等它恢复；1 = 密钥 / 参数问题，停下回报

# R26c：先跑档 1–3（试点），无人值守。退出码 3 = 服务停了 6 小时以上，自动再等再试，最多 4 轮
$n = 0
do {
  uv run python -m tools.image_queue run $Q --tiers 1-3 --max-outage-hours 6
  $rc = $LASTEXITCODE; $n++
} while ($rc -eq 3 -and $n -lt 4)
uv run python -m tools.image_queue status $Q --tiers 1-3

# R26d：档 1–3 跑完立即初筛（这一步可以先回报，档 4–5 继续在后台跑）
foreach ($j in "vintage_old_school|Cam_01_ClassroomHero","vintage_old_school|Cam_02_WindowToCourtyard",
               "vintage_old_school|Cam_03_CorridorTracking","vintage_old_school|Cam_04_ExteriorFacadeWide",
               "vintage_old_school|Cam_05_CourtyardOrbit","vintage_old_school|Cam_06_NeighborhoodStreet",
               "vintage_old_school|Cam_07_CountyBasinOverview","vintage_old_school|Cam_08_StreetDetailsCloseup",
               "demo_cozy_corner_v4|Cam_01_Kiosk","hillside_approach|Cam_01_StairsUp",
               "hillside_approach|Cam_02_LandingDown","hillside_approach|Cam_03_Overview") {
  $s, $c = $j.Split("|")
  uv run python -m tools.replicate candidates scenes/$s/scene_manifest.json --camera $c
}
foreach ($s in "vintage_old_school","hillside_approach") {
  uv run python -m tools.ref_packs prescreen scenes/$s/scene_manifest.json
}

# R26e：其余（档 4–5），同样的续跑循环；跑完再对三个场景各做一次 prescreen
$n = 0
do {
  uv run python -m tools.image_queue run $Q --tiers 4-5 --max-outage-hours 6
  $rc = $LASTEXITCODE; $n++
} while ($rc -eq 3 -and $n -lt 4)
foreach ($s in "demo_cozy_corner_v4","vintage_old_school","hillside_approach") {
  uv run python -m tools.ref_packs prescreen scenes/$s/scene_manifest.json
}
```

**通过标准**：

- R26a：pytest 全过；三个场景 `ref_packs jobs` 打印的 `no anchor image on disk (skipped)` 都为空（不为空就在回报里写明）。
- R26b：`plan` 打印 5 档，合计不超过 **7462**（比它多就停下回报，不要跑）。`probe` 记下退出码和耗时。
- R26c / R26e：
  - 日志里的 `[OUTAGE] … pausing …s` 是服务在挂、正在等，**不是错误**，不用管。
  - 退出码 0 = 跑完。退出码 3 且 4 轮都用完 = 服务停了 24 小时以上，回报最后一条 `[SERVICE DOWN]`。
  - 退出码 1 = 有任务真失败（通常是内容审核拒绝），回报 `[FAILED JOBS]` 那一行的任务 id，**不要改提示词重刷**。
  - 中途要关机 / 重启：直接停，之后重跑同一条命令即可，只补缺的。
- R26d：每个机位 `candidates` 打印 `kept [...]`；`prescreen` 打印 `[PRESCREEN] picked_auto=… needs_review=…`。

**收尾**（档 1–3 完成先提交推送一次，全部完成再提交一次，都提交到 `feat/image-gen-outage-queue`）：

- **要提交**：三个场景的 `refs/target_jobs.json`、`refs/zone_plate_jobs.json`、`refs/asset_pack_jobs.json`（渲染机重新起草的版本）；`refs/targets/_review/` 对比卡；`refs/_review/packs/` 下的对比卡、`prescreen.json`、`picks.json`；自动选中的 `refs/zones/**/*__t*.png`、`refs/assets/**/*__t*.png`。
- **不要提交**：`.env`、`qa/`（队列文件已在 `.gitignore`）、任何候选 `*__v*.png`（`.gitignore` 已挡；`git status --short | Select-String "__v"` 应为空）、`asset.blend`、`renders/`。
- 回报行：

```text
R26：检查 通过/失败；probe 退出码 … 耗时 …s；
  档1 …/66 档2 …/128 档3 …/1096 档4 …/68 档5 …/6104（status 输出）；
  等待服务恢复共 … 次 / 约 … 小时；真失败任务 id：…；hillside 是否跳过：…；
  candidates 全部 kept：是/否（哪些机位否）；prescreen picked_auto=… needs_review=…
```

## 31. R27 成片也走太阳搜索：Cam_04 / Cam_05 复测（分支 `fix/lookdev-sun-search`）

> R25c（报告 R10）里 Cam_04、Cam_05 的 `compare-lighting` 不过：
> - Cam_04 暗部比参考深 1.60 档，偏冷偏灰；
> - Cam_05 受光面积 0.06，参考是 0.20。
>
> 开发机查到的根因：`sun_search_deg` 只在粘土探针里生效（`blender_shot_probe.py` 调 `search_shot_sun`）。`tools/lookdev.py` 出成片时用的还是预设太阳，所以有两处对不上：
> - Cam_04 的预设太阳 16.5° 照到立面的比例是 0%，探针已经换成 28.5°（照到 17%）；
> - Cam_05 的预设太阳照到 0.35%，探针已经换成 213.7°/28.5°（照到 15%）。
>
> 成片在全阴影里求解，所以天光撞上限、色温撞下限。
> 改动：新增 `lighting_rig.apply_shot_sun_searched`，探针和成片共用同一套太阳搜索。`lookdev_report.json` 的 `exposure` 每张图新增 `sun_elevation_deg`、`sun_lit_share`；搜索后仍低于 2% 的写一条 `SUN_BLOCKED` 警告。
> 没写 `sun_search_deg` 的机位，行为不变。
> 开发机已过：ruff、全部 pytest。**没有在 Blender 里跑过**。
> 前置：无。4 张 Cycles 成片约 40–80 分钟。

```powershell
git switch fix/lookdev-sun-search
git pull
uv run pytest tests/test_d5_lighting.py tests/test_lookdev.py -q

$m = "scenes/vintage_old_school/scene_manifest.json"
New-Item -ItemType Directory -Force qa/r27 | Out-Null
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- $m --cams Cam_01_ClassroomHero,Cam_04_ExteriorFacadeWide,Cam_05_CourtyardOrbit,Cam_06_NeighborhoodStreet
uv run python -m tools.scene_qa compare-lighting `
  scenes/vintage_old_school/refs/01_classroom_golden_hour.png scenes/vintage_old_school/renders/05_final_cam01_classroom_golden.png `
  scenes/vintage_old_school/refs/04_exterior_facade_wide.png scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png `
  scenes/vintage_old_school/refs/05_courtyard_main_gate.png scenes/vintage_old_school/renders/05_final_cam05_courtyard_orbit.png `
  --json qa/r27/lighting_qa.json
```

**通过标准**：

- pytest 退出码 0，日志里没有 Python 报错。
- `lookdev_report.json` 的 `exposure`：
  - Cam_04 `sun_elevation_deg` = 28.5，`sun_lit_share` ≥ 0.12；
  - Cam_05 `sun_rotation_deg` ≈ 213.7，`sun_elevation_deg` = 28.5，`sun_lit_share` ≥ 0.12。
  - 和 R25b 探针选的太阳一致。不一致就是失败，把两边的数都回报。
- `compare-lighting`：
  - Cam_04、Cam_05 都 PASS；
  - Cam_01 仍 PASS（不能退步）。
  - Cam_01 打印 `SUN_BLOCKED` 是已知问题，不算失败。
- 求解历史：照实回报还有哪些参数撞到上下限，重点看 `sun_kelvin` 是否还撞 2000。
- 目视：
  - Cam_04 立面有清楚的阳光面和壁柱投影；
  - Cam_05 院面有大片树影斑驳。

**收尾**：

- **要提交**：`qa/r27/lighting_qa.json`。提交到 `fix/lookdev-sun-search` 并推送。
- **不提交**：渲染图、`.blend`、`lookdev_report.json`。成片发到群里给用户看。
- 回报行：

```text
R27：pytest 通过/失败；Cam_04 sun …/… lit … ；Cam_05 sun …/… lit …；
  compare-lighting Cam_01 …/Cam_04 …/Cam_05 …；撞限参数：…；目视问题：…
```

## 32. R28（E4–E7 两大试点最终 Cycles 验收，分支 `feat/e7-pilot-eevee-replication-and-r28-handoff`）

> 背景：E4–E6 已在开发机（Mac）合并进 `main`，完成了教学楼外立面/门廊/石阶/花池重建、`6864` 单片叶主角法桐重建、`hillside_approach` 参道砌石与 4 级山林重建、以及 `replicate` v4（分阶段锁、单项退步门禁与三模式停滞检测）。
>
> **Mac Blender 4.5.13 EEVEE（E7）实测结果**（仅作粘土形体基线，Cycles 最终成片必须在渲染机 RTX 4060 / Blender 5.1.2 出）：
> - `vintage_old_school:Cam_04_ExteriorFacadeWide`（第 12 轮，`blockout/clay`）：`overall=0.725`（`structure=0.229`, `detail=0.949`, `elements=0.856`, `P2 ok rate=0.667`），`passed=False`。E6 单项退步门禁拦截 `regressed_metrics={'elements': -0.0914}`（vs 第 11 轮 `0.783`；注：#11 为 E2 对 R24 旧渲染图复打分，#12 为 E4/E5 资产重建后首个新渲染，当前主要阻塞项为 `framing -> camera` 与 `ext_facade_corner_pilaster` 遮挡）。
> - `hillside_approach:Cam_01_StairsUp`（第 1 轮，`blockout/clay`）：`overall=0.481`（`structure=0.122`, `detail=0.723`, `elements=0.524`, `P2 ok rate=0.333`），`passed=False`。E5 重建的前景主石阶 `hill_stairs`（IoU `0.513`）、牌坊 `hill_paifang`（IoU `0.471`）与挡土墙 `hill_wall`（IoU `0.301`）全部为 `ok`，待补齐 `shops_left` / `shops_right` 构图入画与相机对齐、以及森林实例密度。
>
> 前置：1）先拉取最新分支；2）若 **R26** 队列已完成机位目标图选图（`replicate pick-ref`），建议先在对应场景用新 `reference_image` 复跑 `replicate run` 再出 Cycles。两场景共 2 张 Cycles 成片，预计 20–45 分钟。

```powershell
git switch feat/e7-pilot-eevee-replication-and-r28-handoff
git pull --ff-only
uv sync --extra dev

# 1. 老校园 Cam_04：资产重建后 Cycles 成片 + lookdev 打分 + 光影/清晰度质检
$m1 = "scenes/vintage_old_school/scene_manifest.json"
New-Item -ItemType Directory -Force qa/r28 | Out-Null
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- $m1 --cams Cam_04_ExteriorFacadeWide
uv run python -m tools.replicate score $m1 --camera Cam_04_ExteriorFacadeWide `
  --render scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png `
  --mode lookdev --no-record --note "R28 E4/E5 Cycles"
uv run python -m tools.scene_qa compare-lighting `
  scenes/vintage_old_school/refs/04_exterior_facade_wide.png `
  scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png `
  --json qa/r28/vintage_cam04_lighting.json
uv run python -m tools.scene_qa check-render scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png `
  --squint-out qa/r28/vintage_cam04_squint.png --check-sharpness `
  --ref scenes/vintage_old_school/refs/04_exterior_facade_wide.png

# 2. 山脚参道 Cam_01：E5 参道/树林 Cycles 成片 + lookdev 打分 + 光影/清晰度质检
$m2 = "scenes/hillside_approach/scene_manifest.json"
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- $m2 --cams Cam_01_StairsUp
uv run python -m tools.replicate score $m2 --camera Cam_01_StairsUp `
  --render scenes/hillside_approach/renders/final_cam01_stairs_up.png `
  --mode lookdev --no-record --note "R28 E5 Cycles"
uv run python -m tools.scene_qa compare-lighting `
  scenes/hillside_approach/refs/01_stairs_up.png `
  scenes/hillside_approach/renders/final_cam01_stairs_up.png `
  --json qa/r28/hillside_cam01_lighting.json
uv run python -m tools.scene_qa check-render scenes/hillside_approach/renders/final_cam01_stairs_up.png `
  --squint-out qa/r28/hillside_cam01_squint.png --check-sharpness `
  --ref scenes/hillside_approach/refs/01_stairs_up.png
```

**通过标准**

- 两条 `tools/lookdev.py` 均无报错且正常生成成片（RTX 4060 显存无 OOM）。
- `Cam_04_ExteriorFacadeWide`：`detail >= 0.85`；`compare-lighting` 与 `check-render --check-sharpness` 过线；目视检查教学楼错缝砌石壁柱、多层花池、4 级 `6864` 单片叶法桐（树冠碎裂透天、无大图板穿帮）与阴影斑驳真实自然。
- `Cam_01_StairsUp`：`compare-lighting` 与 `check-render --check-sharpness` 过线；目视检查花岗岩砌石台阶踏步块面、水平 V 槽挡土墙与山林群落，记录是否需进入次轮摆放迭代（补 `shops_left`/`shops_right` 与加密山林实例）。

**收尾**

- **要提交**：`qa/r28/*_lighting.json`（若需留档）与台账改动；不直接推 `main`。
- **不提交**：成片 PNG、`asset.blend`、`lookdev_report.json`（成片本地目视验收或单独发图）。
- 回报行：

```text
R28：Cam_04 Cycles lookdev_overall=…/detail=… compare-lighting=…/sharpness=…；
  Cam_01 Cycles lookdev_overall=…/detail=… compare-lighting=…/sharpness=…；
  显存与目视结论：…
```

