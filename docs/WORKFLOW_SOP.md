# 端到端操作手册（WORKFLOW SOP v10）

本手册规范了每一个新场景从 0 到电影级 Cycles CG 与完整大环境生态成片的标准执行步骤，结合 [docs/MODELING_CRAFT_GUIDE.md](MODELING_CRAFT_GUIDE.md) 的专业工艺标准与 **5 大把关阶段（Gate 1 / 2 / 2.5 / 3 / 4）+ 9 重自动化 QA 门禁**，将人工返工与跨版本退化压至最低。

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
   - **复刻盘点（Replication Inventory）**：按 [prompts/00c_inventory_extraction.md](../prompts/00c_inventory_extraction.md) 让多模态模型从主图/镜头参考图读出「可数道具的最少数量 + 大面积表面材质」，写入清单 `inventory` 块，并检查清单是否摆够、材质是否用上：
     ```powershell
     uv run python -m tools.manifest_tool inventory scenes/<scene>/scene_manifest.json
     ```
3. **【闸门 1 检查表】**（用户拍板后才进入生图与建模）：
   - [ ] 主概念图画风、空间层次与物理构造清晰；
   - [ ] 四圈层 360° 封口规划无露空死角，无 2D 纸片背景板；
   - [ ] Hero/Mid/近景 Small 细拆粒度与 `vignettes` 故事聚落充实；
   - [ ] `manifest_tool inventory` 无 `INVENTORY_UNDERCOUNT` / `SURFACE_MATERIAL_UNUSED`（参考图里有的东西，清单里都摆够了）。

---

## Stage 1：空间白模占位与多机位对齐 →【闸门 2】

1. 在 Blender 中运行 `blender_lib.scene_assembler.build_blockout()` 摆放灰盒与主/辅机位。
2. EEVEE 渲染 `renders/01_blockout_cam.png` 并生成 50% 叠图：
   ```powershell
   uv run python -m tools.compare_sheet overlay scenes/<scene>/refs/00_master_concept.png scenes/<scene>/renders/01_blockout_cam.png scenes/<scene>/renders/01_gate2_overlay.png --alpha 0.45
   ```
3. 用量化相似度代替「肉眼看叠图」：
   ```powershell
   uv run python -m tools.fidelity compare scenes/<scene>/refs/00_master_concept.png scenes/<scene>/renders/01_blockout_cam.png --heatmap scenes/<scene>/renders/01_gate2_fidelity.png
   ```
   白模阶段只看 `EDGE_MISALIGNED`（结构线/透视是否对上）与 `ASPECT_MISMATCH`（画幅比例），色差类告警在此阶段可忽略。
4. 调整焦距、机位与包围盒尺寸直至透视、地平线与周边遮挡完全对齐，回写锁定 `scene_manifest.json`。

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
uv run python -m tools.scene_qa gate25 scenes/<scene>/scene_manifest.json --min-res 512 --strict-content
```
- [ ] 100% 预期圣经图、独立彩图、粘土四视图、局部特写、拼板与贴图均已存在且分辨率达标；
- [ ] 所有 PBR Albedo 贴图（除白底镂空叶簇外）符合 `sRGB 24–245` 物理能量守恒；
- [ ] **参考图内容审查**无告警：独立彩图/粘土图/单视角图为干净纯色底（`BACKGROUND_NOT_CLEAN`）、主体完整未被裁切（`SUBJECT_CROPPED`）、不过小也不铺满（`SUBJECT_TOO_SMALL` / `SUBJECT_FULL_BLEED`），单视角图的主体宽高比与清单 `dims` 一致；
- [ ] 复刻盘点（`inventory`）无缺口。

> 不加 `--strict-content` 时，内容审查与盘点只输出告警、不拦截，适合迁移期的旧场景。

---

## Stage 3：高工艺独立建模与 3D 单件硬门禁 →【闸门 3】

对每个 `source == "bpy_script"` 资产严格按 `docs/MODELING_CRAFT_GUIDE.md` 构建 `build.py`：
1. 坐标原点位于底面中心 `(0, 0, 0)`，默认正面朝 `-Y`，单位米制；
2. 优先复用 `blender_lib.geo_primitives`（深窗洞进深、4mm 阴影缝勒脚、安全 `/\` 坡屋顶 + 山墙封口、双面正立 UV 标牌、悬链线、`Bevel + WeightedNormal` 与人类微扰动）及 `blender_lib.env_details`（达芬奇分枝树、盆栽、垂坠布料、木箱盆具）；
3. 自动运行两项单资产校验：
   - **3D 几何体检**：`blender_lib.asset_qa.audit_standalone_asset()` 必须通过（底面原点、尺寸吻合、零 `None` 空槽、UV 存在、多边形复杂度达标、`PIVOT_*` 齐全、屋顶法线向上）；
   - **细节预算（反方块世界）**：`blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/<scene>/scene_manifest.json` 按 `tier × 材质族` 预算逐资产量化面数、子部件数、裸长方体面积占比、未倒角 90° 硬边占比与砖石/瓦面浮雕密度（预算表与标定见 [DETAIL_BUDGET.md](DETAIL_BUDGET.md)），再用 `manifest_tool detail-budget <manifest> --strict` 汇总并检查贴图像素密度（px/m）是否达到资产档位要求；
   - **视觉闭环对比**：`clay_turntable.render_asset_clay_views()` + `compare_sheet side-by-side` 拼出目标白模与渲染四视图对比卡，迭代至轮廓厚度与构造完全一致；
   - **剪影量化比对**：对每个视角运行剪影 IoU 与宽高比校验（参考单视角图 vs. 粘土渲染）：
     ```powershell
     uv run python -m tools.fidelity silhouette refs/assets/<id>/views/view_front.png renders/<id>_clay_front.png --view front --dims <W> <D> <H> --min-iou 0.75 --strict
     ```
   - **【闸门 3 检查表】**：
     - [ ] 全资产 `audit_standalone_asset()` 100% 通过（含 `check_factory_leaks=True` 零默认 Cube 泄漏），无简陋裸方块与 V 型反顶；
     - [ ] `manifest_tool detail-budget --strict` 零 `DETAIL_*` / `TEXEL_DENSITY_LOW`（确需豁免的资产在清单 `detail_budget` 中写明覆盖值）；
     - [ ] 复杂 `ai_3d_mesh` 资产经 `mesh_normalize` 规整双 UV 通道（`UVMap` 1m + `BakeUV`）并用 `hero_projection`（`dilate_foreground_rgba` + `ShaderNodeRaycast`）完成多视角烘焙；
     - [ ] 四视图白模对比卡经视觉核验过关，且各视角剪影 IoU `>= 0.75`、宽高比与 `dims` 偏差 `<= 20%`。
   - **镜头复刻闭环**：给每个交付镜头在清单里写 `shot_spec`（P0/P1/P2 必备元素、区域框、数量、工艺清单），用 `tools.replicate run` 每轮只改修复清单前一两条，退步回退、停滞换策略，直到分数过线、P0/P1 全 ok 后交人工终审，详见 [REPLICATION_LOOP.md](REPLICATION_LOOP.md)。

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

## Stage 5：智能总装、大环境搭建、Blender 5.1 物理光影与 9 重终审门禁 →【闸门 4】

1. **智能总装与大环境世界引擎联动**：
   - 调用 `scene_assembler.assemble_scene(..., auto_rebuild_stale=True)` 自动重导过期 `asset.blend` 并完成 `bind_material_library()` 材质槽绑定；
   - 大街区与自然外景联动三大环境引擎：
     - `blender_lib/modular_arch_kit.py`：`plan_parcel_street_grid()` 沿 `1.65m` 退线排布四风格（町屋 / 平顶商铺 / 砖院宅 / 灰泥旅馆）四面精雕 `LOD0`/`LOD1` 共享网格建筑，商铺段自动敞开正面（`open_shopfront_gaps=True`），双面垂直招牌按外法线右手法则映射防镜像 UV；
     - `blender_lib/terrain_biome.py`：`plan_layered_hillside_biome()` 构建「镇边过渡带 + 68° 陡坡岩林 + 山顶密林」三层山地群落，`build_hillside_road_terminus()` 在路网尽端建起挡土墙、单调抬升青石阶梯、木檐牌坊与道路凸面镜；
     - `blender_lib/street_dressing.py`：布置朝向马路的鹅颈铁艺八边路灯、多级分叉有机行道树、亮灯贩卖机，以及 `populate_courtyard_dressing()` 庭院花箱、踏脚石与石灯微生态。
2. **Blender 5.1 物理光影、多房间/招牌图集与片场去穿帮**：
   - `blender_lib.stylized_shader`：加载多房间视差/斜视角贴图图集（`build_multi_window_interior_material(atlas_grid=...)`）、2×2 店招图集（`build_atlas_signbox_material()`）及有机扭曲岩层山地材质（`build_biome_terrain_material()`）；
   - `blender_lib.lighting_env`：`apply_lighting_preset()` 启用 `MULTIPLE_SCATTERING` 物理天光 / `setup_twilight_cloud_sky()` 双阶暮色流云、分机位 EV100 曝光、`STREAKS` + `FOG_GLOW` 安全双段辉光（严禁 `GHOSTS`）、`add_window_light_portals()` 与 `add_shadow_pocket_practicals()`（Light Linking）；控光黑旗 `CinemaNegativeFill_*` 默认关闭 `visible_shadow`/`visible_glossy`，`RimFillLight` 关闭 `visible_glossy`，杜绝湿路面黑影矩形与白/蓝光斑反射穿帮。
   - **Q4 光影排布与测光**（详见 [MODELING_CRAFT_GUIDE.md 第十六节](MODELING_CRAFT_GUIDE.md)）：
     - 渲染前 `scene_qa plan-lighting <manifest>` 必须 PASS，不允许正面平光，也不允许阳光照不到窗或主立面。
     - 灯光由 `lighting_rig.build_lighting_rig(manifest, scene)` 按清单 `lighting.rig` 生成。
     - 每个机位先 `apply_shot_sun()`，再 `auto_expose_camera()` 按参考图测光，不手写 EV。
     - 成片后运行 `scene_qa compare-lighting REF RENDER ...`，零 `EXPOSURE_MISMATCH` / `SHADOWS_CRUSHED` 才能交图。
3. **交图前 9 重自动化硬门禁与 6 机位视觉查错闭环（不达标禁止呈交用户）**：
   - **总场景与环境 3D 硬门禁**（在总装脚本中全部执行）：
     1. `asset_qa.audit_assembled_scene(..., check_focus_frustum=True)`（空槽 / 反顶 / 碰撞 / 视锥遮挡与对焦）；
     2. `asset_qa.audit_metric_uv_density()`（`1 UV = 1m` 米制密度）；
     3. `asset_qa.audit_grounding_clearance()`（近景道具/陶罐防浮空过陷）；
     4. `asset_qa.audit_environment_enclosure()`（6 机位 360° 无虚空围合）；
     5. `asset_qa.audit_large_scene_fidelity()`（反火柴盒 / 反光板墙 / 坡地防悬空 / 显存实例复用比）；
     6. `asset_qa.audit_v8_urban_integrity()`（路网无阻断 / 树屋零穿模 / 建筑材质多样性）；
     7. `asset_qa.audit_v9_arch_detail_fidelity()`（`LOD0` 精雕面数密度 / 窗口与灯箱 `[0, 1]` 图集 UV 未被覆盖）；
     8. `asset_qa.audit_v10_environment_craft()`（镇边与陡坡植被覆盖率 / 家具与围墙防穿模 / 黑旗与辅助光去穿帮 / 双面招牌零镜像）；
   - **成片直方图、焦平面清晰度与 Squint 明度第 9 重门禁**：
     ```powershell
     uv run python -m tools.scene_qa check-render scenes/<scene>/renders/04_final_cycles_v10.png --squint-out scenes/<scene>/renders/08_squint_v10.png --check-sharpness
     ```
     加 `--ref <镜头参考图>` 同时输出与参考图的量化相似度（结构线对齐 F1、整体调色偏移、3×3 分区色差、Squint 明度相关性）；加 `--strict-fidelity` 时相似度告警直接判失败。需要看具体哪一块不像时，用 `tools.fidelity compare ... --heatmap out.png` 出分区色差热力图。
     确认无大面积过曝死白（`< 3.5%`，逆光 `--backlit < 8%`）、无死黑吞没（`< 6%`）、焦平面 ROI 拉普拉斯方差 `>= 18.0`，且 Squint 三联灰阶图前/中/远景明度层次清晰。
4. **6 机位渲染 + 2× 局部裁剪修模闭环**：
   - 多机位覆盖：**Cam 1** 主英雄视角、**Cam 2** 街道纵深走廊与山脚尽端、**Cam 3** 68mm 长焦、**Cam 4** 45° 高空鸟瞰、**Cam 5** 微距材质特写、**Cam 6** 42mm 建筑工艺近景，外加 **VFX Lookdev** 灰球/铬球/24 色卡校验帧；
   - 若直接观察成片仍看不清远小构件，强制做 **2× 局部裁剪放大（ROI Crop）** 核对雨棚倾角、阳台位置、树干分叉轮廓、石阶起伏与灯笼细节，修模重渲后再输出并排对比图与 7 维自检清单：
     ```powershell
     uv run python -m tools.compare_sheet roi-zoom ref.png render.png out_roi_2x.png --zoom 2.0
     uv run python -m tools.scene_qa review-template <scene_id> scenes/<scene>/renders/04_final_cycles_v10.png
     ```
5. **仓库体积瘦身纪律**：`.glb` 原始三维网格与重型中间大图 `*_v10.png` 均由 `.gitignore` 屏蔽，仅将 88% 质量压缩后的 JPG 展示图（`< 1.5MB`/张）沉淀至 [docs/showcase](showcase/) 纳入 Git 追踪；同时 `.github/workflows/ci.yml` 自动拦截 Ruff、Pytest、文档断链与 `scenes/*/scene_manifest.json` 校验失败。
