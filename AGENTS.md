# AGENTS.md — 项目协作地图与开发规范

> 本文档是所有开发者与 AI Agent 接手本项目时的第一入口，防止换对话后遗忘上下文、破坏规范或重复踩坑。

## 1. 项目定位

本项目旨在构建一套 **「ChatGPT Image (`gpt-image` API) + AI Agent + Blender-MCP」** 协同的风格化/半写实电影级 3D 场景端到端建模工作流（当前已升级至 **v3 物理工艺与自动化质检版**）：

- **上游高覆盖拆解**：通过 `gpt-image` API 生成 10–14 张四圈层视觉圣经、100% Hero/Mid/近景 Small 独立去遮挡彩图与粘土多视图、多局部构造特写及 AI 贴图/双面标牌，并经 `Gate 2.5` 覆盖率与反照率硬门禁验收；
- **中游专业工艺建模**：遵循 [MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md) 十大法则（大中小阶梯、窗洞进深、物理阴影缝、防反顶屋顶、`Bevel + WeightedNormal`、达芬奇分枝树、人类微扰动），采用「一物一脚本 + 一物一 `.blend`」模块化构建并通过 `asset_qa` 3D 硬检与 EEVEE 四视图对比；
- **下游真实物理光影还原**：校准 Albedo 物理能量守恒（`sRGB 30–240`），叠加五层方向性风化与 OpenPBR/Fresnel 波纹玻璃，配合 Blender 5.1 `MULTIPLE_SCATTERING` 天空、窗洞 Light Portals、Light Linking、分机位 EV100 曝光与安全双段辉光，最终经 `asset_qa` + `scene_qa`（直方图 + Squint 灰阶图）双门禁把关输出电影成片。

## 2. 目录地图

```text
├── AGENTS.md                         # 本文件：项目定位、命令与禁忌
├── README.md                         # 快速入门指南与老校园/小镇成片展示
├── .env.example                      # 环境变量模板（严禁提交 .env）
├── pyproject.toml                    # Python 依赖、Ruff 与 Pytest 配置
├── docs/
│   ├── PRD.md                        # 需求定位、目标场景、MVP 与二期清单
│   ├── MODELING_CRAFT_GUIDE.md       # [v3 核心] 专业 3D 建模与物理光影工艺圣经
│   ├── ARCHITECTURE.md               # 六阶段系统架构、模块边界与数据流
│   ├── ARCH_GRID.md                  # 建筑模数网格、PIVOT_* 枢轴、SLOT_* 材质槽与仿真契约
│   ├── DECISIONS.md                  # 架构决策记录（ADR-001 ~ ADR-009）
│   └── WORKFLOW_SOP.md               # 端到端实操手册与 Gate 1~4 + Gate 2.5 硬门禁检查表
├── prompts/                          # 7 套标准化 v3 gpt-image 拆解提示词模板库
├── schemas/                          # JSON Schema 契约（兼容 v1.0 / v2.0 / v3.0）
├── tools/
│   ├── manifest_tool.py              # 清单校验、脚手架、gen-jobs 任务编译与 coverage 检查
│   ├── image_gen.py                  # gpt-image API 封装（默认 high、SHA-256 缓存、429/503 退避）
│   ├── batch_image_gen.py            # 批量生图调度（本地回环自动单并发防 503）
│   ├── texture_maps.py               # PBR Albedo 校准 + Normal/Bump/Roughness/Alpha 派生
│   ├── compare_sheet.py              # 叠图 / 并排 / 多视图 / Squint 三联灰阶体检卡
│   └── scene_qa.py                   # Gate 2.5 覆盖率+反照率校验 & 渲染曝光直方图门禁
├── blender_lib/
│   ├── _compat.py                    # Blender 4.x / 5.x 跨版本兼容层
│   ├── geo_primitives.py             # 高工艺建筑/硬表面积木（窗洞/阴影缝/防反顶屋顶/双面牌/悬链线）
│   ├── env_details.py                # 达芬奇分枝树、盆栽、垂坠晾衣、接地杂草散布
│   ├── clay_turntable.py             # EEVEE 粘土四视图转台渲染
│   ├── stylized_shader.py            # 五层方向性风化、OpenPBR、Fresnel波纹玻璃、薄纱、地形材质
│   ├── lighting_env.py               # Blender 5.1 多散射天空、4套物理预设、Portals、Light Linking
│   ├── scene_assembler.py            # 自动重导过期资产、SLOT_* 绑定与分层总装
│   └── asset_qa.py                   # Gate 3/4 3D 硬门禁（原点/尺寸/空槽/反顶/穿模/相机射线）
├── scenes/                           # 具体场景实例目录（每个场景独立目录与资产库）
├── tests/                            # 单元测试与冒烟测试
└── .github/                          # CI 工作流与 PR 模板
```

## 3. 常用开发与验证命令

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

# Gate 2.5 一键验收（覆盖率 + PBR 反照率物理校准检查）
uv run python -m tools.scene_qa gate25 scenes/<scene>/scene_manifest.json

# 批量生图（本地回环默认单并发防 503，默认 quality="high"，命中 SHA-256 缓存）
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/visual_bible_jobs.json
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/asset_refs_jobs.json
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/texture_jobs.json

# Albedo 物理校准（sRGB 30..240）+ 派生 Normal / Bump / Roughness（叶片可加 --alpha-cutout）
uv run python -m tools.texture_maps derive scenes/<scene>/refs/textures/brick_albedo.png --out-dir scenes/<scene>/refs/textures --calibrate-albedo --normal

# 视觉对比卡 + Squint 灰阶体检卡 + 渲染曝光直方图质检
uv run python -m tools.compare_sheet overlay ref.png render.png out_overlay.png --alpha 0.45
uv run python -m tools.compare_sheet side-by-side ref.png render.png out_compare.png
uv run python -m tools.compare_sheet squint render.png out_squint.png --blur 6.0
uv run python -m tools.scene_qa check-render render.png --squint-out out_squint.png
```

## 4. 核心工程规范与禁忌事项

1. **单一真相源**：每个场景必须维护合法的 `scene_manifest.json`（需通过 `schemas/scene_manifest.schema.json` 校验，新场景优先用 `schema_version: "3.0"`）；禁止在总装脚本中随意硬编码与清单冲突的坐标和尺寸。
2. **独立资产原则（一物一脚本一 `.blend`）**：
   - 每个自建模型脚本 `scenes/<scene>/assets/<id>/build.py` 必须以 **真实米制（meters）** 建在世界原点，**几何原点归于底部中心（Bottom-Center at `(0, 0, 0)`）**，朝向默认面向 `-Y`（Blender 标准正视图方向）。
   - 严禁把所有几十个物体的构建代码堆进同一个大文件里；多利用 `blender_lib.geo_primitives` 与 `blender_lib.env_details`。
3. **强制视觉闭环与专业工艺标准**：所有建模、材质与布光必须遵守 [docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md)（严禁无进深齐平窗、V 型反屋顶、土豆球树、哑光假玻璃、纯黑/纯白 Albedo 及合成器 `GHOSTS` 白点节点）。
4. **五大把关闸门与自动化硬门禁（不可跳过）**：
   - Gate 1：四圈层主概念图 + `scene_manifest.json` 细拆清单
   - Gate 2：空间白模占位（Blockout）+ 相机透视叠图对齐
   - Gate 2.5：`scene_qa gate25`（100% 参考图覆盖率 + PBR 反照率校准）
   - Gate 3：`asset_qa.audit_standalone_asset()` + 粘土四视图对比验收
   - Gate 4：`asset_qa.audit_assembled_scene()` + `scene_qa check-render --squint-out` + Cycles 成片终审
5. **API 成本与缓存纪律**：`tools/image_gen.py` 默认开启基于提示词+参考图哈希的本地缓存，禁止无故覆盖重刷已确认的拆解图；严禁硬编码或提交任何 API Key。
6. **Git 交付铁律**：禁止直推 `main` 分支，所有改动走标准命名分支 + 本地门禁全绿 + PR + 远端 CI 全绿，等待人工确认后合并。
7. **防退化与跨版本铁律**：禁止把 `scenes/demo_cozy_corner/renders/*.png` 等本地临时渲染纳入提交；Blender 脚本必须兼容 Blender 4.x 与 5.1（如 `MULTIPLE_SCATTERING`、`aerosol_density`/`dust_density`、`compositing_node_group`、`copy=True` 存盘）。
