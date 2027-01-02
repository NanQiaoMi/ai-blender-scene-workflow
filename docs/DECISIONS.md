# 架构决策记录（ADR / DECISIONS）

记录本项目在前期深度对齐阶段敲定的所有关键技术与流程决策，明确“选了什么、排除了什么、为什么”，避免后续迭代反复摇摆或踩回旧坑。

---

## ADR-001：定位风格化/半写实完整场景渲染

- **状态**：已采纳
- **决策**：工作流优先面向风格化/半写实场景（微缩箱庭、概念插画 3D 化、短片渲染），暂不针对游戏引擎（UE/Unity）做极低模烘焙与骨骼绑定。
- **理由**：该方向最能发挥 ChatGPT Image 在构图统一、白模拆解与手绘质感上的优势，单人/Agent 协作的投入产出比最高。

## ADR-002：定制物件代码精建 + 通用自然物 PolyHaven 兜底

- **状态**：已采纳
- **决策**：主体建筑、核心家具与风格化道具由 Agent 编写独立 Blender Python (`bpy`) 脚本并结合粘土三视图对比迭代；复杂自然物（花草、树枝、碎石、常见杂物）通过 Blender-MCP 原生 PolyHaven 能力拉取并加挂风格化调色节点。
- **排除方案**：纯代码手搓复杂花草/雕塑（易呈积木风且耗时极高）；一期接入付费第三方图生 3D API（Tripo/Rodin 等留待二期扩展）。

## ADR-003：`gpt-image` API 自动化接入 + 本地哈希缓存

- **状态**：已采纳
- **决策**：通过 `.env` 注入 OpenAI（或兼容中转）API 凭证，由 `tools/image_gen.py` 自动完成主图生成、基于原图的 Image Edit 物体拆解与无缝贴图生成，并按「提示词 + 参考图内容哈希 + 参数」做本地磁盘缓存。
- **理由**：实现半自动高效率拆图，同时彻底防止脚本重跑时重复消耗生图额度。

## ADR-004：文件工程模块化 + Blender-MCP 实时执行双轨制

- **状态**：已采纳
- **决策**：严禁把整个大场景塞进单段临时脚本；所有模型必须沉淀为「一物一 `build.py` + 一物一 `.blend`」及「单一真相源 `scene_manifest.json`」，执行层通过用户已接好的 Blender-MCP 实时调用，并兼容 Blender CLI 无头复现。
- **理由**：兼顾 MCP 的“所见即所得”体验与大型工程的“独立可回滚、可 Git 管理、不炸档”。

## ADR-005：AI 手绘贴图优先 + 三平面盒式映射与视角投影防 UV 翻车

- **状态**：已采纳
- **决策**：优先使用 `gpt-image` 定制与主图笔触一致的手绘贴图；大面积基底采用无缝平铺图 + Blender Box Projection 消除 UV 撕裂，核心正面图案采用正交图 + `Project from View` 投射；本地自动派生 Bump/Roughness 并叠加 AO/Bevel 风格化着色器节点。
- **理由**：解决纯手绘贴图在程序化建模网格上最容易出现的 UV 拉伸、接缝明显与表面发平问题。

## ADR-006：EEVEE 验收 + Cycles 成片双引擎切换与四大把关闸门

- **状态**：已采纳
- **决策**：Blockout 占位与几十轮单物体粘土对比一律用 EEVEE 秒出图；最终光影、体积雾与成片切换 Cycles + OpenImageDenoise + AgX。全流程设立 4 个强制人工确认闸门（主图清单 → 空间占位 → 分批白模 → 终版成片）。
- **理由**：在保证电影级光影质感的前提下，把视觉自检闭环的耗时压缩到最低，并在每个高成本分支前阻断返工风险。

## ADR-007：v3 四圈层 360° 封口与「1+3」零盲写高覆盖生图策略

- **状态**：已采纳（v3 升级）
- **决策**：吸取 `vintage_old_school` 早期只建孤岛并仅生成 26/112 张参考图导致 10 轮返工的教训，v3 强制立项阶段覆盖 `L0_core` → `L1_transition` → `L2_context_street` → `L3_horizon_360` 四圈层与 `vignettes[]` 故事聚落；生图贯彻「1+3 结合」——10–14 张视觉圣经 + 100% Hero/Mid/近景 Small 独立彩图与粘土多视图 + `<= 6` 件微杂物拼板，并由 `tools/manifest_tool.py gen-jobs` 与 `tools/scene_qa.py gate25` 硬门禁兜底。
- **理由**：彻底消灭“凭空盲写代码导致的粗模、露空与背面穿帮”，依托本地 SHA-256 哈希缓存做到宁可前期多出图也不后期多轮改模。

## ADR-008：真实世界物理材质风化与 Blender 5.x 多重散射 / 光门 / Light Linking 体系

- **状态**：已采纳（v3 升级）
- **决策**：遵循 `docs/MODELING_CRAFT_GUIDE.md`，所有贴图经 `calibrate_pbr_albedo()` 锁定 `sRGB 30–240` 能量守恒；通用着色器强制集成五层方向风化（顶部积灰、底部返潮、垂直雨痕、宏观脏迹、`ShaderNodeBevel`）、OpenPBR `Coat`/`Sheen`、真实 Fresnel 波纹玻璃与双面正立 UV 标牌；光影层采用 Blender 5.x `MULTIPLE_SCATTERING` 天空 + 分机位 EV100 曝光 + Cycles 窗洞 Light Portals + Light Linking + 安全双段辉光（明令禁用会产生白点伪影的 `GHOSTS`）。
- **理由**：从物理机理上根治塑料感、哑光假窗、太阳压暗泥泞感以及室内采样噪点问题。

## ADR-009：自动化 3D 几何与曝光直方图硬门禁前置拦截低级缺陷

- **状态**：已采纳（v3 升级）
- **决策**：在 Gate 3 与 Gate 4 渲染交图前强制执行 `blender_lib/asset_qa.py`（检查底面原点、尺寸、UV、多边形下限、空材质槽、屋顶法线防 V 型反顶、AABB 穿模碰撞、相机防卡墙射线）及 `tools/scene_qa.py`（曝光过曝/死黑直方图 + 灰阶 Squint 检查卡），并在 `scene_assembler` 中启用 `auto_rebuild_stale=True`。
- **理由**：把原本需要人工打开 `.blend` 肉眼排查的问题全自动前置秒级拦截，将单场景修改轮次压缩至 1–2 轮。

---

## ADR-010：v4 交付定位锁定 Blender 5.1 Cycles 离线电影级 CG（2026-12）
- **决策**：v4 升级以 **Blender 5.1 Cycles 离线电影 CG**（对标 *The Last of Us* / *Charge*）为唯一目标渲染环境，暂不引入 UE5/Unity 实时低模 LOD 与 ORM 打包妥协。
- **理由**：保留完整多边形倒角、物理布料、真体积光、OpenPBR 多层着色与视差窗等高写实细节，最大化单帧/短片画质上限。

## ADR-011：混合建模路线（架构 GN/程序化 × 复杂道具 AI 图生 3D + 多视角投影重烘）（2026-12）
- **决策**：建筑与规则结构延续 `geo_primitives` / `geonodes_craft`（3D 交错瓦片、贴面藤蔓、窗洞进深）精确建模；复杂有机道具通过 `mesh_3d_adapter` + `mesh_normalize` 导入 AI 3D 白模并由 `hero_projection`（`ShaderNodeRaycast` 自遮挡剔除）投影烘培至 2K 统一贴图。
- **理由**：兼顾建筑的精确米制模数与复杂有机道具的美术细节上限。

## ADR-012：零版权风险 PBR 通道分解策略（`MultiScaleGradient` + 可选 `DeepBump ONNX`）（2026-12）
- **决策**：拒绝捆绑存在非商用条款重权重的本地大模型（如 CHORD），由 `gpt-image` API 负责平光去影、十字 Mask 真无缝修补与干湿/青苔变体，本机通过零漂移 `MultiScaleGradientNormalEstimator` 与可选轻量开源 `DeepBumpOnnxNormalEstimator` 派生 Normal/Bump/Roughness。
- **理由**：保证商业与开源分发零合规风险，且不与 Cycles 抢占 8GB VRAM。

## ADR-013：RTX 4060 8GB 显存与 `UVMap (1m)` + `BakeUV` 双通道契约（2026-12）
- **决策**：近景（`<= 8m`）方允许开启 Adaptive Micro-Displacement 且锁定 `dicing_rate >= 1.5..1.8`、`max_subdivisions <= 5..6`、`offscreen_dicing_scale = 8.0`；Hero 贴图 `<= 2K`，平铺/贴花 `<= 1K`；所有资产主 `UVMap` 强制 `1 UV = 1m`。
- **理由**：确保在 8GB 笔记本显卡上稳定高速出图（约 17 秒/帧 @ 96 samples），同时跨资产木/砖/石物理尺度自然一致。

## ADR-014：v5 P0 引擎底层加固（真微置换、防双倍风化、筒瓦/分叉藤、刚体质心与防呆门禁）（2026-12）
- **决策**：
  1. 在 `stylized_shader.build_height_lerp_puddle_material()` 打通 `ShaderNodeDisplacement` → `OutputMaterial.Displacement` 真实位移接线，配合 `geonodes_craft` 默认 `SIMPLE` 自适应细分保硬边直角；
  2. `add_directional_weathering_stack()` 增加节点幂等锚点防双倍叠加，`build_interior_mapping_window_material()` 升级防 `CLIP` 黑边斜视角钳制并提供 `compute_interior_box_uv()`；
  3. `build_3d_interlocking_roof_tiles()` 默认升级弧形 `barrel` 筒瓦，`build_surface_creeping_vine()` 升级细藤分叉与高密折叶；
  4. `geo_primitives.begin_clean_asset_scene()` + `asset_qa.find_factory_default_leaks()` 硬拦截默认 `Cube/Camera/Light` 泄漏；`physics_bake.bake_rigid_body_settle()` 自动做刚体质心归一化；`texture_maps` 内置 `prep-decal`/`prep-gobo`；`batch_image_gen` 消除 `refs/scenes/` 双拼路径；`ci.yml` 增加 `workflow_dispatch`。
- **理由**：彻底根除 v4 实机压测与逐行代码审阅中发现的暗病与高发踩坑，确保后续 v5 视觉与 AI-3D 迭代在零底层缺陷基线上快速推进。

## ADR-015：v6 360° 街角世界搭建引擎、暮色流云天空与平直面防折痕法线机制（2026-12）
- **决策**：
  1. 新增 `blender_lib/env_worldbuilding.py`，沉淀可跨场景复用的 360° 无缝十字街道（`build_seamless_street_intersection`）、退台石基砖墙院门（`build_layered_garden_wall_segment`）、深窗洞挑檐町屋立面（`build_detailed_machiya_facade`）、电线杆悬链电线（`build_utility_pole_and_wires`）、路缘湿润落叶集群（`build_wet_fallen_leaves_cluster`）及远景天际线环（`build_distant_skyline_ring`）；
  2. 在 `blender_lib/lighting_env.py` 新增程序化透视流云暮色天空（`setup_twilight_cloud_sky`，修正 World 射线 `Z` 真实高程映射并加入地平线云雾渐隐）与远景路灯暖光虚化点（`add_distant_bokeh_practicals`）；
  3. 在 `blender_lib/geo_primitives.py` 新增 `mark_sharp_edges_by_angle()` 并升级 `build_mesh_object()`，为平滑着色自动硬化 `>= 35°` 折角边界与 `WEIGHTED_NORMAL`/`EDGE_SPLIT`，根除建筑白墙斜对角法线折痕；
  4. 在 `blender_lib/asset_qa.py` 新增 `check_ground_horizon_coverage()` 与 `audit_environment_enclosure()`，前置拦截任何多角度机位露出悬空底座虚空边的穿帮问题。
- **理由**：彻底改变“高精细主角站在悬空小块沙盘＋粗糙背景板里”的割裂感，将多角度零穿帮、街道纵深与空气层次固化为全项目级基础设施。

## ADR-016：v7 大场景模块化实例化、自然地形群落与反精度断层架构（2026-12）
- **状态**：已采纳（v7 PR-1）
- **决策**：
  1. 新增 `blender_lib/modular_arch_kit.py`，确立“零火柴盒、四面全细节”建筑文法，通过 `LOD0`（0–35m，含木格栅、雨棚斜撑、栏杆竖条与倒角）与 `LOD1`（35–150m，保留真实凹陷窗洞、挑檐腰线、真向外斜坡屋顶及烟囱/水箱屋顶轮廓、仅省去毫米倒角）双级 **Shared Mesh 实例复用**，同步重构 `env_worldbuilding.build_distant_skyline_ring()` 彻底淘汰原平顶长方体天际线；
  2. 新增 `blender_lib/terrain_biome.py`，构建连续平地到丘陵山坡平滑过渡的高度场地形（兼顾城市街区与纯自然山地）、自动向下延伸的坡地石砌挡土墙/地基裙边（零悬空），以及按坡度与海拔规则过滤的共享网格树木/灌木/岩石群落；
  3. 新增 `blender_lib/street_dressing.py`，提供基于碰撞净空规划的路灯、行道树池护栏、自动贩卖机、停放单车、路缘防撞柱、排水篦子及车道虚线实例套件；
  4. 在 `stylized_shader.py` 与 `lighting_env.py` 中分别新增零贴图开销的 `Object Info -> Random` 实例换色与逐窗随机亮灯矩阵、地形坡度海拔着色器，以及保持近景清晰、随距离与海拔递变的 Cycles 空气透视薄雾。
- **理由**：解决 v6 在更大街区或开放大世界镜头下露出的“远景大盒子、中景背面光板、大地面光秃死板、8GB 显存压力”四大根本瓶颈，实现从微距到 150m 天际线的一致精度与工业化可扩展性。

## ADR-017：v8 贯通十字地块街区、四类迥异建筑、分层松柏林冠与防穿模门禁（2026-12）
- **状态**：已采纳（v8 PR-1）
- **决策**：
  1. 修正 `env_worldbuilding.compute_street_corner_layout()` 跨路穿帮：`SouthOpp_Sidewalk` 与 `WestOpp_Sidewalk` 分别严格对齐 `hx0` 与 `hy0` 并支持复合路缘标记（如 `"north_west"` / `"east_south"` / `"north_east"`），配合 `build_seamless_street_intersection()` 让南北向与东西向两条主干道 100% 贯通至地平线；
  2. 在 `modular_arch_kit.py` 新增沿街排布的 `plan_parcel_street_grid()`（按四象限临街面、背街巷道及砖墙围栏分段排布地块，严守 `1.35m` 人行道退线），并将四类建筑预设（`machiya_townhouse` 烧杉黑木 / `corner_shopfront` 现代平顶女儿墙商铺 / `brick_courtyard_house` 红棕砖院宅 / `timber_inn` 米白灰泥木构旅馆）彻底拉开外墙材质与屋顶轮廓差异；同步实现角柱安全开窗数（`1/2/3` 跨）、二楼阳台强制落地门（`"balcony_door"`）、接地侧墙角落空调外机（零咬窗框）、发光垂直店招（`SLOT_LIT_SIGNBOX`）以及显式保护 `[0, 1]` 窗玻璃 UV；
  3. 升级 `terrain_biome.py` 与 `stylized_shader.py`：地形增加第 3 阶高频山脊噪波并配置三尺度世界坐标杂色叠层与双级高低频凹凸（消除光滑灰泥感）；森林群落升级为 7 层下垂针叶树冠、28% 低分叉阔叶树与 7 枝密叶灌木；`build_multi_window_interior_material()` 基于逐窗 `[0, 1]` UV 实现真实双侧窗帘阴影、天花板到地面暖光渐隐与随机亮灯；
  4. 在 `asset_qa.py` 新增 `check_road_corridor_unobstructed()`（`ROAD_CORRIDOR_BLOCKED`）、`check_vegetation_building_clearance()`（`VEGETATION_PIERCING_BUILDING`）、`check_district_material_diversity()`（`MONOTONE_DISTRICT_MATERIALS`）及 Blender 实机总门禁 `audit_v8_urban_integrity()`。
- **理由**：彻底根治 v7 实拍中暴露的“人行道横切主路、散点方块空地、全区单调米白墙塑料窗、光溜秃山配扫帚树、树木穿墙咬屋檐”五大硬伤，为 PR-2 真实电影感蓝调暮色街区与茂密森林重制奠定基础设施底座。

## ADR-018：v9 非主角建筑群电影级精雕文法、多室/多店招图集着色器与细节门禁（2026-12）
- **状态**：已采纳（v9 PR-1）
- **决策**：
  1. 在 `modular_arch_kit.py` 将材质槽由 8 槽扩展至向后兼容的 9 槽（新增 `SLOT_LANTERN_WASHI` 门廊灯笼槽位），并大幅提升建筑次级工艺精度：
     - 主体形体新增一层护墙板及压顶线脚、`LOD0` 背街单层偏厦退台附屋、山墙露明木构梁架（横梁/束柱/斜撑/破风板）；
     - 限制阳台仅生于前立面及宽敞后立面（彻底根除窄巷侧墙阳台外探），并为每座阳台强制加装三根 45° 承重斜撑与阳台角盆栽；
     - `LOD0` 坡顶新增 3D 纵向瓦垄、檐口瓦当、屋脊鬼瓦与金属雨樋天沟；平顶女儿墙商铺天台增设内圈护栏、楼梯间门、双空调主机+镀锌排风管与鱼骨电视天线；
     - 窗口加装独立倾斜小雨檐、雨户箱、窗台花箱；空调外机补齐 L 型钢支架、百叶格栅与顺墙铜管；垂直店招升级为锻铁悬臂支架+金属外框灯箱，附着前门暖光壁灯与巷道电表箱；同时在 Box UV 流程中保护窗口（`mat_idx=4`）与灯箱（`mat_idx=7`）的显式 `[0, 1]` 图集 UV；
  2. 在 `stylized_shader.py` 为 `build_multi_window_interior_material()` 增加 `atlas_grid=(cols, rows)` 按窗跨随机切格采样（配合窗帘明暗与天花板光衰减彻底消除“千窗一面”），并新增 `build_atlas_signbox_material()` 支持 2×2 店铺招牌图集按楼随机切格发光及金属槽边暗角晕染；
  3. 在 `asset_qa.py` 新增 `check_lod0_architectural_richness()`（`UNDERDETAILED_LOD0_BUILDING`）、`check_explicit_uv_range()`（`CLOBBERED_ATLAS_UV`）及 Blender 实机审计器 `audit_v9_arch_detail_fidelity()`。
- **理由**：在不突破 8GB 显存安全线的前提下（保留共享网格实例化 + 图集着色器偏移），解决 v8 长焦审查下暴露的配角建筑“千窗一面、平滑屋顶、灯箱白板、缺少悬臂支架/铜管/山墙木构与日常附着微道具”等真实感落差。

## ADR-019：v10 三层山林生态、山脚石阶收口、开放街景庭院、片场去穿帮与环境硬门禁（2026-12）
- **状态**：已采纳（v10 PR-1）
- **决策**：
  1. **地形群落与 PBR 岩壁破除秃山死区**：在 `terrain_biome.py` 新增三层植被散布 `plan_layered_hillside_biome()`，补充镇边过渡带（`fringe`）无海拔死区限制的阔叶/灌木/石簇，并将中坡斜坡植被上限提升至 `68°` 同步深化陡坡 `z_embed` 嵌地；在 `stylized_shader.py` 的 `build_biome_terrain_material()` 新增水平岩层节理波（`BANDS`）与可选 Box 投影地面/岩壁 PBR 贴图及粗糙度噪声变化，消除灰泥塑料感；
  2. **北向主街山脚自然收口**：新增 `plan_hillside_road_terminus()` 与 `build_hillside_road_terminus()`，在北路尽头构建石砌护坡挡土墙、18 级青石上山阶梯、木檐入口牌坊、4 盏木灯笼、弯道防护栏杆、橘顶道路凸面镜与坡脚护石；
  3. **开放沿街店面与庭院生活微生态**：在 `modular_arch_kit.py` 将沿街围墙后退至 `wall_setback_m = 1.65m` 并支持商铺段自动留空（`open_shopfront_gaps = True`）及长围墙段自动挂载 `courtyard_wall_specs` 木门位，同时新增 `compute_vertical_face_uv_right()` 按竖直面外法线映射左右水平切向消除双面招牌背面汉字镜像；在 `street_dressing.py` 修正灯杆/贩卖机朝向马路、将行道树重做为 S 形弯曲主干 + 5 枝错层多级分叉树冠，并新增 `plan_courtyard_micro_dressing()` / `populate_courtyard_dressing()` 充实庭院花箱、踏脚石、木箱与庭院石灯；
  4. **片场控光去穿帮 + 4 项环境硬门禁**：在 `lighting_env.py` 默认关闭黑旗 `CinemaNegativeFill_*` 的 `visible_shadow`/`visible_glossy` 及 `RimFillLight` 的 `visible_glossy` 杜绝湿路面黑影矩形与蓝方块反射，并为暮色流云天空增添双阶絮云细节；在 `asset_qa.py` 新增 `audit_v10_environment_craft()`（镇边/山坡植被覆盖率、家具与围墙防穿模、片场辅助光与黑旗防穿帮、双面招牌防镜像 UV 四重检查）。
- **理由**：系统性根除 v9 大景别（街景走廊、高空俯瞰、建筑近景）暴露的山坡剃秃、镇边空环、街尾撞山、封闭墙笼、扫帚行道树、招牌背面镜像以及黑旗/面光路面穿帮七大环境短板。

## ADR-020：镜头复刻闭环（shot_spec + 保真度评分卡 + 迭代台账）（2026-12）
- **状态**：已采纳（试点 `vintage_old_school` Cam_01 / Cam_04）
- **决策**：
  1. 在清单 `cameras[].shot_spec` 写明每个镜头必须出现的 P0/P1/P2 元素（资产、参考图区域框、最少数量、工艺清单、材质与景别），由 `replicate spec-check` 检查，参考图有而清单没有的元素记为设计缺口；
  2. 新增纯 numpy 评分卡 `blender_lib/shot_fidelity.py`（layout / structure / detail / elements，lookdev 另加 tone / color），输出按回报排序的修复清单，细节不足的画面格子映射回覆盖它的资产；
  3. 新增 Blender 探针 `tools/blender_shot_probe.py`（相机射线统计每个资产的可见占比、画面框、实例数、是否白模代理）与 CLI `tools/replicate.py`；每轮写入 `<cam>.ledger.jsonl`，比历史最佳低 0.02 判退步并给出回退命令（不自动执行），连续 3 轮分差 < 0.01 判停滞；
  4. 验收 = 分数过线 + P0/P1 元素全 ok → 用户终审。
- **理由**：v10 成片在 structure 指标上与无关图片相当（0.08–0.11 vs ≤ 0.07），Cam_04 甚至不是同一栋楼。此前没有任何环节把渲染和参考图放在一起量化比较，修改靠目测、退步无人发现。闭环让每轮改动有据可查，把试错集中到修复清单最前面的问题上。

## ADR-021：通用 lookdev 执行器（lookdev.json + 纯 Python 计划 + Blender 执行）（2026-12）
- **状态**：已采纳（P3a 引擎；vintage 迁移在 P3b，v4 迁移在 P6）
- **决策**：
  1. 每个场景的成片差异写在 `scenes/<scene>/lookdev.json`（`schemas/lookdev.schema.json`），清单用可选字段 `lookdev_config` 指向它；没有配置时按材质族默认值、贴图 `slot_name`/资产槽位配对和清单相机自动出图；
  2. `blender_lib/lookdev_plan.py` 纯 Python 解析出完整计划（材质族与来源、贴图文件、分配规则、倒角宽度、镜头），`tools.lookdev plan` 在任何电脑上几秒内报出错误与缺图；
  3. `blender_lib/lookdev_runtime.py` 只执行计划：总装 → 材质 → 槽位绑定 → 分配规则（按导入时槽位名匹配）→ 倒角（`auto` 取 P1 屏幕预算）→ 氛围 → 逐氛围逐镜头测光渲染 → 相对路径报告；配置表达不了的事放进场景 `hooks` 模块；
  4. 摆放微调（黑板/标语离墙距离、开窗角度）属于场景数据，写回清单，不进 lookdev。
- **理由**：此前每个场景各有一份上千行的专用渲染脚本，材质、贴花和摆放补丁混在一起，换场景就要重写，也无法在 Mac 上检查。拆成「配置 + 计划 + 执行器」后，新场景只写数据，错误在渲染前暴露。

## ADR-022：可实测的构件清单（E1）（2026-12）
- **状态**：已采纳（样板：vintage Cam_04、hillside Cam_01）
- **决策**：
  1. 清单 `assets[].breakdown.features[]` 写从参考图读出来的构件（数量、四坡/双坡、踏步级数、立面进深、外包尺寸、方墩/圆柱、单片叶尺寸），每项带量程、优先级和读图依据；
  2. `blender_lib/feature_check.py`（纯 numpy）在 Blender 里对完整网格逐项实测，结果写进 `measure.json`，由 `tools/asset_loop.py` 转成修复单并参与判定；
  3. 资产闭环必须有靶子（参考包或构件清单）才能判过；没有靶子的 P0/P1 资产由 `asset_loop targets` 列出。
- **理由**：D4 资产闭环上线后 78 个台账全部没有参考图（渲染机生图 503），构件检查在 0 项上判通过，闭环实际上在空跑。镜头说明里写着"四坡顶""方形石墩"，却没有任何环节去量模型是不是这样。构件清单直接从已有镜头参考图读，不依赖生图；参考包到了以后剪影比对照常叠加。

## ADR-023：太阳方向从参考图反求 + 光斑指数 + 色温护栏（E2）（2026-12）
- **状态**：已采纳（试点 vintage Cam_04；hillside Cam_01 等 #88 合入后补线索）
- **决策**：
  1. `shot_spec.lighting_targets.sun_cues` 写参考图里的太阳线索（shadow 投影对 / dapple 树影光斑 / shading 同材质明暗），纯 numpy `blender_lib/sun_from_ref.py` 解出方位、高度与误差，`replicate sun-from-ref --write` 写回计划太阳并把偷光搜索窗收窄到 2×误差（15–45°）；
  2. 优先级 shadow > dapple > shading：AI 参考图明暗不物理，shading 只用于选边与兜底；
  3. `tone_stats.dapple` 量化碎光，参考有碎光而成片缺失时报 `DAPPLE_MISSING`；
  4. 调色求解的色温锁在 `key_color` ±1000K，粘土或太阳被挡时不用色温追暖色。
- **理由**：此前偷光搜索在 ±90° 内接受任何能照到建筑的方向，与参考图无关；成片暖色靠把色温压到 2000K 下限，画面发橙而光向、碎光都不对。把太阳当成从参考图「量」出来的数据，lookdev 只在误差范围内微调，减少无效试错。

## ADR-024：细节预算 v4（材质 × 屏幕档位 + 平板墙与主角树叶标定）（E3）（2026-12）
- **状态**：已采纳（标定样板：vintage `Cam_04` 18 资产 + hillside 套件）
- **决策**：
  1. `blender_lib/material_standards.GEOMETRY_RULES` 按屏幕档位拆出 `by_tier`（`geometry_rules_for_tier(tier)`），覆盖 `masonry`、`roof`、`wood`、`fabric`、`plaster` 与 `foliage`（`hero` 单块叶团上限由 `1.5 m²` 收紧至 `0.25 m²`，`mid` `0.50 m²`）；
  2. `01_Architecture` 的 `max_plain_area_ratio` 由一刀切 `0.60` 改为按档位分层：`hero 0.25`、`mid 0.45`、`small 0.60`（保留资产级覆盖优先级）；
  3. 存量资产新露出的平板/叶团缺口记入 `tests/detail_v3_debt.json`，留给 E4（建筑套件 v2）和 E5（自然套件 v2）清偿。
- **理由**：v3 下 `Cam_04` 的主楼侧墙、翼楼立面（平板占比 33–58%）与主角法桐大叶卡（1.10–1.16 m²）全部亮绿灯，门禁没拦住"方块感"。把尺度卡在当前 `Cam_04` 实测数据之后，E4/E5 重建是否达标有客观红绿线。

## ADR-025：建筑套件 v2（E4，按需启用参数 + `vintage_old_school` `Cam_04` 建筑重建）（2026-12）
- **状态**：已采纳（试点 `vintage_old_school` 主教学楼、门廊、石阶与花池）
- **决策**：
  1. 在 `blender_lib/kits/facade.py` 与 `exterior.py` 新增全可选（缺省保持零改动）v2 参数：`plinth_h`（通长错台勒脚）、`bay_piers`（开间通高石壁柱，±22 cm 凸出满足 `facade_relief`）、`masonry_relief`（水平沟槽背衬 + 倒角错缝砌块面板，使 Hero 外墙 `plain_area_ratio ≤ 0.03` 且 `masonry ≥ 6.5 parts/m²`）、`portico.pier_style="square"`（双方形砌石墩 + 厚檐板雨棚 + 雕花牛腿/井字梁，`polys ≥ 4500`）与 `entrance.risers` 显式级数配合底缘内收防方块石阶（`cuboid_area_ratio < 0.75`）；
  2. 在 `blender_lib/kits/yard.py` 与 `grounds.py` 新增可选 `beds[].height`（多层砌石围墙 + 挑檐压顶高花池，土壤托盘仅贴顶面布置以避免垂直侧裙触发叶团体积误报）；
  3. 同步更新 `scenes/vintage_old_school/scene_manifest.json` 经 `kit-expand` 重建立面/翼楼/门廊/台阶/花池，`tests/detail_v3_debt.json` 清偿 10 个建筑资产的 14 项历史欠账，`kit_demo_classroom` / `kit_demo_schoolyard` / `hillside_approach` 保持零变更。
- **理由**：在不影响现有套件示范场景与室内外窗洞对齐契约（`GROUND_Z = -0.30`, `floor_z = 0.30`）的前提下，用参数化真实构件一次性解决 E1 构件实测与 E3 v4 细节预算暴露的平墙、圆柱错构、门廊倒角过细与台阶方块化问题。

## ADR-026：自然套件与山地参道套件 v2（E5，4 级单片叶冠层 + 砌石参道重组）（2026-12）
- **状态**：已采纳（试点老校园 `tree_sycamore_hero_a/b` 与 `hillside_approach` `hill_stairs` / `hill_wall` / `land` 森林岩石）
- **决策**：
  1. 在 `blender_lib/kits/nature.py` 新增按需启用的 4 级分支（`levels` / `leaf_count` / `leaf_size`）、`build_hero_broadleaf_data()` / `build_hero_broadleaf_object()`（为每片 V 折叶提供 `[0..1]` 显式 UV 以适配 Alpha 镂空叶簇贴图）及层理岩石 `strata=true`，并重建 `vintage_old_school` 两棵英雄法桐（`6864` 片 0.15–0.28 m 独立叶片，单叶面积 `<= 0.031 m² << 0.25 m²`）；
  2. 在 `blender_lib/kits/hillside.py` 与 `approach.py` 新增可选 `masonry_v2=true`：`stair_flight` 改用独立小块花岗岩踏步+踢面+两侧砌块面层颊墙（`>= 4.4 parts/m²` 消除 `DETAIL_MONOLITHIC_MASONRY`）与 `0.76 m` 抱鼓石，`retaining_wall` 背面改用水平 V 槽背衬消除平板面（`plain_area_ratio = 0.156 <= 0.25`）；
  3. 更新 `scenes/hillside_approach/scene_manifest.json`（`width=4.6`, `steps=27`, `masonry_v2=true`, `max_instances=160`, `strata=true`）并展开清理 `tests/detail_v3_debt.json` 中 `hill_stairs` 与 `hill_wall` 欠账，存量未启用场景保持零改动。
- **理由**：同时根除老校园法桐与 `hillside_approach` 试点中最后的 E1 缺口与 E3 v4 欠账（大叶卡块、参道大块整体砌筑、挡土墙平滑背面），令两大试点场景的核心建筑与自然主角全面就绪，为 E6 复刻闭环收官铺路。

## ADR-027：复刻闭环 v4 分阶段锁、单项退步与多模式停滞检测（E6，2026-12）
- **状态**：已采纳（实现于 `tools/replicate.py`，测试于 `tests/test_replication_loop_v4.py`）
- **决策**：
  1. 新增 `STAGE_LOCKS`（`blockout` 锁相机 `LOCK_CAMERA_DRIFT`、`primary` 锁 P0/P1 元素 `LOCK_ELEMENTS_BROKEN`、`tertiary` 锁几何 `structure` 掉分 `<= 0.06` `LOCK_STRUCTURE_REGRESSED`）；每轮台账记录 `camera_snapshot` 与 `locks_active`，锁违规强制置 `passed = false`，并在 `run` / `auto` / `score` 提供 `--unlock` 显式解锁开关；
  2. 在 `judge_iteration` 中加入单项指标退步阈值 `METRIC_REGRESSION_TOLERANCE = 0.05`（防止“某项大掉分但另一项微涨掩盖退步”），并用 `build_rollback_plan()` 统一封装 `regressed.patch` 与仅限干净基线提交的 `--rollback` 恢复条件；
  3. 停滞检测从单一波动极差扩展为 `flat_score` / `oscillating` / `same_top_fix` 三模式，输出 `stall_reason` 与分流建议，并在台账与汇报中保持对历史 v1/v3 台账格式向后兼容。
- **理由**：在多轮 EEVEE 自动化复刻中阻止“调大形把已对齐相机改偏、改材质把几何轮廓改坏、某指标剧烈退步被总分掩盖、以及分数来回震荡或死磕同一修法无效空转”四类常见闭环漂移。

## ADR-028：元素相似度进门禁，材质预览必须是真材质（F1）（2026-12）
- **状态**：已采纳（标定样板：`hillside_approach` `Cam_01_StairsUp` 第 20 轮）
- **决策**：
  1. 元素级裁切比对从 `primary` 起卡线（`element_match` 0.40 / 0.55 / 0.75 / 0.75 / 0.80），以 `match` 计入 overall（0.25，`elements` 由 0.30 降为 0.15）；`tertiary` 起不允许有不像参考的 P0 元素；缺失、被挡、错位的元素按"不像"计；
  2. 比对改为 bbox 与同区域两种对齐取优，有机元素不卡 `edges`，粘土 `orient` 线由 0.85 调为 0.80；
  3. `--mode preview` 与成片共用 `lookdev_runtime.dress_scene`；没套上材质的预览一律不过线；
  4. 台账加 `gate_version`，旧门禁下 `primary` 及之后的过线作废重过。
- **理由**：第 20 轮以 0.818 判过线，而 11 个元素里只有 1 个和参考相像；材质阶段的预览一直渲染资产自带的占位灰，之后的颜色、光影分数没有意义。先让量具说真话，再谈迭代。

## ADR-029：模型是否过期按内容判断，不看文件时间（2026-12）
- **状态**：已采纳（实现于 `blender_lib/build_stamp.py`，测试于 `tests/test_build_stamp.py`）
- **决策**：
  1. 每次构建在 `asset.blend` 旁写 `asset.build.json`：源码指纹（`build.py` 及其直接、间接导入的仓库模块）和模型文件的 SHA-256；任一对不上，或没有记录，就重建；
  2. 套件生成的脚本只依赖自己那个构件所在的模块，不依赖整张构件表，改一个套件不会牵连全场景；手写脚本按完整导入关系计算；
  3. 在脚本之外被改过的模型，重建前留成 `asset.blend1`；不重建直接总装时打印警告。
- **理由**：迁移到 Windows 时，解压把所有文件时间改成一样，63 个山道模型和 1 个老校园模型过期却没被发现，一整轮分数和对比图因此作废。文件时间会被复制、解压、切分支改写，不能证明模型由哪版代码生成。

## ADR-030：砌石和瓦的单元密度只算露出面（2026-12）
- **状态**：已采纳（实现于 `blender_lib/exposure.py`，测试于 `tests/test_exposure.py`）
- **决策**：
  1. `min_parts_per_m2` 改读 `exposed_parts_per_m2`：看得见的单元数 ÷ 看得见的面积，分子分母用同一个标准；
  2. 门槛不变，其他指标不变，`parts_per_m2` 只留作参考；
  3. 只考虑资产自身的遮挡，不猜它在场景里靠着什么。
- **理由**：石阶按真实做法建成实心，708 m² 表面里只有约 310 m² 看得见，旧算法等于要求给看不见的面也砌石头。改后石阶是 3.90，仍低于 4.0，没有为了让它过线而调整取样参数；之后把护墙石块切小约 8%，到 4.23 过线。

## ADR-031：石阶和挡土墙不查轮廓复杂度（2026-12）
- **状态**：已采纳（实现于 `detail_metrics.SOLID_MASS_PIECES`，测试于 `tests/test_detail_budget_v3.py`）
- **决策**：`stair_flight` 和 `retaining_wall` 两种构件不套用整栋楼的轮廓下限 1.8；资产级 `detail_budget` 单独写了的仍然照查；楼房和其他构件不变。
- **理由**：轮廓分用来拦方块楼，对实心体没有分辨力：同尺寸、毫无细节的台阶块 1.46，做好的石阶 1.44；挡土墙去掉扶壁反而从 1.57 升到 1.65。照着它改模型只会偏离参考图。砌石密度、平板占比、倒角和参考图比对仍然约束这两类资产。
