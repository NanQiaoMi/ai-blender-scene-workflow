# 系统架构与工作流设计（ARCHITECTURE v3）

## 1. 总体分层架构

系统按**“工艺与数据契约 → 视觉拆解与质检工具层 → Blender 物理建模/材质/光影库 → 场景实例层”**四层解耦，确保新增场景或升级引擎时互不污染，并将 80% 返工拦截在进入下一阶段之前：

```mermaid
flowchart LR
    subgraph Contract["1. 工艺规范与数据契约层"]
        CG["MODELING_CRAFT_GUIDE.md<br/>(十大专业工艺圣经)"]
        M["scene_manifest.json<br/>(v3 四圈层 / vignettes / subparts)"]
        S["schemas/scene_manifest.schema.json"]
        P["prompts/*.md (7 套 v3 拆解模板)"]
    end

    subgraph Tools["2. 本地自动化与 QA 工具层 (tools/)"]
        MT["manifest_tool.py<br/>(校验 / gen-jobs / coverage)"]
        IG["image_gen.py + batch_image_gen.py<br/>(high质量 + 本地单并发防503)"]
        TM["texture_maps.py<br/>(Albedo物理校准 + Normal/Bump/Rough)"]
        CS["compare_sheet.py<br/>(叠图 / 并排 / 灰阶 Squint 卡)"]
        SQ["scene_qa.py<br/>(Gate 2.5 / 反照率 / 曝光直方图)"]
    end

    subgraph Blender["3. Blender 物理引擎库 (blender_lib/)"]
        GP["geo_primitives.py + env_details.py<br/>(窗洞进深 / 防反顶屋顶 / 达芬奇树)"]
        CT["clay_turntable.py<br/>(EEVEE 粘土四视图舞台)"]
        SS["stylized_shader.py<br/>(5层风化 / OpenPBR / Fresnel玻璃)"]
        SA["scene_assembler.py<br/>(自动重导stale资产 + 分层总装)"]
        LE["lighting_env.py<br/>(Blender 5.1多散射 / Portals / Light Linking)"]
        AQ["asset_qa.py<br/>(单资产/全场景碰撞/反顶/相机射线门禁)"]
    end

    subgraph Scene["4. 场景实例层 (scenes/<name>/)"]
        R["refs/ (视觉圣经 / 全覆盖白模彩图 / 贴图)"]
        A["assets/<id>/ (build.py + asset.blend)"]
        ASM["assemble.py + renders/"]
    end

    CG -.指导.-> M
    S -.校验.-> M
    P --> MT
    M --> MT --> IG --> R
    R --> TM --> R
    R --> SQ
    GP --> A
    A --> CT --> CS
    A --> AQ
    A --> SA --> ASM
    R --> SS --> ASM
    LE --> ASM
    AQ --> ASM
    ASM --> SQ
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
