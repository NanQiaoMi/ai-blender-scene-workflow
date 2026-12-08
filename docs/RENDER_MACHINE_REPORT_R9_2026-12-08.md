# 渲染机实测报告 R9（R21：`Cam_02` 内开 85° 窗扇、22 mm 机位与窗帘 A/B 门禁验收）

- **测试分支**：`chore/render-machine-verify-r9-2026-12-08`（基于 `origin/feat/vintage-camera-align` @ `0437a51`）
- **运行环境**：Windows 11 + NVIDIA GeForce RTX 4060 Laptop GPU (8 GB) + Blender 5.1.2 (`hash ec6e62d40fa9`) + Python 3.13 (`uv`)

## 一行回报摘要（R21）

```text
R21：检查 通过；build PASS 2/2；A：翼楼 vf=0.0092（含翼楼窗/壁柱/屋顶合计 0.0215） 法桐 vf=0.0531 窗帘 vf=0.1203+0.1811 穿插 有 → 不通过；B：翼楼 vf=0.0092（全翼楼合计 0.0215） 法桐 vf=0.0660 → 通过；02b 生图 未生成（按 A 不通过/B 通过门禁规范跳过）；target_source=scenes/vintage_old_school/refs/02_window_to_courtyard.png
```

---

## 1. R21a — 纯 Python 离线检查

全部退出码 `0`：

| 检查项 | 命令 | 结果 |
| --- | --- | --- |
| 外壳/Lookdev/镜头 测试 | `uv run pytest tests/test_vintage_shell_kits.py tests/test_lookdev.py tests/test_vintage_shot_specs.py -q` | `72 passed in 25.41s` |
| 清单 Schema 校验 | `uv run python -m tools.manifest_tool validate scenes/vintage_old_school/scene_manifest.json` | `[OK] Valid scene manifest` |
| 套件一致性预演 | `uv run python -m tools.manifest_tool kit-expand scenes/vintage_old_school/scene_manifest.json` | `[KIT-EXPAND DRY-RUN] environments=8 added=0 updated=0 orphans=0 pruned=0` |
| 规范与缺口检查 | `uv run python -m tools.replicate spec-check scenes/vintage_old_school/scene_manifest.json` | `5 camera(s)`, `errors=0`, `design_gaps=0`, `warnings=0` |
| `Cam_02` 机位复现 | `uv run python -m tools.replicate match-camera scenes/vintage_old_school/scene_manifest.json --camera Cam_02_WindowToCourtyard` | `rms=19.5px max=23.6px lens_fixed=True`，解算坐标与清单一致（已知警告 `rms > 12px`） |

---

## 2. R21b — 2 个窗资产重建

全部退出码 `0`、无 `Traceback`：

- `arch_casement_window_sash_open` (`tier=hero`)：`polys=5656`, `parts=58`, `raw_box_area=0.00`, `cuboid_share=0.05`, `sharp=0.19` → **`PASS`**
- `arch_wall_window_bay_frame` (`tier=hero`)：`polys=13899`, `parts=79`, `raw_box_area=0.29`, `cuboid_share=0.42`, `sharp=0.12` → **`PASS`**

---

## 3. R21c — `Cam_02` 窗帘 A/B 粘土布局图、探针与穿插判定

两张布局图分辨率均为 **`1536×1024`**；两份探针 `render.exposure.target_source` 均为仓库相对路径 **`scenes/vintage_old_school/refs/02_window_to_courtyard.png`**，经核查不含本机绝对路径或盘符。

### 3.1 探针可见率对比（A vs B）

| 指标 / 资产 | A：原样保留 `ovr_curtain_north` | B：`--hide ovr_curtain_north` | 说明 |
| --- | --- | --- | --- |
| `sky_fraction` | `0.0` | `0.0033` | 去窗帘后右上透出微弱天空 |
| `assembly.hidden` | `None` | `['ovr_curtain_north']` | B 按预期仅隐藏 `y=1.2` 窗帘实例 |
| `ext_adjacent_school_wing`（翼楼墙体） | `0.009155` | `0.009155` | 单算墙身约 `0.0092`；全翼楼 7 子件合计 **`0.021525`**（见下） |
| `tree_sycamore_hero_a`（法桐 A） | `0.053060` | `0.065959` | A 树干左半被窗帘遮挡；B 树干/树冠完整露出 |
| `tree_sycamore_hero_b`（法桐 B） | `0.001058` | `0.011149` | A 几乎全被遮；B 清晰露出（`> 0.01`） |
| `yard_notice_kiosk`（宣传栏） | `0.000163` | `0.003947` | B 左侧清楚露出坡顶宣传栏；A 几乎完全被遮 |
| `yard_bicycle_shed`（车棚） | `0.0` | `0.001383` | A 全遮；B 露出左侧车棚轮廓 |
| `furn_curtain_rod_sheer`（邻窗帘杆/布） | `0.120280` | `0.120280` | 画面最左侧邻窗窗帘，未穿插开窗 |
| `__unmapped__`（即 `ovr_curtain_north`） | `0.181112` | `0.0` | A 中该实例占画幅 18.1% |
| `arch_casement_window_sash_open`（内开窗扇） | `0.168945` | `0.236003` | A 中左扇下角被左片窗帘吞没 |

> 全翼楼各子部件在 A 与 B 中可见率一致，合计 **`0.021525`**（`ext_adjacent_school_wing: 0.009155`, `wing_sash_1740x1740: 0.005534`, `wing_pilaster: 0.002482`, `wing_roof: 0.001994`, `wing_corner_pier: 0.001058`, `wing_downspout: 0.000936`, `wing_gutter_long: 0.000366`）。

### 3.2 2× 放大目视判定（本地对比卡已检查，不提交 `qa/`）

- **A（`Cam_02_WindowToCourtyard_clay.png`）→ 判定：不通过**：
  1. 从 2× 放大对比卡 `r21_cam02_ab_roi2x.png` 清晰可见：向内旋转 85° 的**左窗扇下框与左侧 `ovr_curtain_north` 窗帘褶皱发生穿插**，左片窗帘从前方垂落遮住左窗扇大半面积并遮挡法桐 A 树干左侧、宣传栏与车棚；右片窗帘也掠过右窗扇上内缘。
  2. 虽能看到右侧翼楼与正前方法桐，但因存在明确物理穿插（不满足第 2 条），A 判定不通过。
- **B（`Cam_02_WindowToCourtyard_nocurtain_clay.png`）→ 判定：通过**：
  1. 两扇向内开 85° 的窗扇与窗框完整无遮挡、**零穿插**；
  2. 窗洞正中直见法桐 A 粗树干与树冠（`0.0660 > 0.01`），右侧可见两层红砖翼楼（整楼像素 `0.0215 > 0.01`，其中主墙身 `0.0092`），左侧窗框内侧还清晰露出宣传栏坡顶（`0.0039`）、车棚（`0.0014`）与法桐 B（`0.0111`）；
  3. 相机位于教室内未穿墙，构图干净平衡。

---

## 4. R21d — 生图门禁结论（未执行 `02b` 生图）

按 **R21** 硬规则：**A 不通过、B 通过 → 不生成 `02b`**。本轮未调用 `batch_image_gen`，不产生任何接口费用。
建议开发机将 `ovr_curtain_north` 移除或改为完全收拢至墙柱外侧（避免内开 85° 窗扇扫过穿透），更新清单后下一轮即可基于净构图直接生成 `02b_window_to_courtyard_scene.png`。

---

## 5. 全量本地质量门禁与提交物清单

- `uv run ruff check .`：通过
- `uv run ruff format --check .`：通过
- `uv run pytest -q`：`776 passed`
- 本轮显式提交文件（已排除 `.env`、`asset.blend`、`scene_master.blend`、`renders/`、`qa/`）：
  - `docs/RENDER_MACHINE_REPORT_R9_2026-12-08.md`
  - `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard_clay.png`
  - `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard.probe.json`
  - `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard_nocurtain_clay.png`
  - `scenes/vintage_old_school/refs/_layout/Cam_02_WindowToCourtyard_nocurtain.probe.json`
