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
| `rebuild_assets` | 总装前先重跑哪些资产的 `build.py` 并重存 `asset.blend`：`"none"`（默认）、`"stale"`（缺失或比 `build.py` 旧的）、`"all"` 或资产 id 列表（按顺序全部重建）（必须是清单里的 `bpy_script` 资产） |
| `materials` | 名字 → 规格。`SLOT_` 开头的会替换所有资产里的该槽位；其他名字是「点缀材质」，供 `assign` 使用。可写 `family`、`kind`、`texture`、`tex_stem`、`files`（直接指定 `albedo`/`normal`/`bump`/`roughness`/`alpha` 文件名，优先于主干查找）、颜色（`base_color`、`tint`、`translucency_tint`、`transparency_tint`）与各项数值 |
| `decals` | 贴花简写：每条展开成一个 `Decal_<match>` 材质 + 一条分配规则（默认第 0 个槽位，可加 `exclude`、`min_slots`） |
| `assign` | 按顺序执行、后者覆盖前者：`match` 是物体名前缀（资产物体名为 `<资产id>_<部件>`），用 `slot`（推荐）或 `index` 选槽位，可加 `exclude`（物体名包含其中任一词就跳过）、`min_slots`（原有槽位少于该数就跳过）、`only_if_empty` |
| `bevel` | 渲染时给硬边加倒角修改器。`width_m: "auto"` 取该资产在最近镜头下 1.5 px 对应的最小倒角（P1 屏幕预算），夹在 `[min_width_m, max_width_m]` |
| `atmosphere` | `volumes` 体积光盒、`motes` 浮尘、`lights` 额外灯（都可按 `moods` 只在白天/黄昏出现）、`instance_scatter_systems` |
| `render` | `cycles` 原样传给 `configure_cycles_and_compositor`；`shots` 列表（相机、输出名、分辨率、采样、起始/固定曝光、`mood`、`apply_sun`：默认套用镜头太阳偏转，`false` 时保持该氛围灯光装置的原太阳）；`save_master_blend` |
| `hooks` | 可选的场景 Python 模块，处理配置表达不了的事（如动画关键帧）。可定义 `after_assembly(ctx)`、`after_lookdev(ctx)`、`before_mood(ctx, mood)`、`after_mood(ctx, mood)`、`build_<名字>(ctx, spec)`。`ctx.rig` 是当前氛围的灯光装置，`ctx.report["exposure"]` 是已渲镜头的曝光记录 |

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

## 4. 执行顺序（Blender 端）

1. 按 `rebuild_assets` 重建资产；清空文件，`assemble_scene` 总装（资产、实例、覆盖实例、相机），实例化散布；钩子 `after_assembly`。
2. 逐个构建材质，绑定所有 `SLOT_*` 槽位（导入的占位材质被删除，库材质改回干净的槽位名）。
3. 依次执行 `assign` 规则（贴花也在其中），按**导入时**的槽位名匹配，不受第 2 步改名影响。
4. 倒角修改器：物体名的最长资产前缀，或向上找到的 `<资产id>_root` 父级，决定用哪个宽度。
5. 氛围（体积、浮尘、额外灯）；钩子 `after_lookdev`；报告仍为空的材质槽位。
6. 按 `day` → `dusk` 逐个氛围：重建灯光装置、钩子 `before_mood`、切换按氛围显示的物体；逐个镜头：应用镜头太阳偏转（`apply_sun`）、自动（或固定）曝光、渲染；该氛围镜头全部渲完后调用钩子 `after_mood`（例如老校园的 4 帧动画小样）。
7. 写 `lookdev_report.json`。

## 5. 相关文件

- [blender_lib/material_families.py](../blender_lib/material_families.py)：材质族默认值与槽位名关键字（P2 会把它扩成完整的材质族标准）。
- [blender_lib/lookdev_plan.py](../blender_lib/lookdev_plan.py)：纯 Python 计划解析与物体级规则（可单测）。
- [blender_lib/lookdev_runtime.py](../blender_lib/lookdev_runtime.py)：Blender 端执行器，只执行计划，不做任何解析。
- [tests/test_lookdev.py](../tests/test_lookdev.py)：计划、规则、命令行退出码。
- 渲染机验证：[RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 9 节（R5 冒烟）、第 10 节（R6 老校园等效验收）。
- 老校园从手写脚本迁移的逐段对照与已知差异：[LOOKDEV_VINTAGE_MIGRATION.md](LOOKDEV_VINTAGE_MIGRATION.md)。
