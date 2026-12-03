# 系统架构与工作流设计（ARCHITECTURE v4）

## 1. 总体分层架构

系统按**“工艺与数据契约 → 视觉拆解与质检工具层 → Blender 物理建模/材质/光影库 → 场景实例层”**四层解耦，在 v4 中全面补齐了 **无限单视角生图与混合投影重烘、物理布料/刚体静态烘焙、Blender 5.1 Raycast 遮挡风化与 Interior Mapping、电影塑光与 VFX 校色，以及游资级硬门禁**，将返工拦截在提交之前：

```mermaid
flowchart LR
    subgraph Contract["1. 工艺规范与数据契约层"]
        CG["MODELING_CRAFT_GUIDE.md<br/>(v4 游戏级 CG 工艺圣经)"]
        M["scene_manifest.json<br/>(v3 四圈层 + cg_profile=game_cg)"]
        S["schemas/scene_manifest.schema.json"]
        P["prompts/*.md (拆解提示词库)"]
    end

    subgraph Tools["2. 本地自动化与 QA 工具层 (tools/)"]
        MT["manifest_tool.py<br/>(校验 / --unlimited-cg / coverage)"]
        IG["image_gen.py + batch_image_gen.py<br/>(透明抠图/mask/fidelity + 防503)"]
        TM["texture_maps.py<br/>(亮度保色校准 + 十字无缝 + Multiscale/DeepBump法线)"]
        AD["mesh_3d_adapter.py<br/>(AI 3D .glb/.obj 导入适配)"]
        CS["compare_sheet.py<br/>(叠图 / 并排 / Squint / 6宫格2x roi-zoom)"]
        SQ["scene_qa.py<br/>(Gate 2.5 / 曝光直方图 / --check-sharpness)"]
    end

    subgraph Blender["3. Blender 5.1 物理引擎库 (blender_lib/)"]
        GP["geo_primitives + env_details + geonodes_craft + env_worldbuilding<br/>(窗洞/3D瓦片/微置换/植物/360°街角)"]
        V7["modular_arch_kit + terrain_biome + street_dressing<br/>(v7 四面全细节模块化LOD实例 / 平地-山地高度场与森林群落 / 街道生活生态)"]
        PB["physics_bake + decal_system + trim_uv + mesh_normalize<br/>(布料/刚体烘焙 / 无阴影贴花 / TrimUV / 双UV规整)"]
        HP["hero_projection + clay_turntable<br/>(多视角Raycast投影重烘 + 粘土四视图)"]
        SS["stylized_shader.py<br/>(Raycast遮挡风化/HeightLerp水洼/视差窗/实例色偏随机化/坡度地形着色)"]
        SA["scene_assembler.py<br/>(自动重导stale资产 + 分层总装)"]
        LE["lighting_env.py<br/>(5.1天光与暮色流云/Portals/黑旗/Gobo/IES/Halation/距离分层空气透视/VFX校色)"]
        AQ["asset_qa.py<br/>(碰撞/反顶/视锥对焦/米制UV/贴地BVH/360°围合门禁)"]
    end

    subgraph Scene["4. 场景实例层 (scenes/<name>/)"]
        R["refs/ (圣经 / 彩图 / 贴图 / decals / interiors)"]
        A["assets/<id>/ (build.py + asset.blend)"]
        ASM["assemble_and_render.py + renders/"]
    end

    CG -.指导.-> M
    S -.校验.-> M
    P --> MT
    M --> MT --> IG --> R
    R --> TM --> R
    R --> SQ
    GP --> A
    PB --> A
    AD --> HP --> A
    A --> CT["clay_turntable"] --> CS
    A --> AQ
    A --> SA --> ASM
    R --> SS --> ASM
    LE --> ASM
    AQ --> ASM
    ASM --> SQ
    CS --> SQ
```

## 2. 六阶段端到端流水线详解（含 Gate 1 / 2 / 2.5 / 3 / 4）

### Stage 0：四圈层环境分析与主控清单（Gate 1）
- 支持双入口：**文字灵感生主图**（`prompts/00_master_concept.md`）或 **直接导入参考图**。
- 严格遵循 `docs/MODELING_CRAFT_GUIDE.md` 一次性规划 **四圈层 360° 空间封口（`L0_core` → `L1_transition` → `L2_context_street` → `L3_horizon_360`）**、**大-中-小形体阶梯** 与 **`vignettes[]` 故事聚落**，并编写 `scene_manifest.json`（Schema v3.0）。
- 运行 `manifest_tool validate`、`scaffold` 与 **`gen-jobs`**，自动编译出全部视觉圣经、全覆盖资产图与贴图任务单。

### Stage 1：空间白模占位与相机对齐（Gate 2）
- 运行 `blender_lib.scene_assembler.build_blockout()` 摆放灰盒与多机位相机。
- EEVEE 渲染后用 `tools/compare_sheet.py overlay` 生成 50% 叠图核对透视、地平线与四圈层封口情况，锁定坐标与焦距。

### Stage 2：全场景视觉圣经与「1+3」高覆盖拆解（Gate 2.5 硬门禁）
- 依据 `prompts/00b_visual_bible_pack.md` 先生成 10–14 张全场景视觉圣经（L0–L3 多视角、鸟瞰总图、多时段光影脚本、2×3 材质风化板、道具风貌板）。
- 再用 `batch_image_gen` 跑通 **「1+3 结合」零盲写拆解**：100% Hero（彩图 + 四视图 + 多局部特写）、100% Mid（彩图 + 四视图）、近景可见 Small（逐件独立彩图 + 三视图）、散落微件（`<= 6` 件高密板）及全套贴图/双面标牌/镂空叶簇。
- **强制门禁**：必须通过 `uv run python -m tools.scene_qa gate25 scenes/<scene>/scene_manifest.json`（100% 预期图存在且最短边 `>= 512 px` + PBR 反照率合规）才允许进入建模阶段。

### Stage 3：高工艺独立建模与 3D 硬门禁（Gate 3）
- 优先复用 `blender_lib/geo_primitives.py`（深窗洞进深、4mm 阴影缝勒脚、防 V 型反顶坡屋顶、正反双面 UV 标牌、悬链线、`Bevel + WeightedNormal` 与人类微扰动）与 `blender_lib/env_details.py`（达芬奇分枝树、盆栽、垂坠晾衣、接地杂草落叶）。
- 每个资产建完后，自动通过 `clay_turntable.py` 渲染四视图对比卡，并强制运行 **`blender_lib/asset_qa.audit_standalone_asset()`**（校验原点、尺寸、零 `None` 槽、UV 层、最小多边形复杂度、`PIVOT_*` 与屋顶法线方向）。

### Stage 4：物理能量守恒校准与五层方向性风化材质
- 先运行 `tools/texture_maps.py derive --calibrate-albedo --normal` 将 AI 反照率贴图校准到 `sRGB 30–240` 并派生法线/凹凸/粗糙度（植物枝叶额外 `--alpha-cutout`）。
- 调用 `blender_lib/stylized_shader.py` 的 `build_physical_pbr_material()`（OpenPBR `Coat`/`Sheen`/`Subsurface` + 顶部积灰/底部毛细返潮/垂直雨水流挂/宏观脏迹/Cycles 光追 `ShaderNodeBevel`）、物理 Fresnel 波纹玻璃、半透薄纱织物、正交双面标牌与坡度山地着色器。

### Stage 5：智能总装、Blender 5.1 物理光影与全自动质检（Gate 4）
- `scene_assembler.assemble_scene(..., auto_rebuild_stale=True)` 自动重导过期 `asset.blend` 并验证零 `None` 空槽。
- `lighting_env.py` 应用 Blender 5.1 `MULTIPLE_SCATTERING` 物理天空、分机位 EV100 曝光、Cycles 窗洞 **Light Portals**、**Light Linking** 暗部故事灯（开尔文色温）、平滑径向体积雾，以及安全的 **双段光学辉光（`STREAKS` + `FOG_GLOW`，严禁 `GHOSTS`）**。
- 交图审阅前强制运行两道硬门禁：
  1. `asset_qa.audit_assembled_scene()`：零空槽、防 V 型反屋顶、防穿模碰撞、全机位防卡墙/防遮挡射线检测；
  2. `tools/scene_qa.py check-render --squint-out`：直方图过曝/死黑/对比度门禁 + 三联灰度 Squint 明度检查卡。

## 3. Blender-MCP 与 CLI 双轨执行策略

- **优先交互模式**：通过 Blender-MCP 实时执行模块化脚本片段与资产测试，注意所有文件保存均使用 `copy=True` 避免锁定已加载场景或卸载 MCP 插件。
- **可复现兜底模式**：全套流程支持 `blender --background --factory-startup --python-exit-code 1 --python <script.py>` 离线无头复现与回归验收。
