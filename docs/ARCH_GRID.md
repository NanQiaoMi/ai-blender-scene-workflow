# Architectural Grid & Pipeline Contract (`ARCH_GRID.md`)

> 本文档锁定 **1980s–1990s 中国怀旧老校园（Vintage Chinese Old School）** 全 3D 可动画场景资产库的建筑模数网格、动画枢轴命名、材质槽位契约与仿真时间轴规范。所有 Zone 1–6 的独立资产脚本（`build.py`）与总装脚本（`assemble.py`）必须严格遵守本契约，确保跨模块无缝拼接与零穿模。

---

## 1. 建筑模数网格（Architectural Grid Contract）

所有尺寸均采用 **真实米制（meters）**，坐标系遵循 Blender 右手系（**+Z 向上**，资产默认正面朝向 **-Y**，几何原点归于 **底部中心 `(0, 0, 0)`**）。

| 参数键 (`arch_grid.*`) | 锁定值 | 说明 |
| --- | --- | --- |
| `bay_width_m` | `2.40 m` | 标准开间/柱网模数（教室通常为 3–4 开间，即 `7.20 m` / `9.60 m`） |
| `floor_height_m` | `3.60 m` | 标准层高（楼板顶面到上层楼板顶面） |
| `clear_ceiling_m` | `3.30 m` | 室内净高（楼板+梁厚 `0.30 m`） |
| `wall_thickness_m` | `0.24 m` | 标准中国“24 墙”（红砖+双面抹灰，单侧半厚 `0.12 m`） |
| `corridor_width_m` | `2.40 m` | 教学楼外廊/水磨石走廊净宽（与 1 个标准开间对齐） |
| `window_opening_m` | `1.80 × 1.80 m` | 标准钢窗/木窗洞口宽 × 高 |
| `window_sill_z_m` | `0.85 m` | 窗台高度（距本层室内完成面 `z = 0.0`） |
| `window_lintel_z_m` | `2.65 m` | 窗洞上沿高度（`0.85 + 1.80 = 2.65 m`） |

### 1.1 拼接与精度纪律
1. **模数对齐容差**：结构件（墙体、柱、窗框、走廊栏板、楼梯踏步）对接误差须 `<= 0.002 m`，禁止共面重叠导致 Cycles Z-Fighting。
2. **零 2D 背景卡（Zero 2D Backdrop Cards）**：远景树冠、围墙、远山/邻栋教学楼均须为全 3D 几何体（可配合 Alpha 镂空叶片簇与几何实例化），严禁使用单面贴图背景板。
3. **无头安全构建**：所有 `build.py` 必须优先使用 `bmesh` 构建网格并写入有效 UV 层，避免依赖视图上下文的 `bpy.ops.mesh.*` 操作。

---

## 2. 动画枢轴命名契约（`PIVOT_*`）

凡需支持角色交互、风吹或机械运动的组件，必须在独立资产 `.blend` 内创建 **Empty 枢轴对象**，置于精确旋转/滑动中心，作为对应活动子网格的父级，并在 `scene_manifest.json` 的 `assets[].rig_pivots` 中登记：

| 枢轴命名规范 | 典型用途 | 默认旋转/运动轴 |
| --- | --- | --- |
| `PIVOT_DOOR_HINGE` | 教室木门/后门合页 | 本地 `Z` 轴（`0°..105°`） |
| `PIVOT_WINDOW_SASH_L` / `PIVOT_WINDOW_SASH_R` | 老式双开木/钢窗扇 | 本地 `Z` 轴 |
| `PIVOT_WINDOW_TRANSOM` | 上亮子/翻窗 | 本地 `X` 轴 |
| `PIVOT_FAN_BLADES` | 教室老式吊扇叶轮 | 本地 `Z` 轴连续旋转 |
| `PIVOT_CLOCK_HOUR` / `PIVOT_CLOCK_MINUTE` | 教室挂钟时针/分针 | 本地 `Y` 轴 |
| `PIVOT_CURTAIN_PIN` | 窗帘顶轨挂钩/布料固定点 | 布料模拟 Pin Group 锚点 |
| `PIVOT_GATE_LEAF_L` / `PIVOT_GATE_LEAF_R` | 校园锻铁大门左右扇 | 本地 `Z` 轴 |
| `PIVOT_DRAWER_*` | 讲台/书桌抽屉 | 本地 `Y` 轴平移 |

- 命名正则：`^PIVOT_[A-Z0-9_]+$`。
- 枢轴对象 `empty_display_type = "ARROWS"`，尺度统一为 `(1.0, 1.0, 1.0)`。

---

## 3. 材质槽位命名契约（`SLOT_*`）

独立资产脚本只负责分配具备语义名称的占位材质槽位（`SLOT_*`），不硬编码最终贴图路径。总装阶段由 `blender_lib.scene_assembler.bind_material_library()` 按槽位名批量绑定共享的高精度手绘/PBR 材质库（自动忽略 Blender 复制产生的 `.001` 后缀）：

| 槽位名 | 适用表面 | 典型着色器类型 |
| --- | --- | --- |
| `SLOT_WALL_PLASTER` | 室内泛黄白灰墙面 | `uv_pbr` / `box_seamless` |
| `SLOT_DADO_GREEN` | 80–90 年代经典绿色墙裙（油漆/护墙板） | `uv_pbr` / `box_seamless` |
| `SLOT_WOOD_FLOOR` | 教室磨损木地板 | `uv_pbr` |
| `SLOT_TERRAZZO_FLOOR` | 走廊/楼梯水磨石地面 | `uv_pbr` / `box_seamless` |
| `SLOT_BRICK_RED` | 教学楼外立面清水红砖 | `uv_pbr` / `box_seamless` |
| `SLOT_STUCCO_EXTERIOR` | 外墙水刷石/抹灰 | `box_seamless` |
| `SLOT_WOOD_DESK` | 课桌椅、讲台、门窗老木料 | `uv_pbr` |
| `SLOT_CHALKBOARD` | 黑板漆面（含粉笔擦痕） | `ortho_project` / `uv_pbr` |
| `SLOT_GLASS_CLEAR` | 教室/走廊建筑薄玻璃（Cycles Shadow Ray 透光） | `thin_glass` |
| `SLOT_METAL_IRON` | 暖气片、窗框、锻铁校门、风扇罩 | `solid_pbr` / `uv_pbr` |
| `SLOT_FABRIC_CURTAIN` | 窗帘、红领巾、锦旗布料 | `uv_pbr` |
| `SLOT_FOLIAGE_LEAF` | 梧桐/槐树/樱花叶簇（Alpha 镂空 + 背光透射） | `alpha_foliage` |
| `SLOT_BARK_TREE` | 乔木树干与分枝 | `uv_pbr` / `box_seamless` |
| `SLOT_CONCRETE_AGED` | 操场水泥地、台阶、花坛压顶 | `box_seamless` |

- 命名正则：`^SLOT_[A-Z0-9_]+$`。

---

## 4. 动画帧率与仿真预卷规则（Animation & Simulation）

- **标准帧率**：统一锁定 **`24 fps`**（电影级运动节奏，与 Cycles 运动模糊 shutter `0.5` 配合）。
- **物理仿真预卷（Pre-roll）**：
  - 预卷区间：**`-40` 至 `0` 帧**（共 41 帧）。
  - 所有布料模拟（窗帘、旗帜）、柔性植物摆动与微尘漂浮须从 `-40` 帧启动，使初始静止状态在第 `0` 帧完全自然沉降，正式镜头自 **`1` 帧** 起算。
  - 必须使用固定随机种子（Deterministic Seed），保证多机位/多次渲染结果一致。

---

## 5. 六大空间分区规划（Zone 1–6）

1. **Zone 1 — Hero Classroom**：核心教室内部（墙裙、黑板、讲台、课桌椅、挂钟、吊扇、窗帘、文具杂物）。
2. **Zone 2 — Corridor & Stairwell**：外廊水磨石地面、栏杆、公告栏、教室门、楼梯间。
3. **Zone 3 — Exterior Facade & Roof**：红砖/水刷石外立面、窗套、雨棚、坡屋顶/女儿墙、排水管。
4. **Zone 4 — Courtyard / Gate / Playground**：锻铁校门、传达室、旗杆、篮球架/乒乓球台、花坛与矮墙。
5. **Zone 5 — Full-3D Hero Trees & Distant 3D Horizon**：全 3D 梧桐/槐树/樱花主树、灌木与远景 3D 校园轮廓建筑。
6. **Zone 6 — Multi-Camera / Lighting / Anim FX**：多机位导演镜头、Nishita 物理天空与四层布光、Mist 景深雾、微尘与风场仿真。
