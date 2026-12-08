# 渲染机实测报告（Round 6：R15 / R16 / R17 / R18 老校园 P6c 全栈联合验收）

> 目标受众：开发机（Mac 端）AI / 维护者。本报告基于 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 19–22 节（R15、R16、R17、R18），在 Windows 渲染机上对合入 PR #63 修复后的 P6c 最终栈顶 `feat/vintage-foliage-landmarks`（PR #62 + #64 + #65 + #66，基线 commit `cf243d5` + `e957f7f`）执行一次完整端到端验收，并与本机留存的 R14a 迁移前基准 `_p6c_base/` 逐镜对比。

## 1. 环境与基线摘要

- **测试分支**：`chore/render-machine-verify-r6-2026-12-08`（基于 `feat/vintage-foliage-landmarks` @ `cf243d5`，已干净合入 `feat/vintage-shell-interior` @ `e957f7f` 含 PR #63 无 PIL / Windows `portable_path` / `lookdev_runtime` 过期资产重导修复）
- **环境**：Blender 5.1.2 / Python 3.13.14 (`uv`) / Windows / NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB)

### 模板格式汇总（可直接对照第 19 / 20 / 21 / 22 节）

```text
环境：Blender 5.1.2 / Python 3.13.14 / Windows / RTX 4060 Laptop GPU / P6c-5 cf243d5 (+PR#63 e957f7f)
R15：迁移后 Cam_01 clay=0.488 lookdev=0.631 (Δ=-0.035，外墙/天光变化)，Cam_04 clay=0.542 lookdev=0.462 (基准见 R14：0.495/0.666，0.552/0.456)；compare 成片 layout>=0.870 9/9 通过（严格 0.98 线 0/9）、粘土 layout>=0.85 7/8（仅 Cam_04 clay 0.816）；build PASS 11/11；detail FAIL（套件）：0；贴地 / 穿插问题：院内/街道道具贴地正常；但 st_bay 两侧排水边沟下沉至 z<-0.30 而 land_ground 未开挖，导致整条马路两侧边缘穿出明亮绿草条（SLOT_GRASS_MEADOW）；已知风险出现了哪些：透过南半部一层窗可见空场；木校牌在柱左侧有微缝不穿插；门楣校牌已由 P6c-3 补回
R16：Cam_01 clay=0.488 lookdev=0.631，Cam_04 clay=0.542 lookdev=0.462；compare 成片 layout>=0.85 9/9（Cam_03 layout=0.884 / Cam_05 layout=0.941）、粘土 layout>=0.85 7/8；build PASS 26/26（含 site_main_iron_gate_Sign/_SignBack 与挂钩带伞）；detail FAIL：0/26；院门校牌朝向：正（街道侧清晰正读「红星小学」，非镜像）；贴地 / 穿插问题：走廊 10 件与院子 12 件全贴地贴墙无穿插；已知风险出现了哪些：均未出异常
R17：Cam_01 clay=0.488 lookdev=0.631，Cam_04 clay=0.542 lookdev=0.462；compare 成片 layout>=0.85 9/9（Cam_06 layout=0.870 / Cam_08 layout=0.910）；build PASS 12/12（standing_fan _Rotor 挂在 PIVOT_FAN_BLADES_STAND 下，repair_stall 13198 面 PASS）；detail FAIL：0/12；电线搭杆：正常（每排 4 根、11 m 间距贴地且灯朝 -Y，垂线两端准确搭在瓷瓶上，未遮挡阳光小卖部招牌）；贴地 / 穿插问题：宣传栏前铸铁井盖平贴人行道石板，小卖部/报刊亭未穿墙或压路沿（仅两辆三轮车原样停于车道，同上见路面边沟绿草条）；已知风险出现了哪些：均未触发问题
R18：Cam_01 clay=0.488 lookdev=0.631，Cam_04 clay=0.542 lookdev=0.462；compare 成片 layout>=0.85 9/9（Cam_02 0.943 / Cam_06 0.870 / Cam_07 0.995 / Cam_08 0.910）；build PASS 9/9（含 courtyard_house 64988 面、tv_relay_tower 53502 面全 PASS）；detail FAIL：0/9（全场景 149 项仅 8 项未改动的历史镇屋/落叶保留旧 findings）；screen-budget under=0；地标位置 / 烟：水塔/烟囱锅炉房/红白铁塔三者分离站立不穿插不悬空（静态 lookdev 不含动态冒烟）；植物 alpha：柏树/绿篱/花坛/草丛均真实镂空；贴地 / 穿插问题：爬山虎贴合主楼西墙、巷子小院未穿墙压路沿；已知风险出现了哪些：均未触发阻塞风险
```

---

## 2. 纯 Python 与静态门禁（R15a–R18a & 全仓）

> 清理坑记录：切到新栈顶前，本机磁盘残留了 3 个 P6c-2 已退役旧资产的未跟踪目录（`ext_facade_wall_bay_l2`、`ext_brick_foundation_plinth`、`ext_roof_ridge_and_eaves`，内含之前构建的 `asset.blend`/`__pycache__`/`clay_renders`），导致相关存在性测试报错；清理这 3 个残留未跟踪目录后全仓测试立即全绿。建议在手册提示清理或在单测中改为检查 `build.py` 是否存在。

| 检查命令 | 结果 | 关键实测数值 |
| --- | --- | --- |
| P6c 相关 8 个测试集（R15a–R18a + lookdev/material/outdoor） | PASS (`0`) | `359 passed in 74.87s` |
| 全仓 `uv run pytest -q` | PASS (`0`) | **`755 passed in 108.84s`** |
| `uv run ruff check .` / `uv run ruff format --check .` | PASS (`0`) | `All checks passed!`，`471 files already formatted` |
| `manifest_tool validate` / `kit-expand` | PASS (`0`) | `[OK]`，`environments=8 added=0 updated=0 orphans=0 pruned=0` |
| `manifest_tool screen-budget` | PASS (`0`) | `cameras=8 assets=149 under=0 over=9 unseen=0`（达成 **`under=0`**） |
| `tools.lookdev plan --strict` | PASS (`0`) | `materials=88 (slots=19, textured=17, flat fallback=0) errors=0 warnings=0` |
| `tools.replicate spec-check` | PASS (`0`) | `2 camera(s)`, `errors=0 design_gaps=0 warnings=0` |

---

## 3. Blender 单资产构建、子物体检查与 Gate 3 细节审计（R15b–R18b）

### 3.1 全部 57 个单资产独立 `build.py` 构建

在 Blender 5.1.2 (`--factory-startup --python-exit-code 1`) 下逐一执行：
- **R15b (11/11 PASS)**：`ext_facade_wall_bay_l1` (13466面)、`ext_window_green_casement` (5656面)、`ext_pitched_roof_main` (101926面)、`ext_entrance_portico_canopy` (4731面)、`ext_adjacent_school_wing` (10933面)、`site_courtyard_terrain` (30450面)、`site_perimeter_brick_wall` (13238面)、`site_main_iron_gate` (42566面)、`site_flowerbed_border` (6154面)、`st_bay` (20232面)、`land_ground` (9625面)。
- **R16b (25/25 新增 + 院门共 26/26 PASS)**：走廊 10 件、外立面 3 件、院子 12 件全部 `[detail] -> PASS`。
- **R17b (12/12 PASS)**：`env_corner_tuck_shop` (53522面)、`env_street_utility_poles` (10596面)、`env_street_power_lines_span` (4464面)、`env_street_newspaper_kiosk` (10732面)、`prop_vintage_standing_fan` (6910面)、`prop_street_vendor_pushcart` (18110面)、`prop_vintage_cargo_tricycle` (16870面)、`env_vintage_payphone_booth` (3756面)、`env_street_repair_stall` (13198面 `tier=mid -> PASS`)、`prop_street_bulletin_signpost` (10540面)、`prop_street_coal_stove_set` (7474面)、`prop_cleaning_corner_set` (12318面)。
- **R18b (9/9 PASS)**：5 项植物 (`1750–3014` 面)、`env_alley_courtyard_house` (`tier=hero 64988` 面 `-> PASS`)、`env_county_landmarks_tower` (26254面)、`env_county_smokestack_boiler` (33432面)、`env_county_tv_relay_tower` (`tier=mid 53502` 面 `-> PASS`)。

### 3.2 关键子物体 / 枢轴实查

- `site_main_iron_gate/asset.blend` 实含对象：`['site_main_iron_gate', 'site_main_iron_gate_Sign', 'site_main_iron_gate_SignBack']`。
- `prop_vintage_standing_fan/asset.blend` 实含父子关系：`('PIVOT_FAN_BLADES_STAND', 'prop_vintage_standing_fan')`、`('prop_vintage_standing_fan_Rotor', 'PIVOT_FAN_BLADES_STAND')`。

### 3.3 全场景 Gate 3 细节审计（`qa/detail_budget_r18.json`）

- **`audited=149, build_errors=0, with_findings=8`**（较 R14 迁移前 `with_findings=51` 大幅收敛，**R15–R18 全部 57 个迁移与新建资产 0 FAIL**）。
- 仅剩的 8 项均属未改造的历史资产：`foliage_fallen_leaf_geo` (1)、`env_vintage_apartment_block` (3)、`env_town_supply_coop` (4)、`env_town_cinema_hall` (4)、`env_town_post_clinic` (5)、`env_town_two_story_shophouse` (5)、`env_town_courtyard_compound` (5)、`prop_town_bus_stop_kiosk` (5)。

---

## 4. 全量渲染、复刻打分与 `_p6c_base/` 逐镜对比

- **Cycles `tools/lookdev.py`**：耗时 **`523.0 s`**，退出码 `0`，`rebuilt 110 assets`、`assembled=149`、`slots=863`、`bevel=75`、`renders=9`、`errors=0`、`none_slots=[]`、`warnings=1`（仅剩历史 `assign 'tree_' replaced no material slot`）。
- **8 机位粘土探针**：全数退出码 `0`、`missing=0`、`clay_slots=782`。

### 4.1 `Cam_01` / `Cam_04` 复刻打分 vs R14a 基准

| 镜头与模式 | R14a 基准 (`_p6c_base`) | R18 P6c-5 (`_p6c5`) | 差值 | 主要分项对比 |
| --- | --- | --- | --- | --- |
| `Cam_01_ClassroomHero` clay | `0.495` | `0.488` | **`-0.007`** (通过 ≥ `-0.02`) | `structure 0.118→0.119`, `elements 0.868→0.865` |
| `Cam_04_ExteriorFacadeWide` clay | `0.552` | `0.542` | **`-0.010`** (通过 ≥ `-0.02`) | `structure 0.126→0.158`, `elements 0.971→0.954` |
| `Cam_01_ClassroomHero` lookdev | `0.666` | `0.631` | **`-0.035`** (低于 `-0.02`) | `layout 0.669→0.676`, `structure 0.163→0.144`, `tone 1.000→0.857`, `color 0.703→0.642` |
| `Cam_04_ExteriorFacadeWide` lookdev | `0.456` | `0.462` | **`+0.006`** (通过) | `layout 0.091→0.099`, `structure 0.264→0.287`, `color 0.077→0.139` |

> **说明**：`Cam_01` lookdev `tone` 从 `1.000` 变为 `0.857` 导致 `overall` 下降 `0.035`；对照图（`qa/r18_cam01_side_by_side.png`）可见室内桌面、窗户与黑板曝光及细节实测清晰丰富，分差主要来源于西窗外侧翼楼与地面改换套件后的透窗采光与砖墙纹路变化。

### 4.2 逐镜对比（`_p6c_base/` vs `_p6c5/`）

| 镜头 | Cycles 成片 (`layout / structure / color`) | 粘土预览 (`layout / structure / color`) | `layout ≥ 0.85` 判定 |
| --- | --- | --- | --- |
| `Cam_01_ClassroomHero` | `0.917 / 0.755 / 0.871` | `0.929 / 0.795 / 0.999` | PASS (0.917 / 0.929) |
| `Cam_01_dusk_mood` | `0.991 / 0.957 / 0.979` | — | PASS (0.991) |
| `Cam_02_WindowToCourtyard` | `0.943 / 0.746 / 0.888` | `0.876 / 0.705 / 0.994` | PASS (0.943 / 0.876) |
| `Cam_03_CorridorTracking` | `0.884 / 0.586 / 0.808` | `0.853 / 0.551 / 0.952` | PASS (0.884 / 0.853) |
| `Cam_04_ExteriorFacadeWide` | `0.908 / 0.712 / 0.893` | **`0.816`** `/ 0.720 / 0.983` | 成片 PASS (`0.908`)；粘土略低 (`0.816`，见 `qa/r18_cam04_clay_side_by_side.png`) |
| `Cam_05_CourtyardOrbit` | `0.941 / 0.715 / 0.902` | `0.928 / 0.834 / 0.988` | PASS (0.941 / 0.928) |
| `Cam_06_NeighborhoodStreet` | `0.870 / 0.554 / 0.928` | `0.904 / 0.597 / 0.990` | PASS (0.870 / 0.904) |
| `Cam_07_CountyBasinOverview` | **`0.995 / 0.961 / 0.988`** | **`0.997 / 0.979 / 0.991`** | PASS (0.995 / 0.997) |
| `Cam_08_StreetDetailsCloseup` | `0.910 / 0.577 / 0.936` | `0.978 / 0.819 / 0.997` | PASS (0.910 / 0.978) |

---

## 5. 全 8 镜头画面目视检查与新发现问题

1. **R15 外立面 / 院子 / 马路 / 大地**：
   - 主楼 8 开间红砖墙、壁柱、两根圆柱门廊 + 三级台阶、四坡瓦屋顶 + 檐沟落水管及侧翼楼/北附楼造型统一；一层窗仅见单层绿漆窗框与内窗扇；`Cam_07` 大地呈现草地绿色且远山远林连续无断崖。
   - **【实测 Bug】马路两侧排水边沟穿出鲜绿草条（`Cam_06` / `Cam_08`）**：由于 `land` 环境参数是一个 `z = -0.30` 的整块平整地形（`hills.amplitude=0.0`，**未对 `st` 街道区域设置 `carve` 挖低**），而 `st_bay`（`origin_m.z = -0.30`）路缘旁的石板/卵石排水边沟低于 `-0.30 m`，导致 `land_ground`（`SLOT_GRASS_MEADOW`）沿着整条马路南北两侧边沟穿出地面形成两条明显的绿草带（在 `Cam_06` 左下小卖部草地边缘与 `yd` 地面间也存在同高度微弱重叠）。
   - **已知风险确认**：透过主楼南半部一层右窗仍可见空室内；`ext_school_nameplate_sign` 木校名牌在门廊左柱左侧红砖壁柱上，与左柱之间有少量空间无穿插。
2. **R16 走廊/院子 25 道具 & 院门校牌**：
   - 走廊 10 件道具（含 `prop_corridor_coat_hooks` 新挂绿伞）、院子 12 件道具全部稳妥贴地或贴墙。
   - **`Cam_08` 右缘可见大门门楣拱架，校牌在街道侧清晰正读 `红星小学`（正字，未镜像！）**，无需调换 `flip_x`。
3. **R17 街道道具 & 电线杆拆分**：
   - 每排 4 根杆（11 m 间距）立在人行道内不悬空不占车道，鹅颈灯朝向街道 `-Y`；4 根垂线两端稳稳落在横担瓷瓶上，跨中弧度自然未挡 `阳光小卖部` 招牌。
   - `阳光小卖部` / `公用电话` / 宣传栏 / `红星路` 路牌均正字清晰；宣传栏前新加铸铁井盖 **平贴在人行道石板地面上**，未压路缘或台阶；小卖部、报刊亭、修车摊、三轮车、冰棍车、煤炉水壶均贴地不穿墙。
4. **R18 植物、巷子小院与县城三地标**：
   - 柏树、院内绿篱、花坛灌木（注：花坛内低矮叶球团排列偏满偏圆，属于植物造型特征）与草丛均正常 alpha 镂空，无方片；爬山虎贴合主楼西墙（`Cam_04` 左侧公告亭后），着地自然。
   - `Cam_07` 与 `Cam_06` 远景中：水塔、烟囱+锅炉房、红白相间电视转播铁塔三座地标分离站立、不穿插不悬空，红白分段与塔顶造型清晰（静态 `lookdev.py` 未触发动态冒烟）；巷子小院（`env_alley_courtyard_house`）位于建筑群之间，未压占邻房或围墙。

---

## 6. 建议开发机跟进事项

1. **P1 — 为 `scenes/vintage_old_school` 的 `land`（`terrain`）增加 `carve` 挖低街道与院子区域**：
   - 给 `land` 加上覆盖 `st` 街道（及 `yd` 建筑占地）的 `carve` 矩形（挖低至 `z <= -0.55`），即可彻底消除 `Cam_06` / `Cam_08` 整条街道两侧边沟穿出的 `SLOT_GRASS_MEADOW` 绿草条以及院边 z-fighting。
2. **P2 — `tests/test_vintage_*` 清理退役资产残留目录坑**：
   - R15 期间本机因残留 P6c-2 退役目录（仅含未跟踪 `asset.blend`）触发 pytest 失败；建议统一检查 `build.py` 是否存在，或在 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 明确列出需清理的退役目录。
3. **P3 — 视需要调整花坛灌木簇密度及 `Cam_01` lookdev 天光权重**：
   - `Cam_01` lookdev 相比 R14a 基准下降 `0.035` 主要系外窗景物换装引起的 `tone` 变化，画面本身质感良好，可由项目负责人决定是否将新图刷新为后续基准。
