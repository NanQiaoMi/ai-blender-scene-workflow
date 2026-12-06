# AI Blender Scene Workflow

> **一张概念图，长成一座 3D 小镇。**
> `gpt-image` 拆图 × AI Agent 写 Blender 代码 × Blender-MCP 总装渲染。
> 它不是“一键出图”，而是一条**能验收、能维护、能复用**的 3D 场景生产流水线。

<p align="center">
  <img src="docs/showcase/town/07_town_grand_aerial.jpg" alt="青山镇 180×180 m 复古山城与红星小学全域航拍" width="100%" />
  <br /><sub>Blender Cycles 实机渲染 · 示范工程《1980s 山城盆地 · 红星小学与青山镇》全域航拍</sub>
</p>

| 112 | 143 | 10 | 9 |
| :---: | :---: | :---: | :---: |
| 独立 `.blend` 资产脚本 | 零碰撞实例布局 | 轮迭代（v1 → v10） | 重自动质检门禁 |

---

## 目录

1. [解决的问题](#1-解决的问题)
2. [核心原理：像拍电影一样分工](#2-核心原理像拍电影一样分工)
3. [系统架构：四层解耦](#3-系统架构四层解耦)
4. [执行顺序：6 个阶段 · 5 道闸门](#4-执行顺序6-个阶段--5-道闸门)
5. [质检体系：9 重自动门禁](#5-质检体系9-重自动门禁)
6. [效果对比](#6-效果对比)
7. [示范工程：1980s 山城](#7-示范工程1980s-山城)
8. [正在优化的方向](#8-正在优化的方向)
9. [将来要达到的目标](#9-将来要达到的目标)
10. [怎样搭建你自己的工作流](#10-怎样搭建你自己的工作流)
11. [目录结构与文档导航](#11-目录结构与文档导航)

<p align="center">
  <img src="docs/showcase/promo/00_tiktok_13_slides_overview.jpg" alt="项目宣传图 13 张总览" width="100%" />
  <br /><sub>13 张竖屏宣传图总览：问题 → 原理 → 架构 → 流程 → 门禁 → 对比 → 示范 → 优化 → 目标 → 搭建</sub>
</p>

---

## 1. 解决的问题

用 AI 做 3D 场景，最常卡在这 4 件事上：

| 痛点 | 具体表现 | 本项目的解法 |
| --- | --- | --- |
| **比例失调** | 没有白模占位和相机匹配，每件单独做完，拼在一起大小打架、透视全歪 | Stage 1 先做灰盒白模，渲染后与概念图 50% 叠图，锁死透视与焦距 |
| **背面靠猜** | 一张概念图有遮挡，侧面、背面、顶部没有依据，AI 只能凭空脑补 | Stage 2 用 `gpt-image` 为每件资产补齐单视角多视图、局部特写和贴图，要求 100% 覆盖 |
| **画风割裂** | 贴图乱贴、UV 撕裂、塑料反光；写实素材塞进手绘风，一眼违和 | 统一 `1 UV = 1 m`、反照率校准到 sRGB 30–240、五层风化材质 |
| **越改越乱** | 几十个物体堆进一个脚本、一个 `.blend`，改一个零件整个场景跟着崩 | 一物一脚本一 `.blend`；`scene_manifest.json` 作为单一真相源，总装时自动重导过期资产 |

**一句话：先分析、再占位、逐件精建、最后上材质与光影，每一步都有门禁把关，不合格就过不去。**

---

## 2. 核心原理：像拍电影一样分工

人负责审美，AI 负责体力活，脚本负责挑错。

| 角色 | 谁来做 | 职责 |
| --- | --- | --- |
| 🎬 导演 | **你** | 定风格、看关键节点、最终拍板 |
| 🎨 美术组 | **`gpt-image`** | 出概念图、单物体多视图、无缝贴图与招牌贴花，补齐“看不见的那一面” |
| 🧑‍💻 建模师 | **AI Agent** | 照图写 Blender Python：一物一脚本一 `.blend`，真实米制，原点在底部中心，面向 `-Y` |
| 🎥 片场 | **Blender + MCP** | 执行脚本、总装、布光，Cycles 出电影级成片 |
| 🔍 质检员 | **`asset_qa` / `scene_qa`** | 量尺寸、查穿模、测曝光，不达标直接打回 |

所有角色都看同一份清单 **`scene_manifest.json`**：每件物体的尺寸、坐标、枢轴、材质槽、相机都写在里面，并由 [JSON Schema](schemas/scene_manifest.schema.json) 校验。**AI 只能照单施工，不能自由发挥。** 这是整个工作流不会“越改越乱”的根本原因。

<p align="center">
  <img src="docs/showcase/promo/01_problem_principle_architecture.jpg" alt="问题、原理与架构" width="100%" />
</p>

---

## 3. 系统架构：四层解耦

改一层，不动其他层；换一个场景，只换最底层的场景实例。

```text
┌─ L1 工艺规范 + 数据契约 ───────────────────────────────────────────┐
│  MODELING_CRAFT_GUIDE.md · scene_manifest.json · JSON Schema · 7 套提示词模板 │
└───────────────────────────────┬──────────────────────────────────┘
┌─ L2 本地工具与质检（tools/）──▼──────────────────────────────────┐
│  manifest_tool · image_gen / batch_image_gen · texture_maps          │
│  compare_sheet · scene_qa · detail_budget                            │
└───────────────────────────────┬──────────────────────────────────┘
┌─ L3 Blender 引擎库（blender_lib/，20+ 模块）▼────────────────────┐
│  geo_primitives 建筑积木 · geonodes_craft 交错瓦片 · modular_arch_kit 街区 │
│  terrain_biome 三层山林 · street_dressing 街景 · stylized_shader 风化着色  │
│  lighting_env / lighting_rig 电影布光 · scene_assembler 总装 · asset_qa    │
└───────────────────────────────┬──────────────────────────────────┘
┌─ L4 场景实例（scenes/<scene>/）▼─────────────────────────────────┐
│  refs/ 参考图与贴图 · assets/<id>/build.py → asset.blend · 总装 + 渲染脚本 │
└──────────────────────────────────────────────────────────────────┘
```

**数据流：** 清单 → 生图 → 建模 → 总装 → 质检。资产脚本比 `.blend` 新时，`scene_assembler` 会自动重新构建，保证总装用的永远是最新版本。

建模工艺按资产类型走混合路线（详见 [docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md)）：

- **主角建筑**：程序化 + `geonodes_craft`（3D 交错瓦片、贴面藤蔓、8GB 显存安全微置换）
- **配角街区**：`modular_arch_kit` + `terrain_biome` + `street_dressing`（四风格建筑 LOD0/LOD1、三层山林、路灯与行道树）
- **复杂道具**：AI 图生 3D 导入（`mesh_3d_adapter`）+ 多视角投影重烘（`hero_projection`）
- **布料与杂物**：`physics_bake` 无头物理烘焙成静态网格

完整模块边界见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)，关键取舍记录见 [docs/DECISIONS.md](docs/DECISIONS.md)。

---

## 4. 执行顺序：6 个阶段 · 5 道闸门

| 阶段 | 做什么 | 闸门 |
| --- | --- | --- |
| **Stage 0** 四圈层规划 + 主控清单 | 从核心到地平线 360° 规划，拆出每件 Hero / Mid / Small 资产，写进 `scene_manifest.json` | **Gate 1** · 你拍板概念图与清单 |
| **Stage 1** 白模占位 + 相机对齐 | 灰盒摆位，渲染后与概念图 50% 叠图，锁死透视与焦距 | **Gate 2** · 叠图对齐 |
| **Stage 2** 视觉圣经 + 全覆盖拆图 | 彩图、四视图、局部特写、贴图批量生成；SHA-256 缓存命中不重复扣费 | **Gate 2.5** · `scene_qa gate25`（100% 参考图覆盖 + 反照率校准） |
| **Stage 3** 逐件独立建模 | 一物一脚本；构建后自动出粘土四视图并量化细节 | **Gate 3** · 细节预算 + 粘土四视图对比 |
| **Stage 4** PBR 校准 + 五层风化材质 | 反照率压到 sRGB 30–240，派生无错位法线；积灰、返潮、雨痕、青苔 | — |
| **Stage 5** 总装 + 大环境 + 电影光影 | 街区、山林、路灯自动生成；暮色天光、去穿帮黑旗、Cycles 成片 | **Gate 4** · 9 重自动门禁 + 成片体检 |

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/showcase/workflow/01_gate1_visual_bible.jpg" width="100%" /><br /><sub><b>Gate 1</b> · 四圈层视觉圣经</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/workflow/02_gate2_blockout_grid.jpg" width="100%" /><br /><sub><b>Gate 2</b> · 白模占位网格</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/workflow/03_gate2_hero_overlay.jpg" width="100%" /><br /><sub><b>Gate 2</b> · 主角相机叠图对齐</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><img src="docs/showcase/workflow/04_gate3_zone1_compare.jpg" width="100%" /><br /><sub><b>Gate 3</b> · 逐区资产与参考对照</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/workflow/08_gate4_pbr_textures.jpg" width="100%" /><br /><sub><b>Stage 4</b> · PBR 贴图校准</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/workflow/09_gate4_hero_compare.jpg" width="100%" /><br /><sub><b>Gate 4</b> · 主镜头成片对照</sub></td>
  </tr>
</table>

逐步命令与检查表见 [docs/WORKFLOW_SOP.md](docs/WORKFLOW_SOP.md)。

---

## 5. 质检体系：9 重自动门禁

AI 不能自己说“做好了”，要过门禁才算。门禁由 `blender_lib/asset_qa.py`（场景内几何检查）和 `tools/scene_qa.py`（图像检查）实现：

| # | 门禁 | 检查内容 |
| --- | --- | --- |
| 1 | 视锥对焦 | 主体在画面内、焦点对准 |
| 2 | 米制 UV | `1 UV = 1 m`，砖和瓦的尺寸全场一致 |
| 3 | 贴地检查 | BVH 射线检测，道具不悬空、不陷地 |
| 4 | 360° 围合 | 任何机位都看不到虚空 |
| 5 | 反火柴盒 | 大场景不准是方块堆 |
| 6 | 路网与穿模 | 路不断头，树不插进房 |
| 7 | 精雕面数 | 近景 LOD0 建筑细节够密，图集 UV 在 `[0, 1]` 内 |
| 8 | 环境去穿帮 | 陡坡植被覆盖、黑旗与补光不入镜、双面招牌不镜像 |
| 9 | 成片体检 | `scene_qa check-render`：曝光直方图、清晰度、眯眼灰阶 |

**Gate 3 细节预算（拒绝“方块世界”，已上线，见 [PR #38](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/38)）** — 以 Hero 级资产为例：

| 指标 | Hero 级要求 |
| --- | --- |
| 面数 | ≥ 4000 |
| 独立构件数 | ≥ 12 |
| 裸长方体面积占比 | ≤ 35% |
| 未倒角硬边占比 | ≤ 25% |

<p align="center">
  <img src="docs/showcase/promo/02_stages_gates_optimizing.jpg" alt="执行顺序、质检门禁与优化方向" width="100%" />
</p>

---

## 6. 效果对比

### 同一个茶亭：从玩具到电影

<p align="center">
  <img src="docs/showcase/v1/06_gate4_final_compare_v1.jpg" alt="概念图与 v1 初版成片对照" width="100%" />
  <br /><sub><b>v1 初版</b>：结构对了，但平光、方块、塑料感，还有空背景与过曝白窗，像玩具</sub>
</p>

<p align="center">
  <img src="scenes/demo_cozy_corner_v4/renders/06_compare_v1_vs_v4.png" alt="同机位 v1 基线 vs v4 游戏级 CG 对比" width="100%" />
  <br /><sub><b>同机位 v1 → v4</b>（`demo_cozy_corner` 对 `demo_cozy_corner_v4`，RTX 4060 OPTIX）：根除空洞蓝底、雪花白点、过曝白窗、土豆灌木与平整塑料屋顶</sub>
</p>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v10/03_final_hero_v10.jpg" width="100%" /><br /><sub><b>v10 主镜头</b>：真实砖墙、雨后湿地、暖灯暮色</sub></td>
    <td align="center" width="50%"><img src="scenes/demo_cozy_corner_v4/renders/07_roi_2x_compare_v1_vs_v4.png" width="100%" /><br /><sub><b>6 宫格 2× 局部放大</b>（`compare_sheet roi-zoom`）：交错陶瓦、布料暖帘、视差窗、水洼倒影</sub></td>
  </tr>
</table>

### 连环境的穿帮都会被抓出来：v9 → v10

<p align="center">
  <img src="docs/showcase/v10/01_compare_corridor_v9_vs_v10.jpg" alt="v9 vs v10 长街走廊对比" width="100%" />
  <br /><sub><b>v9</b>：山坡光秃、长街尽头直接撞山、路面有补光灯黑影 → <b>v10</b>：山脚石阶牌坊收尾、三层杉林山坡、路面倒影干净</sub>
</p>

### v1 → v10 演进轨迹

<p align="center">
  <img src="docs/showcase/v10/00_full_evolution_v1_to_v10.jpg" alt="v1 到 v10 完整迭代演进总览" width="100%" />
</p>

| 版本 | 关键升级 |
| --- | --- |
| v1 | 单个茶亭基线，跑通 Gate 1~4 |
| v4 | 游戏级 CG：Raycast 风化、水洼、视差窗、物理布料、VFX 校色 |
| v5 | AI 图生 3D + 多视角投影烘焙，物理 PBR 内核加固 |
| v6 – v7 | 360° 无缝街角 → 模块化街区 + 后山森林 |
| v8 – v9 | 贯通十字街 + 分层松柏山林；配角建筑精雕与店招图集 |
| v10 | 三层山林地貌、山脚石阶牌坊、开放街景庭院、片场去穿帮 |

<details>
<summary><b>展开查看各版本更多实拍（v1 / v6 / v8 / v10）</b></summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v1/05_final_cycles_v1.jpg" width="100%" /><br /><sub><b>v1</b> · 初版 Cycles 成片基线</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v6/02_final_v6.jpg" width="100%" /><br /><sub><b>v6</b> · 360° 电影级街角</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v8/02_final_hero_v8.jpg" width="100%" /><br /><sub><b>v8</b> · 贯通十字街区主镜头</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v8/05_aerial_district_hills_v8.jpg" width="100%" /><br /><sub><b>v8</b> · 街区与山林航拍</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v10/07_aerial_overview_v10.jpg" width="100%" /><br /><sub><b>v10</b> · 全环境航拍</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v10/06_arch_craft_closeup_v10.jpg" width="100%" /><br /><sub><b>v10</b> · 建筑工艺特写</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v10/10_multi_angle_grid_v10.jpg" width="100%" /><br /><sub><b>v10</b> · 多机位零穿帮网格</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v10/09_vfx_lookdev_calibration_v10.jpg" width="100%" /><br /><sub><b>v10</b> · 铬球 / 灰球 / 色卡校色</sub></td>
  </tr>
</table>

</details>

---

## 7. 示范工程：1980s 山城

《红星小学与青山镇》从一间复古教室起步，10 轮迭代扩展到 **`180 × 180 m`** 的山城盆地：**112** 个独立资产、**20** 张年代看板贴花、**46** 张精选镜头、**24 fps** 风吹旗帜与窗帘动画。

<table>
  <tr>
    <td align="center" width="100%" colspan="2"><img src="docs/showcase/backlit30/30_mountain_basin_epic_sunset_finale.jpg" width="100%" /><br /><sub>群山盆地 · 落日</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/master/05_final_cam01_classroom_golden.jpg" width="100%" /><br /><sub>教室夕阳</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/master/05_final_cam06_neighborhood_street.jpg" width="100%" /><br /><sub>红星路老街</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/master/05_final_cam03_corridor_golden.jpg" width="100%" /><br /><sub>走廊斜阳</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/town/02_town_cinema_hall.jpg" width="100%" /><br /><sub>人民电影院</sub></td>
  </tr>
</table>

<details>
<summary><b>展开查看摄影集（16 景精选 + 30 景逆光 + 小镇扩建）</b></summary>

<p align="center"><img src="docs/showcase/portfolio/00_Portfolio_16Shot_Contact_Sheet.jpg" width="100%" /><br /><sub>多机位全场景 16 景</sub></p>
<p align="center"><img src="docs/showcase/backlit30/00_Backlit_Cinema_30Shot_Contact_Sheet.jpg" width="100%" /><br /><sub>逆光电影感 30 景</sub></p>

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/showcase/town/01_town_supply_coop.jpg" width="100%" /><br /><sub>供销社</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/town/03_town_post_clinic.jpg" width="100%" /><br /><sub>邮电所与卫生院</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/town/04_town_shophouse.jpg" width="100%" /><br /><sub>临街铺屋</sub></td>
  </tr>
  <tr>
    <td align="center" width="33%"><img src="docs/showcase/town/05_town_bus_stop.jpg" width="100%" /><br /><sub>公交站</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/town/06_town_courtyard_compound.jpg" width="100%" /><br /><sub>合院</sub></td>
    <td align="center" width="33%"><img src="docs/showcase/master/05_final_anim_strip.jpg" width="100%" /><br /><sub>风吹动画连环帧</sub></td>
  </tr>
</table>

</details>

---

## 8. 正在优化的方向

> 已合入 `main`：[PR #38](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/38) 细节预算 · [PR #39](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/39) craft_kit · [PR #40](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/40) Q4 光影 · [PR #41](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/41) B1 教室重建 · [PR #42](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/42) 镜头复刻闭环 · [PR #36](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/36) Python 3.13+ 兼容 · [PR #37](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/37) 复刻度门禁。

**新门禁上线，自己先不及格。** Gate 3 细节预算门禁一跑，112 个资产里有 **86 个不达标**。现在分 5 批逐件重建：

| 批次 | 范围 | 资产数 |
| --- | --- | :---: |
| B1 | 教室家具与陈设 | 23 |
| B2 | 走廊与楼梯 | 15 |
| B3 | 教学楼外立面 | 14 |
| B4 | 校园操场 | 15 |
| B5 | 小镇与街道 | 19 |

重建规则：尺寸、枢轴、材质槽一律不动，只加细节；确属误报的远景资产，逐件写明理由后豁免。

同时推进的还有：

- ☀️ **Q4 光影排布**（`lighting_plan` / `scene_qa plan-lighting`）：按太阳与镜头的夹角分级，渲染前就拦住“正面平光”和“阳光照不到窗”。
- 📷 **参考图测光**（`lighting_rig` / `tone_stats` / `scene_qa compare-lighting`）：按参考图自动定曝光，成片与参考图对比暗部深度、受光占比、色温。
- 🧱 **构件工具包**（`blender_lib/craft_kit.py`）：封装倒角、线脚、榫卯，让 AI 默认就做出有细节的模型。
- 🔁 **双版本兼容**：Blender 4.x 与 5.1 共用一套脚本；8GB 显存的笔记本也能跑。

---

## 9. 将来要达到的目标

| | 目标 | 说明 |
| --- | --- | --- |
| **质** | 半写实电影级画质 | 强物理材质、丰富做旧细节、大气光影，同时保留构图美感 |
| **动** | 从静帧到镜头漫游 | 同一个场景自由打光、自由运镜，直接剪成短片 |
| **混** | 混合建模路线 | 建筑用程序化精确控制；单车、布包、雕花交给 AI 图生 3D，再多视角投影统一贴图 |
| **通** | 换题材也能跑 | 同一套清单、模板和门禁，换一张概念图就能开下一个场景 |

**终极目标：你只负责审美和拍板，从一张图到可运镜的完整 3D 场景，其余交给流水线。**

<p align="center">
  <img src="docs/showcase/promo/03_future_and_setup.jpg" alt="将来的目标与搭建步骤" width="70%" />
</p>

---

## 10. 怎样搭建你自己的工作流

### 第 1 步：准备环境

- Python 3.11+，推荐安装 [`uv`](https://docs.astral.sh/uv/)
- Blender 4.x 或 5.1，并连接 **Blender-MCP**，让 AI Agent 能直接操控 Blender（支持 `--background` 无头运行与 OPTIX/CUDA 加速）
- OpenAI 或兼容协议的 `gpt-image` API Key

### 第 2 步：安装依赖并自检

```bash
cp .env.example .env          # 填入 OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_IMAGE_MODEL
uv sync --extra dev
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

> `.env` 只放在本地，已被 `.gitignore` 忽略，**绝不提交**。

### 第 3 步：写清单 → 脚手架 → 生图任务单

```bash
M=scenes/my_scene/scene_manifest.json   # 新场景优先使用 schema_version "3.0"
uv run python -m tools.manifest_tool validate $M
uv run python -m tools.manifest_tool scaffold $M
uv run python -m tools.manifest_tool gen-jobs $M
```

### 第 4 步：批量生图 + 贴图派生 + Gate 2.5

```bash
uv run python -m tools.batch_image_gen run scenes/my_scene/refs/visual_bible_jobs.json
uv run python -m tools.batch_image_gen run scenes/my_scene/refs/asset_refs_jobs.json
uv run python -m tools.batch_image_gen run scenes/my_scene/refs/texture_jobs.json

uv run python -m tools.texture_maps derive scenes/my_scene/refs/textures/brick_albedo.png \
  --out-dir scenes/my_scene/refs/textures --calibrate-albedo --normal

uv run python -m tools.scene_qa gate25 $M
```

### 第 5 步：AI 逐件建模 → Gate 3 细节预算

让 AI Agent 按 [docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md) 为每件资产写 `scenes/my_scene/assets/<id>/build.py`（开头调用 `geo_primitives.begin_clean_asset_scene()`，米制、底部中心原点、面向 `-Y`），每件资产构建后用 `blender_lib/clay_turntable.py` 出粘土四视图，与参考图对比验收。

> 量化细节预算（`tools/blender_detail_audit.py` + `manifest_tool detail-budget --strict`）已随 [PR #38](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/38) 合入 `main`。

### 第 6 步：总装、排光、成片体检

```bash
blender -b --factory-startup --python-exit-code 1 --python scenes/my_scene/assemble_and_render.py

uv run python -m tools.compare_sheet roi-zoom ref.png render.png out_roi_2x.png --zoom 2.0
uv run python -m tools.scene_qa check-render render.png --squint-out out_squint.png --check-sharpness
```

> 渲染前排光检查 `scene_qa plan-lighting` 与成片-参考影调对比 `scene_qa compare-lighting` 已随 [PR #40](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/40) 合入 `main`。

### 重建示范场景

```bash
# 暮色街角茶铺 + v10 十字街区与三层山林（6 机位 + 9 重 QA 门禁）
blender --background --factory-startup --python-exit-code 1 --python scenes/demo_cozy_corner_v4/assemble_and_render.py

# 青山镇 180×180 m 复古山城盆地
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/lookdev_and_render.py
```

---

## 11. 目录结构与文档导航

```text
├── docs/            # PRD、架构、工艺圣经、SOP、ADR 决策记录、细节预算、演示图
├── prompts/         # 7 套 gpt-image 拆解提示词模板
├── schemas/         # scene_manifest JSON Schema（v1.0 / v2.0 / v3.0）
├── tools/           # 本地工具：清单、生图、贴图、对比卡、scene_qa 质检
├── blender_lib/     # Blender 引擎库：建模积木、街区、山林、着色、布光、asset_qa
├── scenes/          # 场景实例：demo_cozy_corner(_v4)、vintage_old_school
└── tests/           # 单元测试、清单契约测试、文档断链守卫
```

| 文档 | 内容 |
| --- | --- |
| [docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md) | 建模、物理光影工艺圣经与 2× 查错规范 |
| [docs/WORKFLOW_SOP.md](docs/WORKFLOW_SOP.md) | 端到端实操手册与闸门检查表 |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 六阶段系统架构、模块边界与数据流 |
| [docs/ARCH_GRID.md](docs/ARCH_GRID.md) | 建筑模数网格、枢轴与材质槽契约 |
| [docs/DECISIONS.md](docs/DECISIONS.md) | 架构决策记录（ADR） |
| [docs/PRD.md](docs/PRD.md) | 需求定位、目标场景与范围 |
| [prompts/](prompts/) | `gpt-image` 拆解提示词模板库 + 参考图复刻盘点（`00c`）读图模板 |
| [AGENTS.md](AGENTS.md) | AI Agent 协作地图与禁忌事项 |

## 开源协议

本项目以 [MIT License](LICENSE) 开源。
