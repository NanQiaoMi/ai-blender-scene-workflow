# 端到端操作手册（WORKFLOW SOP）

本手册规范了每一个新场景从 0 到终版 Cycles 成片的完整执行步骤与 4 个强制人工把关闸门。

---

## Stage 0：环境与需求分析 →【闸门 1】

1. **确定入口**：
   - **灵感起手**：依据 `prompts/00_master_concept.md` 分析世界观、构图、光线、材质笔触，调用 `tools/image_gen.py` 生成 `scenes/<scene>/refs/00_master_concept.png`。
   - **参考图起手**：直接将用户提供的参考图放入 `scenes/<scene>/refs/00_master_concept.png`。
2. **编写场景总控清单**：
   - Agent 读图完成环境、相机、四层光影与全量物体拆解，生成 `scenes/<scene>/scene_manifest.json`。
   - 运行校验与脚手架生成：
     ```powershell
     uv run python -m tools.manifest_tool validate scenes/<scene>/scene_manifest.json
     uv run python -m tools.manifest_tool scaffold scenes/<scene>/scene_manifest.json
     ```
3. **【闸门 1 检查表】**（需用户拍板后才进入拆图与建模）：
   - [ ] 主概念图画风、氛围、构图满意；
   - [ ] 物体分级表（Hero / Mid / Small / Foliage）无明显遗漏；
   - [ ] 自建（`bpy_script`）与开源库（`polyhaven`）分工合理；
   - [ ] 预计调用 `gpt-image` API 张数透明可控。

---

## Stage 1：空间白模占位与相机对齐 →【闸门 2】

1. 在 Blender 中运行 `blender_lib.scene_assembler.build_blockout("scenes/<scene>/scene_manifest.json")`，自动摆放全场景灰盒占位体与主相机。
2. EEVEE 渲染 `scenes/<scene>/renders/01_blockout_cam.png`。
3. 生成叠图对比卡：
   ```powershell
   uv run python -m tools.compare_sheet overlay scenes/<scene>/refs/00_master_concept.png scenes/<scene>/renders/01_blockout_cam.png scenes/<scene>/renders/01_gate2_overlay.png --alpha 0.45
   ```
4. 微调相机焦距、机位及关键物体尺寸，直至空间透视、前景/中景/背景遮挡比例完全对齐，并回写同步 `scene_manifest.json`。
5. **【闸门 2 检查表】**：
   - [ ] 叠图轮廓与地平线高度吻合；
   - [ ] 主体建筑与各核心道具的大小比例协调无穿模。

---

## Stage 2：单物体视觉拆解（`gpt-image` API）

严格按 `scene_manifest.json` 逐项生成参考图（**必须传入 `00_master_concept.png` 作为条件参考图调用 Edit 接口**）：

- **Hero 核心大件**：
  1. 孤立去遮挡彩色图：`refs/assets/<id>/isolated_color.png`
  2. 粘土白模三视图（Front | Side | Back/Top）：`refs/assets/<id>/clay_ortho.png`
  3. （仅高细节结构件）局部特写图：`refs/assets/<id>/detail_closeup.png`
- **Mid 中景道具**：
  1. 粘土白模组合板（Front | Side | 3/4）：`refs/assets/<id>/clay_ortho.png`
  2. 正面彩色参考：`refs/assets/<id>/isolated_color.png`
- **Small 小件**：按主题分组生成拼板参考 `refs/props/<group>_sheet.png`。
- **拆解自检**：Agent 需目视确认生成的正视图与侧视图高度、比例、结构自洽，若严重错位则在记录原因后调参重生成一次。

---

## Stage 3：独立建模与视觉自检闭环 →【闸门 3】

对每个 `source == "bpy_script"` 的资产独立循环执行：

1. 阅读 `refs/assets/<id>/clay_ortho.png` 与 `dimensions_m`，编写 `scenes/<scene>/assets/<id>/build.py`：
   - 坐标原点位于物体底面中心 `(0, 0, 0)`，正面朝 `-Y`；
   - 善用细分曲面、倒角、阵列、镜像、贝塞尔曲线与几何节点，拒绝生硬未倒角的原始方块。
2. 通过 Blender-MCP（或 CLI）运行 `build.py` 导出 `scenes/<scene>/assets/<id>/asset.blend`，并用 `blender_lib.clay_turntable` 渲染 EEVEE 粘土四视图 `clay_render_grid.png`。
3. 运行 `tools/compare_sheet.py side-by-side` 将目标白模三视图与渲染白模四视图拼成对比卡 `clay_compare.png`。
4. Agent 逐项审视对比卡（外轮廓、长宽高比例、子部件完整度、倒角厚度），修正 `build.py` 最多迭代 **2～3 轮**直至达标。
5. 对 `source == "polyhaven"` 的自然物通过 Blender-MCP 拉取并保存为本地标准化 `.blend` 资产。
6. **【闸门 3 检查表】**（按 Hero 批 → Mid/Small 批展示对比总表）：
   - [ ] 各独立资产比例、细节、倒角轮廓与白模三视图一致；
   - [ ] 无破面、法线翻转、悬空浮件。

---

## Stage 4：AI 手绘贴图定制与风格化着材

1. 依据 `prompts/03_handpainted_texture.md` 为场景核心材质家族生成无缝平铺手绘 Albedo 贴图（如墙面、木料、砖石、织物）及独有正面贴花（招牌、挂画、地毯）。
2. 自动派生凹凸与粗糙度贴图：
   ```powershell
   uv run python -m tools.texture_maps derive scenes/<scene>/refs/textures/<mat>_albedo.png --out-dir scenes/<scene>/refs/textures
   ```
3. 使用 `blender_lib.stylized_shader` 批量创建风格化材质：
   - 大面基底采用 **Box Projection（三平面盒式混合）** + 派生 Bump/Roughness + AO 缝隙压暗 + 边缘磨损高光；
   - 招牌/花绘面采用 **正交视图 UV 投影**；
   - PolyHaven 自然物套用同色系风格化滤镜节点统一笔触色调。

---

## Stage 5：总装、光影与环境氛围还原 →【闸门 4】

1. 运行 `scenes/<scene>/assemble.py` 将所有独立资产按 `scene_manifest.json` 装入标准 Collection 分层，并校验最终相机机位。
2. 调用 `blender_lib.lighting_env` 落实四层布光与环境因素：
   - **L1 世界环境光**：色温匹配的程序化天空或 HDRI（决定阴影底色）；
   - **L2 主方向光**：匹配原图主投影角度与阴影软硬度；
   - **L3 局部故事光**：窗内暖光、路灯/提灯点面光、自发光材质；
   - **L4 轮廓与暗部微补光**：勾勒主体层次，防止死黑；
   - **环境因素**：局部体积雾盒子、悬浮微尘/落叶散布、树影 Gobo 投影、相机景深（DOF）。
3. 切换 **Cycles + OpenImageDenoise + AgX 色彩管理 + 合成器（柔和辉光 Glare + 轻暗角 + 色彩平衡）** 渲染最终成片 `renders/04_final_cycles.png`。
4. 生成终审并排对比卡 `renders/04_gate4_final_compare.png`（Master Concept vs Final Cycles Render）。
5. **【闸门 4 检查表】**：
   - [ ] 构图透视与空间层次准确还原；
   - [ ] 手绘材质质感统一，无明显接缝或塑料感；
   - [ ] 光影主次、冷暖对比、体积雾与环境细节氛围达标。
