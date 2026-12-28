# 通用 Lookdev 与成片渲染（`tools/lookdev.py`）

> 目的：任何场景都用同一个入口完成「总装 → 材质 → 贴花 → 倒角 → 氛围 → 打光 → 成片」，场景之间的差异只写在各自的 `scenes/<scene>/lookdev.json` 里，不再为每个场景手写一份上千行的渲染脚本。

## 1. 两步用法

```bash
# 第一步（任何电脑，几秒）：把配置和清单对一遍，列出每个 SLOT 用什么材质、哪些贴图缺失
uv run python -m tools.lookdev plan scenes/<scene>/scene_manifest.json [--json plan.json] [--strict]

# 第二步（渲染机，Blender 4.x / 5.1）：按计划总装并出图
blender -b --factory-startup --python-exit-code 1 --python tools/lookdev.py -- \
    scenes/<scene>/scene_manifest.json [--cams Cam_01,Cam_04] [--moods day] [--no-render]
```

- `plan` 有错误（未定义的材质、找不到的相机、贴花缺图、钩子文件不存在等）时退出码为 1；加 `--strict` 时警告（如贴图文件缺失、规则匹配不到任何资产）也算失败。
- Blender 端开头会重新跑一遍同样的计划，有错误就不总装、不渲染，直接退出 1。
- 输出在 `<output_dir>`（默认 `renders/`）：成片、`lookdev_report.json`（只含相对路径）、`_gobo/` 树影贴图。

## 2. 没有 `lookdev.json` 时的默认行为

一个场景**可以没有** `lookdev.json`，此时：

| 项目 | 默认 |
|---|---|
| 材质 | 清单里每个用到的 `SLOT_*` 都自动生成一个材质 |
| 材质族 | `textures[].material_preset` → 槽位名关键字（如 `GLASS` → 玻璃、`LEAF` → 植被）→ `custom` |
| 贴图 | 清单中 `slot_name` 等于该槽位的贴图 → 资产 `materials`/`material_slots` 并列表里与该槽位配对最多的贴图 |
| 贴图文件 | 先看贴图自己的 `*_path`，再按文件名主干在 `refs/textures/` 下找 `<主干>_albedo_seamless.png`（优先）/ `_albedo.png`、`_normal`、`_bump`/`_height`、`_roughness`、`_alpha` |
| 平铺 | `1 / real_world_tile_m`（或 `tile_size_m`），保持 1 UV = 1 m |
| 缺图 | 退化成该材质族的纯色，并给出 `texture_missing` 警告 |
| 镜头 | 每个清单相机出一张白天成片 `final_<相机>.png`；单相机清单的相机名为 `camera` |
| 打光 | 清单 `lighting` 里的灯光装置（`lighting_rig`），按参考图自动测光 |
| 散布 | 清单 `scatter_systems` 按种子确定性地实例化 |

槽位名关键字**不会**猜出贴花（贴花必须有图），所以 `SLOT_SIGNBOARD` 这类槽位默认是普通材质。

## 3. `lookdev.json` 各段

契约见 [schemas/lookdev.schema.json](../schemas/lookdev.schema.json)，清单通过可选字段 `lookdev_config` 指向它（默认找场景目录下的 `lookdev.json`）。

| 段 | 作用 |
|---|---|
| `texture_dir` | 贴图目录（相对场景），默认 `refs/textures` |
| `rebuild_assets` | 总装前先重跑哪些资产的 `build.py` 并重存 `asset.blend`：`"none"`（默认）、`"stale"`（缺失或与源码对不上的，见下）、`"all"` 或资产 id 列表（按顺序全部重建）（必须是清单里的 `bpy_script` 资产） |
| `materials` | 名字 → 规格。`SLOT_` 开头的会替换所有资产里的该槽位；其他名字是「点缀材质」，供 `assign` 使用。可写 `family`、`kind`、`texture`、`tex_stem`、`files`（直接指定 `albedo`/`normal`/`bump`/`roughness`/`alpha` 文件名，优先于主干查找）、颜色（`base_color`、`tint`、`translucency_tint`、`transparency_tint`）与各项数值 |
| `decals` | 贴花简写：每条展开成一个 `Decal_<match>` 材质 + 一条分配规则（默认第 0 个槽位，可加 `exclude`、`min_slots`） |
| `assign` | 按顺序执行、后者覆盖前者：`match` 是物体名前缀（资产物体名为 `<资产id>_<部件>`），用 `slot`（推荐）或 `index` 选槽位，可加 `exclude`（物体名包含其中任一词就跳过）、`min_slots`（原有槽位少于该数就跳过）、`only_if_empty` |
| `bevel` | 渲染时给硬边加倒角修改器。`width_m: "auto"` 取该资产在最近镜头下 1.5 px 对应的最小倒角（P1 屏幕预算），夹在 `[min_width_m, max_width_m]` |
| `atmosphere` | `volumes` 体积光盒、`motes` 浮尘、`lights` 额外灯（都可按 `moods` 只在白天/黄昏出现）、`instance_scatter_systems` |
| `render` | `cycles` 原样传给 `configure_cycles_and_compositor`；`shots` 列表（相机、输出名、分辨率、采样、起始/固定曝光、`mood`、`apply_sun`：默认套用镜头太阳偏转，`false` 时保持该氛围灯光装置的原太阳）；`save_master_blend` |
| `standards` | 材质族标准的例外（见第 4 节）：`{"exceptions": {"SLOT_X": {"codes": [...], "reason": "..."}}}`；`"enabled": false` 整体关闭（不推荐） |
| `hooks` | 可选的场景 Python 模块，处理配置表达不了的事（如动画关键帧）。可定义 `after_assembly(ctx)`、`after_lookdev(ctx)`、`before_mood(ctx, mood)`、`after_mood(ctx, mood)`、`build_<名字>(ctx, spec)`。`ctx.rig` 是当前氛围的灯光装置，`ctx.report["exposure"]` 是已渲镜头的曝光记录 |

### 模型过期怎么判断

每次构建会在 `asset.blend` 旁写一份 `asset.build.json`（不入库），记录两样东西：构建它的源码指纹（`build.py` 加上它直接或间接导入的仓库模块），以及模型文件自身的哈希。判断只看内容、不看文件时间，所以复制、解压、切分支都不会骗过它。规则在 `blender_lib/build_stamp.py`：

| 原因 | 含义 |
|---|---|
| `missing_blend` | 模型文件不存在 |
| `no_build_record` | 没有构建记录，无从知道它由什么代码生成，按过期处理。旧模型首次运行时会全部重建一遍 |
| `source_changed` | 构建之后源码改过 |
| `blend_changed` | 模型在脚本之外被改过或替换过。重建前把它留成 `asset.blend1` |

搬模型时把 `asset.build.json` 一起带上，就不用重建。不重建直接总装（`--no-rebuild` 或 `"none"`）时，若有对不上的模型会打印 `[assemble] WARNING`。

### 材质 `kind`

| kind | 构建方式 |
|---|---|
| `textured` | UV 平铺 PBR（反照率 + 法线/凹凸/粗糙度 + AO），可叠加着色器倒角、物体空间脏污、清漆、半透、透明、自发光 |
| `solid` | 纯色 PBR，同样可叠加上述层 |
| `glass` | 菲涅尔反射 + 透明本体，阴影光线直接穿过，可加轻微波纹 |
| `foliage` | 透明裁切叶片 + 背光半透；有 `tint` 时乘上物种色 |
| `decal` | 图片按物体 Generated 坐标的 XZ（或 YZ）平面铺满一次，可水平翻转、可自发光 |
| `image_sphere` | 等距柱状图球面投影（地球仪） |
| `hook` | 调用钩子模块里的 `build_<builder>(ctx, spec)` |

颜色可写 `#RRGGBB`（sRGB）或线性 `[r, g, b]` 列表。

## 4. 材质族标准（P2）

`plan` 会把每个材质和它所属材质族的「真实范围」对一遍（[blender_lib/material_standards.py](../blender_lib/material_standards.py)），超出范围就是 **error**：`plan` 退出 1，复刻闭环 material 阶段的预检也会拦下（`LOOKDEV_std_*`）。

| 检查 | 量什么 | 代码 |
|---|---|---|
| 反照率 | 有反照率贴图时取贴图的 sRGB 亮度中位数（植被只量 alpha 不透明的部分，有 `tint` 时按线性相乘折算）；没有贴图时取 `base_color` | `std_albedo_dark` / `std_albedo_bright` |
| 饱和度 | 反照率贴图的 HSV 饱和度中位数（红砖 ≤ 0.8，抹灰 ≤ 0.6……） | `std_saturation` |
| 粗糙度 | 有粗糙度贴图时取贴图中位数（此时着色器不用数值），否则取数值 | `std_roughness_low` / `_high` |
| 金属度 | 非金属族 ≤ 0.1，裸金属族（`brushed_metal`）≥ 0.9。0.3–0.8 的「半金属」看起来像灰塑料 | `std_metallic` |
| 浮雕 | 砖、混凝土、抹灰、原木、瓦、树皮、锈铁、沥青等 `textured` 材质必须有法线或凹凸贴图 | `std_relief_missing` |

主要范围（反照率为 sRGB 0–255）：

| 材质族 | 反照率 | 粗糙度 | 金属度 |
|---|---|---|---|
| brick_masonry | 55–170 | 0.60–0.97 | 非金属 |
| concrete_aged | 80–205 | 0.60–0.97 | 非金属 |
| aged_plaster | 110–236 | 0.55–0.97 | 非金属 |
| painted_wood | 35–228 | 0.30–0.85 | 非金属 |
| bare_wood | 45–185 | 0.35–0.88 | 非金属 |
| brushed_metal | 110–245 | 0.12–0.65 | 金属 |
| painted_metal（新） | 25–225 | 0.30–0.85 | 非金属（漆面铸铁、铁艺） |
| rusted_metal（新） | 30–150 | 0.60–0.98 | 非金属 |
| glazed_ceramic | 35–240 | 0.03–0.40 | 非金属 |
| cotton_fabric / sheer_fabric | 30–236 / 130–246 | 0.65–1.0 / 0.55–1.0 | 非金属 |
| wet_asphalt | 12–95 | 0.05–0.85 | 非金属 |
| clay_tile / slate / polished_stone | 35–165 / 20–115 / 60–228 | 0.55–0.97 / 0.50–0.98 / 0.06–0.45 | 非金属 |
| bark / foliage | 30–165 / 25–170 | 0.70–1.0 / 0.30–0.85 | 非金属 |
| glass | — | 0–0.12 | — |

`custom`、`decal`、`emissive` 以及 `kind` 为 `decal` / `image_sphere` / `hook` 的材质不检查。贴图在这台电脑上缺失或读不出时，相应的那一项不判（只留 `texture_missing` 警告），所以没有贴图的机器不会冒出假的违规。

**例外**：确实需要偏离标准时，在 `lookdev.json` 里写明原因：

```json
"standards": {
  "exceptions": {
    "SLOT_METAL_IRON": {"codes": ["std_metallic"], "reason": "为 R6 等效验收暂留 0.55，P6 改为 painted_metal"}
  }
}
```

被豁免的违规降为 info，并在输出中附上原因。没写原因的例外是 error；不再触发的例外是 warning（`std_exception_unused`），提醒你把它删掉。

**槽位名关键字**：`IRON` / `CAST` → `painted_metal`，`RUST` → `rusted_metal`，`METAL` / `STEEL` / `BRASS` / `COPPER` / `ALUMIN` → `brushed_metal`。`brushed_metal` 的默认值改成真正的金属（金属度 1.0、浅灰底色、粗糙度 0.38）；旧的 `stylized_shader.PHYSICAL_MATERIAL_PRESETS["brushed_metal"]` 金属度也由 0.82 改为 1.0（只影响 v4 旧版脚本 `assemble_and_render.py`）。

**和 Gate 3 的关系**：每个材质族同时指定一个几何组（masonry / wood / metal / fabric / glass / plaster / foliage），`detail_metrics` 的分组细节规则按它判定，见 [DETAIL_BUDGET.md](DETAIL_BUDGET.md)。

## 5. 执行顺序（Blender 端）

1. 按 `rebuild_assets` 重建资产；清空文件，`assemble_scene` 总装（资产、实例、覆盖实例、相机），实例化散布；钩子 `after_assembly`。
2. 逐个构建材质，绑定所有 `SLOT_*` 槽位（导入的占位材质被删除，库材质改回干净的槽位名）。
3. 依次执行 `assign` 规则（贴花也在其中），按**导入时**的槽位名匹配，不受第 2 步改名影响。
4. 倒角修改器：物体名的最长资产前缀，或向上找到的 `<资产id>_root` 父级，决定用哪个宽度。
5. 氛围（体积、浮尘、额外灯）；钩子 `after_lookdev`；报告仍为空的材质槽位。
6. 按 `day` → `dusk` 逐个氛围：重建灯光装置、钩子 `before_mood`、切换按氛围显示的物体；逐个镜头：应用镜头太阳偏转（`apply_sun`；写了 `sun_from_ref` 的镜头只在反求误差窗内搜索，见 [REPLICATION_LOOP.md](REPLICATION_LOOP.md) 「太阳方向从参考图反求」）、自动（或固定）曝光（调色求解的色温锁在 `key_color` ±1000K，太阳被挡时不追暖色）、渲染；该氛围镜头全部渲完后调用钩子 `after_mood`（例如老校园的 4 帧动画小样）。
7. 写 `lookdev_report.json`。

## 6. 相关文件

- [blender_lib/material_families.py](../blender_lib/material_families.py)：材质族默认值与槽位名关键字；[blender_lib/material_standards.py](../blender_lib/material_standards.py)：材质族标准与几何组；[tests/test_material_standards.py](../tests/test_material_standards.py)。
- [blender_lib/lookdev_plan.py](../blender_lib/lookdev_plan.py)：纯 Python 计划解析与物体级规则（可单测）。
- [blender_lib/lookdev_runtime.py](../blender_lib/lookdev_runtime.py)：Blender 端执行器，只执行计划，不做任何解析。
- [tests/test_lookdev.py](../tests/test_lookdev.py)：计划、规则、命令行退出码。
- 渲染机验证：[RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 9 节（R5 冒烟）、第 10 节（R6 老校园等效验收）。
- 老校园从手写脚本迁移的逐段对照与已知差异：[LOOKDEV_VINTAGE_MIGRATION.md](LOOKDEV_VINTAGE_MIGRATION.md)。

## 贴图投影与远近精度（F2）

套件构件的 UV 密度不一致（墙、台阶、门廊约 0.6，窗、路灯约 1.0），同一张石材贴上去会忽大忽小。带贴图的材质可以用 `projection` 绕开 UV：

| `projection` | 用在哪 | 行为 |
| --- | --- | --- |
| `uv`（默认） | 贴图按 UV 画好的资产 | 和以前一样 |
| `box` | 石、木、灰泥、瓦、树皮 | 按贴图的 `real_world_tile_m` 用真实米制铺贴；每个物体错开一段，重复构件的污渍不会一样 |
| `world` | 道路、铺地、草地 | 同上，但用世界坐标，相邻路段拼接处连续；物体不要带旋转 |

- `variation`（0–1）：每个物体的明暗、色相、粗糙度微差，再加一层细颗粒。石材常用 0.5。
- **远近精度检查**：计划阶段会算出每种材质离镜头最近处需要多少 px/m，低于一像素一纹素就报 `texture_soft`，并给出建议的平铺尺寸。近处用小平铺保清晰，远处用大平铺减少重复。贴图还没生成时按 1024 px 估算。
- 同一个槽位要用不同材质时，用 `assign` 按资产分开，例如 `hill_paifang` 的 `SLOT_STONE_DRESSED` 用雕刻花岗岩，`hill_wall` 的用挡土墙石。
- 清单 `textures[]` 新增 `variants`（候选张数）和 `style_ref`（颜色与做旧程度参考哪张图），`gen-jobs` 会写进任务单。石缝、板缝已经建模的材质，要在 `description` 里写明"不画缝"。
