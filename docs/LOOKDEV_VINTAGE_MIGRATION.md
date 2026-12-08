# 老校园 lookdev 迁移对照表（P3b）

> 旧：`scenes/vintage_old_school/lookdev_and_render.py`（1880 行手写脚本）
> 新：通用入口 [tools/lookdev.py](../tools/lookdev.py) + [scenes/vintage_old_school/lookdev.json](../scenes/vintage_old_school/lookdev.json) + [scenes/vintage_old_school/lookdev_hooks.py](../scenes/vintage_old_school/lookdev_hooks.py)
> 旧脚本保留到本迁移在渲染机上验收通过（每镜分数差 ≤ 0.02、无空槽位）并合并后，再单独删除。用法见 [LOOKDEV.md](LOOKDEV.md)，渲染机验收步骤见 [RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 第 10 节（R6）。

## 1. 逐段对照

| 旧脚本 | 新位置 | 说明 |
|---|---|---|
| `REBUILD_ASSETS` + `_rebuild_upgraded_foliage()` | `lookdev.json` → `rebuild_assets`（77 个） | 总装前逐个跑 `build.py` 重存 `asset.blend`；`plan` 会检查每个 id 都是清单里的 `bpy_script` 资产 |
| `_assemble_campus()`：黑板 / 标语 / 地图 `y -= 0.055` | `scene_manifest.json` 三个资产的 `location_m` 直接减 0.055 | 摆放只认清单（AGENTS.md 单一真相源）；旧脚本同步删掉了这段，避免重复偏移 |
| `_assemble_campus()`：中间窗扇强制转 36° | 清单 `ovr_window_sash_open_mid.rotation_deg = [0, 0, 36]`，删掉该条的枢轴覆盖（P6c-1 起改为教室套件 `open_deg: 36` 的独立窗扇 `arch_casement_window_sash_open`） | 同上 |
| `_assemble_campus()` 其余（资产、实例、覆盖实例、相机） | 通用 `assemble_scene()` | 根节点名由 `<id>_ROOT` 变为 `<id>_root`；钩子不依赖根节点名 |
| `_manifest_uv()` / `_tex_stem()` | 计划解析：`texture` 的 `tile_size_m` → `1/tile`，否则 `uv_scale`；文件按 `tex_stem` 找 | 配置里每个贴图材质都写了 `texture` + `tex_stem` + `uv_scale`（兜底） |
| `_build_material_library()`：15 个 `SLOT_*` | `materials` 中 15 个 `SLOT_*` 条目（全部显式参数） | 窗帘的半透 / 透明、叶片的 `files`（反照率 + alpha）、玻璃都在配置里 |
| `_build_simple_pbr()` / `_add_translucency_to_material()` / `_add_physical_edge_bevel_and_weathering()` | 通用 `kind: textured / solid` + `bevel_m`、`grunge`、`translucency*`、`transparency*`、`emission*` | 34 个纯色点缀材质 = `family: custom` + 线性 `base_color` |
| `_build_fresnel_glass_material()` | `kind: glass`（`glass_tint`、`min_refl`、`max_refl`、`waviness`） | 2 个点缀玻璃 + `SLOT_GLASS_CLEAR` |
| `_build_tinted_sprig_foliage()` | `kind: foliage` + `tint` + `files` | 3 个物种色叶片 |
| `_build_decal_material()` | `decals` 段（23 条）→ 自动展开 `Decal_<前缀>` 材质 + 分配规则 | 按前缀长度升序排列，等效于旧的「最长前缀优先」 |
| `_build_spherical_globe_material()` | `kind: image_sphere`（`HeroDecal_VintageGlobeMap`） | |
| `_build_mountain_basin_material()` | 钩子 `build_HeroMat_MountainBasinRidges()`（`kind: hook`） | 节点树逐行照搬 |
| `_apply_hero_storytelling_overrides()`（约 630 行 if/elif） | `assign` 段（208 条规则） | 旧的 `len(slots) > n` 守卫 = `min_slots: n+1`；`"x" not in name` = `exclude`；树皮只补空槽 = `only_if_empty` |
| `NONE_SLOTS` 打印 | `lookdev_report.json` → `none_slots`（非空即报错） | |
| `_soften_exterior_silhouettes_and_scatter_weeds()`：倒角 | `bevel` 段（前缀 `ext_/env_/site_/yard_`、排除词、宽 0.016、2 段、32°） | |
| 同上：墙脚杂草 70 丛 | 钩子 `after_lookdev` → `_scatter_weeds()`（种子 1991，5 区 × 14） | |
| `_add_atmosphere_and_scatter()`：丁达尔体积盒、95 粒浮尘 | `atmosphere.volumes` / `atmosphere.motes`（种子 1988） | |
| 同上：140 片落叶 | 钩子 `_scatter_fallen_leaves()` | 与浮尘共用种子 1988，先空转 380 次随机数，位置与旧版一致 |
| `_setup_24fps_animation()` | 钩子 `after_lookdev` → `_setup_24fps_animation()` | 风扇、秋千关键帧不变 |
| `build_lighting_rig()` + `configure_cycles_and_compositor()` | `render.cycles`（参数原样）+ 清单 `lighting` | `diffuse_bounces: 8`、`save_master_blend: true` |
| 8 个白天镜头元组 | `render.shots`（输出名、分辨率、采样、`start_ev` 均与旧版相同） | `ONLY_CAMS` 环境变量 → `--cams` 参数 |
| `05_exposure_log.json` | `lookdev_report.json` → `exposure`（以输出文件名为键） | |
| 4 帧动画小样 `05_anim_f*.png` | 钩子 `after_mood(ctx, "day")` | 只在不加 `--cams` 时渲染，与旧版 `ONLY_CAMS` 行为一致 |
| `_add_practical_dusk_lamps()` | `atmosphere.lights`（5 盏，`moods: ["dusk"]`） | |
| 黄昏镜头（固定 −0.5 EV、1280×854、72 采样） | `render.shots` 中 `mood: dusk`、`exposure_ev: -0.5`、`apply_sun: false` | 旧版黄昏不套镜头太阳偏转，新配置用 `apply_sun: false` 保持一致 |

## 2. 已知差异（不算回归）

| 差异 | 影响 | 原因 / 处理 |
|---|---|---|
| 对联贴花 `window_couplet_decal.png` 未配置 | 对联仍为素纸，和旧版实际效果相同（旧版遇到缺图直接跳过） | 新执行器缺图会报错；贴图生成（需用户确认生图任务单）后在 `decals` 加回一条即可 |
| 吊扇叶片的枢轴覆盖（35°）现在生效 | 叶片初始角度与旧版略有不同 | 旧版实例化时忽略了枢轴覆盖，通用总装按清单执行 |
| 黄昏灯在所有氛围里都存在，白天隐藏 | 无（隐藏的灯不参与渲染） | 通用执行器按 `moods` 切换显示 |
| 倒角在氛围 / 散布之前执行 | 无（散布物体是空物体实例，不会被加倒角） | 通用执行顺序 |
| 旗杆贴花旧版的半透色 | 无（旧版该参数被反照率贴图连线覆盖，实际未生效） | 新配置不再写 |
| 根节点名 `<id>_ROOT` → `<id>_root` | 读取 `scene_master.blend` 的 `render_demo_clips.py` 按根节点名找烟囱塔和四棵主树 | 已改为两种名字都认；`blender_shot_probe.py` 本来就两种都认 |

## 3. 重新生成配置

`lookdev.json` 是从旧脚本逐条翻译后手工核对的，以后**直接编辑 JSON**即可。改完先在任何电脑上跑：

```bash
uv run python -m tools.lookdev plan scenes/vintage_old_school/scene_manifest.json --strict
```

应为 `errors=0 warnings=0`。
