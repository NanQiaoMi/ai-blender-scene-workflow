# 渲染机第 3 轮实测报告（R5–R8：P1 / P2 / P3 / P5, 2026-12-07）

> 依据 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 9–12 节，在 Windows + RTX 4060 + Blender 5.1.2 渲染机上验证叠栈 PR 链顶端 `feat/material-standards`（#53，叠合 #48 P1 + #50 P3a + #51 P3b + #52 P5 + #53 P2）。**R5、R6、R7、R8 全部按标准跑通**，并在真实 Blender 环境下拦截并修复了 1 处无 `PIL` 崩溃阻塞 Bug（见问题 #1）。

## 1. 测试环境与标准回报

```text
环境：Blender 5.1.2 / Python 3.13.14 / Windows / NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB) / commit 5a49981
R5（v4 通用 lookdev）：R5a/R5b 均退出码 0（修补 material_standards 无 PIL 降级后）；assembled=9 slots=71 bevel=0 errors=0 warnings=0 none_slots=[]；ev=-0.354，12 个带贴图槽位纹理正常，4 个缺贴图槽位呈预期纯色
R6（vintage 等效迁移）：plan errors=0 warnings=0（仅 SLOT_METAL_IRON info 豁免）；none_slots=[]；slots_bound=777 bevel_objects=75 hooks=(wall_weeds=70, fallen_leaves=140, animated_pivots=6) anim_strip=4；compare OK 13/13（layout=1.000, structure=0.999–1.000, color=0.998–1.000, mad≤0.002）；Cam_01 overall 旧=0.665 新=0.666（Δ=0.001）；Cam_04 overall 旧=0.456 新=0.456（Δ=0.000）
R7（P5 分阶段闭环）：preflight Cam_01 errors=(0,0,2,2,2,2)；Cam_04=(0,0,6,6,6,6)（secondary 起均为已知 TIER_UNDER）；init Cam_02 元素数=30 P0=5（P1=12, P2=13，清单零改动）；Cam_01 blockout iter_011 overall=0.495 passed=False（structure=0.118 < 0.30, detail=0.256, elements=0.868）
R8（P2 材质族审计）：vintage plan errors=0 warnings=0；全量 114 资产审计 build_errors=0，passed=59/114，with_findings=55（R2 13 件资产对比 zero diff）；23 件 SLOT_DADO_GREEN 资产中 Zone 1 4 件与外立面 2 件全过木作规则（sharp_edge_ratio 0.3%–15.3% ≤ 30%），未重建 B2–B5 批次 13 件触发 DETAIL_HARD_EDGES_WOOD（32.1%–83.4% > 30%）
```

---

## 2. 本轮发现并修复的阻塞 / 兼容代码问题

### 修复 #1（P2 / R5a 阻断 Bug）：Blender 内置 Python 无 `PIL` 导致 `tools/lookdev.py` 启动即崩溃
- **触发位置**：[blender_lib/material_standards.py](../blender_lib/material_standards.py) `image_stats()` / `_image_stats()`，经 `blender_lib/lookdev_runtime.py::run_lookdev()` 调用 `plan_from_manifest_path(manifest_path, validate=True)` 时在 Blender 5.1.2 内触发：
  ```text
  File "blender_lib/material_standards.py", line 278, in _image_stats
    from PIL import Image
  ModuleNotFoundError: No module named 'PIL'
  ```
- **根因**：`shot_fidelity.py` / `tone_stats.py` 均注记 Blender 内置 Python 只有 `numpy` 没有 `PIL`，而 PR #53 的 `material_standards.py::image_stats` 仅捕获了 `(OSError, ValueError)`，未捕获 `ImportError`。
- **修复**：在 [blender_lib/material_standards.py](../blender_lib/material_standards.py) `image_stats()` 中补充捕获 `ImportError`，在无 `PIL` 的 Blender 运行时优雅跳过像素统计（`return None`，由外部 `uv run python -m tools.lookdev plan --strict` 负责完整 PIL 像素检查），并在 [tests/test_material_standards.py](../tests/test_material_standards.py) 新增 `test_image_stats_returns_none_without_pil` 单测锁定。

### 修复 #2（R0 / Windows 兼容）：`tools/replicate.py::portable_path()` POSIX 路径前缀脱敏
- 与 PR #44/#49 相同，修复了 Windows 下 `Path("/somewhere/else/render.png").is_absolute()` 返回 `False` 导致 `test_portable_path_never_leaks_absolute_paths` 失败的问题，修复后全量 **361 passed**。

---

## 3. 分项实测详情

### 3.1 R5 — `demo_cozy_corner_v4` 通用 lookdev 冒烟（P3a）
- `uv run python -m tools.lookdev plan scenes/demo_cozy_corner_v4/scene_manifest.json`：`errors=0 warnings=4`（4 个缺图警告，无 `std_*` 报错）。
- **R5a (`--no-render`)**：退出码 0，`assembled=9, slots=71, bevel=0, none_slots=[], errors=0, warnings=0`。
- **R5b (渲染 `final_camera.png`)**：退出码 0，`ev=-0.354 (match_reference, p50=0.13711 / target=0.14)`，OptiX + AgX 正常；肉眼核查茶铺木瓦砖石、暖帘、菜单黑板、灯笼发光与玻璃反射均正常，4 个已知未配贴图槽位（陶罐、门帘侧片、路面标线、铁件）呈预期纯色，无洋红丢图或全黑/全白故障。

### 3.2 R6 — `vintage_old_school` 等效迁移验收（P3b，全量 13 张图）

- **R6a（旧脚本 `lookdev_and_render.py`）**：退出码 0，`NONE_SLOTS: []`，`loaded=114, slots_bound=773`。
- **R6b（新入口 `tools/lookdev.py`）**：退出码 0，`NONE_SLOTS: []`，`rebuilt=77, assembled=114, slots_bound=777, bevel_objects=75, atmosphere=(volumes=1, motes=1, lights=5), hooks=(wall_weeds=70, fallen_leaves=140, animated_pivots=6), errors=[], warnings=["assign 'tree_' replaced no material slot"]`。
- **R6c 逐镜像素/结构对比（13/13 `OK`，阈值 `>= 0.98`）**：

| 文件 | layout | structure | color | mad | 结果 |
| --- | --- | --- | --- | --- | --- |
| `05_anim_f001.png` | `1.000` | `0.999` | `0.999` | `0.002` | **OK** |
| `05_anim_f040.png` | `1.000` | `1.000` | `0.998` | `0.002` | **OK** |
| `05_anim_f080.png` | `1.000` | `1.000` | `0.998` | `0.002` | **OK** |
| `05_anim_f120.png` | `1.000` | `1.000` | `0.998` | `0.002` | **OK** |
| `05_final_cam01_classroom_golden.png` | `1.000` | `1.000` | `0.998` | `0.001` | **OK** |
| `05_final_cam01_dusk_mood.png` | `1.000` | `1.000` | `0.999` | `0.001` | **OK** |
| `05_final_cam02_window_courtyard.png` | `1.000` | `1.000` | `0.999` | `0.002` | **OK** |
| `05_final_cam03_corridor_golden.png` | `1.000` | `1.000` | `1.000` | `0.000` | **OK** |
| `05_final_cam04_exterior_facade.png` | `1.000` | `1.000` | `1.000` | `0.001` | **OK** |
| `05_final_cam05_courtyard_orbit.png` | `1.000` | `1.000` | `1.000` | `0.000` | **OK** |
| `05_final_cam06_neighborhood_street.png` | `1.000` | `1.000` | `1.000` | `0.000` | **OK** |
| `05_final_cam07_county_basin_overview.png` | `1.000` | `1.000` | `1.000` | `0.000` | **OK** |
| `05_final_cam08_street_details_closeup.png` | `1.000` | `1.000` | `1.000` | `0.000` | **OK** |

- **R6d 复刻评分对比（`--no-record`，阈值 `<= 0.02`）**：
  - `Cam_01_ClassroomHero`：旧 `overall=0.665`（`layout=0.670, structure=0.163, detail=0.912, tone=1.000, color=0.705`） vs 新 `overall=0.666`（`layout=0.670, structure=0.163, detail=0.912, tone=1.000, color=0.703`）→ **Δ = 0.001**
  - `Cam_04_ExteriorFacadeWide`：旧 `overall=0.456`（`layout=0.091, structure=0.264, detail=0.985, tone=0.571, color=0.077`） vs 新 `overall=0.456`（`layout=0.091, structure=0.264, detail=0.985, tone=0.571, color=0.077`）→ **Δ = 0.000**

### 3.3 R7 — 分阶段复刻闭环冒烟（P5）
- **R7a 六阶段 `preflight`**：
  - `Cam_01_ClassroomHero`：`blockout=0 err`, `primary=0 err`, `secondary/tertiary/material/light=2 err`（均为已知 `TIER_UNDER`: `arch_cast_iron_radiator`, `prop_window_couplet`；`material/light` 另含 1 条豁免 warning `LOOKDEV_std_metallic`）。
  - `Cam_04_ExteriorFacadeWide`：`blockout=0 err`, `primary=0 err`, `secondary/tertiary/material/light=6 err`（均为 `TIER_UNDER`: `ext_facade_corner_pilaster`, `ext_rain_gutter_downspout`, `site_stone_walkway`, `site_flowerbed_border`, `yard_notice_kiosk`, `foliage_flowerbed_shrubs`；`material/light` 另含 1 条豁免 warning）。
- **R7b `replicate init`**：`Cam_02_WindowToCourtyard` 生成 `30` 个元素（`P0=5, P1=12, P2=13`），含遮挡与 craft 提醒，`scene_manifest.json` `git diff` 为空。
- **R7c `Cam_01` `blockout` 粘土冒烟**：`iter_011` 正常跑通并写入 [Cam_01_ClassroomHero.ledger.jsonl](../scenes/vintage_old_school/replication/Cam_01_ClassroomHero.ledger.jsonl)，`stage="blockout"`, `overall=0.4948`, `structure=0.1179 < 0.30`, `detail=0.2562`, `elements=0.8675`, `passed=False`（未晋级 `primary`）。

### 3.4 R8 — 材质族标准 Gate 3 全量审计（P2）
- `uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict`：`errors=0 warnings=0`（唯一 info：`SLOT_METAL_IRON` `std_metallic` 豁免）。
- 全量 114 件资产 Blender 审计：`build_errors=0`，`passed=59/114`（`hero 26/53`, `mid 21/42`, `small 12/19`），`with_findings=55`；与 R1 的 13 件资产对比 `DIFF_IN_R2=[]`（非 DADO 资产无任何意外漂移）。
- **23 件使用 `SLOT_DADO_GREEN` 的资产**：
  - 已精修批次全部达标（0 条木作硬边超标）：`arch_wall_front_blackboard` (`0.153`), `arch_wall_back_solid` (`0.104`), `arch_wall_window_bay_frame` (`0.076`), `arch_classroom_door_frame` (`0.111`), `ext_window_green_casement` (`0.007`), `ext_entrance_door` (`0.003`)；
  - 尚未精修的 B2–B5 批次（共 13 件）按预期新增触发 `DETAIL_HARD_EDGES_WOOD`（`sharp_edge_ratio` `0.321`–`0.834 > 0.30`）：`arch_corridor_outer_window_wall` (`0.740`), `arch_corridor_transom_wall` (`0.321`), `env_alley_courtyard_house` (`0.620`), `env_corner_tuck_shop` (`0.422`), `env_street_newspaper_kiosk` (`0.361`), `env_street_repair_stall` (`0.373`), `env_town_cinema_hall` (`0.387`), `env_town_courtyard_compound` (`0.689`), `env_town_post_clinic` (`0.797`), `env_town_supply_coop` (`0.834`), `env_town_two_story_shophouse` (`0.705`), `env_vintage_apartment_block` (`0.829`), `prop_town_bus_stop_kiosk` (`0.355`)。

---

## 4. 合并与后续建议

1. **PR #50 / #51 / #52 / #53 的基础设施已全部实机验收通过**（包含本分支附带的 `material_standards.py` 无 PIL 降级修复与 `portable_path` 修复后，P3a 冒烟、P3b 13/13 等效迁移、P5 分阶段闭环与 P2 Gate 3 材质分组全部验证通过）。
2. **`lookdev_report.json` 中 1 条非阻断提示**：`assign 'tree_' replaced no material slot`（因各树种已按具体资产名匹配材质），可在后续清理 `lookdev.json` 时顺手去掉该冗余规则。
3. **场景层既有待修项**（与第 2 轮一致）：`Cam_04` 外立面直射光遮挡、`R1` 4 件几何预算未过资产、`TIER_UNDER`（`Cam_01` 2 处、`Cam_04` 6 处）及 `clay_dome` 低反差灰雾仍待下一轮场景迭代解决。
