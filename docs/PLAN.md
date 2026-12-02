# v4 演进计划书：游戏级 CG 建模与无限生图引擎

> 本文档锁定 **v4 游戏级 CG 升级蓝图** 与 PR-A ~ PR-D 演进路线，确保多轮跨对话开发不偏移目标、不破坏已有兼容性与硬件红线。

---

## 1. 目标定位与行业标杆

- **交付目标**：**Blender 5.1 Cycles 离线电影级 CG 渲染**（高画质静帧与镜头漫游短片；本阶段不引入 UE5/Unity 实时低模减面与 ORM 打包妥协）。
- **美术标杆**：**次世代半写实电影 CG**（对标 *The Last of Us* / Blender Studio *Charge*：强真实物理材质、丰富做旧叙事与电影级大气光影，同时保留艺术构图美感）。
- **混合建模路线**：
  - **建筑 / 硬表面 / 规则家具**：继续采用精确程序化建模与 Geometry Nodes 工艺积木（尺寸严谨、门窗/线脚/脊瓦完全可控）；
  - **复杂有机道具**（单车、布包、雕花、雕塑、灌木等）：解禁「**无限多视角 `gpt-image` 生图 → AI 图生 3D 白模（Blender MCP `generate_3d` / `.glb`）→ 底心米制规整 → 多视角相机投影重烘统一贴图**」。
- **零版权风险轻量 PBR 通道**：由 `gpt-image` 负责平光去影（De-lighting）、十字 Mask 真无缝修补与干湿/青苔风化变体，本机以**像素严格对齐的多尺度频域梯度法线求解器 + 可选轻量开源 DeepBump（ONNX，< 1GB VRAM）**生成无错位 Normal / Height / Roughness。

---

## 2. 本机硬件与 Blender 5.1 运行红线

| 维度 | 实测基线 | 强制工程约束 |
| --- | --- | --- |
| **渲染引擎** | `D:\Blender 5.1\blender.exe`（Python 3.13） | 充分利用 5.1 原生 `ShaderNodeRaycast`、GN `UV Unwrap (No Flip)`、Cycles Light Tree、`RGB_ALBEDO_NORMAL` 降噪与 `displacement_method='BOTH'` |
| **GPU / VRAM** | NVIDIA GeForce RTX 4060 Laptop（**8GB VRAM**） | 近景（`< 8m`）才启用 Adaptive Micro-Displacement，且锁定 `dicing_rate >= 1.5..2.0`、`max_subdivisions <= 6`、`offscreen_dicing_scale = 8.0`；Hero 贴图上限 `2048px`，平铺/贴花上限 `1024px`；严禁本地大模型与 Cycles 并行占显存 |
| **UV 与尺度契约** | `UVMap` + `BakeUV` 双通道 | 所有自建与规整资产主 `UVMap` 强制 **`1 UV = 1 米`**，瓷砖/砖木物理尺度唯一由材质 `1 / tile_size_m` 控制；Hero 额外维护无重叠 `[0, 1]` `BakeUV` |
| **生图无限化** | `gpt-image` API（`background="transparent"` / `mask` / `quality` 探测降级） | 取消单张 4 合 1 挤压，采用 6~10 张独立高清蓝图、Per-Shot 灰模对齐电影目标图、50~200+ 透明贴花、12~20 套 Interior Mapping 视差窗、Trim Sheets 与渐进式多视角投影 |

---

## 3. 四阶段原子 PR 拆分路线（PR-A ~ PR-D）

### PR-A (`feat/v4-core-bugfixes-and-image-engine`) — 先治未病 + 无限生图引擎
1. **清零已实查 v3 暗病**：
   - `blender_lib/asset_qa.py`：改为 `depsgraph.object_instances` 真世界矩阵审计（覆盖 100% Collection Instances 且消除 `_InstLib_*` 原点误报）；
   - `tools/texture_maps.py`：`calibrate_pbr_albedo` 改按亮度（Luminance）保色相压缩（不再把红砖/绿叶洗灰）；
   - `blender_lib/stylized_shader.py`：真物理 `ShaderNodeFresnel` 玻璃（`F0 ≈ 0.04` + 波纹法线双连）、`build_decal_material` 接入 `Alpha`、`BOX` 投影启用 Triplanar Whiteout 法线混合（严禁误接切线 `ShaderNodeNormalMap`）、世界坐标风化 + 粗粝/返潮 Roughness 联动 + 无 Bump 污染的独立 `Bevel` 曲率边缘磨损、透射材质 `Translucent BSDF` 接入法线；
   - `blender_lib/lighting_env.py`：消除 `Sky(sun_disc=True) + KeyLight(SUN)` 双太阳、补全 `SPOT`/`AREA` 朝向瞄准、温和物理化 `DustMotes`、启用 Cycles `use_light_tree` / `RGB_ALBEDO_NORMAL` / `volume_bounces>=2` / `transmission_bounces>=8` 与 `Mist` 合成接线；
   - `tools/manifest_tool.py`：模板存盘补全 `copy=True`、统一 `1 UV = 1m`、替换 `assemble.py` `NotImplementedError` 为真实可执行 Stage 5 骨架。
2. **无限生图与可商用 PBR 升级**：
   - `tools/image_gen.py` & `batch_image_gen.py`：支持 `background`、`output_format`、`mask`、`input_fidelity`，内置 HTTP 400 参数探测降级与向后兼容的缓存哈希；
   - `tools/texture_maps.py`：新增十字 Mask 真无缝贴图循环（`roll -> cross mask -> edit -> unroll`）与可插拔 `NormalEstimator`（`MultiScaleGradientNormalEstimator` + 可选 `DeepBumpOnnxNormalEstimator`）；
   - `tools/manifest_tool.py`：`gen-jobs --unlimited-cg` 输出独立单视角蓝图、透明贴花、Interior Mapping 视差窗、Trim Sheet 与 Per-Shot 灰模对齐精修任务单。

### PR-B (`feat/v4-projection-physics-geonodes-and-foliage`) — 多视角投影 × 物理烘焙 × 植物/GN
- 新增 `blender_lib/hero_projection.py`（渐进式涂装 + 16px Alpha 边缘外扩 + Blender 5.1 `ShaderNodeRaycast` 自遮挡剔除 + 2K `BakeUV` 烘焙）；
- 新增 `blender_lib/physics_bake.py`（无头布料/刚体静态烘焙）、`blender_lib/decal_system.py`（2mm 贴合 + 无阴影贴花）、`blender_lib/trim_uv.py`、`blender_lib/geonodes_craft.py`（3D 交错瓦片、贴面藤蔓、8GB 安全微置换）、`blender_lib/mesh_normalize.py`、`tools/mesh_3d_adapter.py`；
- 升级 `blender_lib/env_details.py`（4~5 级曲线树骨架 + 25~35% 天空负空间 + 多变体弧面叶卡 + 凸包法线传递）。

### PR-C (`feat/v4-raycast-weathering-interior-and-cinema-lighting`) — 5.1 物理着色 × 电影塑光
- 在 `stylized_shader.py` 落地 `ShaderNodeRaycast` 屋檐遮挡屏蔽雨痕与接地接触生苔、`HeightLerp` 路面真水洼与剥落抹灰、Interior Mapping 视差窗节点组、RNM 双尺度微细节、`Object Info -> Random` 实例去重；
- 在 `lighting_env.py` 落地镜头外吸光黑旗（Negative Fill）、真 Alpha 树影 Gobo、IES 光域网、胶片红晕 Halation/颗粒、诊断 AOV 与带灰球/铬球/24 色卡的 VFX Lookdev 转台。

### PR-D (`feat/v4-qa-gates-and-cozy-corner-benchmark`) — 游戏级硬门禁 × 真机样板对比
- 落地渲染前视锥对焦检测、世界米制 `1 UV = 1m` Texel Density 审计、BVH 顶点贴地检、6 宫格 2× ROI 局部放大对比卡与焦平面清晰度检查；
- 在严格保护旧版 `scenes/demo_cozy_corner/` 与 `scenes/vintage_old_school/` 既有资产测试的前提下，新建同机位（`[4.2, -5.0, 2.05]`）高密样板 **`scenes/demo_cozy_corner_v4/`**，在 RTX 4060 + Blender 5.1 上实跑全链路并产出 **v1/v3 vs v4 同机位游戏级 CG 对比卡** 终审验收。

---

## 4. 客观验收门槛

- 所有 PR 均须通过 `ruff format --check .`、`ruff check .`、`pytest -v`（保持既有测试零退化）；
- 所有 Blender 节点、物理烘焙与 QA 门禁须通过 `D:\Blender 5.1\blender.exe --background --factory-startup --python-exit-code 1` 实机验证；
- PR-D 须产出同机位对比卡 + 6 宫格 2× ROI 放大对比卡 + Squint 灰阶剪影卡 + VFX 校色图。
