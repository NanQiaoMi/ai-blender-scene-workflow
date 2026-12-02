# 端到端操作手册（WORKFLOW SOP v4）

本手册规范了每一个新场景从 0 到次世代游戏级 Cycles CG 成片的完整执行步骤，结合 `docs/MODELING_CRAFT_GUIDE.md` 的专业工艺标准与 **5 大强制把关闸门（Gate 1 / 2 / 2.5 / 3 / 4）**，将人工返工压至最低。

---

## Stage 0：四圈层规划与主控清单 →【闸门 1】

1. **确定入口**：
   - **灵感起手**：依据 `prompts/00_master_concept.md` 生成 `scenes/<scene>/refs/00_master_concept.png`。
   - **参考图起手**：放入 `scenes/<scene>/refs/00_master_concept.png`。
2. **编写 v3/v4 场景总控清单（`schema_version: "3.0"`, 可设 `cg_profile: "game_cg"`）**：
   - 必须完整规划 `world_rings`（`L0_core` → `L1_transition` → `L2_context_street` → `L3_horizon_360`）、`visual_bible`、`vignettes` 及所有资产的 `subparts`、`detail_regions`、`closeup_visible`、`material_slots` 与相机 `exposure_ev`。
   - 运行校验、脚手架与 **一键编译全部生图任务单（`--unlimited-cg` 解禁独立视角、贴花、视差窗与 Trim Sheet）**：
     ```powershell
     uv run python -m tools.manifest_tool validate scenes/<scene>/scene_manifest.json
     uv run python -m tools.manifest_tool scaffold scenes/<scene>/scene_manifest.json
     uv run python -m tools.manifest_tool gen-jobs scenes/<scene>/scene_manifest.json --unlimited-cg
     ```
3. **【闸门 1 检查表】**（用户拍板后才进入生图与建模）：
   - [ ] 主概念图画风、空间层次与物理构造清晰；
   - [ ] 四圈层 360° 封口规划无露空死角，无 2D 纸片背景板；
   - [ ] Hero/Mid/近景 Small 细拆粒度与 `vignettes` 故事聚落充实。

---

## Stage 1：空间白模占位与多机位对齐 →【闸门 2】

1. 在 Blender 中运行 `blender_lib.scene_assembler.build_blockout()` 摆放灰盒与主/辅机位。
2. EEVEE 渲染 `renders/01_blockout_cam.png` 并生成 50% 叠图：
   ```powershell
   uv run python -m tools.compare_sheet overlay scenes/<scene>/refs/00_master_concept.png scenes/<scene>/renders/01_blockout_cam.png scenes/<scene>/renders/01_gate2_overlay.png --alpha 0.45
   ```
3. 调整焦距、机位与包围盒尺寸直至透视、地平线与周边遮挡完全对齐，回写锁定 `scene_manifest.json`。

---

## Stage 2：全覆盖视觉拆解 →【闸门 2.5 硬门禁】

严格使用 `manifest_tool gen-jobs` 编译出的任务清单分批跑通（本地中转自动单并发防 503）：

```powershell
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/visual_bible_jobs.json
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/asset_refs_jobs.json
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/texture_jobs.json
```

**【闸门 2.5 硬门禁 — 100% 通过后才许开建模型】**：
```powershell
uv run python -m tools.scene_qa gate25 scenes/<scene>/scene_manifest.json --min-res 512
```
- [ ] 100% 预期圣经图、独立彩图、粘土四视图、局部特写、拼板与贴图均已存在且分辨率达标；
- [ ] 所有 PBR Albedo 贴图（除白底镂空叶簇外）符合 `sRGB 24–245` 物理能量守恒。

---

## Stage 3：高工艺独立建模与 3D 单件硬门禁 →【闸门 3】

对每个 `source == "bpy_script"` 资产严格按 `docs/MODELING_CRAFT_GUIDE.md` 构建 `build.py`：
1. 坐标原点位于底面中心 `(0, 0, 0)`，默认正面朝 `-Y`，单位米制；
2. 优先复用 `blender_lib.geo_primitives`（深窗洞进深、4mm 阴影缝勒脚、安全 `/\` 坡屋顶 + 山墙封口、双面正立 UV 标牌、悬链线、`Bevel + WeightedNormal` 与人类微扰动）及 `blender_lib.env_details`（达芬奇分枝树、盆栽、垂坠布料、木箱盆具）；
3. 自动运行两项单资产校验：
   - **3D 几何体检**：`blender_lib.asset_qa.audit_standalone_asset()` 必须通过（底面原点、尺寸吻合、零 `None` 空槽、UV 存在、多边形复杂度达标、`PIVOT_*` 齐全、屋顶法线向上）；
   - **视觉闭环对比**：`clay_turntable.render_asset_clay_views()` + `compare_sheet side-by-side` 拼出目标白模与渲染四视图对比卡，迭代至轮廓厚度与构造完全一致。
   - **【闸门 3 检查表】**：
     - [ ] 全资产 `audit_standalone_asset()` 100% 通过（含 `check_factory_leaks=True` 零默认 Cube 泄漏），无简陋裸方块与 V 型反顶；
     - [ ] 复杂 `ai_3d_mesh` 资产经 `mesh_normalize` 规整双 UV 通道（`UVMap` 1m + `BakeUV`）并用 `hero_projection`（`dilate_foreground_rgba` + `ShaderNodeRaycast`）完成多视角烘焙；
     - [ ] 四视图白模对比卡经视觉核验过关。

---

## Stage 4：反照率校准与五层方向性风化着材

1. 批量校准 Albedo 并派生法线/凹凸/粗糙度（叶片加 `--alpha-cutout`）：
   ```powershell
   uv run python -m tools.texture_maps derive scenes/<scene>/refs/textures/<mat>_albedo.png --out-dir scenes/<scene>/refs/textures --calibrate-albedo --normal
   ```
2. 使用 `blender_lib.stylized_shader` 创建物理材质库：
   - 架构与道具使用 `build_physical_pbr_material()`（OpenPBR 分层 + 顶部积灰 + 底部毛细返潮 + 垂直雨痕 + `ShaderNodeBevel`）；
   - 玻璃使用 `build_thin_glass_material()`（真实 Fresnel 反光波纹 + `Is Shadow Ray` 透光）；
   - 窗帘使用 `build_sheer_fabric_material()`；标牌使用 `build_decal_material(..., use_uv=True)`；远山使用 `build_terrain_slope_material()`。

---

## Stage 5：智能总装、Blender 5.1 物理光影与终审硬门禁 →【闸门 4】

1. **智能总装**：调用 `scene_assembler.assemble_scene(..., auto_rebuild_stale=True)`，自动重导过期 `asset.blend` 并完成 `bind_material_library()` 材质槽绑定。
2. **物理光影搭建**：调用 `blender_lib.lighting_env`：
   - `apply_lighting_preset()` 启用 Blender 5.x `MULTIPLE_SCATTERING` 物理天光、分机位 EV100 曝光与安全双段辉光（`STREAKS` + `FOG_GLOW`，严禁 `GHOSTS`）；
   - `add_window_light_portals()` 在室内开窗处放置 Cycles 光门消噪；
   - `add_shadow_pocket_practicals()` 配合 `apply_light_linking()` 以真实开尔文色温点亮暗部；
   - `add_radial_volume_fog()` 构建零硬边体积光束与微尘。
3. **交图前多道自动化硬门禁（不达标禁止呈交用户）**：
   - **总场景 3D 体检**：`blender_lib.asset_qa.audit_assembled_scene(..., check_focus_frustum=True)` 必须通过（零 `UNBOUND_MATERIAL_SLOT`、零 `INVERTED_V_ROOF`、零 `HARD_COLLISION`、全机位零 `CAMERA_OBSTRUCTED` 与 `FOCUS_OUT_OF_FRUSTUM`），配合 `audit_metric_uv_density()`（`1 UV = 1m`）与 `audit_grounding_clearance()`（防浮空/过陷）。
   - **成片直方图、焦平面清晰度与 Squint 明度体检**：
     ```powershell
     uv run python -m tools.scene_qa check-render scenes/<scene>/renders/04_final_cycles_v4.png --squint-out scenes/<scene>/renders/08_squint_v4.png --check-sharpness
     ```
     确认无大面积过曝死白（`< 3.5%`，逆光 `--backlit < 8%`）、无死黑吞没（`< 6%`）、焦平面 ROI 拉普拉斯方差 `>= 18.0`，且 Squint 三联灰阶图前/中/远景明度层次清晰。
4. 生成并排对比卡、6 宫格 2× ROI 细节放大对比卡（`tools/compare_sheet.py roi-zoom`）、VFX Lookdev 校色图及 **7 维结构化视觉自检清单**：
   ```powershell
   uv run python -m tools.scene_qa review-template <scene_id> scenes/<scene>/renders/04_final_cycles_v5.png
   ```
5. **仓库体积瘦身纪律**：`.glb` 原始三维网格与重型中间大图 `*_v5.png` 均由 `.gitignore` 屏蔽，仅将 88% 质量压缩后的 JPG 展示图（`< 1.5MB`/张）沉淀至 `docs/showcase/` 纳入 Git 追踪。
