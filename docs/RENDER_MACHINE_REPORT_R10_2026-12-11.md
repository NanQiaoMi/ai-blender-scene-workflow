# 渲染机验证报告 R10（2026-12-11：R25 光影 / R24 预览标定 / R22a–c 粘土图与目标单）

> 基线提交：`2894f07`（`origin/main`，已合入 PR #73–#85：D1–D7 闭环与四批拆分建筑重建）
> 测试分支：`chore/render-machine-verify-r10-2026-12-11`
> 运行环境：Blender 5.1.2 / Python 3.13 / Windows / NVIDIA RTX 4060 Laptop GPU (8GB)

---

## 一、标准回报摘要（对应 `docs/RENDER_MACHINE_TESTING.md`）

```text
环境：Blender 5.1.2 / Python 3.13 / Windows / NVIDIA GeForce RTX 4060 8GB / base 2894f07

R25（D5 光影）：
  R25a：通过（test_d5_lighting + test_q4_lighting 59 passed；vintage_old_school / hillside_approach 清单均 [OK]；hillside lookdev plan --strict errors=0 warnings=0）
  R25b（Blender 5.1.2 EEVEE 粘土探针 1024×682）：
    Cam_01_ClassroomHero：lighting=rig+clay_skylight+sun_lamp | exp=solve_tone ev=3.2249 err=30.944 | chosen_lit=0.0000（已知 SUN_BLOCKED: 0.0% 可见表面见太阳，searched=39）| abs_leak=False | 无灰雾、桌下/墙角暗部清楚
    Cam_04_ExteriorFacadeWide：lighting=rig+clay_skylight+sun_lamp | exp=solve_tone ev=1.0377 err=15.682 | chosen_lit=0.1719 >= 0.12（elev 16.5°→28.5°）| abs_leak=False | 立面太阳方向与投影清晰
    Cam_05_CourtyardOrbit：lighting=rig+clay_skylight+sun_lamp | exp=solve_tone ev=1.3125 err=17.542 | chosen_lit=0.1502（rot 198.7°→213.7°, elev 28.5°）| abs_leak=False | 院内投影方向清楚
  R25c（Cycles 成片）：lookdev done assembled=216 slots=1194 bevel=200 renders=5 warnings=3 errors=0 NONE_SLOTS=[]（零 ellipse gobo 退回）
    compare-lighting（qa/r25/lighting_qa.json 原样 3 行）：
      PASS 05_final_cam01_classroom_golden.png vs 01_classroom_golden_hour.png | exposure=+0.47st shadows=+0.83st lit=+0.05 warm=-0.02 localC×1.01
      FAIL 05_final_cam04_exterior_facade.png  vs 04_exterior_facade_wide.png  | exposure=+0.41st shadows=+1.60st lit=+0.02 warm=-0.13 localC×1.24 [SHADOWS_CRUSHED +1.60st, SATURATION_MISMATCH -0.16, COLOR_TEMPERATURE_MISMATCH -0.13]
      FAIL 05_final_cam05_courtyard_orbit.png   vs 05_courtyard_main_gate.png   | exposure=+0.50st shadows=+0.59st lit=-0.14 warm=-0.04 localC×0.88 [LIGHT_PATTERN_MISMATCH 0.06 vs 0.20]
    solve_tone 撞上下限：Cam_01 sky_strength→4.4（上限）, sun_strength→0.2063, sun_kelvin→2000.0（下限）；Cam_04 sky_strength→4.4（上限）, sun_kelvin→2000.0（下限）；Cam_05 sun_strength→3.3（上限）, sun_elevation_deg 16.5→19.5→22.5, sun_kelvin→2000.0（下限）；Cam_06 sky_strength 1.1→2.9957, sun_kelvin→2000.0（下限）
    目视：Cam_06 天空程序云可见且太阳附近留空、PR #82–#85 重建建筑与街面贴合良好；Cam_01 高 EV(+5.8355) 下课桌/地面/黑板出现间接光与降噪暗斑

R24（D7 12 机位看板与 EEVEE vs Cycles 标定）：
  看板 9/12 可跑，0 就绪（8 vintage + 1 cozy_v4 为 blockout 阶段，3 hillside 已有 refs 与 shot_spec 草稿待 init --write）
  Cam_01_ClassroomHero：EEVEE overall=0.5790 / Cycles overall=0.7252 Δ=-0.1462（layout Δ-0.4315 structure Δ-0.0320 detail Δ-0.0358 color Δ-0.5481 tone Δ-0.2857 element_match=0.0）偏差
  Cam_04_ExteriorFacadeWide：EEVEE overall=0.5958 / Cycles overall=0.6134 Δ=-0.0176（layout Δ-0.1155 structure Δ+0.0359 detail Δ-0.0011 color Δ-0.3411 tone Δ+0.1429 element_match=0.0）通过
  Cam_06_NeighborhoodStreet：EEVEE overall=0.6741 / Cycles overall=0.7575 Δ=-0.0834（layout Δ-0.1432 structure Δ+0.1050 detail Δ-0.1081 color Δ-0.5041 tone Δ-0.2857 element_match=0.0）偏差
  预览材质问题：element_crops.png 均无粉色/全黑缺材质，但 EEVEE 预览跳过 lookdev PBR 贴图与暖色温且树叶卡仍为灰白多边形片，导致 color 极低（0.0148–0.1137），3 镜中有 2 镜超出 ±0.05 容差

R22（Q1 目标图候选 —— 完成 R22a–c，R22d/e 因本地生图服务持续 503 延后）：
  R22a：通过（test_ref_targets + test_vintage_shot_specs 42 passed；3 场景清单均 [OK]）
  R22b：粘土图 11/11 通过（Cam_02_WindowToCourtyard 因 R21 判定 ovr_curtain_north 仍在清单按规跳过；11 镜均宽 1536、abs_leak=False、目视构图准确无穿墙）
  R22c：hillside_approach 4 张风格图已在仓库磁盘（1536×1024 RGB，未重复调用）
  R22d/e：已完成 3 份 target_jobs.json 起草与 --dry-run（cozy_v4=6 / hillside=18 / vintage=42，共 66 张，variants=6，style= 均非空）；实跑阻塞（.env 默认 127.0.0.1:18080 未监听；按用户确认切换系统环境变量 127.0.0.1:3000/v1 + gpt-image-2 并鉴权通过后，demo_cozy_corner_v4 6 条 × 3 次重试 = 连续 18 次全部返回 HTTP 503 "The image generation tool encountered an error. Please try again."，已按用户确认先交付当前成果，待生图通道恢复后补跑 R22d/e）
```

---

## 二、R25：D5 光影详细结果（Blender 5.1.2）

### 2.1 R25a 纯 Python 基线
- `uv run pytest tests/test_d5_lighting.py tests/test_q4_lighting.py -q`：`59 passed`。
- `uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json`：`[OK]`。
- `uv run python -m tools.manifest_tool validate scenes/hillside_approach/scene_manifest.json`：`[OK]`。
- `uv run python -m tools.lookdev plan scenes/hillside_approach/scene_manifest.json --strict`：`errors=0 warnings=0`（退出码 `0`）。

### 2.2 R25b 粘土探针（EEVEE，`1024×682`，Blender 5.1.2）

| 机位 | `render.lighting` | `exposure.mode` | `ev` | `error` | `planned` → `chosen` `lit_share` | `abs_leak` | 目视结论 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_01_ClassroomHero` | `rig+clay_skylight+sun_lamp` | `solve_tone` | `3.2249` | `30.944` | `0.0000` → `0.0000` (`228.0°`, `16.5°`) | `False` | 无灰雾感，桌下/墙角暗部清晰；探针打印已知警告 `WARNING SUN_BLOCKED: only 0.0% of visible surfaces see the sun` |
| `Cam_04_ExteriorFacadeWide` | `rig+clay_skylight+sun_lamp` | `solve_tone` | `1.0377` | `15.682` | `0.0000` (`16.5°`) → `0.1719` (`314.3°`, `28.5°`) | `False` | 满足 `>= 0.12`；立面与门廊/窗檐投影清晰锐利，无灰雾 |
| `Cam_05_CourtyardOrbit` | `rig+clay_skylight+sun_lamp` | `solve_tone` | `1.3125` | `17.542` | `0.0035` (`198.7°`, `16.5°`) → `0.1502` (`213.7°`, `28.5°`) | `False` | 无灰雾，大树与门廊在院面投影清楚 |

### 2.3 R25c Cycles 成片、`solve_tone` 轨迹与 `compare-lighting`
运行 `blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/vintage_old_school/scene_manifest.json --cams Cam_01_ClassroomHero,Cam_04_ExteriorFacadeWide,Cam_05_CourtyardOrbit,Cam_06_NeighborhoodStreet`（`Cycles / AgX / 96 samples / GPU OPTIX`）：
- 总装汇总：`assembled=216`、`slots_bound=1194`、`bevel_objects=200`、`renders=5`（含默认黄昏镜 `05_final_cam01_dusk_mood.png`）、`errors=0`、`NONE_SLOTS=[]`。
- 警告 3 条（均非材质断槽）：`assign 'env_alley_courtyard_house_roof' replaced no material slot`、`assign 'env_county_smokestack_boiler_roof' replaced no material slot`、`assign 'tree_' replaced no material slot`。
- 日志未出现 `using the ellipse gobo`（真树几何投影生效）。

**`solve_tone` 选定参数与迭代趋势**：

| 成片 | 迭代次数 | 选定 `ev` | `error` | 选定核心参数 | 撞上下限记录 |
| --- | --- | --- | --- | --- | --- |
| `05_final_cam01_classroom_golden.png` | `4` | `5.8355` | `3.203` | `sky_strength=4.4, sun_strength=0.2063, sun_kelvin=2000.0, sky_kelvin=5150.0, look_index=4.0` | `sky_strength` 撞上限 `4.4`、`sun_kelvin` 撞下限 `2000.0`；`ev` 从 `0.15` 攀升至 `5.8355` 后略回落至 `5.2105` |
| `05_final_cam04_exterior_facade.png` | `4` | `-1.7415` | `6.216` | `sky_strength=4.4, sun_strength=1.3854, sun_kelvin=2000.0, sky_kelvin=5150.0, look_index=2.0` | `sky_strength` 撞上限 `4.4`、`sun_kelvin` 撞下限 `2000.0` |
| `05_final_cam05_courtyard_orbit.png` | `4` | `-1.4504` | `3.093` | `sky_strength=1.8531, sun_strength=2.037, sun_elev=16.5, sun_kelvin=2000.0, sky_kelvin=5764.05` | 第 2 步后 `sun_strength` 撞上限 `3.3`，连续两步抬高 `sun_elevation_deg` `16.5°→19.5°→22.5°`、`sun_kelvin` 撞下限 `2000.0` |
| `05_final_cam06_neighborhood_street.png` | `4` | `-2.2468` | `1.132` | `sky_strength=2.3322, sun_strength=0.825, sun_kelvin=2000.0, sky_kelvin=5658.25, look_index=3.0` | `sky_strength` 连升 `1.1→2.9957`（最终步）；`sun_kelvin` 撞下限 `2000.0` |

**`scene_qa compare-lighting` 指标对照**（完整数据见 `qa/r25/lighting_qa.json`）：

| 镜头（vs 参考图） | 判定 | `exposure_stops` | `shadow_stops` | `highlight_stops` | `lit_share` | `saturation` | `warmth` | `local_contrast_ratio` | 主要问题 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_01` vs `01_classroom_golden_hour.png` | **PASS** | `+0.475` | `+0.835` | `+0.391` | `+0.0508` | `-0.0148` | `-0.0156` | `1.009` | 无 |
| `Cam_04` vs `04_exterior_facade_wide.png` | **FAIL** | `+0.406` | `+1.604` | `-0.572` | `+0.0182` | `-0.1612` | `-0.132` | `1.242` | `SHADOWS_CRUSHED` / `SATURATION_MISMATCH` / `COLOR_TEMPERATURE_MISMATCH` |
| `Cam_05` vs `05_courtyard_main_gate.png` | **FAIL** | `+0.501` | `+0.593` | `-0.552` | `-0.1377` | `-0.060` | `-0.0418` | `0.882` | `LIGHT_PATTERN_MISMATCH (0.06 vs 0.20)` |

**成片目视检查**：
- `Cam_06_NeighborhoodStreet`：天空程序云层清晰且太阳附近自动留空；街景各栋按 PR #82–#85 重建后比例、檐口、店铺立面与路面贴合自然，未发现悬空或穿模。
- `Cam_01_ClassroomHero`：当前 `ev=+5.8355` 抬高曝光以补偿室内低受光时，课桌、木地板与黑板区域出现较明显 Cycles 间接光/降噪暗斑（需结合后续室内进光量与样本数/反光板白名单调优）。
- 已将 4 张日景成片及 `lookdev_report.json` 归档于本地 `qa/r25/`（不提交仓库），并通过 `git restore scenes/vintage_old_school/renders/` 还原仓库内已跟踪历史成片，确保旧测零改动。

---

## 三、R24：D7 12 机位看板与 EEVEE / Cycles 标定

### 3.1 R24a 全机位看板摘要（本地 `qa/board_r24.md`）
`uv run python -m tools.replicate board ...` 汇总：**12 camera(s): 9 runnable, 0 ready for final review.**
- `vintage_old_school`（8 镜）：全部 `ref=yes`、`stage=blockout`、可运行（`Cam_02` 当前卡在 `element_missing -> yard_flagpole_and_flag`）。
- `demo_cozy_corner_v4`（1 镜）：`Cam_01_Kiosk` `elements=12, ref=yes, stage=blockout, iters=1, best=0.409`。
- `hillside_approach`（3 镜）：均 `ref=yes, elements=0, iters=0`，待开发机运行 `replicate init --write` 生成 `shot_spec`。

### 3.2 R24b 同一探针下 EEVEE 预览 vs Cycles 成片评分差（容差 `±0.05`）
3 镜（含室内 `Cam_01`、立面 `Cam_04` 与街景 `Cam_06`）各跑一轮 `--stage material --force --skip-preflight` EEVEE 预览与同一探针下的 Cycles `score`，新增 6 行台账（相对路径已校验）：

| 机位 | 轮次 (`EEVEE` / `Cycles`) | `overall` | `layout` | `structure` | `detail` | `elements` | `tone` | `color` | `Δoverall (EEVEE − Cycles)` | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_01_ClassroomHero` | `#12` EEVEE / `#13` Cycles | `0.5790` / `0.7252` | `0.2478` / `0.6793` | `0.1287` / `0.1607` | `0.9448` / `0.9806` | `0.8371` / `0.8371` | `0.7143` / `1.0000` | `0.0196` / `0.5677` | **`-0.1462`** | **偏差**（最大分项差 `color -0.5481`、`layout -0.4315`） |
| `Cam_04_ExteriorFacadeWide` | `#9` EEVEE / `#10` Cycles | `0.5958` / `0.6134` | `0.0000` / `0.1155` | `0.2762` / `0.2403` | `0.9626` / `0.9637` | `0.9471` / `0.9471` | `0.7143` / `0.5714` | `0.0148` / `0.3559` | **`-0.0176`** | **通过**（`color Δ=-0.3411` 与 `tone Δ=+0.1429` 相互抵消） |
| `Cam_06_NeighborhoodStreet` | `#2` EEVEE / `#3` Cycles | `0.6741` / `0.7575` | `0.6071` / `0.7503` | `0.3602` / `0.2552` | `0.8525` / `0.9606` | `0.8534` / `0.8534` | `0.7143` / `1.0000` | `0.1137` / `0.6178` | **`-0.0834`** | **偏差**（最大分项差 `color -0.5041`、`tone -0.2857`） |

- `element_match` 6 轮均为 `0.0`；`elements` 在同探针下两引擎严格一致（`0.8371 / 0.9471 / 0.8534`）。
- **`element_crops.png` 逐组目视结论**：6 轮均未见粉色贴图丢失或全黑异常；但 EEVEE 预览图使用灰/白素色与未绑定 `lookdev` 贴花及未透空树叶卡多边形片，`color` 分仅 `0.0148–0.1137`（Cycles 为 `0.3559–0.6178`），导致室内与街景 EEVEE 总分显著低于 Cycles（`±0.05` 外）；`Cam_04` 总分接近是正负分项抵消所致，`material` 阶段在开发机直接以 EEVEE 总分判定需谨慎或优先校准 `color`/`tone` 权重。

---

## 四、R22：Q1 11 机位目标候选（R22a–c 已完成，R22d/e 阻塞说明）

### 4.1 机位执行与 R22b/c 产物明细

> 按 R21 判定（`ovr_curtain_north` 仍在 `scenes/vintage_old_school/scene_manifest.json` 中），`vintage_old_school|Cam_02_WindowToCourtyard` 本轮依规跳过。

| 场景 | 机位 | 粘土图分辨率 | `assembled` | `sky_fraction` | 粘土图目视结论 | 风格锚点 (`style=`) | `target_jobs.json` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `vintage_old_school` | `Cam_01_ClassroomHero` | `1536×1024` | `216` | `0.0` | 通过：课桌/讲台/黑板/西窗视角正确 | `01_classroom_golden_hour.png` | 已生成（6 变体） |
| `vintage_old_school` | `Cam_03_CorridorTracking` | `1536×1024` | `216` | `0.0` | 通过：含 #71 4.8m 北向延伸走廊与门窗 | `03_corridor_stairwell.png` | 已生成（6 变体） |
| `vintage_old_school` | `Cam_04_ExteriorFacadeWide` | `1536×1024` | `216` | `0.0` | 通过：8 开间长条教学楼与入口门廊无车棚遮挡 | `04_exterior_facade_wide.png` | 已生成（6 变体） |
| `vintage_old_school` | `Cam_05_CourtyardOrbit` | `1536×1024` | `216` | `0.0157` | 通过：操场、旗杆、传达室、校门与梧桐完整 | `05_courtyard_main_gate.png` | 已生成（6 变体） |
| `vintage_old_school` | `Cam_06_NeighborhoodStreet` | `1536×1024` | `216` | `0.0895` | 通过：街道电线杆、商铺与街摊构图清楚 | `05_courtyard_main_gate.png` | 已生成（6 变体） |
| `vintage_old_school` | `Cam_07_CountyBasinOverview` | `1536×1024` | `216` | `0.1538` | 通过：县城鸟瞰、老校园与烟囱群落全景清晰 | `05_courtyard_main_gate.png` | 已生成（6 变体） |
| `vintage_old_school` | `Cam_08_StreetDetailsCloseup` | `1536×1024` | `216` | `0.0485` | 通过：公用电话亭、书报亭与街边近景完整 | `05_courtyard_main_gate.png` | 已生成（6 变体） |
| `demo_cozy_corner_v4` | `Cam_01_Kiosk` | `1536×864` | `21` | `0.0` | 通过：木构茶亭、灯笼、长凳与攀藤砖墙无穿墙 | `00_master_concept.png` | 已生成（6 变体） |
| `hillside_approach` | `Cam_01_StairsUp` | `1536×1024` | `75` | `0.19` | 通过：石阶上行仰视参道、灯柱与牌坊山林 | `01_stairs_up.png` | 已生成（6 变体） |
| `hillside_approach` | `Cam_02_LandingDown` | `1536×1024` | `75` | `0.2223` | 通过：平台回望石阶、错落民居与远山村落 | `02_landing_down.png` | 已生成（6 变体） |
| `hillside_approach` | `Cam_03_Overview` | `1536×1024` | `75` | `0.0869` | 通过：山脚街区与山林参道鸟瞰全景清楚 | `03_overview.png` | 已生成（6 变体） |

- R22b 全部 11 份 `_layout/*.probe.json` 均满足 `abs_leak=False`。
- R22c 检查：`scenes/hillside_approach/refs/` 下 `00_master_concept.png`、`01_stairs_up.png`、`02_landing_down.png`、`03_overview.png` 均已存在于仓库（全部为 `1536×1024` RGB PNG）。

### 4.2 R22d 生图阻塞记录与后续恢复动作
1. `.env` 默认配置的本地中转 `http://127.0.0.1:18080/v1`（`gpt-image-2.6`）当前端口未监听（TCP `WinError 10061`）。
2. 按用户确认改用本地已启动的 `http://127.0.0.1:3000/v1` 与模型 `gpt-image-2`（通过环境变量 `IMAGE_GEN_IGNORE_DOTENV=1` 沿用系统环境中的有效 `OPENAI_API_KEY`，`GET /v1/models` 返回 `HTTP 200`，本地 `.env` 已还原未提交）。
3. 实跑 `scenes/demo_cozy_corner_v4/refs/target_jobs.json --workers 1`（6 张）时，6 条任务每条均内部重试 3 次，**连续 18 次请求全部返回**：
   `Error code: 503 - The image generation tool encountered an error. Please try again.`
4. 未生成任何目标候选 PNG；待 `18080` 或 `3000` 上游生图通道恢复后，直接重跑 3 条 `batch_image_gen` + 11 镜 `replicate candidates` 即可衔接 R22d/e 闭环。

---

## 五、全量门禁结果

- `uv run ruff check .`：通过（`0` 错误）
- `uv run ruff format --check .`：通过
- `uv run pytest -q`：通过
- `scenes/vintage_old_school/renders/`：已跟踪成片零变更；`.env`、`.blend`、`renders/`、`qa/board_r24.md`、`qa/r25/*.png`、`qa/r25/lookdev_report.json` 均未纳入提交。
