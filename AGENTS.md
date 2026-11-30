# AGENTS.md — 项目协作地图与开发规范

> 本文档是所有开发者与 AI Agent 接手本项目时的第一入口，防止换对话后遗忘上下文、破坏规范或重复踩坑。

## 1. 项目定位

本项目旨在构建一套 **「ChatGPT Image (`gpt-image` API) + AI Agent + Blender-MCP」** 协同的风格化/半写实 3D 场景端到端建模工作流：

- **上游拆解**：通过 `gpt-image` API 完成环境概念图生成/分析、单物体去遮挡、粘土白模正/侧/顶三视图拆解、局部特写与无缝手绘贴图定制；
- **中游建模**：定制主体与道具采用「一物一脚本 + 一物一 `.blend` 资产」模块化构建，并通过 **EEVEE 粘土四视图自动渲染对比（Render-Compare-Refine）** 迭代精修；常见自然绿植与通用杂物由 **PolyHaven** 开源库兜底并统一风格化调色；
- **下游还原**：通过 `scene_manifest.json` 统一坐标与比例自动总装，采用 **AI 手绘贴图优先流（无缝 Box Projection + 正交视图投影 + 自动派生 Bump/Roughness + AO 边缘叠层）**，最终切换 **Cycles + 降噪 + AgX 合成** 完成四层布光与环境氛围（体积雾、微尘、树影 Gobo、景深）还原。

## 2. 目录地图

```text
├── AGENTS.md                         # 本文件：项目定位、命令与禁忌
├── README.md                         # 快速入门指南
├── .env.example                      # 环境变量模板（严禁提交 .env）
├── pyproject.toml                    # Python 依赖、Ruff 与 Pytest 配置
├── docs/
│   ├── PRD.md                        # 需求定位、目标场景、MVP 与二期清单
│   ├── ARCHITECTURE.md               # 6 阶段系统架构、模块边界与数据流
│   ├── ARCH_GRID.md                  # v2 建筑模数网格、PIVOT_* 枢轴、SLOT_* 材质槽与仿真契约
│   ├── DECISIONS.md                  # 架构决策记录（ADR）
│   └── WORKFLOW_SOP.md               # 端到端实操手册与四大闸门检查表
├── prompts/                          # 标准化 gpt-image 拆解提示词模板库
├── schemas/                          # JSON Schema 契约（scene_manifest 等）
├── tools/                            # 本地 Python 自动化工具包（生图、贴图派生、对比拼图、清单校验）
├── blender_lib/                      # Blender 侧复用模块（粘土转台、手绘着色器、总装、布光环境）
├── scenes/                           # 具体场景实例目录（每个场景独立目录与资产库）
├── tests/                            # 单元测试与冒烟测试
└── .github/                          # CI 工作流与 PR 模板
```

## 3. 常用开发与验证命令

本项目推荐使用 `uv` 管理 Python 依赖与虚拟环境（亦兼容标准 `python`/`pytest`）：

```powershell
# 同步依赖（含开发与测试依赖）
uv sync --extra dev

# 代码静态检查与格式检查（Ruff）
uv run ruff check .
uv run ruff format --check .

# 运行单元测试与冒烟测试
uv run pytest -v

# 场景清单校验、脚手架生成与 API 次数估算
uv run python -m tools.manifest_tool validate scenes/<scene>/scene_manifest.json
uv run python -m tools.manifest_tool scaffold scenes/<scene>/scene_manifest.json
uv run python -m tools.manifest_tool summary scenes/<scene>/scene_manifest.json

# gpt-image 生图与参考图编辑（自动读 .env 并命中本地哈希缓存）
uv run python -m tools.image_gen generate --prompt-file prompt.txt --out scenes/<scene>/refs/00_master_concept.png
uv run python -m tools.image_gen edit --prompt-file prompt.txt --ref scenes/<scene>/refs/00_master_concept.png --out out.png

# 并发批量生图（默认 quality="high"，复用 tools.image_gen SHA-256 缓存）
uv run python -m tools.batch_image_gen run scenes/<scene>/refs/batch_jobs.json --workers 2

# 从手绘 Albedo 派生 Bump / Roughness（可选 --make-seamless / --normal / --alpha-cutout）
uv run python -m tools.texture_maps derive scenes/<scene>/refs/textures/wood_albedo.png --out-dir scenes/<scene>/refs/textures --normal

# 生成视觉对比验收卡（叠图 / 并排 / 多视图拼板）
uv run python -m tools.compare_sheet overlay ref.png render.png out_overlay.png --alpha 0.45
uv run python -m tools.compare_sheet side-by-side ref.png render.png out_compare.png
```

## 4. 核心工程规范与禁忌事项

1. **单一真相源**：每个场景必须维护合法的 `scene_manifest.json`（需通过 `schemas/scene_manifest.schema.json` 校验）；禁止在总装脚本中随意硬编码与清单冲突的坐标和尺寸。
2. **独立资产原则（一物一脚本一 `.blend`）**：
   - 每个自建模型脚本 `scenes/<scene>/assets/<id>/build.py` 必须以 **真实米制（meters）** 建在世界原点，**几何原点归于底部中心（Bottom-Center at `(0, 0, 0)`）**，朝向默认面向 `-Y`（Blender 标准正视图方向）。
   - 严禁把所有几十个物体的构建代码堆进同一个大文件里。
3. **强制视觉自检闭环**：每个定制白模建完后必须渲染粘土多视图并与参考白模拼成对比图核验，禁止“盲写代码不看图就宣称完成”。
4. **四大人工把关闸门（不可跳过）**：
   - Gate 1：主概念图 + `scene_manifest.json` 资产清单
   - Gate 2：空间白模占位（Blockout）+ 相机透视叠图对齐
   - Gate 3：分批独立模型白模验收
   - Gate 4：手绘材质 + 四层光影与环境氛围 Cycles 成片终审
5. **API 成本与缓存纪律**：`tools/image_gen.py` 默认开启基于提示词+参考图哈希的本地缓存，禁止无故覆盖重刷已确认的拆解图；严禁硬编码或提交任何 API Key。
6. **Git 交付铁律**：禁止直推 `main` 分支，所有改动走标准命名分支 + 本地门禁全绿 + PR + 远端 CI 全绿，等待人工确认后合并。
