# 系统架构与工作流设计（ARCHITECTURE）

## 1. 总体分层架构

系统按**“数据契约 → 视觉拆解工具层 → Blender 资产与渲染层 → 场景实例层”**四层解耦，确保新增场景或替换底层图像/渲染引擎时互不污染：

```mermaid
flowchart LR
    subgraph Contract["1. 契约与提示词层"]
        M["scene_manifest.json<br/>(单一真相源)"]
        S["schemas/scene_manifest.schema.json"]
        P["prompts/*.md<br/>(拆解模板)"]
    end

    subgraph Tools["2. 本地自动化工具层 (tools/)"]
        IG["image_gen.py<br/>(gpt-image API + 缓存)"]
        TM["texture_maps.py<br/>(Albedo → Bump/Roughness)"]
        CS["compare_sheet.py<br/>(并排 / 叠图对比卡)"]
        MT["manifest_tool.py<br/>(校验与资产脚手架)"]
    end

    subgraph Blender["3. Blender 模块库 (blender_lib/)"]
        CT["clay_turntable.py<br/>(EEVEE 粘土四视图舞台)"]
        SS["stylized_shader.py<br/>(手绘三平面 / 视角投影 / AO节点)"]
        SA["scene_assembler.py<br/>(非破坏性总装与分层)"]
        LE["lighting_env.py<br/>(四层布光 + 体积雾 + Cycles AgX)"]
    end

    subgraph Scene["4. 场景实例层 (scenes/<name>/)"]
        R["refs/ (主图/白模/贴图)"]
        A["assets/<id>/ (build.py + asset.blend)"]
        ASM["assemble.py + renders/"]
    end

    S -.校验.-> M
    P --> IG
    M --> MT --> A
    IG --> R
    R --> TM --> R
    A --> CT --> CS
    R --> CS
    A --> SA --> ASM
    R --> SS --> ASM
    LE --> ASM
```

## 2. 六阶段端到端流水线详解

### Stage 0：环境分析与主控清单
- 支持双入口：**文字灵感生主图**（`gpt-image` generation）或 **直接导入参考图**。
- 将画面拆解为 `scene_manifest.json`，明确记录：
  - `environment`：风格、时段、天气、主色调、体积雾与微尘参数；
  - `camera`：目标画幅、等效焦距、机位与视点；
  - `lighting`：世界天光、主光方向/色温/软硬、局部故事光、轮廓补光；
  - `assets[]`：每个物体的 `id`、`tier`（`hero`/`mid`/`small`/`foliage`）、`source`（`bpy_script`/`polyhaven`）、真实米制 `dimensions_m`、`transform`（位置/旋转/缩放）以及所需贴图策略。

### Stage 1：空间白模占位与相机对齐（Blockout）
- 读取 `scene_manifest.json` 在 Blender 中生成低成本灰白占位盒与目标相机。
- EEVEE 渲染占位图后，调用 `tools/compare_sheet.py` 生成 **50% 半透明叠图与并排对比图**。
- 校准相机焦距与各资产包围盒尺寸后，回写锁定 `scene_manifest.json`（Gate 2）。

### Stage 2：单物体视觉拆解（Image Edit 条件生成）
- **始终以 Master Concept 原图作为参考输入调用 `gpt-image` Image Edit**，锁定外形与画风一致性。
- 分级拆解策略（兼顾精度与 API 成本）：
  - `hero`：孤立彩色去遮挡图 + 正/侧/背(顶) 纯正交粘土白模三视图 + 按需细节特写；
  - `mid`：正/侧/3/4 合并粘土白模板 + 正面彩色图；
  - `small`：合并道具参考板（Props Sheet）；
  - `foliage` / 通用自然物：跳过拆图，走 PolyHaven 拉取并进入风格化滤镜通道。

### Stage 3：独立建模与视觉闭环（Render-Compare-Refine）
- 每个 `bpy_script` 资产在 `scenes/<scene>/assets/<id>/build.py` 中独立构建：
  - 严格真实米制尺寸；
  - 原点位于底面几何中心 `(0, 0, 0)`，默认正面朝 `-Y`。
- 建完后自动送入 `blender_lib/clay_turntable.py`，套用统一哑光粘土覆盖材质，用 **EEVEE** 极速渲染正视图、侧视图、背/顶视图与 3/4 透视图。
- `tools/compare_sheet.py` 将目标粘土三视图与渲染四视图拼成对比卡，Agent 读图核查比例、轮廓、厚度与倒角差异，自动修改 `build.py` 迭代（默认上限 3 轮），通过后保存独立 `asset.blend`。

### Stage 4：AI 手绘贴图优先与风格化着材
针对「手绘笔触高度统一 + 避免自动建模 UV 撕裂」的核心难题，采用三路着色策略：
1. **无缝手绘基底 + 三平面盒式映射（Box Projection）**：由 `gpt-image` 生成无缝平铺手绘材质（石膏墙、老木板、石板、织物），使用 Object Coordinate + Box Blend 贴合任意硬表面。
2. **核心立面/图案视角投影（Project from View）**：看板、门窗彩绘、海报、地毯花纹生成正面正交彩色图，用脚本执行正交投影 UV，零变形保留笔触。
3. **立体化派生 + 节点叠层**：`tools/texture_maps.py` 从手绘 Albedo 自动计算低频柔和的 `Bump`（凹凸）与 `Roughness`（粗糙度）图；`blender_lib/stylized_shader.py` 统一叠加 **AO 凹槽染色** 与 **边缘磨损微高光**；PolyHaven 植物/岩石同步挂载同色系风格化调色节点，消除写实与手绘的割裂感。

### Stage 5：总场景装配、光影与环境因素还原
- `blender_lib/scene_assembler.py` 按 `scene_manifest.json` 非破坏性装配所有独立 `.blend` 资产并按标准 Collection 分层：
  - `01_Architecture` / `02_Hero` / `03_Props` / `04_Foliage` / `05_Lights_Cam` / `06_Atmosphere`
- `blender_lib/lighting_env.py` 落地四层布光（天光环境 → 主方向光 → 局部冷暖故事光/自发光 → 轮廓补光）+ 环境因素（局部体积雾盒子、Geometry Nodes 微尘/落叶散布、树影 Gobo 投影、相机景深）。
- 切换 **Cycles + OpenImageDenoise + AgX 色彩管理 + 合成器柔和辉光（Glare）与色彩微调**，输出终版成片并与主概念图并排对比验收（Gate 4）。

## 3. Blender-MCP 与 CLI 双轨执行策略

- **优先交互模式**：通过用户已连接的 Blender-MCP 执行模块化脚本片段（导入 `blender_lib` 与 `scenes/<scene>/assets/<id>/build.py`），在用户打开的 Blender 窗口中实时看到场景生长。
- **可复现兜底模式**：同一套脚本零改动支持 `blender --background --python <script.py>` 离线重跑与批量回归渲染，确保资产永不因误操作“炸档”。

## 4. 长期演进与扩展点

- **图像后端可插拔**：`tools/image_gen.py` 通过 OpenAI 兼容协议封装，未来可零成本扩展 Gemini / Flux / 本地 ComfyUI 适配器。
- **复杂有机建模二期扩展**：`scene_manifest.json` 的 `source` 字段已预留扩展位（如未来接入 `ai_3d_mesh`），无需改动总装、材质与渲染层。
