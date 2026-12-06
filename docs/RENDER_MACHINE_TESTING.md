# 渲染机测试清单（Render Machine Testing）

> 用途：在高配渲染机上，把开发机（Mac）上**没法验证或没跑完**的东西逐项验证掉。
> 每一项都写了：**测什么、怎么跑、看什么算通过、失败了记什么**。按 T0 → T4 的顺序做，前一项不过不要往后走。
> 相关文档：[DETAIL_BUDGET.md](DETAIL_BUDGET.md)（Gate 3 细节预算）、[REPLICATION_LOOP.md](REPLICATION_LOOP.md)（镜头复刻闭环）、[WORKFLOW_SOP.md](WORKFLOW_SOP.md)（全流程闸门）。

## 0. 当前待验证项一览（2026-12，main @ #42 之后）

| 编号 | 测什么 | 来源 | 开发机上的状态 | 预计耗时 |
| --- | --- | --- | --- | --- |
| T0 | 纯 Python：lint、单元测试、清单校验、shot_spec 检查 | 全部 | 已通过（218 passed） | 5 分钟 |
| T1 | B1 教室区 25 个资产的 Blender 细节审计（Gate 3） | #41 | **未跑**，只过了离线纯 Python 检查 | 10–20 分钟 |
| T2 | B1 资产粘土四视图 + Zone 1 总装粘土预览 | #41 | **未跑** | 20–40 分钟 |
| T3 | 复刻闭环探针：粘土太阳灯是否打出阳光与投影；Cam_01 / Cam_04 新基线 | #42 | **未验证**（Mac 上的验证渲染被中断） | 每镜 5–15 分钟 |
| T4 | Cycles 成片 + lookdev 打分 | #40 / #42 | 旧成片有分数，新资产未出成片 | 1–3 小时 |

## 1. 环境准备

```bash
git clone https://github.com/NanQiaoMi/ai-blender-scene-workflow.git
cd ai-blender-scene-workflow
uv sync --extra dev
```

- 参考图（`scenes/*/refs/`）已经在仓库里，clone 即得，**不要重新生图**。
- Blender：4.5 LTS 或 5.1 均可（脚本兼容两者）。成片脚本 `lookdev_and_render.py` 按 5.1 + OPTIX 写。
- 让工具找到 Blender（任选一种）：
  - 命令行加 `--blender "D:\Blender 5.1\blender.exe"`；
  - 或设置环境变量 `BLENDER_BIN`；
  - 默认查找顺序：`--blender` → `BLENDER_BIN` → macOS `/Applications/Blender.app/...` → Windows `D:\Blender 5.1\blender.exe` → `PATH` 上的 `blender`。
- 下文命令里的 `blender` 指你机器上的 Blender 可执行文件，Windows 上替换为完整路径。

开始前记下环境（贴进最后的回报里）：

```bash
blender --version
uv run python --version
git rev-parse --short HEAD
```

## 2. T0 纯 Python 基线

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json
uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json
```

**通过标准**

- ruff 两项无报错；pytest 全部通过（main @ #42 时为 218 passed）；清单 `[OK]`。
- `spec-check` 不应有 error。`entrance_door`、`window_couplet` 等没有资产的元素会报 `DESIGN_GAP`，这是**已知设计缺口**，不算本次失败。

**失败时记录**：失败的测试名 + 最后 30 行输出。若是 `argparse ... badly formed help string`，属于 Python 3.13+ 兼容问题（见 PR #36），记下 Python 版本即可。

## 3. T1 B1 资产 Blender 细节审计（Gate 3）

测什么：#41 用 `craft_kit` 重建的教室区 25 个资产，在真实 Blender 里构建后，是否满足 tier×材质细节预算（不再是方块拼装、硬边有倒角、平板墙有构造、贴图像素密度够）。

B1 资产（25 个）：

```text
arch_ceiling_beam_bay,arch_classroom_door_frame,arch_classroom_door_leaf,arch_floor_plank_bay,arch_teacher_dais_steps,arch_transom_hopper_window,arch_wall_back_solid,arch_wall_front_blackboard,arch_wall_window_bay_frame,furn_back_storage_locker,furn_bookshelf_corner,furn_ceiling_fan_vintage,furn_chalkboard_framed,furn_curtain_rod_sheer,furn_pendant_enamel_lamp,furn_wall_clock_vintage,prop_canvas_schoolbag,prop_china_wall_map,prop_cleaning_corner_set,prop_enamel_thermos_mug,prop_open_textbook,prop_slogan_banner,prop_tin_pencil_case,prop_vintage_globe,prop_wall_speaker_pa
```

```bash
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/vintage_old_school/scene_manifest.json --out scenes/vintage_old_school/qa/detail_budget_b1.json --assets <上面那一行> --strict
uv run python -m tools.manifest_tool detail-budget scenes/vintage_old_school/scene_manifest.json --strict
```

**通过标准**

- 审计命令退出码 0，末行汇总 `build_errors=0`，25 个资产均无 findings。
- `detail-budget --strict` 退出码 0。若报的是 **B2–B5 批次**（走廊、外立面、操场、街道）的资产不达标，那是还没重建的批次，属预期；只要 B1 的 25 个都过即可。

**失败时记录**：`qa/detail_budget_b1.json` 里失败资产的 id 与 findings（或 `build_errors` 的报错栈）。不要为了过线去加豁免，豁免必须逐件写理由并经用户确认。

## 4. T2 B1 粘土四视图与 Zone 1 总装预览

测什么：数字过线不等于看起来对。用粘土图人工核对 B1 资产的轮廓与构造，并看总装后的教室在 Cam_01 / Cam_02 下是否还像“方块世界”。

```bash
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/build_zone1.py
```

脚本会重建 Zone 1 的全部 `asset.blend`，为签名 Hero 资产出粘土四视图，并从 `Cam_01_ClassroomHero`、`Cam_02_WindowToCourtyard` 出总装粘土预览；输出路径见日志（渲染产物不进 git）。该脚本按 Blender 5.1+ 编写，4.5 上若报 API 错误，先记录报错，改用 5.1 再跑。

**逐张核对（粘土图上应能看到）**

- 黑板：外框有线脚断面，粉笔槽有进深；不是一块平板。
- 门框 / 门扇：门套线脚、门板分格凹凸、五金件可见。
- 窗：窗洞有进深（≥ 0.2 m）和窗台；气窗有分格。
- 墙：踢脚线、墙裙、腰线等横向构造，转角不是锐利直角。
- 课桌椅以外的小物（地球仪、暖壶、铁皮笔盒、书包）：有车削 / 圆角 / 布料起伏，不是盒子。
- 总装预览：无悬空、无穿模；墙地交界有构造线。

**失败时记录**：哪张图、哪个资产、哪一条不符合（截图圈出来）。

## 5. T3 复刻闭环探针与粘土太阳灯

测什么：

1. #42 在探针里加的**真实 SUN 灯**（EEVEE 的天空太阳不投影）是否让粘土图出现阳光斑与投影、方向是否和参考图一致；
2. 用当前量具为 Cam_01 / Cam_04 建立**新基线**（探针改了，量具哈希变了，第一轮自动成为新基线，不会被误判为退步）。

```bash
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --note "render machine: verify clay SUN lamp + B1 assets"
uv run python -m tools.replicate run scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --note "render machine: verify clay SUN lamp"
uv run python -m tools.replicate status scenes/vintage_old_school/scene_manifest.json
```

产物在 `scenes/vintage_old_school/qa/replication/<cam>/iter_NNN/`：`render.png`、`diagnostic.png`（参考图 | 渲染图+元素框 | 细节热力图）、`probe.json`、`scorecard.json`、`report.md`、`blender.log`。

**通过标准（这一步验证的是“量具”，不是分数过线）**

- `probe.json` 里 `render.lighting` 为 `"rig+clay_dome+sun_lamp"`，且有 `sun_lamp`（`energy` ≈ 5.5）与 `clay_dome` 字段，`exposure.ev` 应在 0 附近而不是 −3；若是 `"fallback_sun"`，看同一处的 `error` 和 `blender.log`。
- `diagnostic.png` 中间那张粘土图：
  - Cam_01：窗户方向（画左）射入的阳光在地面 / 课桌上形成**明显的亮斑和投影**，课桌腿、窗框有影子；
  - Cam_04：立面上有屋檐、门廊投下的阴影，阴影方向与参考图大致一致；
  - 整体不发白、不死黑（曝光已按参考图自动求解）。
- 台账新增一行，判定为 `baseline` 且标记 `instrument_changed`。

**分数参考**（不是本步的通过条件）：Mac 上旧量具的粘土基线为 Cam_01 0.448、Cam_04 0.498，达标线 overall 0.65。两镜的头号修复项都是**机位**（清单相机与参考图透视不一致），机位对齐是下一阶段的开发任务，本步不处理。

**失败时记录**：`probe.json` 的 `render` 段、`diagnostic.png`、`blender.log` 末 50 行。

## 6. T4 Cycles 成片与 lookdev 打分（可选，最重）

测什么：B1 新资产 + Q4 光影在 Cycles 成片里的效果，以及成片与参考图的保真度分数。

```bash
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/lookdev_and_render.py
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_01_ClassroomHero --render scenes/vintage_old_school/renders/05_final_cam01_classroom_golden.png --mode lookdev --note "render machine: B1 + Q4 final"
uv run python -m tools.replicate score scenes/vintage_old_school/scene_manifest.json --camera Cam_04_ExteriorFacadeWide --render scenes/vintage_old_school/renders/05_final_cam04_exterior_facade.png --mode lookdev --note "render machine: Q4 final"
uv run python -m tools.scene_qa check-render scenes/vintage_old_school/renders/05_final_cam01_classroom_golden.png --check-sharpness
```

**看什么**

- lookdev 分数和旧成片比（旧：Cam_01 0.537、Cam_04 0.417）；B1 只动了教室，Cam_04 分数不该明显变化。
- `check-render` 曝光与清晰度通过。
- 人眼看：教室里不再像方块拼装，阳光入窗、暗部够深。

## 7. 测完回传什么

**要提交的**（新开分支，例如 `chore/render-machine-verify-<日期>`，走 PR）：

- `scenes/vintage_old_school/replication/*.ledger.jsonl`：T3 / T4 新增的台账行（只含相对路径，可以公开）。
- 测试中发现并修复的代码问题（每个问题单独说明）。

**不要提交的**：`renders/`、`qa/`（审计报告、迭代产物）、`asset.blend`、`scene_master.blend`。这些都已在 `.gitignore` 里。

**回报模板**（贴到 PR 描述或对话里）：

```text
环境：Blender x.y / Python x.y / Windows|Linux / GPU / commit abc1234
T0：通过 | 失败（测试名…）
T1：25/25 通过 | 失败资产：…（findings…）
T2：通过 | 问题：资产 + 哪一条 + 截图
T3：sun_lamp 生效 是/否；Cam_01 overall=…，Cam_04 overall=…；diagnostic 截图
T4：（如跑）Cam_01 lookdev=…，Cam_04 lookdev=…；check-render 结果
```

## 8. 已知问题（不算本次测试失败）

- Python 3.13+ 的 argparse 对帮助文本里的 `%` 更严格；main 已修了会触发的那一处，其余加固在 PR #36。
- 复刻闭环的元素检查只看“在不在、在哪、数量够不够”，不看形状（如参考图是四坡顶、清单是双坡顶），形状差异只能从 `structure` 分和人工看图发现。
- `entrance_door`、`window_couplet` 在 Cam_04 的 shot_spec 里没有对应资产（设计缺口），相关元素会一直是 `asset_missing`。
