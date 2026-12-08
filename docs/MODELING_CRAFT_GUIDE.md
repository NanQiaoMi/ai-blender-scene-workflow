# 专业 3D 环境建模与物理光影工艺圣经（MODELING CRAFT GUIDE）

> 本文档沉淀了 **影视视效（VFX）/ AAA 环境美术 / 建筑写实表现（ArchViz）与 Blender 5.x Cycles OpenPBR** 的核心专业规范。所有新场景的 `scene_manifest.json` 规划、参考图拆解、独立建模（`build.py`）、材质着色（`stylized_shader`）、布光摄影（`lighting_env`）及自动化质检（`asset_qa` / `scene_qa`）必须严格遵守本指南，目标是在 **1～2 轮内达到电影级完成度**，消除“盲写、方块感、浮空、塑料材质、死黑/暴白与多轮返工”。

---

## 一、大-中-小形体阶梯法则（Big–Medium–Small 70/20/10）与故事聚落（Vignettes）

1. **三层尺度过渡（禁止跳级）**：
   - **Primary（大型主体 ~70%）**：决定空间格局与天际线轮廓的建筑主壳、墙体、屋顶、地形山体、大乔木主冠。
   - **Secondary（中型结构 ~20%）**：打破大平面的建筑语汇与中等道具——窗洞进深套、檐口雨棚、楼梯扶手、廊柱、门头招牌、桌椅柜架、单车/推车。
   - **Tertiary（微型细节 ~10%）**：赋予“有人生活气息”的视觉锚点——门把合页、螺栓铆钉、接线盒、水龙头、晾衣夹、茶杯文具、墙角杂草、落叶碎石。
   - **铁律**：**绝不把极小细节孤零零贴在大块空白表面上**；中间必须有 Secondary 结构做过渡。
2. **聚落化叙事（Clusters & Vignettes，禁止随机乱撒）**：
   - 道具按真实人类活动逻辑成组配置在 `vignettes[]` 中（例如：*教室讲台聚落* = 讲台 + 地球仪 + 粉笔盒 + 教案 + 搪瓷杯 + 保温瓶；*巷口生活聚落* = 门廊 + 红灯笼 + 蜂窝煤炉 + 铝壶 + 竹竿晾衣 + 盆栽）。
   - 每个主视域转角都应构成一个独立的微型构图（Vignette），避免大面积空地或孤立单品。

---

## 二、真实建筑构造逻辑（Reveals、Shadow Gaps 与 Grounding）

| 构造要素 | 专业指标与做法 | 反面案例（严禁） |
| --- | --- | --- |
| **窗洞进深（Window Reveals）** | 窗框深嵌墙体 `0.10–0.15 m`，拆分为：结构洞口 → 室外斜坡窗台（带底槽滴水线）→ 外框/窗套 → 扇框/压条 → 薄玻璃片。 | 玻璃片或单层窗框与外墙面齐平贴死（Flush）。 |
| **物理阴影缝（Shadow Gaps）** | 墙脚、门框、踢脚线、台面与墙面交界保留 `2–4 mm` 物理退让凹槽或分隔压条，利用 Cycles 自然产生暗部轮廓线。 | 两个大块几何体无过渡直接生硬穿插。 |
| **重力落地（Grounding）** | 建筑配勒脚/台阶/散水坡，电杆配水泥墩护套，墙角/树根/路缘叠加杂草、落叶、碎石或苔藓过渡；禁止模型底部悬空或与地面 Z-Fighting。 | 方块建筑直接插在无限大平地上，像贴纸浮在表面。 |
| **安全坡屋顶与封口** | 双坡/四坡屋顶必须带出檐（`0.35–0.65 m`）、檐口封檐板（Fascia）、外露椽头、脊瓦、天沟落水管及 **山墙/二楼/背立面全封闭**；斜坡板件须校验世界法线 `+Z > 0` 防 V 型反顶。 | 屋檐无厚度、山墙留三角黑洞、欧拉角符号写反导致 V 型反顶。 |
| **实体厚度与防单面** | 墙体遵循真实厚度（如 `0.24 m`），玻璃/布料/标牌具备真实厚度或双面构造；户外招牌/黑板/告示牌正面与背面均须完整建模贴花（防背面空白或镜像文字）。 | 零厚度纸片墙体、单面穿帮、文字左右镜像翻转。 |

---

## 三、硬表面无伪影倒角与人类微扰动（Breaking CG Perfection）

1. **`Bevel + WeightedNormal` 标准修饰器栈**：
   - 现实世界不存在数学意义上的绝对 90° 剃刀边缘。所有建筑、家具、金属结构件必须加物理微倒角（`0.004–0.020 m`）或 Cycles `ShaderNodeBevel`。
   - 对带倒角并开启平滑着色的大平面（墙面、桌面、柜板），在修饰器栈底部叠加 **`WeightedNormal`（`FACE_AREA` 面面积加权）** 并保持平滑角度阈值，确保大面绝对平直、边缘精准抓出高光折线，杜绝大平面发黑鼓包伪影。
2. **确定性微扰动（Micro-Jitter）**：
   - 瓦片、砖块、木板、书本、课桌椅、街边小道具严禁 100% 数学对齐。
   - 使用带固定种子的 `apply_micro_jitter()` 注入微弱角度偏转（`±0.4°~1.8°`）与毫米级位置/高度扰动（`±1~4 mm`），瞬间打破 CG 阵列呆板感。

---

## 四、植物生物学结构法则（达芬奇分枝守恒）

1. **达芬奇分枝截面积守恒（Leonardo's Rule）**：
   - 母枝截面积近似等于各子枝截面积之和（`r_parent^2 ≈ sum(r_child^2)`）；主干底部带根基膨大（Root Flare）与地面自然衔接。
2. **无缝焊接弯曲分枝**：
   - 严禁使用多段独立圆柱拼接导致树干出现横向断层缝隙；采用连续多截面环形放样（Welded Swept Trunk）并叠加向光自然弯曲与树皮纹理。
3. **多层通透立体树冠**：
   - 使用 **Alpha 镂空精细枝叶卡簇 + `Translucent BSDF`（背光透射）** 错落包裹外层树梢，内层树冠深色调形成核心阴影体积，彻底禁止低多边形土豆球（Icosphere）或几何圆锥树。

---

## 五、PBR 反照率物理能量守恒（Albedo Energy Conservation）

1. **物理亮度红线（避免过曝溢光与死黑吞光）**：
   - 真实世界没有任何漫反射材质的线性反照率是纯黑 `0.0` 或纯白 `1.0`。
   - **非金属漫反射（Dielectrics）**：线性亮度严格控制在 **`0.02 – 0.85`**（对应 sRGB **`30 – 240`**）。新鲜白灰墙/白纸 sRGB ≤ `235–242`；煤灰/黑漆 sRGB ≥ `28–40`。
   - **纯反照率纪律**：Albedo 贴图严禁烘焙方向性太阳阴影、环境光遮蔽（AO）黑斑或强烈高光反射；所有明暗与质感交给 Cycles 光追和粗糙度/法线贴图。
2. **色彩空间严格分流**：
   - `Albedo` / `Emission` 必须为 **`sRGB`**；
   - `Roughness` / `Normal` / `Bump` / `Metallic` / `Alpha` 必须为 **`Non-Color`**。

---

## 六、五层方向性风化与 Blender 5.x OpenPBR 分层

粗糙度变化（Roughness Variation）对真实感的贡献往往高于颜色本身。`stylized_shader` 对标准建筑与道具材质依次叠装：

1. **基础纹理与粗糙度动态范围映射**：通过 `MapRange` / `ColorRamp` 将派生粗糙度锁定在物理真实区间（如木漆 `0.38–0.72`、红砖 `0.68–0.92`、金属 `0.25–0.58`），避免整块统一塑料反光。
2. **顶部重力积灰（Top-Facing Dust）**：利用 `Geometry.Normal.Z > 0.70` 混入低频噪点，对朝上表面轻度去饱和并把粗糙度推高至 `0.85–0.96`。
3. **底部毛细返潮/地脚污渍（Rising Damp）**：沿物体本地/世界底部 `Z < 0.55 m` 叠加波浪噪点过渡，压暗反照率并微调湿润/粗糙变化。
4. **垂直雨水流挂脏痕（Vertical Rain Streaks）**：通过极度拉伸 Z 轴的 `Object/World` 坐标噪点，在窗台下方与外墙立面形成自然垂直水渍。
5. **凹槽聚垢 + 边缘微磨 + 光追倒角（AO + Edge Wear + `ShaderNodeBevel`）**：AO 压暗缝隙死角，结合 `Bevel`/`Pointiness` 暴露边缘微亮/磨损；并按材质族启用 Blender 5.x OpenPBR 物理通道：
   - **清漆/搪瓷/木器**：`Coat Weight` + `Coat Roughness`；
   - **织物/棉麻窗帘/积灰**：`Sheen Weight` + `Sheen Tint`（掠射角纤维绒光），薄纱窗帘叠加 `Translucent BSDF` + 微量 `Transparent BSDF`；
   - **建筑薄玻璃**：物理 IOR Fresnel 反射曲线 + 极微玻璃表面波纹法线（模拟真实平板玻璃轻微起伏）+ `Light Path -> Is Shadow Ray` 阳光无损穿透；
   - **有机与薄片**：真实米制 `Subsurface Scale` 或树叶背光透射。

---

## 七、真实世界物理光影、Light Portals 与分机位 EV100 曝光

1. **物理多重散射天光 + 严守日/天光能量比**：
   - 优先使用 Blender 5.x **`MULTIPLE_SCATTERING`** 物理天空（向下兼容 `NISHITA`，且自动兼容 `dust_density` → `aerosol_density`）。
   - **核心禁令**：**严禁为了压暗室内或防止天空爆掉而把物理太阳光强行削弱到 `0.1`**，否则阴影与亮部丧失物理动态比，整个画面会变成灰蒙蒙的泥浆。正确做法是维持真实太阳/天空能量比，通过 **相机独立曝光 `exposure_ev`** 控制画面明暗。
2. **分机位物理曝光（Per-Camera EV100）**——下列数值只作为自动测光的起点，成片曝光以 `lighting_rig.auto_expose_camera()` 对参考图测光的结果为准（见第十六节）：
   - 明亮晴天室外全景：`EV -2.3 ~ -1.9`
   - 室内向室外窗景过渡：`EV -1.2 ~ -0.7`
   - 日间采光室内特写：`EV 0.0 ~ +0.4`
   - 蓝调暮色室内外对比：`EV -0.8 ~ -0.3`
3. **Cycles 室内光门（Light Portals）**：
   - 所有室内场景的开窗/门口外侧必须放置贴合洞口尺寸的 **`AREA` 灯光并勾选 `is_portal = True`**，引导 Cycles 路径追踪把采样集中投向窗外天光，大幅消除室内暗部萤火虫噪点并还原细腻间接天光反弹。
4. **Blender 4/5 原生 Light Linking 与有源故事灯**：
   - 暗部补光优先使用绑定到物理灯具（吊灯、壁灯、门灯、报刊亭灯）的 **真实开尔文色温光源（2700K～9000K）**；
   - 需要局部提亮背光死角而不打爆天花板或邻墙时，使用 **Light Linking** 限定仅照射目标暗区集合。

---

## 八、电影级明度层级（Squint Test）与安全光学后处理

1. **眯眼灰阶测试（Squint Test）与直方图门禁**：
   - 去色并模糊后，画面的 **前景 / 中景 / 远景** 必须能一眼读出清晰的亮暗层次，视觉焦点区域对比度最高。
   - **曝光红线**：全图过曝纯白像素（`>= 252`）原则上 `< 3.5%`（纯正对太阳逆光镜头除外），死黑吞没像素（`<= 4`）`< 6%`。
2. **安全双段光学辉光与防伪影**：
   - 逆光/太阳星芒镜头启用 **`STREAKS`（星芒）+ `FOG_GLOW`（柔焦光晕）** 双段辉光与 `sample_clamp_direct = 0.0`；
   - **严禁启用 `GHOSTS` 眩光节点**（Cycles 高动态天空下会在画面斜对角生成明显白点伪影）；
   - 搭配 `AgX`（或 `AgX - Medium High Contrast` / `AgX - Punchy`）与极轻微镜头色散（`0.0015–0.0025`）。

---

## 九、四圈层 360° 空间封口与「1+3」零盲写生图标准

1. **四圈层立项强制全覆盖**：
   - `L0_core`（核心室内/视觉中心）→ `L1_transition`（窗外走廊、门廊、庭院围合）→ `L2_context_street`（邻栋建筑、街道铺装、车辆电杆生活区）→ `L3_horizon_360`（360° 远景山脊、成片真 3D 森林与远镇轮廓，**零 2D 纸片背景板**）。
2. **「1+3 结合」零盲写参考图标准**：
   - **全场景视觉圣经（10–14 张）**：覆盖 L0–L3 多视角、多时段光影脚本、材质风化板与故事道具风貌板；
   - **100% Hero 核心大件**：孤立彩色图 + 4 视图粘土白模（Front / Side / Back / 3/4）+ 2～4 张局部构造特写；
   - **100% Mid 中景物件**：孤立彩色图 + 粘土四视图；
   - **近景可见 Small 细节件（`closeup_visible: true`）**：逐件独立出彩色图 + 粘土多视图，彻底杜绝杯子、地球仪、灯具、标牌盲写；
   - **仅海量微杂物**（落叶、碎石、草丛等 `closeup_visible: false`）走 `<= 6` 件高密设定拼板；
   - **100% AI 手绘 PBR 基底、双面防镜像贴花与白底镂空叶簇贴图**。

---

## 十、自动化 QA 硬门禁红线（Gates 2.5 / 3 / 4）

1. **Gate 2.5（生图完备门禁）**：`manifest_tool coverage` 达标 `100%`，所有预期参考图与贴图存在且最短边 `>= 512 px`；所有 PBR Albedo 符合能量守恒校准。
2. **Gate 3（单资产硬门禁）**：底面几何中心在 `(0, 0, 0)`、真实米制包围盒误差可控、法线外翻、零 `None` 空材质槽、多边形复杂度达标（拦截未细化裸方块）、`PIVOT_*` 齐全、`build.py` 更新后自动强制重导 `asset.blend`；并满足 [DETAIL_BUDGET.md](DETAIL_BUDGET.md) 的 `tier × 材质` 细节预算（裸长方体面积占比、长方体构件占比、未倒角硬边占比、砖石浮雕密度、贴图 px/m）。线脚、斜接框、车削件、收分腿、砖砌体请直接用 [`blender_lib/craft_kit.py`](../blender_lib/craft_kit.py)，范例见课桌、课椅、窗扇、立面墙段、讲台五个 `build.py`。
3. **Gate 4（总场景与成片硬门禁）**：零未绑定材质槽、斜坡屋顶世界法线朝上（拦截 V 型反顶）、资产朝向与碰撞穿模检测通过、全机位防卡墙/防前遮挡射线检测通过、以及成片灰度 Squint 图与曝光直方图达标。


---

## 十一、v4 次世代游戏级 CG 工艺跃升规范

在 v3 物理基线之上，v4 针对 *The Last of Us* / Blender Studio *Charge* 级别的离线 CG 成片补充以下核心硬规范：

1. **无限单视角 `gpt-image` 生图与「AI 图生 3D → 多视角投影重烘」**：
   - `manifest_tool gen-jobs --unlimited-cg` 解禁生图上限：输出独立高清蓝图、透明贴花（`decal_jobs.json`）、Interior Mapping 视差房间（`interior_jobs.json`）、Trim Sheet（`trim_jobs.json`）与灰模对齐电影精修图（`shot_paintover_jobs.json`）；
   - 复杂有机道具（单车、布包、雕塑等）通过 `tools/mesh_3d_adapter.py` + `blender_lib/mesh_normalize.py` 导入 AI 3D 网格，规整至 **`1 UV = 1m` (`UVMap`) + `[0,1]` 不重叠 `BakeUV`**，再由 `blender_lib/hero_projection.py`（Blender 5.1 `ShaderNodeRaycast(only_local=True)` 自遮挡剔除 + 16px Alpha 外扩）渐进多视角重烘至 ≤ `2K` 统一贴图。
2. **Blender 5.1 Raycast 环境交互着材与 `HeightLerp` 雨后水洼**：
   - `add_directional_weathering_stack(use_raycast_occlusion=True, contact_moss_strength=...)` 利用世界空间 `ShaderNodeRaycast(only_local=False)` 实现真屋檐避雨遮挡与贴地接触生苔；
   - `build_height_lerp_puddle_material()` 在凹凸高度低谷形成低粗糙度（`0.012–0.025`）真实镜面水洼与渐湿暗化过渡带；
   - `build_interior_mapping_window_material()` 仅凭单张室内房间平面，用切线空间光线步进还原带窗帘、家具与灯光纵深的真 3D 室内空间。
3. **实体 3D 微构造与物理静态烘焙（替代僵硬几何与大片平整曲面）**：
   - `blender_lib/geonodes_craft.py`：屋面铺设错落 **3D 交错瓦片**（`build_3d_interlocking_roof_tiles`）、墙面吸附 **3D 贴面藤蔓**（`build_surface_creeping_vine`），仅近景（`<= 8m`）开启 8GB VRAM 安全微置换（`dicing_rate >= 1.5..1.8`、`max_subdivisions <= 5..6`、`offscreen_dicing_scale = 8.0`）；
   - `blender_lib/physics_bake.py`：无头预演布料防穿模悬垂（`bake_cloth_to_static_mesh`）与桌面茶具/杂物刚体落位（`bake_rigid_body_settle`）后固化为静态网格；
   - `blender_lib/decal_system.py`：`2–4 mm` 射线贴合 + `visible_shadow = False` 无影子透明污渍/招贴贴花；
   - `blender_lib/trim_uv.py`：建筑物脚线、檐口与线脚采用标准化横带 Trim Sheet UV；
   - `blender_lib/env_details.py`：4 级 Catmull-Rom 植物曲线主干 + 25–35% 天空负空间修剪 + 弧面 V 折叶卡 + 凸包法线传递柔和树冠受光。
4. **电影塑光校准与 v4 收官四重硬门禁**：
   - `lighting_env.py` 新增镜头外吸光黑旗（`add_negative_fill_flag`）、Alpha 树影 Gobo（`add_alpha_gobo_card`）、IES 光域网（`attach_ies_profile`）、Halation 红晕/胶片颗粒与包含灰球/铬球/24 色卡的 **VFX Lookdev 转台（`create_vfx_lookdev_calibration_rig`）**；
   - 渲染前必须通过 `asset_qa.check_camera_focus_in_frustum()`（杜绝 DOF 脱靶）、`audit_metric_uv_density()`（`0.75–1.30`）、`audit_grounding_clearance()`（防浮空/过陷）；渲染后通过 `compare_sheet roi-zoom` 6 宫格 2× 放大与 `scene_qa check-render --check-sharpness` 焦平面拉普拉斯清晰度硬检。

---

## 十二、v6 电影级环境世界搭建与 360° 无虚空围合规范

为彻底消除“孤立底座悬空掉进纯蓝虚空、平砖平板抢戏、背景建筑成光秃假盒子与平墙斜折痕”问题，v6 新增全套通用环境世界引擎（`blender_lib/env_worldbuilding.py`）：

1. **拒绝悬空底座（360° 街角围合红线）**：禁止使用孤立方块底座；所有街角/室外场景须通过 `build_seamless_street_intersection()` 铺设 `>= 64m` 湿润沥青交叉马路、对向带路缘石人行道、斑马线与铸铁井盖，配合 `build_distant_skyline_ring()` 生成 L3 远景天际线，并强制经 `asset_qa.audit_environment_enclosure()`（校验全机位下视角 `20m` 内零 `GROUND_HORIZON_VOID_EXPOSED`）。
2. **平直建筑面防斜折痕法线硬化**：所有建筑墙面、台基与街景硬表面在 `build_mesh_object(..., smooth_shading=True)` 时自动通过 `mark_sharp_edges_by_angle(angle_deg=35.0)` 标记锐边并挂载 `WeightedNormal(keep_sharp=True)` / `EdgeSplit`，杜绝大平面横穿对角线斜影伪影。
3. **退台层次、街景烟火气与湿润微生态**：
   - 中景围墙优先使用 `build_layered_garden_wall_segment()`（花岗岩墙裙、砖柱+石帽、瓦檐压顶、排水孔与带屋檐木院门）；
   - 邻街建筑必须使用 `build_detailed_machiya_facade()`（石勒脚、柱梁框架、16cm 深窗洞木格子、出挑雨檐与暖光内景）；
   - 配齐 `build_utility_pole_and_wires()`（电线杆、瓷瓶与悬链线电缆）及 `build_wet_fallen_leaves_cluster()`（沿路缘石/墙角平方聚集的弧面湿润落叶）。
4. **暮色流云天空与前暖后冷背景退让**：启用 `lighting_env.setup_twilight_cloud_sky()` 透视多层流云与晚霞地平线，结合 `add_distant_bokeh_practicals()` 在街道远端布置暖光虚化路灯点，同时压暗降饱和中景砖墙，稳稳托起前景主角。

---

## 十三、v7 大场景精度一致性与反火柴盒工艺规范

当场景从微缩街角扩展至完整大街区、多街口与自然山地远景时，必须杜绝“近景精细、中远景突发降级成方块/光板墙/光秃大平板”的断层现象：

1. **模块化四面全细节建筑与双级真实例（`blender_lib/modular_arch_kit.py`）**：
   - 所有建筑均须通过文法拼装生成**前后左右 4 个立面全细节**（真凹陷窗框、挑檐窗台、屋顶向外斜坡瓦顶与烟囱/水箱屋顶轮廓），严禁任何“仅正面有窗、侧面背面光板”或平顶火柴盒；
   - `0–35m` 使用 `LOD0`（含木格栅、雨棚斜撑、栏杆竖条与微倒角），`35–150m` 使用 `LOD1`（保留四面真凹窗、腰线与真坡屋顶结构，仅省略毫米级微倒角），同街区几十栋楼统一走 **Shared Mesh 实例复用**，守住 8 GB 显存红线；
   - 着色器挂载 `add_instance_palette_variation()` 与 `build_multi_window_interior_material()`，零额外贴图显存实现跨楼栋换色与逐窗随机亮/暗灯。
2. **平地到山地过渡与群落生态（`blender_lib/terrain_biome.py` + `street_dressing.py`）**：
   - 使用 `sample_terrain_height()` / `build_heightfield_terrain_mesh()` 平滑衔接城市地面与周边丘陵山坡（支持 `flat_radius_m=0` 纯自然大世界）；坡地建筑强制附带 `compute_foundation_skirt_depth()` 向下延伸地基裙边及石砌挡土墙，森林/灌木/岩石按坡度海拔分布并微微扎入地表；
   - 主景外街道必须通过 `street_dressing` 实例化路灯、行道树池、贩卖机、单车、护栏、排水篦子与车道标线，禁止大面积空白石板/沥青。
3. **四项反方块硬门禁红线（`asset_qa.audit_large_scene_fidelity`）**：
   - ① **反火柴盒**：任何大型结构（`max(W, D) >= 2m`, `H >= 1.5m`）不得低于面数与表面积密度下限（`LAZY_BOX_STRUCTURE`）；
   - ② **反光板墙**：单栋建筑至少 3 个水平立面具备 `>= 4cm` 实体凹凸起伏（`BARE_FLAT_FACADE`）；
   - ③ **坡地零悬空**：建筑最低点不得悬空于包络脚印最低地表之上 `> 6cm`（`FLOATING_ON_TERRAIN`）；
   - ④ **显存与实例化预算**：全场景唯一网格总面数受控且多建筑/森林集群保持合理实例复用率（`VRAM_UNIQUE_POLY_BUDGET_EXCEEDED` / `LOW_INSTANCING_RATIO`）。

---

## 十四、v8–v9 四风格街区精雕、双图集着材与路网防穿模规范

1. **贯通十字地块街区与四类差异化建筑**：
   - 使用 `env_worldbuilding.compute_street_corner_layout()` 严格对齐四象限人行道内沿线并支持复合拐角路缘（如 `"north_west"` / `"east_south"`），保证双向主干道贯通至地平线；
   - `plan_parcel_street_grid()` 严格遵循人行道退线与背街巷道留空，同步区分至少 4 类风格化材质与天际线轮廓（町屋、平顶女儿墙商铺、红砖院宅、米白灰泥旅馆），防止满屏同色方块。
2. **LOD0 配角建筑精细构造铁律**：
   - **护墙板与退台偏厦**：一层加做木质护墙板及压顶线脚，`LOD0` 背面支持单层偏厦退台与山墙露明木构梁架；
   - **3D 瓦垄天沟与天台构件**：坡顶布置纵向瓦垄、檐口瓦当、脊瓦鬼瓦及金属雨樋天沟；平顶女儿墙天台布设内圈护栏、楼梯间门、双空调外机与鱼骨天线；
   - **窗部与附着生态**：窗户配独立小雨檐、雨户箱或带木框/陶盆的花箱，空调外机配 L 形支架与顺墙铜管；`LOD0` 架构需通过 `audit_v9_arch_detail_fidelity()` 面数与复杂度门禁。
3. **双图集着色器与显式 UV 保护**：
   - 窗口玻璃（`mat_idx=4`）与垂直店招灯箱（`mat_idx=7`）使用独立的 `[0, 1]` 图集 UV，严禁在后置 Box UV 映射时覆盖掉已生成的显式图集坐标（`CLOBBERED_ATLAS_UV`）；
   - 通过 `build_multi_window_interior_material(atlas_grid=...)` 与 `build_atlas_signbox_material()` 按楼栋/窗跨随机切格采样，消除“千窗一面”和纯白无字灯箱；同时经 `audit_v8_urban_integrity()` 拦截道路阻断、树屋穿模与单调区段。

---

## 十五、v10 三层山林地貌、山脚石阶收口、片场去穿帮与 2× 裁切修模规范

针对大场景多角度（街景走廊、长焦、鸟瞰、42mm 建筑近景）和 2× 放大裁切中高频暴露的环境与细节瑕疵，固化以下硬规程：

1. **四面构件本地轴向与对齐准则（防错位/穿模）**：
   - **窗雨棚与挑檐倾角**：绕建筑立面先构建本地坐标（前倾角仅绕本地 `+X` 轴倾斜如 `rot_deg=(18.0, 0.0, yaw)`），严禁在 `east`/`west` 侧墙混用世界 Y 倾角导致雨棚翻翘错轴；
   - **阳台与遮雨棚互斥对齐**：二层阳台必须对齐实际 `balcony_door` 门洞跨位并配 `-42°`（绕本地 X）斜撑托架；阳台正下方严禁再生成冗余红瓦遮雨棚；
   - **凸面镜与花箱材质纪律**：道路凸面镜反光盘必须使用高光金属材质（如 `mat_idx=3`）而非自发光窗口材质；窗台花箱/花盆使用木围栏框、暗色覆土与陶盆组合，禁止复用红色雨棚块冒充花朵；
   - **连续锥形主干树**：庭院主树与行道树采用从根部至 `0.82 * H` 连续平滑收尖的中轴主干（`1.25R -> 0.11R`）配错落斜生一级大枝，严禁在中段截断留出平头树桩。
2. **三层山林地貌与北端山脚石阶收口**：
   - `terrain_biome.plan_layered_hillside_biome()` 打通「镇边过渡带 + 68° 陡坡岩林 + 山顶密林」消除 34–47m 镇边灰圈；山脚路端 `build_hillside_road_terminus()` 的阶梯高程必须满足随进深单调抬升（`max(z_top, terrain(x, y) + 0.20)`），防止台阶半埋入山体；
   - 山体地形材质 `build_biome_terrain_material()` 须采用低频高扭曲有机岩层波纹（避免笔直条纹墙感）并补种山坡侧翼树灌。
3. **开放沿街断面、双面招牌零镜像与鹅颈路灯**：
   - 沿街围墙退后至 `1.65m` 并为临街商铺留出敞开断面与木院门，路灯、三层亮灯贩卖机与家具正面严格朝向马路且远离墙体；
   - 街灯悬臂采用多段控制点鹅颈弧臂配下卷草支撑与八边框 carriage 灯笼；双面灯箱招牌通过 `compute_vertical_face_uv_right()` 按外法线右手法则映射 U 方向，确保正反两面汉字均正向可读（零镜像）；
   - 片场控光黑旗（`CinemaNegativeFill_*`）关闭 `visible_shadow`/`visible_glossy`，`RimFillLight` 关闭 `visible_glossy`，消灭湿路面矩形黑影与玻璃/水洼白蓝方块反射；上述四项由 `asset_qa.audit_v10_environment_craft()` 全自动拦截。
4. **2× 局部裁剪查错闭环**：
   - 任何远小构件（如侧墙雨棚、阳台斜撑、路灯头、山脚阶梯、行道树分叉）严禁只凭全图缩略图判断过关，必须使用 2× 局部裁剪放大核验，发现穿模或错位立即修模并重新运行全量 QA 与 Cycles 渲染。

---

## 十六、Q4 光影：太阳与镜头夹角、清单驱动灯光装置与参考图测光门禁

v1 成片「像方块世界」的光影根因（Q4 量化诊断）：中间调比参考暗 0.9–2.1 档、暗部深 0.8–3.2 档，外立面两个镜头（Cam04/05）太阳在镜头身后（夹角 176°/168°）。正面光把每个面照得一样亮，倒角、砖缝、线脚都投不出影子，只剩轮廓。

1. **先排光，再布光（`plan-lighting`）**：
   - 用 `blender_lib/lighting_plan.py` 计算每个机位前向与太阳方位的水平夹角：`< 60°` 逆光、`60–110°` 侧光（最能刻画质感）、`110–145°` 3/4 前侧光、`≥ 145°` 正面光。
   - 太阳约定（Blender 4.5 实测）：Nishita `sun_rotation = 0` 太阳在 +Y，`90` 在 +X。
   - 机位字段：
     - `lighting_intent`：外景默认 `not_front`，室内默认 `any`。
     - `sun_receiving_normal`：窗口或主立面的外法线，用来检查阳光是否真的照得到。
     - `sun_rotation_override_deg`：分镜头「偷光」，是电影常规做法。
     - `reference_image`：参考图路径，用于测光与门禁。
   - 外景太阳高度建议 ≤ 50°，否则立面缺少掠射光（`TOP_LIGHT_FLAT`）。
2. **清单驱动灯光装置（`lighting.rig` → `lighting_rig.build_lighting_rig()`）**：
   - **只有一个太阳**：用 Nishita 天空自带的日盘，不再额外叠一盏 SUN 灯（双重照明会把画面冲平）。粘土探针是唯一例外，见下面「粘土天光」。
   - **天空带云**：`sky.clouds.coverage`（0 = 晴空，1 = 阴天）在天空上叠一层程序云（`blender_lib/sky_clouds.py`）。日盘周围留一圈不长云，云不会遮掉主光。单个机位可用 `shot_spec.lighting_targets.cloud_coverage` 覆盖。
   - **补光默认关闭**：Cycles 已有 8 次漫反射反弹，再加反光板会把阴影抬两次，画面发灰。`bounce_cards` 只在清单里定义；要点亮某块，必须在该机位的 `shot_spec.lighting_targets.fill_lights` 里写上名字**和理由**（至少 8 个字）。没写理由的不会亮，日志会打印原因。标 `sun_driven: true` 的反光板没有太阳时不亮。
   - **实用灯白天自动关**：统一写在 `lighting.practical_lights`。日景（`day` 且太阳在地平线以上）默认全关，黄昏按 `practicals_dusk_scale` 全亮。日景确实要开灯（参考图里灯亮着），写 `lighting_targets.practicals: {"mode": "on", "reason": "..."}`。
   - **雾只在要的时候有**：合成器距离雾和粘土图的体积雾默认都是 0。镜头要空气透视时写 `lighting_targets.aerial_perspective: {"strength": 0.2, "reason": "..."}`。没有 `shot_spec` 的旧机位保持原来的雾。
   - **分镜头太阳**：方位用相机的 `sun_rotation_override_deg`；高度、日盘大小（影子软硬）写在 `lighting_targets.sun_elevation_deg` / `sun_size_deg`。色温从 `key_color` 里的 `~3000K` 读取。
   - **树影用真树**：`foliage_shadows: "geometry"`（默认）把 `gobos[]` 每一项换成一棵清单里的真树（`tree_asset`，默认第一个 `tree_*` 资产），放在太阳光线上，相机和反射里看不见，只投影子。找不到树模型时自动退回椭圆叶片卡。`"gobo"` 强制用旧的叶片卡，`"off"` 不加树影。
   - **Look**：默认 `AgX - Base Contrast`，调色求解器会按局部对比上下调一档。
3. **调色靠测，不靠写（`auto_expose_camera()`，`exposure.mode: "solve_tone"`）**：
   - 先渲染 25% 分辨率、16 采样的预览，用 `tone_stats` 与参考图比较，再由 `blender_lib/tone_solver.py` 把每项差距换成一个灯光参数，带阻尼迭代（默认 4 轮），保留误差最小的一轮：
     - 中间调 + 高光 → 曝光；
     - 暗部深度 → 天空强度（暗部比参考深就加天光，比参考浅就减）；
     - 受光面积占比 → 太阳强度；太阳强度到上限还不够，太阳抬高 3°（不超过 ±10°），越过遮挡；
     - 色温 → 太阳 / 天空色温（粘土图是灰的，不追色温，只用 `key_color`）；
     - 局部对比 → AgX Look 上下一档。
   - 参数范围在 `lighting.rig.tone_solver` 里调；`mode: "match_reference"` 退回只解曝光。
   - 没有参考图的机位以 `exposure.target_p50` 为目标，只解曝光。
   - 每个机位的求解历史写进 `lookdev_report.json` / 探针 JSON 的 `exposure.history`。
4. **粘土天光（EEVEE 探针，`lighting_rig.setup_clay_lighting()`）**：
   - EEVEE 不会从天空日盘投出清晰的影子，所以粘土图用一盏 SUN 灯做主光，配一个**有方向的**解析天光：天顶蓝、地平线浅、太阳一侧更亮、地面暗。SUN 灯强度 = `clay.sun_to_sky_ratio`（默认 7）× 天光照到地面的照度，主光永远压得住天光。
   - 旧的均匀天光罩会把每个面照得一样亮。背阴的粘土因此像蒙了一层雾，太阳被挡住时整张图都是这样。现在同时打开 EEVEE 屏幕空间光追 + 快速 GI，天光会被遮挡，角落和缝里有暗部。
   - `lighting_targets.sun_search_deg` > 0 时，探针会先射线检查画面里有多少表面晒得到太阳；低于 `min_sun_lit_share` 时，在 ±`sun_search_deg` 范围内找最接近原计划、又能照亮画面的太阳角。结果写进探针 JSON 的 `render.sun_reach`；几乎晒不到时打印 `SUN_BLOCKED`。
5. **光影门禁（`scene_qa compare-lighting`）**：成片与参考图逐对比较以下七项，任一超出容差即 FAIL，并给出中文修正提示：
   - 曝光
   - 暗部深度（`SHADOWS_CRUSHED` / `SHADOWS_LIFTED_FLAT`）
   - 高光余量
   - 受光面积占比
   - 饱和度
   - 色温
   - 局部对比
   - 容差见 `blender_lib/tone_stats.py` 的 `DEFAULT_LIGHTING_TOLERANCES`。

```powershell
uv run python -m tools.scene_qa plan-lighting scenes/<scene>/scene_manifest.json
uv run python -m tools.scene_qa compare-lighting refs/01.png renders/01.png refs/04.png renders/04.png --json renders/lighting_qa.json
```

