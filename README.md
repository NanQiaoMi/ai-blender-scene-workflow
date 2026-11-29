# AI Blender Scene Workflow

一套将 **ChatGPT Image (`gpt-image` API)**、**AI Agent 代码建模** 与 **Blender-MCP** 深度串联的**风格化/半写实 3D 场景端到端生产工作流**。

核心思想是**“先分析、再定构图占位、拆白模三视图逐件精建、再定制手绘贴图与四层光影还原”**，解决 AI 辅助 3D 场景中常见的“比例失调、画风割裂、细节崩坏、大场景越改越乱”四大痛点。

## 工作流 6 阶段与 4 大闸门

1. **Stage 0 — 环境与场景分析**：一句话生主概念图（或导入参考图）→ 输出结构化 `scene_manifest.json` → **【闸门 1 确认】**
2. **Stage 1 — 空间白模占位与相机对齐**：在 Blender 里摆出极简灰盒与主相机，EEVEE 叠图对齐透视和比例 → **【闸门 2 确认】**
3. **Stage 2 — 单物体视觉拆解**：基于主图调用 `gpt-image` Image Edit 拆出孤立物体图、粘土白模正/侧/顶三视图与细节特写
4. **Stage 3 — 独立建模与视觉闭环**：定制物件一物一脚本 + 独立 `.blend`（EEVEE 粘土四视图自动比对迭代），通用自然物走 PolyHaven 开源库 → **【闸门 3 分批验收】**
5. **Stage 4 — AI 手绘贴图与风格化着材**：无缝手绘贴图 + Box Projection 映射、正面视角投影贴花、自动派生 Bump/Roughness 与 AO 边缘增强节点
6. **Stage 5 — 总装、光影与环境还原**：非破坏性总装 + 四层布光 + 体积雾/微尘/树影 Gobo + Cycles 降噪与 AgX 后期合成 → **【闸门 4 成片终审】**

## 3 分钟快速上手

### 1. 环境准备

- Python 3.11+（推荐已安装 `uv`）
- Blender 4.x + 已连接的 **Blender-MCP**
- OpenAI 或兼容协议的 `gpt-image` API Key

### 2. 配置密钥与环境

```powershell
Copy-Item .env.example .env
# 编辑 .env，填入你的 OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_IMAGE_MODEL
```

### 3. 安装依赖并运行本地校验

```powershell
uv sync --extra dev
uv run ruff check .
uv run pytest -v
```

## 文档导航

- 需求与范围定义：[docs/PRD.md](docs/PRD.md)
- 系统架构与模块边界：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- 关键架构决策记录（ADR）：[docs/DECISIONS.md](docs/DECISIONS.md)
- 端到端实操 SOP 与闸门检查表：[docs/WORKFLOW_SOP.md](docs/WORKFLOW_SOP.md)
- `gpt-image` 拆解提示词模板库：[prompts/](prompts/)
- Agent 协作地图与禁忌：[AGENTS.md](AGENTS.md)
