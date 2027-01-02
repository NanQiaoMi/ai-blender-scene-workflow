# AGENTS.md — 项目协作地图与开发规范

> 本文档是所有开发者与 AI Agent 接手本项目时的第一入口，防止换对话后遗忘上下文、破坏规范或重复踩坑。

## 1. 项目定位

本项目旨在构建一套 **「ChatGPT Image (`gpt-image` API) + AI Agent + Blender-MCP」** 协同的风格化/半写实电影级 3D 场景端到端建模工作流（当前已升级至 **v10 电影级 3D 场景、无限生图与大环境生态工作流**）：

- **上游无限拆解与零版权 PBR**：通过 `gpt-image` API（`--unlimited-cg` 解禁生图上限，支持透明底/Mask 十字无缝/高保真）生成四圈层圣经、独立单视角多视图、透明贴花、Interior Mapping 视差窗、多房间/多店招图集、Trim Sheet 与 Per-Shot 精修目标，并经 `Gate 2.5` 验收；本机以零漂移 `MultiScaleGradient`（及可选轻量 DeepBump ONNX）生成无错位 Normal/Height/Roughness；
- **中游混合工艺与大环境引擎**：遵循 [MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md)，主角架构采用程序化 + `geonodes_craft`（3D 交错瓦片、贴面藤蔓、8GB 安全微置换），配角街区采用 `modular_arch_kit` + `terrain_biome` + `street_dressing`（四风格全细节 `LOD0`/`LOD1`、三层山林与山脚石阶牌坊、开放街景庭院、鹅颈八边路灯），复杂道具采用 AI 3D 导入 + `hero_projection`，布料/杂物采用 `physics_bake` 静态烘焙，统一 `1 UV = 1m`；
- **下游真实物理光影与 9 重硬门禁**：校准 Albedo（亮度保色 `sRGB 30–240`），启用 `ShaderNodeRaycast` 屋檐避雨/接触生苔、`HeightLerp` 雨后镜面水洼、多房间/招牌双图集、双阶暮色流云、去穿帮黑旗/辅助光、Gobo 树影、IES 与 Halation；渲染前后强制通过 `asset_qa`（含视锥对焦、米制 UV、BVH 贴地、360° 围合、反方块、v8 路网/树屋、v9 精雕/图集 UV、v10 全环境工艺）与 `scene_qa check-render --check-sharpness` + 2× 局部裁剪放大及 VFX Lookdev 校色验收。

## 2. 目录地图

```text
├── AGENTS.md                         # 本文件：项目定位、命令与禁忌
├── README.md                         # 快速入门指南与老校园/小镇及 v1~v10 演进成片展示
├── .env.example                      # 环境变量模板（严禁提交 .env）
├── pyproject.toml                    # Python 依赖、Ruff 与 Pytest 配置
├── docs/
│   ├── PRD.md                        # 需求定位、目标场景、MVP 与二期清单
│   ├── MODELING_CRAFT_GUIDE.md       # [v10 工艺圣经] 物理光影、v7-v10 大环境构造与 2x 查错规范
│   ├── ARCHITECTURE.md               # 六阶段系统架构（v10）、模块边界与数据流
│   ├── ARCH_GRID.md                  # 建筑模数网格、PIVOT_* 枢轴、SLOT_* 材质槽与仿真契约
│   ├── DECISIONS.md                  # 架构决策记录（ADR-001 ~ ADR-031）
│   ├── REPLICATION_LOOP.md           # 镜头复刻闭环：shot_spec、保真度评分卡、迭代台账与标定
│   ├── LOOKDEV.md                    # [P3] 通用 lookdev：lookdev.json 各段、默认行为与执行顺序
│   ├── ENV_KITS.md                   # [P4] 环境套件：environments[] 参数、kit-expand 展开与字段归属规则
│   ├── RENDER_MACHINE_TESTING.md     # 渲染机测试清单：本轮（R0–R9）测什么、怎么跑、通过标准与回传模板
│   ├── WINDOWS_MIGRATION.md          # Windows 环境搭建、验收与已知风险（Mac 迁移记录）
│   ├── HANDOFF_WINDOWS.md            # 当前开发状态、未收尾事项与下一步（接手先看）
│   └── WORKFLOW_SOP.md               # 端到端实操手册（v10）与 5 阶段 / 9 重硬门禁检查表
├── prompts/                          # 7 套标准化 v3 gpt-image 拆解提示词模板 + 00c 复刻盘点读图模板
├── schemas/                          # JSON Schema 契约（兼容 v1.0 / v2.0 / v3.0）
├── tools/
│   ├── replicate.py                  # 复刻闭环 CLI：spec-check / match-camera / sun-from-ref / run / score / status / review / target-jobs / candidates / pick-ref
│   ├── lookdev.py                    # [P3] 通用 lookdev：plan（纯 Python）/ Blender 内总装+材质+成片，见 docs/LOOKDEV.md
│   ├── blender_shot_probe.py         # （Blender 内运行）总装 + 相机射线探针 + 粘土渲染
│   ├── manifest_tool.py              # 清单校验、脚手架、gen-jobs (--unlimited-cg)、coverage、detail-budget、kit-expand、new-scene 与 split-assets
│   ├── ref_packs.py                  # [D3] prompts/ 模板编译：分区风格图 + 逐资产参考图包（4 候选、自动初筛选图、每分区对比卡、pick 换图）
│   ├── asset_split.py                # [D3] 方块楼拆成小部件：原 id 留外壳，窗/门/屋顶/天沟/招牌/阳台/雨棚新 id（planned）+ instances[]
│   ├── new_scene.py                  # [D7] 从环境套件预设起一个新场景（资产 + shot_spec 草稿 + NEXT_STEPS.md）
│   ├── detail_budget.py              # Gate 3 贴图像素密度（px/m）检查 + 细节审计报告汇总
│   ├── blender_detail_audit.py       # （Blender 内运行）逐资产 build() 后按 tier×材质预算量化细节
│   ├── image_gen.py                  # gpt-image API 封装（透明底/mask/fidelity、SHA-256 缓存、400探测）
│   ├── batch_image_gen.py            # 批量生图调度（本地回环自动单并发；503 等服务故障暂停等待后续跑，`probe` 探测网关，`variants` 候选，`--dry-run` 只列不调）
│   ├── image_queue.py                # [R26] 三场景统一生图队列：机位目标图 → 试点资产参考包 → 其余，断网续跑
│   ├── texture_maps.py               # 亮度保色 Albedo 校准 + 十字无缝 + Multiscale/DeepBump 法线
│   ├── mesh_3d_adapter.py            # AI 图生 3D (.glb/.obj/.fbx) 导入与规整适配
│   ├── compare_sheet.py              # 叠图 / 并排 / 6宫格2x roi-zoom / Squint 三联体检卡
│   ├── fidelity.py                   # 量化复刻度：结构线对齐 F1、分区色差热力图、Squint 相关、剪影 IoU、参考图内容审查
│   └── scene_qa.py                   # Gate 2.5（覆盖率/反照率/内容审查/盘点）、曝光直方图、--check-sharpness 与 --ref 相似度、Q4 plan-lighting / compare-lighting 光影门禁
├── blender_lib/
│   ├── _compat.py                    # Blender 4.x / 5.x 跨版本兼容层
│   ├── geo_primitives.py             # 高工艺建筑/硬表面积木（窗洞/阴影缝/防反顶屋顶/双面牌/悬链线）
│   ├── kits/                         # [P4] 环境套件：room / corridor 规划器、构件几何、kit-expand 展开与 bpy 构建入口
│   ├── geonodes_craft.py             # 3D 交错瓦片、贴面藤蔓与 RTX 4060 8GB 安全自适应微置换
│   ├── physics_bake.py               # 无头布料悬垂与刚体落位静态烘焙
│   ├── decal_system.py               # 2mm 射线贴合与无阴影透明贴花
│   ├── trim_uv.py                    # 建筑线脚 Trim Sheet UV 带状映射
│   ├── mesh_normalize.py             # AI 3D 资产底心米制规整与 UVMap(1m)+BakeUV 双通道
│   ├── hero_projection.py            # Blender 5.1 Raycast 多视角渐进投影重烘（<= 2K）
│   ├── env_details.py                # 4级曲线/连续锥形树干 + 天空负空间 + V折弧面叶卡 + 凸包法线树冠
│   ├── env_worldbuilding.py          # [v6] 360°无缝十字街道、退台院墙院门、町屋立面、电线杆、落叶微生态与LOD1天际线
│   ├── modular_arch_kit.py           # [v7-v10] 四风格全细节模块化建筑文法、正向双面灯箱与 LOD0/LOD1 共享网格实例街区引擎
│   ├── terrain_biome.py              # [v7-v10] 三层山地高度场、山脚单调青石阶梯牌坊、斜坡挡土墙与群落森林引擎
│   ├── street_dressing.py            # [v7-v10] 鹅颈八边路灯、S形分叉行道树、亮灯贩卖机与庭院微生态引擎
│   ├── clay_turntable.py             # EEVEE 粘土四视图转台渲染
│   ├── stylized_shader.py            # 5.1 Raycast风化、水洼、多室/店招双图集、实例换色与扭曲岩层地形着色
│   ├── lighting_env.py               # 5.1 多散射/双阶暮色流云、去穿帮黑旗与辅助光、Gobo、IES、Halation、距离雾与VFX校色
│   ├── sun_from_ref.py               # [E2] 纯 numpy：参考图投影对 / 树影光斑椭圆 / 同材质明暗 → 太阳方位、高度与误差
│   ├── lighting_plan.py              # [Q4] 纯 Python：太阳-镜头夹角分级、正面平光/阳光入窗检查、分镜头偷光建议、测光步进
│   ├── lighting_rig.py               # [Q4/D5] 清单驱动灯光装置（天光日盘+云/补光默认关/实用灯白天自动关/真树树影）+ 分镜头光照计划 + 调色求解
│   ├── tone_stats.py                 # [Q4] 纯 numpy 影调指纹（中间调/暗部深度/受光占比/色温/局部对比）与成片-参考对比
│   ├── tone_solver.py                # [D5] 纯 Python 调色求解：影调差距 → 曝光/天光/太阳强度与高度/色温/AgX Look 的阻尼步进
│   ├── sky_clouds.py                 # [D5] 程序云层 + 粘土探针方向性解析天光（太阳灯按天光照度标定）
│   ├── build_stamp.py                # 纯 Python 构建记录：按源码与模型内容判断 asset.blend 是否过期（不看文件时间）
│   ├── scene_assembler.py            # 自动重导过期资产、SLOT_* 绑定与分层总装
│   ├── material_families.py          # [P3] 纯 Python 材质族默认值与槽位名关键字
│   ├── lookdev_plan.py               # [P3] 纯 Python：lookdev.json × 清单 → 材质/贴花/分配/倒角/镜头计划
│   ├── lookdev_runtime.py            # [P3] Blender 端通用 lookdev 执行器（只执行计划）
│   ├── shot_fidelity.py              # 纯 numpy 镜头保真度评分卡（layout/structure/detail/elements/tone/color）+ 修复清单排序
│   ├── camera_match.py               # 纯 numpy 相机反求：标注点（含命名未知量）→ 位置/朝向/焦距，回投到平面
│   ├── detail_metrics.py             # 纯 numpy 细节度量：子部件、裸方块面积比、硬边比、材质族浮雕密度 + 分级预算
│   ├── exposure.py                   # 纯 numpy：资产哪些面从外面看得见（砌石/瓦单元密度只算露出面）
│   ├── feature_check.py              # [E1] 纯 numpy：breakdown.features 构件清单实测（数量/踏步级数/四坡/立面进深/外包/方墩圆柱/叶片尺寸）
│   ├── screen_budget.py              # [P1] 纯 numpy 相机驱动档位：屏幕占比 → hero/mid/small、最小倒角、浮雕建模阈值、贴图 px/m 与平铺上限、tier "auto"
│   └── asset_qa.py                   # 3D/材质/视锥对焦/米制UV/贴地BVH/360°围合/v7反方块/v8路网/v9精雕/v10环境 8 重硬门禁
├── scenes/                           # 具体场景实例目录（每个场景独立目录与资产库）
├── tests/                            # 单元测试、清单契约与文档断链守卫测试
└── .github/                          # CI 工作流（Lint/Format/Manifest校验/Pytest）与 PR 模板
```

## 3. 常用开发与验证命令

**机器分工**（2026-12-27 起）：写代码、测试、EEVEE 预览、Cycles 成片和生图都在同一台 Windows 机器（Blender 5.1.2）上做。文档里的「渲染机」和「开发机」现在都指它；带日期的旧报告保留当时的说法。Mac（Blender 4.5）上的历史分数不能和 Windows 的直接比。

**环境变量**：`BLENDER_BIN` 指向 `blender.exe`（唯一读取的 Blender 变量，写在 `.env` 里不生效），`PYTHONUTF8=1`。两者都设成系统环境变量，见 [docs/WINDOWS_MIGRATION.md](docs/WINDOWS_MIGRATION.md) 第 2 节。

本项目推荐使用 `uv` 管理 Python 依赖与虚拟环境（亦兼容标准 `.venv`）：

```powershell
# 同步依赖（含开发与测试依赖）
uv sync --extra dev

# 代码静态检查与格式检查（Ruff）与单元测试
uv run ruff check .
uv run ruff format --check .
uv run pytest -v

# 清单校验、脚手架、一键生成全套生图任务单 & 100% 覆盖率检查
uv run python -m tools.manifest_tool validate scenes/<scene>/scene_manifest.json
uv run python -m tools.manifest_tool scaffold scenes/<scene>/scene_manifest.json
uv run python -m tools.manifest_tool gen-jobs scenes/<scene>/scene_manifest.json
uv run python -m tools.manifest_tool coverage scenes/<scene>/scene_manifest.json --min-res 512
uv run python -m tools.manifest_tool inventory scenes/<scene>/scene_manifest.json   # 复刻盘点：道具数量与表面材质缺口
blender -b --factory-startup --python tools/blender_detail_audit.py -- scenes/<scene>/scene_manifest.json
uv run python -m tools.manifest_tool detail-budget scenes/<scene>/scene_manifest.json --strict
uv run python -m tools.manifest_tool screen-budget scenes/<scene>/scene_manifest.json   # 相机推算档位/倒角/贴图密度，列出手填档位不符

# 环境套件（见 docs/ENV_KITS.md）：environments[] → 资产 + 生成的 build.py（默认预览，--write 写入）
uv run python -m tools.manifest_tool kit-expand scenes/<scene>/scene_manifest.json --write
# D7 新场景：从环境套件预设起步（schoolyard / classroom / hillside_street），一次生成资产 + build.py + 各机位 shot_spec 草稿 + NEXT_STEPS.md
uv run python -m tools.manifest_tool new-scene <scene_id> --title "<标题>" --preset hillside_street

# Gate 2.5 一键验收（覆盖率 + PBR 反照率 + 参考图内容审查 + 盘点；--strict-content 时后两项也拦截）
uv run python -m tools.scene_qa gate25 scenes/<scene>/scene_manifest.json --strict-content

# 批量生图（本地回环默认单并发防 503，默认 quality="high"，命中 SHA-256 缓存）
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/visual_bible_jobs.json
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/asset_refs_jobs.json
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/texture_jobs.json
# R26 三场景统一队列（试点优先；503 时暂停等待、退出码 3 = 服务长时间不恢复，重跑即续跑）
uv run python -m tools.batch_image_gen probe
uv run python -m tools.image_queue plan --pilot vintage_old_school:Cam_04_ExteriorFacadeWide --pilot hillside_approach:Cam_01_StairsUp --write qa/image_queue.json
uv run python -m tools.image_queue run qa/image_queue.json --tiers 1-3

# Albedo 物理校准（sRGB 30..240）+ 派生 Normal / Bump / Roughness（叶片可加 --alpha-cutout）
uv run python -m tools.texture_maps derive scenes/<scene>/refs/textures/brick_albedo.png --out-dir scenes/<scene>/refs/textures --calibrate-albedo --normal

# 视觉对比卡 + 6 宫格 2x ROI 放大 + Squint 灰阶体检 + 曝光/清晰度质检
uv run python -m tools.compare_sheet overlay ref.png render.png out_overlay.png --alpha 0.45
uv run python -m tools.compare_sheet side-by-side ref.png render.png out_compare.png
uv run python -m tools.compare_sheet roi-zoom ref.png render.png out_roi_2x.png --zoom 2.0
uv run python -m tools.compare_sheet squint render.png out_squint.png --blur 6.0
uv run python -m tools.scene_qa check-render render.png --squint-out out_squint.png --check-sharpness --ref ref.png

# Q4 光影：渲染前排光（正面平光/阳光入窗）+ 成片与参考图影调对比
uv run python -m tools.scene_qa plan-lighting scenes/<scene>/scene_manifest.json
uv run python -m tools.scene_qa compare-lighting ref.png render.png [ref2.png render2.png ...] --json lighting_qa.json

# 镜头复刻闭环（见 docs/REPLICATION_LOOP.md）：一轮 = 重建 + 总装 + 探针 + 粘土渲染 + 打分 + 台账
uv run python -m tools.replicate spec-check scenes/<scene>/scene_manifest.json
uv run python -m tools.replicate match-camera scenes/<scene>/scene_manifest.json --camera <Cam_ID> --overlay match.png [--write]
uv run python -m tools.replicate sun-from-ref scenes/<scene>/scene_manifest.json --camera <Cam_ID> [--write]   # E2：按 sun_cues 从参考图反求太阳
uv run python -m tools.replicate run scenes/<scene>/scene_manifest.json --camera <Cam_ID> --note "<本轮改了什么>"
uv run python -m tools.replicate auto scenes/<scene>/scene_manifest.json --camera <Cam_ID> --max-iter 6   # D6：自动迭代到需要改模型为止
uv run python -m tools.replicate status scenes/<scene>/scene_manifest.json
# D7 全机位看板 / 批量自动驱动（每个可跑的机位依次 auto，需要改模型的不阻塞其他机位）
uv run python -m tools.replicate board scenes/vintage_old_school/scene_manifest.json scenes/demo_cozy_corner_v4/scene_manifest.json scenes/hillside_approach/scene_manifest.json
uv run python -m tools.replicate auto-all scenes/<scene>/scene_manifest.json --max-iter 6 --stop-before-lookdev

# D4 资产级闭环（见 docs/ASSET_LOOP.md）：一个资产对自己的参考包迭代，EEVEE 预览一轮约 10 秒
uv run python -m tools.asset_loop run scenes/<scene>/scene_manifest.json --asset <id> --note "<本轮改了什么>"
uv run python -m tools.asset_loop status scenes/<scene>/scene_manifest.json
uv run python -m tools.asset_loop targets scenes/<scene>/scene_manifest.json --camera <Cam_ID>   # E1：哪些镜头元素资产还没有靶子（参考包 / 构件清单）

# 机位目标图（粘土图定构图 + 旧参考图定风格，每机位 N 张候选 → 自动初筛对比卡 → 用户选一张）
uv run python -m tools.replicate target-jobs scenes/<scene>/scene_manifest.json [--camera <Cam_ID>] [--new-version] --write
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/target_jobs.json --dry-run
uv run python -m tools.replicate candidates scenes/<scene>/scene_manifest.json --camera <Cam_ID>
uv run python -m tools.replicate pick-ref scenes/<scene>/scene_manifest.json --camera <Cam_ID> --variant <N>

# D3 参考图包（R23）：方块楼拆部件、起草分区风格图 + 资产参考图包、生图后初筛自动选图、换图
uv run python -m tools.manifest_tool split-assets scenes/<scene>/scene_manifest.json [--write]
uv run python -m tools.ref_packs jobs scenes/<scene>/scene_manifest.json [--list] [--new-version] --write
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/asset_pack_jobs.json --dry-run --max-calls <N>
uv run python -m tools.ref_packs prescreen scenes/<scene>/scene_manifest.json
uv run python -m tools.ref_packs pick scenes/<scene>/scene_manifest.json --job <id> --variant <N>

# 通用 lookdev（见 docs/LOOKDEV.md）：先查计划（不需要 Blender），再出成片
uv run python -m tools.lookdev plan scenes/<scene>/scene_manifest.json --strict
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- scenes/<scene>/scene_manifest.json [--cams Cam_01] [--no-render]

# 量化复刻度（渲染 vs 参考图）与单资产剪影比对
uv run python -m tools.fidelity compare ref.png render.png --heatmap out_fidelity.png
uv run python -m tools.fidelity silhouette view_front.png clay_front.png --view front --dims 1.2 0.6 0.75 --strict
```

## 4. 核心工程规范与禁忌事项

1. **单一真相源**：每个场景必须维护合法的 `scene_manifest.json`（需通过 `schemas/scene_manifest.schema.json` 校验，新场景优先用 `schema_version: "3.0"`）；禁止在总装脚本中随意硬编码与清单冲突的坐标和尺寸。
2. **独立资产原则（一物一脚本一 `.blend`）**：
   - 每个自建模型脚本 `scenes/<scene>/assets/<id>/build.py` 开头须调用 `geo_primitives.begin_clean_asset_scene()` 清空工厂默认 `Cube`/`Camera`/`Light`，以 **真实米制（meters）** 建在世界原点，**几何原点归于底部中心（Bottom-Center at `(0, 0, 0)`）**，朝向默认面向 `-Y`（Blender 标准正视图方向）。
   - 严禁把所有几十个物体的构建代码堆进同一个大文件里；多利用 `blender_lib.geo_primitives`、`geonodes_craft`（`barrel` 筒瓦 / `SIMPLE` 安全微置换）与 `blender_lib.env_details`。
3. **强制视觉闭环与专业工艺标准**：所有建模、材质与布光必须遵守 [docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md)（严禁无进深齐平窗、V 型反屋顶、土豆球树、哑光假玻璃、纯黑/纯白 Albedo 及合成器 `GHOSTS` 白点节点）。
4. **五大把关闸门与自动化硬门禁（不可跳过）**：
   - Gate 1：四圈层主概念图 + `scene_manifest.json` 细拆清单
   - Gate 2：空间白模占位（Blockout）+ 相机透视叠图对齐 + `fidelity compare` 结构线对齐
   - Gate 2.5：`scene_qa gate25`（100% 参考图覆盖率 + PBR 反照率校准 + 参考图内容审查 + `inventory` 复刻盘点）
   - Gate 3：`asset_qa.audit_standalone_asset(..., detail_budget=...)` + `blender_detail_audit.py` / `manifest_tool detail-budget --strict`（tier×材质细节预算、反方块拼装、贴图 px/m，见 [docs/DETAIL_BUDGET.md](docs/DETAIL_BUDGET.md)；建模用 `blender_lib/craft_kit.py`，`run_build_and_save` 构建后自动打印 `[detail]` 结论）+ 粘土四视图对比验收 + `fidelity silhouette` 剪影 IoU
   - 资产闭环：有参考包的资产先经 `tools.asset_loop run` 过线（正交视图剪影 IoU ≥ 0.80、`breakdown` 构件齐全、细节矩阵全过），再进总装（见 [docs/ASSET_LOOP.md](docs/ASSET_LOOP.md)）
   - 复刻闭环：写了 `shot_spec` 的镜头须经 `tools.replicate run` 迭代到分数过线且 P0/P1 元素全 ok，再交用户终审（见 [docs/REPLICATION_LOOP.md](docs/REPLICATION_LOOP.md)）
   - Gate 4：`asset_qa.audit_assembled_scene()` + `asset_qa.audit_large_scene_fidelity()`（大场景反火柴盒/反光板/防悬空/显存） + `asset_qa.audit_v8_urban_integrity()`（路网无阻断/树屋零穿模/建筑材质多样性） + `asset_qa.audit_v9_arch_detail_fidelity()`（LOD0 精雕面数与窗口/灯箱 `[0, 1]` 图集 UV） + `asset_qa.audit_v10_environment_craft()`（镇边/陡坡植被覆盖、家具与围墙防穿模、片场黑旗/辅助光去穿帮、双面招牌防镜像） + `scene_qa check-render --squint-out --ref` + Cycles 成片终审
5. **生图质量优先与缓存纪律**（2026-12 起不限生图数量，一切以最终质量为准）：同一目标可出多张候选（`variants`），经自动初筛后由用户从对比卡里选定；`tools/image_gen.py` 的提示词+参考图哈希缓存始终开启，**已选定的图永不覆盖**（要换就出新版本 `t<v+1>`，旧版保留）；严禁硬编码或提交任何 API Key。
6. **Git 交付铁律**：禁止直推 `main` 分支，所有改动走标准命名分支 + 本地门禁全绿 + PR + 远端 CI 全绿，等待人工确认后合并。
7. **防退化与跨版本铁律**：禁止把 `scenes/demo_cozy_corner/renders/*.png` 等本地临时渲染纳入提交；Blender 脚本必须兼容 Blender 4.x 与 5.1（如 `MULTIPLE_SCATTERING`、`aerosol_density`/`dust_density`、`compositing_node_group`、`copy=True` 存盘）。
