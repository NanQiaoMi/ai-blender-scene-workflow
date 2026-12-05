# AI Blender Scene Workflow

一套将 **ChatGPT Image (`gpt-image` API)**、**AI Agent 代码建模** 与 **Blender-MCP** 深度串联的**风格化/半写实 3D 场景端到端生产工作流**。

核心思想是**“先分析、再定构图占位、拆白模三视图逐件精建、再定制手绘贴图与四层光影还原”**，系统解决 AI 辅助 3D 场景中常见的“比例失调、画风割裂、细节崩坏、大场景越改越乱”四大痛点。

<p align="center">
  <img src="docs/showcase/town/07_town_grand_aerial.jpg" alt="青山镇 180×180 m 复古山城与红星小学全域航拍" width="100%" />
</p>

> **示范工程实绩 —《1980s 山城盆地 · 红星小学与青山镇》**：从一间复古教室起步，历经 10 轮精细迭代扩展至 **`180 × 180 m`** 山城盆地小镇，累计 **112 个独立 `.blend` 资产脚本**、**143 个零碰撞实例布局**、**20 张确定性年代看板贴花**、Cycles OPTIX + AgX 四层电影级布光（体积光丁达尔、室内外暖光补光、动态风吹旗帜与窗帘）。

### 最新实机渲染成果（v10 环境与世界观升级 · RTX 4060 Cycles 6 机位实拍）

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v10/01_compare_corridor_v9_vs_v10.jpg" alt="v9 vs v10 长街走廊与环境系统对比" width="100%" />
      <br /><sub><b>v9 → v10 环境与生态对比</b>：消灭秃坡灰泥墙、街尾撞山、控光黑影/蓝方块反射与封闭砖墙，升级青石上山阶梯牌坊、三层岩层山林、开放商铺断面与正向双面店招（<a href="#v10-三层山林地貌山脚石阶收口开放街景庭院与片场去穿帮演进v8--v9--v10">查看全部 10 张 v10 实拍</a>）</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/03_final_hero_v10.jpg" alt="v10 Cycles 主镜头实拍" width="100%" />
      <br /><sub><b>主镜头实拍（Cam 1 · v10）</b>：茶亭暖光主焦、窑变竹盖陶罐与邻铺《古書》窗景零退化延续</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/04_street_corridor_v10.jpg" alt="v10 贯通长街与山脚石阶实拍" width="100%" />
      <br /><sub><b>贯通长街实拍（Cam 2 · v10）</b>：街尾青石阶梯牌坊四盏暖灯迎宾、湿路面纯净倒影与层理杉林山坡</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v10/00_full_evolution_v1_to_v10.jpg" alt="v1 到 v10 完整八格迭代演进总览" width="100%" />
      <br /><sub><b>v1 → v10 历代演进轨迹总览</b>：从单亭基线到 PBR 重构、Raycast 投影烘焙、360° 街角、模块化街区、贯通森林十字街、配角双图集精雕到 v10 三层山林与山脚石阶全环境生态</sub>
    </td>
  </tr>
</table>

---

## 核心电影级成片演示（9 大主镜头 + 动态风吹连环帧）

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam01_classroom_golden.jpg" alt="黄金夕阳教室主镜头" width="100%" />
      <br /><sub><b>Cam 01 · 教室黄金夕阳</b>：夕阳斜射课桌椅、讲台地球仪、吊扇与纱帘透光</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam01_dusk_mood.jpg" alt="暮色冷暖对比教室" width="100%" />
      <br /><sub><b>Cam 01 · 暮色暗调氛围</b>：吊灯 2700K 暖光与窗外冷青暮色形成电影级冷暖反差</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam02_window_courtyard.jpg" alt="窗景望向校园庭院" width="100%" />
      <br /><sub><b>Cam 02 · 临窗望向庭院</b>：前景竹壳热水瓶与课桌，窗外红砖牌坊与梧桐绿荫</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam03_corridor_golden.jpg" alt="二层走廊与楼梯间" width="100%" />
      <br /><sub><b>Cam 03 · 走廊与水磨石楼梯</b>：釉面陶瓷洗手槽、消防箱、光荣榜与长廊斜阳</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam04_exterior_facade.jpg" alt="校园主立面" width="100%" />
      <br /><sub><b>Cam 04 · 教学楼正立面</b>：青瓦坡顶、红砖砌体、校门门廊与操场升旗台</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam05_courtyard_orbit.jpg" alt="校园操场全景" width="100%" />
      <br /><sub><b>Cam 05 · 校园操场全景</b>：篮球架、水泥乒乓球台、秋千架、车棚与红旗</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam06_neighborhood_street.jpg" alt="红星路老街透视" width="100%" />
      <br /><sub><b>Cam 06 · 红星路老街纵深</b>：阳光小卖部、老冰棍手推车、报刊亭、电线杆与远景水塔</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam07_county_basin_overview.jpg" alt="山城盆地高空鸟瞰" width="100%" />
      <br /><sub><b>Cam 07 · 青山镇盆地俯瞰</b>：错落红砖与米白家属楼、太阳能热水器与层峦秋林群山</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_cam08_street_details_closeup.jpg" alt="街头生活道具特写" width="100%" />
      <br /><sub><b>Cam 08 · 街头烟火气特写</b>：小卖部价目黑板、修车摊打气筒、煤炉茶壶与三轮货车</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/master/05_final_anim_strip.jpg" alt="24fps动态微风动画四连帧" width="100%" />
      <br /><sub><b>24fps 物理动态帧（F1→F120）</b>：红旗飘动、教室白纱帘曳动、推镜景深自然呼吸</sub>
    </td>
  </tr>
</table>

---

## 青山镇 `180×180 m` 小镇扩建成果（Batch 10 · 6 大新增核心建筑与街景）

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/town/01_town_supply_coop.jpg" alt="青山镇供销合作社综合大楼" width="100%" />
      <br /><sub><b>青山镇供销合作社</b>：二层红砖水刷石壁柱、木货架玻璃橱窗、五角星女儿墙与檐口暖灯</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/town/02_town_cinema_hall.jpg" alt="红星人民电影院" width="100%" />
      <br /><sub><b>红星人民电影院</b>：高跨映厅礼堂、霓虹红星雨棚招牌、木框电影海报窗与映前暖光</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/town/03_town_post_clinic.jpg" alt="青山镇邮电所与卫生院" width="100%" />
      <br /><sub><b>青山镇邮电所与镇卫生院</b>：绿漆邮政雨棚、圆柱邮筒、红十字门廊与二层挑台晾衣</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/town/04_town_shophouse.jpg" alt="临街二层骑楼商住老屋" width="100%" />
      <br /><sub><b>临街二层骑楼老屋</b>：老街面馆/裁缝理发双店面、街边方桌板凳、竹鸟笼与二层木阳台</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/town/05_town_bus_stop.jpg" alt="红星小学站公交候车亭" width="100%" />
      <br /><sub><b>红星小学站公交候车亭</b>：1路/3路手绘线路站牌、绿漆钢架雨棚、候车长椅与分类果皮箱</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/town/06_town_courtyard_compound.jpg" alt="传统四合小院砖木民居组团" width="100%" />
      <br /><sub><b>四合小院砖木民居组团</b>：红纸春联垂花门楼、青砖围墙、坡瓦厢房与院内庭院树影</sub>
    </td>
  </tr>
</table>

---

## 《复古校园山城精选摄影集》（多机位全场景 16 景）

<p align="center">
  <img src="docs/showcase/portfolio/00_Portfolio_16Shot_Contact_Sheet.jpg" alt="复古校园山城精选摄影集 16 景总览接触印相" width="100%" />
</p>

<details>
<summary><b>展开浏览全部 16 张精选单帧摄影作品</b>（点击展开 2 列高清大图）</summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/01_backlit_curtain_sunbeam_halo.jpg" width="100%" /><br /><sub><b>01</b> · 教室窗纱逆光光晕与丁达尔光束</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/02_backlit_sycamore_canopy_flare.jpg" width="100%" /><br /><sub><b>02</b> · 梧桐树冠逆光透射光斑</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/03_backlit_red_flag_sunset_rim.jpg" width="100%" /><br /><sub><b>03</b> · 落日逆光中的红旗金边轮廓</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/04_backlit_basketball_courtyard_halo.jpg" width="100%" /><br /><sub><b>04</b> · 篮球场黄昏逆光光晕</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/05_backlit_old_street_silhouettes.jpg" width="100%" /><br /><sub><b>05</b> · 红星路老街逆光剪影</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/06_classroom_lectern_globe_bokeh.jpg" width="100%" /><br /><sub><b>06</b> · 讲台、地球仪与粉笔盒浅景深虚化</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/07_classroom_blue_hour_twilight.jpg" width="100%" /><br /><sub><b>07</b> · 教室蓝调时刻冷暖对话</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/08_corridor_wash_trough_stairwell.jpg" width="100%" /><br /><sub><b>08</b> · 走廊瓷砖洗手池与楼梯转角光影</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/09_classroom_reverse_desks_fan.jpg" width="100%" /><br /><sub><b>09</b> · 教室反向机位课桌阵列与吊扇</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/10_tuck_shop_warm_counter_portrait.jpg" width="100%" /><br /><sub><b>10</b> · 阳光小卖部暖光橱窗与货柜</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/11_alley_house_porch_lantern_tea.jpg" width="100%" /><br /><sub><b>11</b> · 巷口砖木老屋廊灯茶座</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/12_newsstand_payphone_school_wall.jpg" width="100%" /><br /><sub><b>12</b> · 报刊亭、公用电话亭与红星小学围墙</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/13_apartment_balconies_solar_roof.jpg" width="100%" /><br /><sub><b>13</b> · 家属楼阳台晾衣与屋顶太阳能</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/14_aerial_campus_courtyard_birdseye.jpg" width="100%" /><br /><sub><b>14</b> · 校园红砖庭院俯拍全景</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/15_county_town_watertower_skyline.jpg" width="100%" /><br /><sub><b>15</b> · 山城水塔与转播塔天际线</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/portfolio/16_mountain_basin_golden_panorama.jpg" width="100%" /><br /><sub><b>16</b> · 群山环抱的金色盆地小镇全貌</sub></td>
  </tr>
</table>

</details>

---

## 《复古校园山城逆光电影感 30 景》

<p align="center">
  <img src="docs/showcase/backlit30/00_Backlit_Cinema_30Shot_Contact_Sheet.jpg" alt="复古校园山城逆光电影感 30 景总览印相表" width="100%" />
</p>

<details>
<summary><b>展开浏览全部 30 张逆光电影感单帧</b>（点击展开 2 列高清大图）</summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/01_classroom_textbook_godrays.jpg" width="100%" /><br /><sub><b>01</b> · 课本与丁达尔耶稣光</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/02_classroom_standing_fan_rim.jpg" width="100%" /><br /><sub><b>02</b> · 老式落地电扇逆光金边</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/03_classroom_globe_silhouette_flare.jpg" width="100%" /><br /><sub><b>03</b> · 地球仪剪影与炫光</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/04_corridor_window_long_shadows.jpg" width="100%" /><br /><sub><b>04</b> · 长廊方格窗长影投射</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/05_portico_steps_golden_exit.jpg" width="100%" /><br /><sub><b>05</b> · 教学楼门廊台阶出校背光</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/06_swings_chains_sunset_bokeh.jpg" width="100%" /><br /><sub><b>06</b> · 操场秋千铁链落日虚化</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/07_bicycle_shed_spokes_flare.jpg" width="100%" /><br /><sub><b>07</b> · 车棚二八大杠车轮辐条眩光</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/08_pingpong_table_golden_rim.jpg" width="100%" /><br /><sub><b>08</b> · 水泥乒乓球台落日亮边</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/09_courtyard_bench_fallen_leaves.jpg" width="100%" /><br /><sub><b>09</b> · 操场木长椅与秋日落叶</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/10_outdoor_faucet_sycamore_rays.jpg" width="100%" /><br /><sub><b>10</b> · 庭院水龙头台与梧桐透光</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/11_school_gate_front_sunburst.jpg" width="100%" /><br /><sub><b>11</b> · 红星小学铁艺校门星芒</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/12_red_flag_crimson_glow_telephoto.jpg" width="100%" /><br /><sub><b>12</b> · 长焦透亮迎风红旗</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/13_school_facade_roof_eaves_rim.jpg" width="100%" /><br /><sub><b>13</b> · 教学楼挑檐青瓦金边</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/14_north_wing_courtyard_trees_flare.jpg" width="100%" /><br /><sub><b>14</b> · 北翼教学楼树影眩光</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/15_guard_booth_lamppost_dusk_halo.jpg" width="100%" /><br /><sub><b>15</b> · 传达室小门亭与路灯光晕</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/16_popsicle_cart_umbrella_rim.jpg" width="100%" /><br /><sub><b>16</b> · 老冰棍手推车红白遮阳伞</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/17_cargo_tricycle_long_shadow.jpg" width="100%" /><br /><sub><b>17</b> · 平板三轮货车街头长影</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/18_tuck_shop_awning_backlight.jpg" width="100%" /><br /><sub><b>18</b> · 阳光小卖部条纹雨棚透光</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/19_newsstand_mailbox_golden_flare.jpg" width="100%" /><br /><sub><b>19</b> · 人民报刊亭与邮筒逆光</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/20_payphone_booth_sunset_glass.jpg" width="100%" /><br /><sub><b>20</b> · 公用电话亭玻璃夕阳反光</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/21_bicycle_repair_stall_backlit.jpg" width="100%" /><br /><sub><b>21</b> · 街角修车摊背光烟火气</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/22_east_alley_laundry_sunbeams.jpg" width="100%" /><br /><sub><b>22</b> · 东巷晾衣被单斜阳穿束</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/23_coal_stove_kettle_steam_rim.jpg" width="100%" /><br /><sub><b>23</b> · 蜂窝煤炉水壶余晖微烟</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/24_apartment_balconies_quilt_glow.jpg" width="100%" /><br /><sub><b>24</b> · 筒子楼阳台花棉被透暖光</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/25_west_street_canyon_wires_flare.jpg" width="100%" /><br /><sub><b>25</b> · 西街架空电线杆斜阳峡谷</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/26_rooftop_antennas_solar_sunset.jpg" width="100%" /><br /><sub><b>26</b> · 屋顶鱼骨天线与太阳能剪影</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/27_watertower_smokestack_backlit_steam.jpg" width="100%" /><br /><sub><b>27</b> · 县城水塔与红白烟囱背光</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/28_campus_aerial_golden_veil.jpg" width="100%" /><br /><sub><b>28</b> · 校园鸟瞰金色暮霭轻纱</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/29_street_aerial_sunset_corridor.jpg" width="100%" /><br /><sub><b>29</b> · 街道走廊落日通透感</sub></td>
    <td align="center" width="50%"><img src="docs/showcase/backlit30/30_mountain_basin_epic_sunset_finale.jpg" width="100%" /><br /><sub><b>30</b> · 青山盆地史诗夕阳终章</sub></td>
  </tr>
</table>

</details>

---

## 工作流 6 阶段、v4 游戏级 CG 引擎与同机位跨越对比

> 工作流现已全面升级至 **v4 游戏级 CG 建模与无限生图引擎**（[docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md) | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | [docs/WORKFLOW_SOP.md](docs/WORKFLOW_SOP.md)）：在 v3 专业工程基线之上，新增 **无限单视角 `gpt-image` 生图与 AI 图生 3D 多视角投影重烘**（`hero_projection` / `mesh_3d_adapter`）、**无头物理布料与刚体落位烘焙**（`physics_bake`）、**3D 交错瓦片/贴面藤蔓与 8GB 显存安全微置换**（`geonodes_craft`）、**Blender 5.1 `ShaderNodeRaycast` 屋檐遮挡/接触苔藓 + `HeightLerp` 雨后水洼 + `Interior Mapping` 视差窗**（`stylized_shader`）、**黑旗负补光/Alpha 树影 Gobo/IES/Halation/VFX 校色转台**（`lighting_env`），以及 **`asset_qa`（视锥对焦/米制 UV/BVH 贴地）+ `scene_qa --check-sharpness` + `compare_sheet roi-zoom` 6 宫格 2× 放大硬门禁**。

### 同机位 Benchmark 实测对比（`demo_cozy_corner` 基线 vs `demo_cozy_corner_v4` 次世代游戏 CG，RTX 4060 OPTIX）

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="scenes/demo_cozy_corner_v4/renders/06_compare_v1_vs_v4.png" alt="同机位 v1/v3 基线 vs v4 游戏级 CG 对比" width="100%" />
      <br /><sub><b>100% 同相机位 `[4.2, -5.0, 2.05]` 正面对比</b>：彻底根除旧版空洞蓝底、雪花白点、过曝白窗、低模土豆灌木与平整塑料屋顶</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="scenes/demo_cozy_corner_v4/renders/07_roi_2x_compare_v1_vs_v4.png" alt="6 宫格 2x 放大细节对比" width="100%" />
      <br /><sub><b>6 宫格 2× ROI 细节放大</b>：3D 交错陶瓦、布料烘焙暖帘、Interior Mapping 3D 视差茶室、水洼倒影与折叶树冠</sub>
    </td>
    <td align="center" width="50%">
      <img src="scenes/demo_cozy_corner_v4/renders/05_vfx_lookdev_calibration.png" alt="VFX 铬球/灰球/24色卡校色实拍" width="100%" />
      <br /><sub><b>VFX Lookdev 实体校色验证</b>：场景原生光照下嵌入铬球、18% 中灰球与 24 色卡板校验材质物理反射与色彩准确度</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看 v1 茶亭初版 Gate 1~4 全过程迭代实录（6 张）</b></summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v1/01_gate1_ref_overview_v1.jpg" width="100%" /><br /><sub><b>Gate 1 · 主概念与三视图圣经总览</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v1/02_gate2_blockout_v1.jpg" width="100%" /><br /><sub><b>Gate 2 · 茶亭空间白模占位</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v1/03_gate2_overlay_v1.jpg" width="100%" /><br /><sub><b>Gate 2 · 白模相机透视叠图对齐</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v1/04_gate3_clay_compare_v1.jpg" width="100%" /><br /><sub><b>Gate 3 · 粘土四视图工艺核验</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v1/05_final_cycles_v1.jpg" width="100%" /><br /><sub><b>Gate 4 · v1 初版 Cycles 成片基线</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v1/06_gate4_final_compare_v1.jpg" width="100%" /><br /><sub><b>Gate 4 · v1 概念与初版成片对照（暴露空背景/过曝白窗等问题）</b></sub></td>
  </tr>
</table>

</details>

### v5 内核加固与 AI-3D 多视角投影闭环演进（`v1 → v4 → v5`）

v5 针对工程化落地中的 7 个实战隐患完成内核加固（单层风化幂等去重、真实 `ShaderNodeDisplacement` + `SIMPLE` 微置换、视差窗三维盒采样与 `EXTEND` 钳位、弧面筒瓦/花瓦、多枝贴面攀缘藤、空场景工厂残留零泄漏门禁与透明/Gobo 一键预处理），并在 `demo_cozy_corner_v4` 中打通 **`ceramic_tea_jar_hero` AI-3D `.glb` 导入 → `mesh_normalize` 双通道 UV → `ShaderNodeRaycast` 多视角投影烘焙至 `BakeUV` → 实体成片落地** 完整闭环；成品对比图按 88% 优化 JPG 轻量化沉淀于 `docs/showcase/v5/`：

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v5/01_evolution_v1_v4_v5.jpg" alt="v1 到 v4 到 v5 同机位三代演进" width="100%" />
      <br /><sub><b>三代同机位演进（v1 基线 → v4 游戏级重构 → v5 投影烘焙与内核加固）</b>：新增雕凿花岗岩勒脚、弧面筒瓦屋檐、手写茶字 Indigo 麻布门帘、A 字手写茶单黑板与 AI-3D 多视角烘焙窑变陶罐</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v5/04_final_v5.jpg" alt="v5 最终成片渲染" width="100%" />
      <br /><sub><b>v5 Cycles + AgX 成片（RTX 4060 OPTIX）</b>：真实石板位移起伏、渐变暮色天光、和纸纤维暖灯与无灰尘点体积光</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v5/02_roi_2x_v4_vs_v5.jpg" alt="v4 vs v5 6宫格2x特写对比" width="100%" />
      <br /><sub><b>6 宫格 2× ROI 局部对比（v4 vs v5）</b>：屋檐筒瓦、茶字门帘/内景无拉伸视差窗、灯笼和纸纹理、陶罐与花岗岩基座细节对照</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v5/05_vfx_calib_v5.jpg" alt="v5 VFX Lookdev 校色球与24色卡" width="100%" />
      <br /><sub><b>v5 VFX 铬球/中灰球/24色卡实拍校色</b></sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v5/06_squint_v5.jpg" alt="v5 Squint 眯眼明度体检图" width="100%" />
      <br /><sub><b>v5 Squint 三联明度层阶与焦平面体检</b>：曝光/清晰度通过（`lap_var > 200`，过曝 `0.01%`）</sub>
    </td>
  </tr>
</table>

### v6 360° 电影级街角世界与五视角零穿帮演进（`v4 → v5 → v6`）

针对实拍多视角暴露的“悬空积木底座露蓝边、背景红砖平直抢戏、邻楼为光秃假盒子与平面白墙斜折痕”等环境短板，v6 新增通用世界搭建引擎 `blender_lib/env_worldbuilding.py`、透视暮色流云天空 `setup_twilight_cloud_sky()`、平直墙面 `35°` 锐边自动硬化及 `audit_environment_enclosure()` 全机位地平线门禁，并对 `demo_cozy_corner_v4` 完成 360° 街角世界重构：

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v6/01_evolution_v4_v5_v6.jpg" alt="v4 到 v5 到 v6 三代演进" width="100%" />
      <br /><sub><b>三代环境与工艺演进（v4 → v5 → v6）</b>：外接 64m 湿润沥青十字马路与斑马线、石基木院门退台砖墙、完整呈现 `TEA CORNER` A 字黑板茶单与密生多枝矮灌木</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v6/02_final_v6.jpg" alt="v6 主镜头 Cycles 成片" width="100%" />
      <br /><sub><b>v6 Cycles + AgX 主成片</b>：压暗退让的院墙衬托 2700K 茶亭暖光、深窗洞町屋、墙面攀缘藤、路缘湿润落叶与暮色流云天穹</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v6/03_multi_angle_zero_void_v6.jpg" alt="v6 四扩展机位零穿帮实拍拼图" width="100%" />
      <br /><sub><b>四扩展机位零穿帮实拍（左前3/4 · 正面特写 · 陶罐微距 · 高空鸟瞰）</b>：`audit_environment_enclosure` 全过，任意视角均零悬空蓝边</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v6/04_roi_2x_v5_vs_v6.jpg" alt="v5 vs v6 6宫格2x局部对比" width="100%" />
      <br /><sub><b>6 宫格 2× ROI 局部对比（v5 vs v6）</b>：消除招牌悬空吊杆、白墙斜折痕、菜单裁切、裸管灌木与背景抢戏砖墙</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v6/06_squint_v6.jpg" alt="v6 Squint 眯眼明度体检图" width="100%" />
      <br /><sub><b>v6 Squint 三联明度与曝光体检</b>：过曝 `0.014%`，焦平面 `lap_var=187.59`，前暖后冷层次清晰</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看 v6 全部 4 张独立多视角实拍原图</b></summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v6/07_angle_left_3q_v6.jpg" width="100%" /><br /><sub><b>v6 左前 3/4 街角透视</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v6/08_angle_front_low_v6.jpg" width="100%" /><br /><sub><b>v6 正面低机位仰拍</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v6/09_angle_hero_closeup_v6.jpg" width="100%" /><br /><sub><b>v6 陶罐/黑板/绿植前景特写</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v6/10_angle_high_birdseye_v6.jpg" width="100%" /><br /><sub><b>v6 高空鸟瞰街区与退台院墙</b></sub></td>
  </tr>
</table>

</details>

### v7 零精度断层大片街区 + 后山森林演进（`v5 → v6 → v7`）

针对 v6 在拉大景别后暴露的“远景大盒子、侧面光板墙、大地面空白死板与缺少自然地形”痛点，v7 同步上线三大可复用大场景引擎——`modular_arch_kit.py`（四面全细节 + `LOD0`/`LOD1` 共享网格实例化街区）、`terrain_biome.py`（平地-丘陵高度场地形 + 坡地挡土墙/地基裙边 + 群落森林）与 `street_dressing.py`（路灯/行道树池/贩卖机/单车/标线街道生态），配齐 `audit_large_scene_fidelity()` **四项反方块硬门禁**，在 8 GB 显存内稳定完成 5 机位“魔鬼照妖镜”实拍验收（45 栋建筑 43 份网格共 365 个场景实例，`collision_pairs = 0`，全 5 机位曝光与清晰度全绿通过）：

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v7/01_evolution_v5_v6_v7.jpg" alt="v5 到 v6 到 v7 三代同机位演进" width="100%" />
      <br /><sub><b>三代同机位演进（v5 → v6 → v7）</b>：从茶亭主体精雕，扩展到 360° 街角与多栋四面全细节町屋街区、距离分层空气透视</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v7/02_final_hero_v7.jpg" alt="v7 Cycles 主镜头成片" width="100%" />
      <br /><sub><b>v7 Cycles + AgX 主成片</b>：保留茶亭暖光主焦与工艺细节，背后可见错落 4 面街区与街头暖灯层阶</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v7/06_multi_angle_devil_grid_v7.jpg" alt="v7 四扩展机位魔鬼照妖镜拼图" width="100%" />
      <br /><sub><b>四扩展机位“魔鬼照妖镜”（长街纵深 · 72mm 长焦审细节 · 45° 高空全景 · 陶罐微距）</b>：中远景零火柴盒、零光板墙、零坡地悬空</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v7/04_midfar_telephoto_v7.jpg" alt="v7 72mm 长焦中远景细节特写" width="100%" />
      <br /><sub><b>72mm 长焦中远景特写</b>：真凹陷木格栅窗、斜撑阳台、空调外机、瓦脊老虎窗与坡地石砌挡土墙清晰可辨</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v7/05_aerial_district_hills_v7.jpg" alt="v7 高空 45 度大街区与山地森林全景" width="100%" />
      <br /><sub><b>45° 高空大街区与山地森林全景</b>：42 栋模块化街区实例（12 栋 LOD0 + 30 栋 LOD1）与 268 株群落植被平滑过渡至暮色丘陵</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看 v7 补充实拍（陶罐微距 & VFX Lookdev 校色帧）</b></summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v7/07_micro_detail_v7.jpg" width="100%" /><br /><sub><b>v7 Cam 5 · 陶罐竹盖与苔藓砖缝微距</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v7/08_vfx_calib_v7.jpg" width="100%" /><br /><sub><b>v7 VFX Lookdev 校色球与 24 色卡</b></sub></td>
  </tr>
</table>

</details>

### v8 电影级贯通十字街区、四类迥异建筑、分层松柏山林与蓝调暮色演进（`v6 → v7 → v8`）

针对 v7 大景别魔鬼排查暴露的“跨路人行道遮挡、散点空地、全区单调墙面与直白塑料窗、秃山帚树、树木穿墙及平直暖光压暗失衡”问题，v8 完成全链路重构：修复 `env_worldbuilding` 四向贯通主干道；在 `modular_arch_kit` 上线沿街地块排布 `plan_parcel_street_grid()` 与四类迥异风格（烧杉黑木町屋 / 红砖平顶女儿墙商铺 / 砖墙歇山院宅 / 米白灰泥木构旅馆），配齐角柱安全开窗、二楼落地阳台门、接地外挂空调与透光店招；以三阶山地噪波 + 三尺度凹凸 + 7 层针叶树与低分叉阔叶林打造 **723 株**零穿模植被群落；配合 `audit_v8_urban_integrity()` 新增三大城市/生态防穿模硬门禁（814 个场景实例、43 份共享网格、82,864 唯一面数，5 机位全绿通过）：

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v8/01_evolution_v6_v7_v8.jpg" alt="v6 到 v7 到 v8 三代同机位演进" width="100%" />
      <br /><sub><b>三代同机位演进（v6 → v7 → v8）</b>：茶亭主舞台保持精致暖光焦点，背后跃升为贯通十字路口、真实夜景蓝调暮色与多材质街景</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v8/02_final_hero_v8.jpg" alt="v8 Cycles 主镜头成片" width="100%" />
      <br /><sub><b>v8 Cycles + AgX 主成片</b>：冷冽暮色蓝调天光与暖调和纸灯笼/室内茶坊形成层次丰富的电影冷暖反差</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v8/06_multi_angle_devil_grid_v8.jpg" alt="v8 四扩展机位魔鬼照妖镜拼图" width="100%" />
      <br /><sub><b>四扩展机位“魔鬼照妖镜”</b>：贯通长街雨后反光、68mm 长焦四风格近景细节、45° 十字街区鸟瞰与茶罐长椅微距</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v8/03_street_corridor_v8.jpg" alt="v8 贯通十字长街走廊与森林山坡" width="100%" />
      <br /><sub><b>贯通十字长街与分层松柏后山</b>：南北/东西向主干道零阻断直通山脚，雨后水洼倒映路灯暖光，暮雾林冠连绵至山脊</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v8/04_midfar_telephoto_v8.jpg" alt="v8 68mm 长焦中远景建筑群细节" width="100%" />
      <br /><sub><b>68mm 长焦中远景细节</b>：红砖女儿墙商铺、烧杉黑木町屋与灰泥旅馆并立，逐窗窗帘光影、阳台落地门与外挂空调清晰可辨</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>展开查看 v8 补充实拍（陶罐微距 & VFX Lookdev 校色帧）</b></summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/v8/07_micro_detail_v8.jpg" width="100%" /><br /><sub><b>v8 Cam 5 · 陶罐竹盖与湿润地面微距</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/v8/08_vfx_calib_v8.jpg" width="100%" /><br /><sub><b>v8 VFX Lookdev 校色球与 24 色卡</b></sub></td>
  </tr>
</table>

</details>

### v9 非主角建筑群电影级精雕 + 6 室/4 款日式店招图集（`v7 → v8 → v9`）

针对长焦镜头下配角建筑暴露的“千窗一面、平滑坡屋面、灯箱白板、缺少悬臂支架/铜管/山墙木构与生活微道具”短板，v9 在坚守 8GB 显存安全线（全区 **814 个场景实例、43 份共享网格、105,394 唯一面数**）的同时完成工艺跃升：
- **建筑几何精雕（`modular_arch_kit`）**：新增一层护墙板线脚、宽屋背街单层偏厦退台、山墙露明木构梁架（横梁/束柱/斜撑/破风板）；限制阳台仅生于前/宽后立面并全量补齐 45° 承重斜撑；`LOD0` 坡顶升级为 **3D 纵向瓦垄、瓦当、鬼瓦与金属雨樋天沟**；平顶女儿墙商铺增加内圈护栏、楼梯间门、双空调主机+镀锌排风管与鱼骨电视天线；窗口增设独立小雨檐、雨户箱与窗台花箱；空调配 L 型钢架、百叶格栅与顺墙铜管；附着暖光门廊壁灯与巷道电表箱；
- **多室窗景 & 真实日式店招图集**：配置 3×2 **6 室暮色内景图集**（`district_rooms_atlas_v9.png`）与 2×2 **4 款日式灯箱图集**（`district_signboards_v9.png`：`珈琲` / `拉麺` / `古書` / `和菓子`），配合锻铁悬臂外框与 `audit_v9_arch_detail_fidelity()` 精细度门禁，6 机位全绿通过！

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v9/01_evolution_v7_v8_v9.jpg" alt="v7 到 v8 到 v9 三代同机位演进" width="100%" />
      <br /><sub><b>三代同机位演进（v7 → v8 → v9）</b>：茶亭主景一脉相承，背后配角建筑群逐代升级为四风格街区、多室窗景与真实日式招牌</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v9/02_telephoto_compare_v8_vs_v9.jpg" alt="v8 vs v9 68mm 长焦建筑细节对比" width="100%" />
      <br /><sub><b>同机位 68mm 长焦对比（v8 vs v9）</b>：左侧平滑屋面、重复茶坊窗与波浪灯箱白板，右侧跃升为 3D 瓦垄天沟、山墙木架、6 室异景窗与带字日式灯箱</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/03_final_hero_v9.jpg" alt="v9 Cycles 主镜头成片" width="100%" />
      <br /><sub><b>Cam 1 · v9 Cycles + AgX 主成片</b>：左上邻铺可见真实《古書》灯箱与窗景，与主角茶亭共同构建电影级夜色层次</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/04_street_corridor_v9.jpg" alt="v9 贯通十字长街走廊实拍" width="100%" />
      <br /><sub><b>Cam 2 · v9 贯通十字长街</b>：两侧《拉麺》《珈琲》店招、门廊壁灯与雨后地面倒影、远处松柏山林自然融为一体</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/05_midfar_telephoto_v9.jpg" alt="v9 68mm 长焦中远景细节实拍" width="100%" />
      <br /><sub><b>Cam 3 · 68mm 长焦中远景</b>：山墙露明木构、3D 瓦垄、偏厦退台与 6 室差异化透光窗景一览无余</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/06_arch_craft_closeup_v9.jpg" alt="v9 42mm 配角建筑群近景精雕特写" width="100%" />
      <br /><sub><b>Cam 6 · 42mm 配角建筑近景特写</b>：清晰可见《古書》铁艺框架灯箱、门廊壁灯、雨户箱、窗台花箱、倾斜小雨檐与屋顶天线</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/08_aerial_overview_v9.jpg" alt="v9 45度高空十字街区全景实拍" width="100%" />
      <br /><sub><b>Cam 4 · 45° 高空街区全景</b>：40 栋四面全细节建筑、平顶女儿墙护栏/双空调、砖砌院墙与外围杉林全景</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/09_micro_detail_v9.jpg" alt="v9 茶罐木椅地面苔藓微距实拍" width="100%" />
      <br /><sub><b>Cam 5 · 茶罐与长椅地面微距</b>：窑变釉陶罐、人字纹编织竹盖、风化木长椅榫卯与湿润青石砖缝质感</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/07_multi_angle_grid_v9.jpg" alt="v9 四扩展机位综合验收拼图" width="100%" />
      <br /><sub><b>v9 四视角实拍网格</b>：贯通长街雨夜、68mm 四风格细节、45° 鸟瞰及 42mm 街角商铺近景全部通过曝光与锐度质检</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v9/10_vfx_lookdev_calibration_v9.jpg" alt="v9 VFX Lookdev 灰球铬球与 Macbeth 色卡实拍校验" width="100%" />
      <br /><sub><b>VFX Lookdev 校色校验帧</b>：铬球、18% 中灰球与 24 色 Macbeth 色卡同场实拍验证 AgX 曝光与色温准确度</sub>
    </td>
  </tr>
</table>

### v10 三层山林地貌、山脚石阶收口、开放街景庭院与片场去穿帮演进（`v8 → v9 → v10`）

针对 v9 多角度审片暴露的山腰 ~58° 陡坡剃秃成光滑灰泥墙、34–47m 镇边空环、北向主街断头撞山、沿街封闭砖墙遮挡店面并吞掉路边家具、庭院空板、扫帚状行道树、黑旗/辅助面光在湿路面产生黑影矩形与蓝方块反射及双面招牌背面镜像问题，并经 2× 局部放大复核修正侧墙雨棚轴向、二层阳台对齐、锥形主干树、单调山脚石阶与鹅颈八边路灯，v10 完成系统级环境架构升级（**989 个场景实例、47 份共享网格、107,304 唯一面数、23 栋 LOD0 精雕建筑（最低 4,142 / 均 5,669.7 面），全 9 重 QA 门禁与 6 机位 Cycles 渲染 100% 全绿通过**）：
- **三层山地生态与山脚青石阶梯收口**：`plan_layered_hillside_biome()` 打通「镇边过渡带 + 68° 陡坡岩林 + 山顶密林」并深化陡坡嵌地，`build_biome_terrain_material()` 叠加水平岩层节理（`BANDS`）与 Box 投影地面/岩壁 PBR 贴图；`build_hillside_road_terminus()` 在北街尽头建起石砌挡土墙、18 级青石上山阶梯、木檐入口牌坊、4 盏木灯笼、弯道护栏与橘顶道路凸面镜；
- **开放沿街断面、庭院微生态与片场去穿帮**：沿街围墙后退至 `1.65m` 并敞开商铺正面、为住宅段开启木门洞；重做 S 形多级分叉有机行道树与三层亮灯贩卖机，并经 `populate_courtyard_dressing()` 为庭院补充花箱绿植、踏脚石、木箱与石灯；严格按面外法线右手法则映射双面招牌 UV（256 个灯箱面零镜像），并彻底消除黑旗阴影与辅助面光地面高光反射，接入 `audit_v10_environment_craft()` 四项环境硬门禁。

<table>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v10/01_compare_corridor_v9_vs_v10.jpg" alt="v9 vs v10 长街走廊与环境系统对比" width="100%" />
      <br /><sub><b>Cam 2 长街同机位对比（v9 vs v10）</b>：左图秃山灰墙、断头死路、右下黑影矩形与蓝方块反射，右图跃升为阶梯牌坊迎宾、层理密林护坡、纯净雨夜路面与开放街角商铺</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="100%" colspan="2">
      <img src="docs/showcase/v10/02_compare_aerial_v9_vs_v10.jpg" alt="v9 vs v10 45度高空全景与镇边过渡对比" width="100%" />
      <br /><sub><b>Cam 4 高空鸟瞰对比（v9 vs v10）</b>：彻底填平小镇外围 34–47m 空荡灰圈，院墙木门与庭院花箱踏脚石丰富街区层次</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/03_final_hero_v10.jpg" alt="v10 Cycles 主镜头成片" width="100%" />
      <br /><sub><b>Cam 1 · v10 Cycles + AgX 主成片</b>：茶亭主景光影、材质与微距工艺完美继承</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/04_street_corridor_v10.jpg" alt="v10 贯通十字长街走廊实拍" width="100%" />
      <br /><sub><b>Cam 2 · v10 贯通十字长街与上山阶梯</b>：路面反射纯净无穿帮，街尾暖灯石阶牌坊延伸纵深</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/05_midfar_telephoto_v10.jpg" alt="v10 68mm 长焦中远景细节" width="100%" />
      <br /><sub><b>Cam 3 · 68mm 长焦中远景</b>：右侧《拉麺》立式招牌双向正向可读，路灯悬臂伸向路面，背后现层理岩林</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/06_arch_craft_closeup_v10.jpg" alt="v10 42mm 配角商铺与有机行道树近景" width="100%" />
      <br /><sub><b>Cam 6 · 42mm 街角近景特写</b>：阳台玻璃门彻底消除白色灯光反射圆斑，右侧呈自然弯干多级分叉树冠</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/07_aerial_overview_v10.jpg" alt="v10 45度高空十字街区全景" width="100%" />
      <br /><sub><b>Cam 4 · 45° 高空街区全景</b>：镇边绿带与山坡杉林自然包络 40 栋全细节街区与开放庭院</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/08_micro_detail_v10.jpg" alt="v10 茶罐长椅地面微距" width="100%" />
      <br /><sub><b>Cam 5 · 茶罐与长椅微距</b>：窑变釉陶罐、编织竹盖与湿润青石砖细节零退化</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/10_multi_angle_grid_v10.jpg" alt="v10 四扩展机位综合验收网格" width="100%" />
      <br /><sub><b>v10 四视角实拍综合拼图</b>：长街阶梯 · 68mm 长焦 · 45° 鸟瞰 · 42mm 近景曝光/锐度全过</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/showcase/v10/09_vfx_lookdev_calibration_v10.jpg" alt="v10 VFX Lookdev 灰球铬球与 Macbeth 色卡实拍校验" width="100%" />
      <br /><sub><b>VFX Lookdev 校色校验帧</b>：铬球、18% 中灰球与 24 色卡同场验证场景曝光与冷暖平衡</sub>
    </td>
  </tr>
</table>

1. **Stage 0 — 四圈层环境分析与主控清单**：一句话生主概念图（或导入参考图）→ 输出结构化 v3 `scene_manifest.json` → `manifest_tool gen-jobs` 自动编译全部生图任务单 → **【闸门 1 确认】**
2. **Stage 1 — 空间白模占位与相机对齐**：在 Blender 里摆出极简灰盒与多机位相机，EEVEE 叠图对齐透视和比例 → **【闸门 2 确认】**
3. **Stage 2 — 「1+3」全覆盖视觉拆解**：先出 10–14 张视觉圣经，再批量拆出 100% Hero/Mid/近景 Small 独立彩图与粘土四视图、局部特写及贴图标牌 → **`scene_qa gate25`【闸门 2.5 硬门禁】**
4. **Stage 3 — 高工艺独立建模与 3D 体检闭环**：复用 `geo_primitives` / `env_details` 一物一脚本一 `.blend`，经 `asset_qa.audit_standalone_asset()`、[tier×材质细节预算](docs/DETAIL_BUDGET.md)（`blender_detail_audit.py` + `manifest_tool detail-budget`，拦截方块拼装/未倒角硬边/平板砖墙/低像素密度贴图）与 EEVEE 粘土四视图比对迭代 → **【闸门 3 分批验收】**
5. **Stage 4 — 反照率校准、五层物理风化与双图集着材**：`texture_maps --calibrate-albedo` 校准物理亮度（`sRGB 30–240`）并派生法线/粗糙度，应用 `stylized_shader` 五层风化、Fresnel 波纹玻璃、多室/店招双图集、有机扭曲岩层山地与正向双面标牌
6. **Stage 5 — 智能总装、大环境联动与 9 重 QA 终审**：自动重导过期资产 + 四风格街区/三层山林/开放街景联动 + Blender 5.1 天光与双阶暮色流云/光门/Light Linking/去穿帮黑旗 → **`asset_qa` 8 重 3D/环境门禁 + `scene_qa check-render --squint-out --check-sharpness` + 6 机位 & 2× ROI 复核【闸门 4 成片终审】**

<details>
<summary><b>展开查看工作流 Gate 1~4 对比验收集 & Batch 2~8 细节演进记录（17 张）</b></summary>

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/01_gate1_visual_bible.jpg" width="100%" /><br /><sub><b>Gate 1 · 视觉圣经多机位参考图</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/02_gate2_blockout_grid.jpg" width="100%" /><br /><sub><b>Gate 2 · 5 机位灰盒空间占位网格</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/03_gate2_hero_overlay.jpg" width="100%" /><br /><sub><b>Gate 2 · 灰盒透视与主概念叠图对齐</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/04_gate3_zone1_compare.jpg" width="100%" /><br /><sub><b>Gate 3 · Zone 1 教室白模四视图比对</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/05_gate3_zone2_compare.jpg" width="100%" /><br /><sub><b>Gate 3 · Zone 2 走廊白模四视图比对</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/06_gate3_zone3_compare.jpg" width="100%" /><br /><sub><b>Gate 3 · Zone 3 教学楼外观白模比对</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/07_gate3_zone45_compare.jpg" width="100%" /><br /><sub><b>Gate 3 · Zone 4/5 操场与街区白模比对</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/08_gate4_pbr_textures.jpg" width="100%" /><br /><sub><b>Gate 4 · 自主手绘 PBR 贴图库总览</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/09_gate4_hero_compare.jpg" width="100%" /><br /><sub><b>Gate 4 · 主镜头与初始概念成片对照</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/10_detail_batch2.jpg" width="100%" /><br /><sub><b>迭代 Batch 2 · 室内软装与门窗细化</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/11_detail_batch3.jpg" width="100%" /><br /><sub><b>迭代 Batch 3 · 操场器材与街角杂物加密</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/12_detail_batch4_town.jpg" width="100%" /><br /><sub><b>迭代 Batch 4 · 县城背景楼群实体化</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/13_detail_batch5_glass_forest.jpg" width="100%" /><br /><sub><b>迭代 Batch 5 · 物理反射玻璃与山林植物加密</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/14_detail_batch6_trees_shop.jpg" width="100%" /><br /><sub><b>迭代 Batch 6 · 树冠层级、小卖部与屋檐瓦片细化</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="docs/showcase/workflow/15_detail_batch7_props_light.jpg" width="100%" /><br /><sub><b>迭代 Batch 7 · 街头道具刻画与局部暖灯补光</b></sub></td>
    <td align="center" width="50%"><img src="docs/showcase/workflow/16_detail_batch8_houses.jpg" width="100%" /><br /><sub><b>迭代 Batch 8 · 暗部灯效平衡与民居丰富度提升</b></sub></td>
  </tr>
  <tr>
    <td align="center" width="100%" colspan="2"><img src="docs/showcase/workflow/17_demo_cozy_corner_final.jpg" width="55%" /><br /><sub><b>最小验证场景 ·《暮色暖光街角小茶亭》Cycles 端到端闭环成片</b></sub></td>
  </tr>
</table>

</details>

---

## 3 分钟快速上手

### 1. 环境准备

- Python 3.11+（推荐已安装 `uv`）
- Blender 4.x / 5.x + 已连接的 **Blender-MCP**（支持无头命令行 `--background` 与 GPU OPTIX/CUDA 加速）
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
uv run ruff format --check .
uv run pytest -v
```

### 4. 一键重建并渲染示范场景（Blender Cycles）

```powershell
# 暮色街角茶铺 + v10 十字街区与三层山林全环境（6 机位 + 9 重 QA 门禁）
& "D:\Blender 5.1\blender.exe" --background --factory-startup --python-exit-code 1 --python scenes/demo_cozy_corner_v4/assemble_and_render.py

# 青山镇 180×180 m 复古山城盆地
& "D:\Blender 5.1\blender.exe" --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/lookdev_and_render.py
```

## 文档导航

- **专业 3D 建模与物理光影工艺圣经**：[docs/MODELING_CRAFT_GUIDE.md](docs/MODELING_CRAFT_GUIDE.md)
- 需求与范围定义：[docs/PRD.md](docs/PRD.md)
- 系统架构与模块边界（v10）：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- 建筑模数与材质槽契约：[docs/ARCH_GRID.md](docs/ARCH_GRID.md)
- 关键架构决策记录（ADR-001 ~ ADR-019）：[docs/DECISIONS.md](docs/DECISIONS.md)
- 端到端实操 SOP 与闸门检查表（v10）：[docs/WORKFLOW_SOP.md](docs/WORKFLOW_SOP.md)
- `gpt-image` 7 套 v3 拆解提示词模板库：[prompts/](prompts/)
- Agent 协作地图与禁忌：[AGENTS.md](AGENTS.md)
