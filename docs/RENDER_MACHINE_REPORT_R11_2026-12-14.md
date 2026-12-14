# 渲染机验证报告 R11（2026-12-14：R27 成片太阳搜索 / R28 E4–E7 试点 Cycles 验收 / E5 导入回归修复）

> 基线提交：`1549c15`（`origin/main`，已合入 PR #86–#99：E1–E7 闭环与组件套件 v2 重建）
> 测试分支：`chore/render-machine-verify-r11-2026-12-14`
> 运行环境：Blender 5.1.2 / Python 3.13 / Windows / NVIDIA RTX 4060 Laptop GPU (8GB)
> 分工说明：**R26（大批量生图队列）按用户明确指令交由 Mac 负责，本轮未在 Windows 渲染机运行。**

---

## 一、标准回报摘要（对应 `docs/RENDER_MACHINE_TESTING.md` §31–32）

```text
环境：Blender 5.1.2 / Python 3.13 / Windows / NVIDIA GeForce RTX 4060 8GB / base 1549c15

R27（fix/lookdev-sun-search 复测）：
  pytest 通过（test_d5_lighting + test_lookdev 71 passed；两场景清单 valid；lookdev plan --strict 均 errors=0 warnings=0）；
  Cam_01 sun 303.0°/28.5° lit 0.0273（不再 SUN_BLOCKED）；Cam_04 sun 315.8°/28.5° lit 0.1836（>=0.12，与 R25b 探针一致）；
  Cam_05 sun 198.7°/22.5° lit 0.2222（>=0.12；vs R25b 探针 213.7°/28.5° lit 0.1502）；Cam_06 sun 228.0°/16.5° lit 0.0232；
  compare-lighting（qa/r27/lighting_qa.json 原样）：
    Cam_01 FAIL (exposure=-0.22st shadows=+0.61st lit=+0.05 warm=+0.09 localC×0.83)
    Cam_04 FAIL (exposure=+0.46st shadows=+1.12st lit=-0.00 warm=-0.10 localC×1.25 dapple×0.65)
    Cam_05 FAIL (exposure=+0.16st shadows=+0.88st lit=+0.06 warm=-0.11 localC×1.09 dapple×0.39)
  撞限参数：sun_kelvin 护栏均保持在区间内（Cam_04/Cam_05 迭代末尾触及下限 2500 K / 2400 K，但最佳步骤选在 2807.7 K / 2635.6 K；Cam_06 选定 2500.0 K 触下限；Cam_01 最低 2100.0 K 后回弹）；Cam_04 迭代 #2 触及 sky_strength 上限 4.4（最佳步选在 2.0171）
  目视问题：Cam_01 阳光直接射入室内、R25c 暗斑基本消除但略偏暖饱和；Cam_04/05 阳光与投影明显且法桐树冠碎裂透天，但主砖墙/院中树影斑驳仍少于参考图

R28（E4–E7 试点 Cycles 验收）：
  Cam_04 Cycles lookdev_overall=0.476/detail=0.967（layout=0.166 structure=0.265 tone=0.429 color=0.448；--no-record 无探针致元素 unverified）
    compare-lighting=FAIL (exposure=+0.46st shadows=+1.12st warm=-0.10 dapple=0.24 vs 0.38) / sharpness=PASS (mean=117.13 std=47.37 lap_var=398.61 | likeness=37.6 edgeF1=0.38 gradeDE=11.6 squint_r=0.15)
  Cam_01 Cycles lookdev_overall=0.392/detail=0.784（layout=0.157 structure=0.133 tone=0.571 color=0.194；--no-record 无探针致元素 unverified）
    compare-lighting=FAIL (exposure=-0.25st shadows=+1.41st lit=+0.21 dapple=0.05 vs 0.32) / sharpness=PASS (mean=105.35 std=65.96 lap_var=375.51 | likeness=34.1 edgeF1=0.25 gradeDE=7.3 squint_r=0.28)
  显存与目视结论：RTX 4060 8GB 全程无 OOM（vintage 216 资产全量重建+5 镜、hillside 75 资产全量重建+1 镜均零错误）。Cam_04 错缝砌石壁柱、门廊齿饰、多层花池及 6800 单片叶法桐透天无图板穿帮表现优秀；hillside Cam_01 主石阶踏步、水平 V 槽挡土墙与牌坊雕琢细腻，但两侧商铺未入画、山坡大面积裸露高空泥土斜面与平铺绿草、远山植被仅零星数棵，确认需进入次轮摆放与地形植被密度迭代。
```

---

## 二、发现并修复的上游回归（Commit 1）

在清理本地旧 `asset.blend` 缓存并运行 `tools/lookdev.py` 全量重建 `vintage_old_school` 资产时，Blender 5.1.2 立即在 `context_distant_treeline_3d/build.py` 报错终止：

- **报错**：`ImportError: cannot import name '_add_branch' from 'scenes.vintage_old_school.assets.tree_sycamore_hero_a.build'`
- **根因**：PR #96（E5）将 `tree_sycamore_hero_a/build.py` 重写为 32 行 Nature Kit v2 包装脚本，删去了旧版内部辅助函数 `_add_branch`、`_add_leaf_cluster`、`_finalize_tree_mesh`、`_add_welded_trunk`，而另外两个资产脚本仍直接从该文件导入它们（之前可能因未清旧 `.blend` 缓存未被触发）。
- **修复内容**：
  1. 提取这 4 个遗留树形辅助函数至同目录共享模块 `scenes/vintage_old_school/assets/_tree_utils.py`。
  2. 更新 `scenes/vintage_old_school/assets/context_distant_treeline_3d/build.py` 与 `scenes/vintage_old_school/assets/tree_locust_old_courtyard/build.py` 从 `_tree_utils` 导入。
  3. 新增静态守卫测试 `tests/test_asset_builder_imports.py`（扫描所有 `scenes/*/assets/*/build.py`，校验任意跨资产 `build.py` 导入符号均在目标文件中真实存在），防止后续套件迁移再次打断兄弟资产。

---

## 三、R27：成片太阳搜索复测（`vintage_old_school`，Cycles 96 samples / OPTIX）

为防止 PR #95/#96（E4/E5）改动 `blender_lib/kits/*.py` 后仍复用旧版 `asset.blend`，本轮在渲染前清空了 `scenes/vintage_old_school/assets/*/asset.blend` 与 `scenes/hillside_approach/assets/*/asset.blend`，确认 `lookdev.py` 全量重建 **216/216** 资产（`slots=1194, bevel=200, renders=5, errors=0, NONE_SLOTS=[]`）。

### 3.1 `lookdev_report.json` 太阳搜索与 `solve_tone` 轨迹

| 成片 | 太阳方向 (`rot` / `elev`) | `sun_lit_share` | 选定 `ev` / `error` | `sun_kelvin`（区间） | 撞限参数记录 |
| --- | --- | --- | --- | --- | --- |
| `05_final_cam01_classroom_golden.png` | `303.0°` / `28.5°` | `0.0273`（>0.02） | `+2.7409` / `2.444` | `2100.0`（`2000..4000 K`） | 均未撞死上下限（`ev` 由 R25c `+5.84` 降至 `+2.74`，`sky_strength` 保持 `1.1`） |
| `05_final_cam04_exterior_facade.png` | `315.8°` / `28.5°` | `0.1836`（≥0.12） | `-2.5591` / `3.923` | `2807.7`（`2500..4500 K`） | 选定步未撞限；后续探测步 #2/#3 `sky_strength` 触上限 `4.4`、`sun_kelvin` 触下限 `2500.0` |
| `05_final_cam05_courtyard_orbit.png` | `198.7°` / `22.5°` | `0.2222`（≥0.12） | `-2.4888` / `2.753` | `2635.6`（`2400..4400 K`） | 选定步未撞限；后续探测步 #2/#3 `sun_kelvin` 触下限 `2400.0` |
| `05_final_cam06_neighborhood_street.png` | `228.0°` / `16.5°` | `0.0232` | `-1.8086` / `1.110` | `2500.0`（`2500..4500 K`） | 选定步 `sun_kelvin` 触下限 `2500.0`；`sky_strength` 保持 `1.1` 未攀升 |

> 注：对比 R25b 粘土探针（`Cam_04` `314.3°/28.5° lit=0.1719`、`Cam_05` `213.7°/28.5° lit=0.1502`），R27 中 `Cam_04` 高度同为 `28.5°` 且受光占比 `0.1836 >= 0.12`；`Cam_05` 停在预设方位 `198.7°`、仰角 `22.5°` 即满足 `lit=0.2222 >= 0.12`（R10/R25c 未搜太阳时仅 `0.0631`）。

### 3.2 `scene_qa compare-lighting`（`qa/r27/lighting_qa.json`）

| 镜头（vs 参考） | 判定 | `exposure` | `shadows` | `highlight` | `lit_share` | `saturation` | `warmth` | `localC` | `dapple` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `Cam_01` vs `01_classroom_golden_hour.png` | **FAIL** | `-0.223` | `+0.607` | `+0.760` | `+0.0466` | **`+0.1760`** | **`+0.0899`** | `0.828` | `0.0919 vs 0.2403` |
| `Cam_04` vs `04_exterior_facade_wide.png` | **FAIL** | `+0.460` | **`+1.117`** | `-0.248` | `-0.0023` | **`-0.1554`** | **`-0.1047`** | `1.248` | **`0.2450 vs 0.3787`**（×`0.647`） |
| `Cam_05` vs `05_courtyard_main_gate.png` | **FAIL** | `+0.158` | `+0.878` | `-0.304` | `+0.0573` | `-0.1188` | **`-0.1082`** | `1.091` | **`0.1415 vs 0.3665`**（×`0.386`） |

### 3.3 目视复核结论
- **Cam_01**：阳光首次真实斜射入窗并洒在课桌与木地板上，R25c 中大面积间接光降噪暗斑已基本消失；唯室内整体过暖偏艳，需微调金光色温或饱和度。
- **Cam_04**：太阳斜照右侧地面与上部立面，阴影暗部从 R25c 的 `+1.60st` 改善至 `+1.12st`，门廊/壁柱投影明确；前景左侧树冠不再是大方块/叶片卡团，而是透天稀疏的 4 级自然分枝叶片；主砖墙区域仍缺大块斑驳树影。
- **Cam_05**：操场地面不再被整片阴影遮死（`lit_share` 从 R25c 的 `0.0631` 升至 `0.2581`，略高于参考 `0.2008`），长椅与门廊投影清晰，仅院中地面树影斑驳偏少。
- **Cam_06**：街面重构楼栋、电线杆、货车与远景云天层次自然，无穿模/悬空/明显噪点。
- **仓库保护**：已将 4 张 `vintage_old_school` 成片及 `lookdev_report.json` 归档于本地 `qa/r27/`（不入库），并运行 `git restore scenes/vintage_old_school/renders/` 确保旧跟踪成片零改动。

---

## 四、R28：E4–E7 两大试点 Cycles 验收

| 试点镜头 | `replicate score --mode lookdev --no-record` | `compare-lighting` (`qa/r28/*_lighting.json`) | `check-render --check-sharpness` | 显存与构建 |
| --- | --- | --- | --- | --- |
| `vintage_old_school:Cam_04_ExteriorFacadeWide` | `overall=0.476`（`layout=0.166, structure=0.265, detail=0.967, tone=0.429, color=0.448`, `passed=False`） | **FAIL**：`SHADOWS_CRUSHED (+1.12st)`, `SATURATION (-0.16)`, `WARMTH (-0.10)`, `DAPPLE_MISSING (0.24 vs 0.38)` | **PASS**：`mean=117.13 std=47.37 blown=0.0% crushed=0.058% lap_var=398.61 \| likeness=37.6 edgeF1=0.38 gradeDE=11.6 squint_r=0.15` | `216` 资产全建，RTX 4060 零 OOM |
| `hillside_approach:Cam_01_StairsUp` | `overall=0.392`（`layout=0.157, structure=0.133, detail=0.784, tone=0.571, color=0.194`, `passed=False`） | **FAIL**：`SHADOWS_CRUSHED (+1.40st)`, `LIGHT_PATTERN (lit 0.39 vs 0.18)`, `DAPPLE_MISSING (0.05 vs 0.32)` | **PASS**：`mean=105.35 std=65.96 blown=0.0% crushed=0.271% lap_var=375.51 \| likeness=34.1 edgeF1=0.25 gradeDE=7.3 squint_r=0.28` | `75` 资产全建 (`slots=222, bevel=90, warnings=0, errors=0`)，RTX 4060 零 OOM |

- **关于 `replicate score --mode lookdev --no-record` 低分与 `P0/P1 elements not ok` 说明**：未加 `--probe` 时元素检查均为 `element_unverified`，且 E6 刚升级至 v4 评分口径，属新基线记录；核心结构密度 `Cam_04 detail=0.967 >= 0.85` 达标。
- **`hillside_approach:Cam_01_StairsUp` 专项目视与迭代建议**：
  - **做得好的**：花岗岩砌石台阶踏步块面、抱鼓石、两侧带水平 V 槽与扶壁柱的挡土墙、顶部石灯笼与牌坊檐口雕刻清晰、接缝规整；左阔叶树与右针叶树体态自然；`sun_rotation_deg=225.0, sun_elevation_deg=20.0, sun_lit_share=0.4219` 光照方向感强。
  - **明确需进入次轮摆放与场景完善的问题**：
    1. 两侧商铺（`shop1..4`、`shops_left`/`shops_right`）完全在 16:9 画框之外，前景路面两侧为大面积单调平铺绿草，阶梯底部与道路衔接处存在轻微黑缝；
    2. 牌坊与挡土墙后方直接露出一整面平坦裸土山坡斜墙（无天空、无退层山脊），远山与坡面树木仅左右各见一两株，缺少密集 `hill_forest` 群落遮挡坡面与投射斑驳树影（当前 `dapple=0.05` vs 参考 `0.32`）；
    3. 当前相机距石阶偏正面低机位（`edgeF1=0.25, layout=0.157`），后续可结合目标图与视角拉远/垫商铺入画完成次轮摆放迭代。

---

## 五、全量本地门禁

- `scenes/vintage_old_school/renders/`：已跟踪成片零改动
- 路径隐私扫描（拟提交文档、JSON、源码与测试）：零本机绝对路径与用户名泄露
- `uv run ruff check .`：通过
- `uv run ruff format --check .`：通过
- `uv run pytest -q`：通过
