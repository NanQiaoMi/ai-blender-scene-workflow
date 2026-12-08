# 系统架构与工作流设计（ARCHITECTURE v10）

## 1. 总体分层架构

系统按**“工艺与数据契约 → 视觉拆解与质检工具层 → Blender 物理建模/材质/光影/大环境引擎库 → 场景实例层”**四层解耦，历经 v4–v10 演进，全面补齐 **无限单视角生图与混合投影重烘、四风格全细节 `LOD0`/`LOD1` 街区与双面正向灯箱、三层山林地貌与山脚阶梯牌坊收口、开放商铺与庭院微生态、双图集着色器（多室+招牌）与扭曲岩层山地材质、片场黑旗/辅助光去穿帮以及 9 重自动化硬门禁**，将返工拦截在提交之前：

```mermaid
flowchart LR
    subgraph Contract["1. 工艺规范与数据契约层"]
        CG["MODELING_CRAFT_GUIDE.md<br/>(v10 电影级工艺圣经)"]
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

    subgraph Blender["3. Blender 5.1 物理与大环境引擎库 (blender_lib/)"]
        GP["geo_primitives + env_details + geonodes_craft + env_worldbuilding<br/>(窗洞/3D瓦片/锥形分叉树/360°贯通十字街角)"]
        V10["modular_arch_kit + terrain_biome + street_dressing<br/>(v7-v10 四风格LOD0/1建筑 + 正向双面灯箱 / 三层山林+石阶牌坊 / 鹅颈路灯与庭院微生态)"]
        PB["physics_bake + decal_system + trim_uv + mesh_normalize<br/>(布料/刚体烘焙 / 无阴影贴花 / TrimUV / 双UV规整)"]
        HP["hero_projection + clay_turntable<br/>(多视角Raycast投影重烘 + 粘土四视图)"]
        SS["stylized_shader.py<br/>(Raycast风化/水洼/视差与多室招牌图集/实例换色/扭曲岩层地形着色)"]
        SA["scene_assembler.py<br/>(自动重导stale资产 + 分层总装)"]
        LE["lighting_env.py<br/>(5.1天光与双阶暮色流云/Portals/去穿帮黑旗/Gobo/IES/Halation/距离雾/VFX校色)"]
        AQ["asset_qa.py<br/>(9重硬门禁：几何/米制UV/贴地/360°围合/反方块/v8路网/v9精雕/v10环境工艺)"]
    end

    subgraph Scene["4. 场景实例层 (scenes/<name>/)"]
        R["refs/ (圣经 / 彩图 / 贴图 / decals / interiors / signboxes)"]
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
    V10 --> ASM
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
- **细节预算门禁**：`blender_lib/detail_metrics.py`（纯 numpy，可离线测试）按 `tier × 材质族` 预算度量子部件数、裸长方体面积占比、未倒角硬边占比与砖石/瓦面浮雕密度；`tools/blender_detail_audit.py` 在 Blender 内逐资产执行 `build()` 后出 JSON 报告，`manifest_tool detail-budget` 汇总报告并检查贴图 px/m。预算可在清单顶层 / 资产级 `detail_budget` 覆盖，详见 [DETAIL_BUDGET.md](DETAIL_BUDGET.md)。

### Stage 4：物理能量守恒校准、五层风化与双图集着材
- 先运行 `tools/texture_maps.py derive --calibrate-albedo --normal` 将 AI 反照率贴图校准到 `sRGB 30–240` 并派生法线/凹凸/粗糙度（植物枝叶额外 `--alpha-cutout`）。
- 调用 `blender_lib/stylized_shader.py` 创建通用 `build_physical_pbr_material()`（五层方向性风化 + OpenPBR + Raycast 遮挡）、Fresnel 波纹玻璃、半透薄纱织物、双面正立标牌、逐窗随机 `build_multi_window_interior_material(atlas_grid=...)` 多房间图集、2×2 `build_atlas_signbox_material()` 店招图集及 `build_biome_terrain_material()` 有机扭曲岩层地形着色器。

### Stage 5：智能总装、大环境世界、Blender 5.1 物理光影与 9 重质检（Gate 4）
- `scene_assembler.assemble_scene(..., auto_rebuild_stale=True)` 自动重导过期 `asset.blend` 并验证零 `None` 空槽；结合 `modular_arch_kit`、`terrain_biome` 与 `street_dressing` 构建贯通十字街道、四风格 `LOD0`/`LOD1` 街区、三层山林地貌、山脚石阶牌坊收口及开放庭院生活圈。
- `lighting_env.py` 应用 Blender 5.1 `MULTIPLE_SCATTERING` / `setup_twilight_cloud_sky()` 物理天光与双阶暮色流云、分机位 EV100 曝光、Cycles 窗洞 **Light Portals**、**Light Linking** 暗部故事灯（开尔文色温）、默认关闭 `visible_shadow`/`visible_glossy` 的片场防穿帮黑旗与 `RimFillLight`，以及安全双段光学辉光（`STREAKS` + `FOG_GLOW`，严禁 `GHOSTS`）。
- 交图审阅前强制运行 **9 重自动化硬门禁**：
  1. `asset_qa.py` 八道实机三维体检：`audit_assembled_scene(..., check_focus_frustum=True)`、`audit_metric_uv_density()`、`audit_grounding_clearance()`、`audit_environment_enclosure()`、`audit_large_scene_fidelity()`、`audit_v8_urban_integrity()`、`audit_v9_arch_detail_fidelity()` 与 `audit_v10_environment_craft()`；
  2. `tools/scene_qa.py check-render --squint-out --check-sharpness`：曝光过曝/死黑/对比度门禁、焦平面清晰度检查与三联灰度 Squint 明度卡，配合 2× 局部裁剪放大核验远近建筑与环境细节。
  3. `tools/fidelity.py` 量化复刻度（`check-render --ref` 或 `fidelity compare`）：结构线对齐 F1、整体调色偏移、3×3 分区色差热力图与 Squint 明度相关性，把「像不像参考图」从主观判断变成可追踪的数值；同模块的剪影 IoU（Gate 3）、参考图内容审查（Gate 2.5）与 `manifest_tool inventory` 复刻盘点（Gate 1）在上游提前拦截复刻缺口。

## 3. Blender-MCP 与 CLI 双轨执行策略

- **优先交互模式**：通过 Blender-MCP 实时执行模块化脚本片段与资产测试，注意所有文件保存均使用 `copy=True` 避免锁定已加载场景或卸载 MCP 插件。
- **可复现兜底模式**：全套流程支持 `blender --background --factory-startup --python-exit-code 1 --python <script.py>` 离线无头复现与回归验收。
