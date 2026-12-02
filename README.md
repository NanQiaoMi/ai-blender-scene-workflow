<div align="center">

# AI Blender Scene Workflow

**ChatGPT Image (`gpt-image` API) · AI Agent 模块化编程建模 · Blender 4/5 & Blender-MCP 端到端 3D 场景生产工作流**

[![CI](https://github.com/NanQiaoMi/ai-blender-scene-workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/NanQiaoMi/ai-blender-scene-workflow/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Blender](https://img.shields.io/badge/Blender-4.x%20%7C%205.x-F5792A?logo=blender&logoColor=white)
![Renderer](https://img.shields.io/badge/Cycles-OPTIX%20%2F%20CUDA%20%2B%20AgX-0F766E)
![Assets](https://img.shields.io/badge/Sample%20Town-112%20Assets%20%C2%B7%20143%20Instances-8B5CF6)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[核心成片演示](#核心成片演示) · [山城小镇扩建](#青山镇-180180-m-山城小镇扩建) · [摄影与逆光画廊](#精选摄影集与逆光电影感画廊) · [设计原理与系统架构](#设计原理与系统架构) · [完整接口参考](#完整接口参考) · [3 分钟快速上手](#3-分钟快速上手)

</div>

<p align="center">
  <img src="docs/showcase/town/07_town_grand_aerial.jpg" alt="青山镇 180×180 m 复古山城与红星小学全域航拍" width="100%" />
</p>

> **核心定位**：一套面向**大尺度风格化 / 半写实 3D 场景**的开源工程框架。通过 **“JSON 数据契约 + 参考图条件拆解 + 一物一脚本模块化 `bmesh` 建模 + EEVEE 粘土四视图自检闭环 + AI 手绘 PBR 贴图派生 + Cycles 四层布光与物理氛围渲染”**，让 AI Agent 从一句话灵感出发，稳定构建出 **零穿模、全 3D、可动画、可离线复现** 的电影级大场景。
>
> **旗舰示范场景《1980s 山城盆地 · 红星小学与青山镇》实绩**：占地 **`180 × 180 m`**，包含 **`112` 个独立 `.blend` 资产脚本**、**`143` 个零碰撞实例布局**、**`20` 张确定性中文年代看板贴花**，已输出 `9` 大主镜头、物理风吹动画序列、`16` 景精选摄影集与 `30` 景逆光电影感成片。

---

## 目录导航

- [核心成片演示](#核心成片演示)
- [青山镇 180×180 m 山城小镇扩建](#青山镇-180180-m-山城小镇扩建)
- [精选摄影集与逆光电影感画廊](#精选摄影集与逆光电影感画廊)
- [工作流 6 阶段与 8 轮演进实录](#工作流-6-阶段与-8-轮演进实录)
- [设计原理与系统架构](#设计原理与系统架构)
  - [为什么需要这套工作流？](#为什么需要这套工作流)
  - [四层解耦系统架构图](#四层解耦系统架构图)
  - [六阶段与四大闸门流水线](#六阶段与四大闸门流水线)
  - [五大核心工程机理](#五大核心工程机理)
- [完整接口参考](#完整接口参考)
  - [1. 环境变量配置（`.env`）](#1-环境变量配置env)
  - [2. 本地工具链 CLI（`tools/`）](#2-本地工具链-cli-tools)
  - [3. Blender 模块库 Python API（`blender_lib/`）](#3-blender-模块库-python-api-blender_lib)
  - [4. 独立资产脚本开发契约（`assets/<id>/build.py`）](#4-独立资产脚本开发契约-assetsidbuildpy)
  - [5. 场景清单 Schema、材质槽与枢轴契约](#5-场景清单-schema材质槽与枢轴契约)
  - [6. 示范场景批量渲染脚本 CLI](#6-示范场景批量渲染脚本-cli)
- [3 分钟快速上手](#3-分钟快速上手)
- [工程目录地图](#工程目录地图)
- [如何扩展一个全新场景](#如何扩展一个全新场景)
- [文档导航与开源协议](#文档导航与开源协议)

---

<a id="核心成片演示"></a>
## 核心成片演示（9 大主镜头 + 24fps 物理动态帧）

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

<a id="青山镇-180180-m-山城小镇扩建"></a>
## 青山镇 180×180 m 山城小镇扩建（6 大街区主体建筑与街景）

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

<a id="精选摄影集与逆光电影感画廊"></a>
## 精选摄影集与逆光电影感画廊

### 1.《复古校园山城精选摄影集》（16 景）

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

### 2.《复古校园山城逆光电影感 30 景》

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

<a id="工作流-6-阶段与-8-轮演进实录"></a>
## 工作流 6 阶段与 8 轮细节演进实录（17 张）

<details>
<summary><b>展开查看 Gate 1~4 对比验收集 & Batch 2~8 演进过程图（17 张）</b></summary>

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

<a id="设计原理与系统架构"></a>
## 设计原理与系统架构

### 为什么需要这套工作流？

传统 AI 辅助 Blender 建模常面临“直接生成整场 Python 代码”或“图生网格（Image-to-3D）直拼”导致的结构性崩坏。本工程将软件工程中的**契约驱动、模块化构建与视觉单元测试**引入 3D 场景生产：

| 传统 AI 3D 常见痛点 | 本工作流的工程解法 | 核心落地模块 |
| --- | --- | --- |
| **比例失调 / 建筑漂浮穿模** | 强制真实米制 + `arch_grid` 模数网（`2.40 m` 开间 / `<= 0.002 m` 容差） + Gate 2 灰盒相机叠图对齐 | `schemas/scene_manifest.schema.json`、`blender_lib/scene_assembler.py`、`tools/compare_sheet.py` |
| **盲写脚本不看图 / 造型失真** | 每个独立物件先用参考图拆出纯灰粘土三视图，建模后必经 EEVEE 四视图粘土转台并排核验（Render-Compare-Refine） | `tools/image_gen.py`、`blender_lib/clay_turntable.py`、`tools/compare_sheet.py` |
| **手绘风格割裂 / UV 拉伸** | AI 手绘贴图优先三路映射（无缝三平面盒式投影 + 正交视角投影 + UV PBR）并由 Albedo 确定性派生凹凸/粗糙度/法线 | `tools/texture_maps.py`、`blender_lib/stylized_shader.py` |
| **大场景改一处崩全局** | “一物一脚本 + 一物一 `.blend` + `SLOT_*` 晚绑定”，非破坏性总装配合 Blender-MCP / Headless CLI 双轨执行 | `tools/manifest_tool.py`、`blender_lib/scene_assembler.py`、`blender_lib/lighting_env.py` |

<a id="四层解耦系统架构图"></a>
### 四层解耦系统架构图

系统按 **“契约与提示词层 → 本地自动化工具层 → Blender 引擎层 → 场景实例层”** 四层解耦，新增场景或切换底层图像模型 / Blender 大版本时互不污染：

```mermaid
flowchart LR
    subgraph Contract["1. 契约与提示词层"]
        M["scene_manifest.json (单一真相源)"]
        S["schemas/scene_manifest.schema.json (v1/v2 Schema)"]
        P["prompts/*.md (标准化拆解模板)"]
    end

    subgraph Tools["2. 本地自动化工具层 (tools/)"]
        IG["image_gen.py & batch_image_gen.py (SHA-256 缓存)"]
        TM["texture_maps.py (Albedo -> Bump/Roughness/Normal/Alpha)"]
        CS["compare_sheet.py (并排 / 半透明叠图 / 拼板)"]
        MT["manifest_tool.py (Schema 校验与脚本脚手架)"]
    end

    subgraph Blender["3. Blender 引擎兼容与着色层 (blender_lib/)"]
        CP["_compat.py (Blender 4/5 节点兼容)"]
        CT["clay_turntable.py (EEVEE 粘土四视图转台)"]
        SS["stylized_shader.py (Box / 正交 / AO / 薄玻璃 / 树叶)"]
        SA["scene_assembler.py (Collection 分层总装 & SLOT 绑定)"]
        LE["lighting_env.py (Nishita 天空 / 四层布光 / Cycles AgX)"]
    end

    subgraph Scene["4. 场景实例层 (scenes/&lt;scene&gt;/)"]
        R["refs/ (概念图 / 粘土三视图 / 手绘 PBR 贴图)"]
        A["assets/&lt;id&gt;/ (build.py + asset.blend)"]
        ASM["assemble.py & lookdev_and_render.py -> renders/"]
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
    CP -.适配.-> CT
    CP -.适配.-> SS
    CP -.适配.-> LE
    LE --> ASM
```

<a id="六阶段与四大闸门流水线"></a>
### 六阶段与四大人工把关闸门

```mermaid
flowchart TD
    S0["Stage 0: 概念灵感生成 & scene_manifest.json 建档"] --> G1{"Gate 1: 视觉圣经与资产清单锁定"}
    G1 --> S1["Stage 1: build_blockout 灰盒占位 & 多机位对齐"]
    S1 --> G2{"Gate 2: 透视叠图对比误差收敛"}
    G2 --> S2["Stage 2: gpt-image Edit 分级视觉拆解与贴图生成"]
    S2 --> S3["Stage 3: 独立 build.py 建模 + EEVEE 粘土四视图渲染"]
    S3 --> Loop{"视觉对比达标?"}
    Loop -->|未达标: 修订尺寸/倒角| S3
    Loop -->|通过| G3{"Gate 3: 分区白模整批验收"}
    G3 --> S4["Stage 4: 贴图派生 + SLOT_* 材质库统一着材"]
    S4 --> S5["Stage 5: 非破坏性总装 + 四层布光 + 物理仿真 + Cycles AgX 渲染"]
    S5 --> G4{"Gate 4: 成片终审与 QA 近景核验"}
```

<a id="五大核心工程机理"></a>
### 五大核心工程机理

1. **单一真相源（Single Source of Truth）与建筑模数契约（`arch_grid`）**
   - 每个场景仅由 `scene_manifest.json` 统管坐标、旋转、缩放、分档与材质槽，严格受 `schemas/scene_manifest.schema.json`（JSON Schema Draft 2020-12，支持 `1.0` / `2.0`）约束。
   - 统一 **真实米制（meters）**、右手系 **+Z 向上**、资产本地原点严格归于 **底部中心 `(0, 0, 0)`**、正面默认朝 **`-Y`**。大型建筑锁定 `2.40 m` 标准开间、`3.60 m` 层高、`0.24 m` 墙厚及 `<= 0.002 m` 拼接公差，杜绝 Z-Fighting，且严禁任何 2D 纸片背景卡。
2. **参考图条件拆解、分级成本控制与内容寻址缓存**
   - Stage 2 强制以 Gate 1 锁定的概念原图作为 `edit_image` 的条件参考图，防止各组件“自由发挥跑偏”；按 `tier` 分级拆解（`hero` 独立三视图+特写、`mid` 合并模板、`small` 道具板、`foliage` 走独立 3D 植物或开源库调色）。
   - `tools/image_gen.py` 基于 `(mode, prompt, model, size, quality, ref_images_sha256)` 计算确定性 SHA-256 哈希，同盘持久化 `.meta.json` 与 `.image_gen_log.jsonl`，已确认资产零重复扣费；遇到 `127.0.0.1` / `localhost` 中转端时自动注入 `DefaultHttpxClient(trust_env=False)` 绕过系统代理。
3. **无头 `bmesh` 建模与 EEVEE 粘土自检闭环（Render-Compare-Refine）**
   - 所有独立 `build.py` 优先使用 `bmesh` 构建几何并写入真实 UV，完全不依赖 GUI 视口选择状态（`bpy.ops.mesh.*`），保证既能通过 **Blender-MCP** 实时预览，又能通过 `--background` 离线一键批跑。
   - 建完即送入 `blender_lib/clay_turntable.py`，套用统一哑光灰粘土材质与自适应包围盒的三点棚拍光，快速渲染前/侧/背/顶/3/4 视图并与 AI 粘土参考图自动拼卡核验。
4. **AI 手绘贴图三路着色 + `SLOT_*` 延迟绑定 + Blender 4/5 节点兼容**
   - 通过 `tools/texture_maps.py` 从单张手绘 Albedo 自动计算低频柔和 `Bump`、反相 `Roughness`、Sobel 梯度 `Normal`、无缝四边交叉混合与色键 `Alpha Cutout`。
   - `blender_lib/stylized_shader.py` 提供三平面 `box_seamless`（墙体/石材无接缝包裹）、`ortho_project`（平面正交投影防字迹拉伸）、`uv_pbr`、`thin_glass`（Shadow Ray 透光玻璃）与 `alpha_foliage`（次表面透射叶片），全部自动叠加强化的 **ShaderNodeAmbientOcclusion 凹槽染色**。
   - 资产脚本只需给多边形分配语义槽名（如 `SLOT_BRICK_RED`），总装时由 `bind_material_library()` 按前缀忽略 `.001` 后缀批量绑定；底层由 `_compat.py` 屏蔽 Blender 4.x 与 5.x（如 `EEVEE_NEXT` / `Principled BSDF` Socket 改名 / 合成器 `Glare` 节点）的 API 破坏性差异。
5. **物理天空四层布光、`PIVOT_*` 运动枢轴与 `-40..0` 物理预卷**
   - `blender_lib/lighting_env.py` 按 **天光环境（Nishita Sky / World）→ 主太阳关键光 → 局部 2700K/冷色故事补光 → 轮廓背光** 四层构建光影层次，并挂载 Mist 景深雾、体积散射盒与 AgX 合成器微调。
   - 可动部件统一在 `.blend` 中建立 `PIVOT_*` `ARROWS` 空对象父级（如 `PIVOT_FAN_BLADES`、`PIVOT_DOOR_HINGE`）；动态布料与微风仿真统一锁定 **`24 fps`**，且从 **`-40..0` 帧预卷沉降**，保证正式镜头自第 `1` 帧起自然舒展。

---

<a id="完整接口参考"></a>
## 完整接口参考

<a id="1-环境变量配置env"></a>
### 1. 环境变量配置（`.env`）

复制 [`.env.example`](.env.example) 为 `.env`（`.gitignore` 已屏蔽真实 `.env`）。`tools.image_gen.load_config()` 默认启用 `load_dotenv(override=True)`，项目内 `.env` 优先级高于系统全局环境变量（设置 `IMAGE_GEN_IGNORE_DOTENV=1` 可跳过 `.env` 读取）：

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `OPENAI_API_KEY` | 无（必填） | OpenAI 或兼容协议的图像 API Key（禁止 `sk-replace-` / `your-` / `replace-` 占位前缀） |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | 接口根地址；若为环回地址（`localhost` / `127.0.0.1`），客户端自动禁用环境代理 |
| `OPENAI_IMAGE_MODEL` | `gpt-image-1` | 默认生图与修图模型 |
| `OPENAI_IMAGE_QUALITY` | `medium` | 默认生成画质：`low` / `medium` / `high` / `auto` |
| `BLENDER_MCP_HOST` | `127.0.0.1` | Blender-MCP 监听主机 |
| `BLENDER_MCP_PORT` | `9876` | Blender-MCP 监听端口 |
| `BLENDER_EXECUTABLE` | — | 本地 Blender 4.x / 5.x 可执行文件路径，用于 `--background` 离线复现 |

---

<a id="2-本地工具链-cli-tools"></a>
### 2. 本地工具链 CLI（`tools/`）

均支持通过 `uv run python -m tools.<module> ...` 直接调用：

#### 2.1 `tools.manifest_tool` — 场景清单校验、脚手架生成与规模估算

```powershell
uv run python -m tools.manifest_tool validate <manifest.json> [--schema <custom_schema.json>]
uv run python -m tools.manifest_tool scaffold <manifest.json> [--overwrite]
uv run python -m tools.manifest_tool summary  <manifest.json>
```

| 子命令 | 核心作用 |
| --- | --- |
| `validate` | 对照 JSON Schema 校验必填字段，同时执行语义检查（`assets[].id` 唯一性、`dimensions_m`/`transform.scale` 正数约束、`instances`/`override_instances`/`scatter_systems` 引用完整性） |
| `scaffold` | 按 `scene_manifest.json` 自动创建 `refs/`、`textures/`、`renders/`、`assets/<id>/` 目录与标准 `build.py` / `assemble.py` 骨架 |
| `summary` | 输出各 `tier` / `source` / `status` 分布统计、总实例数以及预估 `gpt-image` API 调用次数 |

#### 2.2 `tools.image_gen` & `tools.batch_image_gen` — 图像生成、条件拆解与并发批处理

```powershell
# 文生主概念图
uv run python -m tools.image_gen generate (--prompt "..." | --prompt-file prompt.txt) `
  --out scenes/<scene>/refs/00_master_concept.png [--size 1536x1024] [--quality high] [--model gpt-image-1] [--force]

# 基于参考图执行单物体去遮挡 / 三视图 / 局部特写条件编辑（可传多张 --ref）
uv run python -m tools.image_gen edit (--prompt "..." | --prompt-file prompt.txt) `
  --ref scenes/<scene>/refs/00_master_concept.png [more_refs.png ...] `
  --out scenes/<scene>/refs/<out>.png [--size 1024x1024] [--quality medium] [--force]

# 多线程并发批跑 JSON 任务表（自动复用 SHA-256 缓存）
uv run python -m tools.batch_image_gen run <jobs.json> [--workers 2] [--quality high] [--model gpt-image-1] [--force]
```

`<jobs.json>` 任务列表格式支持数组或 `{"jobs": [...]}`：
```json
{
  "jobs": [
    {
      "id": "desk_clay_ortho",
      "mode": "edit",
      "prompt": "Orthographic 3-view matte gray clay turnaround sheet...",
      "ref_images": ["00_master_concept.png"],
      "out": "clay/furn_student_desk_double_ortho.png",
      "size": "1024x1024",
      "quality": "high"
    }
  ]
}
```

#### 2.3 `tools.texture_maps` — 手绘 PBR 贴图确定性派生

```powershell
uv run python -m tools.texture_maps derive <albedo.png> --out-dir <out_dir> `
  [--bump-strength 1.0] [--blur-radius 1.0] [--min-roughness 0.45] [--max-roughness 0.88] `
  [--make-seamless] [--seamless-border 0.12] `
  [--normal] [--normal-strength 2.0] [--normal-blur 0.5] [--normal-invert-y] `
  [--alpha-cutout] [--alpha-threshold 240.0] [--alpha-feather 12.0] [--alpha-erode-px 0]
```

> 若输入 `<stem>_albedo.png`，将按约定自动输出 `<stem>_bump.png`、`<stem>_roughness.png`，按需追加 `<stem>_albedo_seamless.png`、`<stem>_normal.png` 与 `<stem>_alpha.png`。

#### 2.4 `tools.compare_sheet` — 视觉验收对比卡合成

```powershell
# 左右并排对比卡（白模 vs 参考 / 成片 vs 概念图）
uv run python -m tools.compare_sheet side-by-side <left.png> <right.png> <out.png> [--left-label "Reference"] [--right-label "Blender Render"]

# 半透明叠图透视对齐验证（Gate 2 Blockout 核心工具）
uv run python -m tools.compare_sheet overlay <base.png> <overlay.png> <out.png> [--alpha 0.45] [--no-split] [--base-label "Master Concept"] [--overlay-label "Blender Blockout"]

# 多图 Contact Sheet 网格拼板
uv run python -m tools.compare_sheet grid <out.png> --images img1.png img2.png ... [--cols 2] [--labels "Shot A" "Shot B"]
```

---

<a id="3-blender-模块库-python-api-blender_lib"></a>
### 3. Blender 模块库 Python API（`blender_lib/`）

在 Blender 脚本或 Blender-MCP 会话中可直接 `import` 调用（全部函数支持 Blender 4.x / 5.x）：

| 模块 | 公开函数签名 | 核心用途 |
| --- | --- | --- |
| **`_compat.py`** | `srgb_to_linear(value)` / `hex_to_rgba(hex_color, alpha=1.0)` | sRGB 到 Blender 线性空间换算及 `#RRGGBB` 色彩解析 |
| | `ensure_node_tree(datablock)` / `find_node_by_type(node_tree, node_type)` / `get_socket(sockets, *candidate_names)` | 跨版本安全创建节点树、模糊匹配 Socket（如 Cycles/BSDF 改名兼容） |
| | `set_render_engine(scene, prefer="eevee")` / `set_view_transform_safe(scene, preferred=("AgX", "Filmic", "Standard"))` | 自动回退 `BLENDER_EEVEE_NEXT` / `BLENDER_EEVEE` 与 `AgX` |
| | `ensure_collection(name, parent=None)` / `compute_look_at_rotation_euler(location, target)` | 按名称幂等获取集合，计算相机 `-Z` 朝向目标点的欧拉角 |
| **`clay_turntable.py`** | `compute_turntable_camera_views(bbox_min, bbox_max, *, margin=1.35, include_top=False)` | 根据物体三维包围盒自动计算前/侧/背/顶/3/4 正交及透视测试机位 |
| | `create_clay_material(name="Clay_Verify_Mat", base_color_hex="#C8C8C8", roughness=0.78)` | 构建统一哑光粘土覆盖材质 |
| | `setup_clay_studio_lights(collection_name="_ClayStudio", *, bbox_min=None, bbox_max=None)` | 搭建随物体尺寸自适应强度的三点白模棚拍灯光 |
| | `render_asset_clay_views(objects, out_dir, *, resolution=(768, 768), views=("front", "side", "back", "three_quarter"), create_contact_grid=True)` | 无头渲染独立资产粘土多视图并自动生成 Contact Grid |
| **`stylized_shader.py`** | `build_box_projected_handpainted_material(name, albedo_path, *, bump_path=None, roughness_path=None, tile_size_m=1.0, box_blend=0.25, ao_tint_hex="#3A2D28", ao_strength=0.35, bump_strength=0.18, roughness_default=0.72)` | 三平面盒式无缝投影 + AO 凹槽加深 + Bump/Roughness 节点网络 |
| | `build_ortho_projected_material(name, albedo_path, *, bump_path=None, roughness_path=None, ao_tint_hex="#3A2D28", ao_strength=0.2, bump_strength=0.12, roughness_default=0.68)` / `apply_planar_front_uv(obj)` | 看板/海报/门窗正面零畸变投影映射与 UV 生成 |
| | `build_uv_handpainted_material(name, albedo_path, *, normal_path=None, bump_path=None, roughness_path=None, uv_scale=(1.0, 1.0), ...)` | 标准 UV 手绘 PBR 材质（支持法线+凹凸双通路及 AO 深度） |
| | `build_thin_glass_material(name, *, tint_hex="#DCE8E6", shadow_tint_hex="#F5FAF9", roughness=0.05, ior=1.45, reflection_blend=0.14)` | 建筑薄玻璃材质（对 Cycles `Is Shadow Ray` 自动透明以让阳光直透室内） |
| | `build_alpha_foliage_material(name, albedo_path, *, alpha_path=None, translucent_factor=0.35, ...)` / `apply_stylized_foliage_filter(material, ...)` | 镂空叶片次表面透光材质与写实绿植风格化统色节点 |
| | `assign_material(obj, material, *, replace_all=True)` | 安全赋予对象材质槽 |
| **`scene_assembler.py`** | `plan_assembly(manifest_path)` / `plan_instances(manifest_path)` / `resolve_asset_blend_path(scene_dir, asset_id)` | 纯 Python 解析清单总装顺序与实例化清单（可脱离 `bpy` 运行单测） |
| | `bind_material_library(materials_by_slot, objects=None)` / `normalize_slot_name(name)` | 忽略 `.001` 后缀，将所有资产 `SLOT_*` 占位槽位批量绑定到共享高精材质库 |
| | `build_blockout(manifest_path, *, clear_existing=True, render_path=None)` | 一键生成灰盒空间占位与主相机，按需出图用于 Gate 2 叠图校准 |
| | `assemble_scene(manifest_path, *, clear_existing=True, link=False, material_library=None)` | 按清单非破坏性总装所有 `.blend`、`instances`、`override_instances` 与 `scatter_systems`，并建全套 `cameras` |
| **`lighting_env.py`** | `setup_nishita_sky(sky_cfg, scene=None)` / `setup_world_sky(lighting_cfg, scene=None)` | 构建物理 Nishita 天空（太阳高度角、方位角、大气/尘埃/臭氧密度）或纯天光环境 |
| | `setup_four_layer_lighting(manifest, collection_name="05_Lights_Cam", scene=None, *, enable_rim_light=None)` | 落地主太阳光、区域补光、局部点光源与轮廓背光四层布光 |
| | `setup_atmosphere(manifest, *, bounds_m=(14.0, 14.0, 8.0), collection_name="06_Atmosphere")` | 添加受控体散射体积雾与微尘散射域 |
| | `enable_cycles_gpu(scene=None, *, preferred_backends=("OPTIX", "CUDA", "HIP", "ONEAPI"))` / `configure_cycles_and_compositor(scene=None, *, samples=96, glare_threshold=1.2, glare_strength=0.35, enable_gpu=True, enable_mist_pass=False, ...)` | 自动探测 OPTIX/CUDA GPU、配置 OpenImageDenoise、AgX 色彩管理、Mist 通道与合成器 Glare |

---

<a id="4-独立资产脚本开发契约-assetsidbuildpy"></a>
### 4. 独立资产脚本开发契约（`assets/<id>/build.py`）

所有自建 3D 物件须遵守“**一物一脚本 + 真实米制 + 底部中心原点 `(0, 0, 0)` + 正面朝 `-Y` + 无头 `bmesh` 构建**”契约：

```python
from pathlib import Path
import bmesh
import bpy

ASSET_ID = "my_custom_prop"
OUT_BLEND = Path(__file__).resolve().parent / "asset.blend"


def build() -> bpy.types.Object:
    """Build modular mesh with bottom-center at (0, 0, 0), facing -Y."""
    bm = bmesh.new()
    # 1) 使用 bmesh 构建几何（单位：米），赋予对应 material_index 与 UV
    # ...
    mesh = bpy.data.meshes.new(f"{ASSET_ID}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(ASSET_ID, mesh)
    bpy.context.scene.collection.objects.link(obj)
    # 2) 按顺序追加语义材质槽（如 SLOT_WOOD_DESK / SLOT_METAL_IRON）
    # 3) 如有活动子件，创建 Empty(empty_display_type="ARROWS") 命名为 PIVOT_* 作为父级
    return obj


if __name__ == "__main__":
    root = build()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
```

---

<a id="5-场景清单-schema材质槽与枢轴契约"></a>
### 5. 场景清单 Schema、材质槽与枢轴契约

#### 5.1 `scene_manifest.json` 核心结构（Schema `1.0` / `2.0`）

<details>
<summary><b>展开查看 <code>scene_manifest.json</code> 完整顶层字段与示例结构</b></summary>

```json
{
  "schema_version": "2.0",
  "scene_id": "vintage_old_school",
  "title": "1980s 山城盆地 · 红星小学与青山镇",
  "master_concept": "refs/00_master_concept.png",
  "arch_grid": {
    "bay_width_m": 2.4,
    "floor_height_m": 3.6,
    "clear_ceiling_m": 3.3,
    "wall_thickness_m": 0.24,
    "corridor_width_m": 2.4,
    "fps": 24,
    "preroll_start_frame": -40,
    "preroll_end_frame": 0
  },
  "style": {
    "art_direction": "Stylized-realistic nostalgic 1980s Chinese mountain school",
    "palette": ["#B84B35", "#DFCBB2", "#47694F", "#F2A950"],
    "texture_strategy": "handpainted_ai_first",
    "time_of_day": "golden_hour"
  },
  "camera": { "resolution": [1280, 854], "lens_mm": 35.0, "location_m": [2.0, -3.5, 1.4], "target_m": [-0.5, 3.8, 1.4] },
  "cameras": [ { "id": "Cam_01_ClassroomHero", "lens_mm": 32.0, "location_m": [2.0, -3.5, 1.4], "target_m": [-0.5, 3.8, 1.4], "is_main": true } ],
  "lighting": { "world_mood": "golden hour sun", "key_light": { "type": "SUN", "color_hex": "#FFB870", "energy": 3.0, "rotation_deg": [68.0, 0.0, 248.0] } },
  "assets": [
    {
      "id": "furn_student_desk_double",
      "name": "双人木质学生课桌",
      "tier": "hero",
      "collection": "02_Hero",
      "source": "bpy_script",
      "dimensions_m": { "width_x": 1.15, "depth_y": 0.45, "height_z": 0.76 },
      "transform": { "location_m": [0.0, 0.0, 0.0], "rotation_deg": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0] },
      "material_slots": ["SLOT_WOOD_DESK", "SLOT_METAL_IRON"],
      "rig_pivots": [{ "name": "PIVOT_DRAWER_L", "location_m": [-0.28, -0.22, 0.62], "axis": "Y" }],
      "status": "assembled"
    }
  ],
  "instances": [ { "id": "inst_desk_r2_c1", "asset_id": "furn_student_desk_double", "collection": "02_Hero", "transform": { "location_m": [-1.8, -1.5, 0.0], "rotation_deg": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0] } } ],
  "override_instances": [],
  "scatter_systems": []
}
```

</details>

#### 5.2 标准材质槽（`SLOT_*`）与动画枢轴（`PIVOT_*`）契约

| `SLOT_*` 材质槽名 | 典型着色通道与适用材质 | `PIVOT_*` 动画枢轴 | 默认运动轴 / 用途 |
| --- | --- | --- | --- |
| `SLOT_WALL_PLASTER` | 泛黄白灰墙面（`uv_pbr` / `box_seamless`） | `PIVOT_DOOR_HINGE` | 本地 `Z` 轴（`0°..105°` 开关门） |
| `SLOT_DADO_GREEN` | 80 年代绿色油漆墙裙 / 钢门框 | `PIVOT_WINDOW_SASH_L` / `R` | 本地 `Z` 轴（双开窗扇） |
| `SLOT_WOOD_FLOOR` / `SLOT_TERRAZZO_FLOOR` | 磨损木地板 / 水磨石长廊地面 | `PIVOT_WINDOW_TRANSOM` | 本地 `X` 轴（上亮子翻窗） |
| `SLOT_BRICK_RED` / `SLOT_STUCCO_EXTERIOR` | 清水红砖墙 / 水刷石柱廊 | `PIVOT_FAN_BLADES` | 本地 `Z` 轴（吊扇连续旋转） |
| `SLOT_WOOD_DESK` / `SLOT_CHALKBOARD` | 课桌讲台木料 / 粉笔黑板面 | `PIVOT_CLOCK_HOUR` / `MINUTE` | 本地 `Y` 轴（教室挂钟指针） |
| `SLOT_GLASS_CLEAR` | `thin_glass`（Cycles Shadow Ray 透光） | `PIVOT_CURTAIN_PIN` | 布料模拟顶轨锚点（纱帘/旗帜） |
| `SLOT_METAL_IRON` / `SLOT_CONCRETE_AGED` | 锻铁校门 / 暖气片 / 操场水泥压顶 | `PIVOT_GATE_LEAF_L` / `R` | 本地 `Z` 轴（校门双扇） |
| `SLOT_FABRIC_CURTAIN` / `SLOT_FOLIAGE_LEAF` / `SLOT_BARK_TREE` | 织物窗帘 / Alpha 次表面树叶 / 树皮 | `PIVOT_DRAWER_*` | 本地 `Y` 轴（抽屉推拉） |

---

<a id="6-示范场景批量渲染脚本-cli"></a>
### 6. 示范场景批量渲染脚本 CLI（`scenes/vintage_old_school/`）

将 `blender`（Blender 4.x / 5.x 可执行文件）加入系统 `PATH` 后，即可直接复现全部成果：

```powershell
# 1. 生成全部 20 张确定性年代看板与标牌贴花（Pillow）
uv run python scenes/vintage_old_school/gen_detail_decals.py

# 2. 全量构建并总装 112 项 .blend 资产、绑定材质库、保存 scene_master.blend 并渲染主镜头与 dusk 成图
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/lookdev_and_render.py

# 3. 批量导出 8 镜头 3 秒缓推动画序列帧（默认 72 帧 @ 1024x576, 28 samples）
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/render_demo_clips.py -- `
  --clips all --frames 72 --width 1024 --height 576 --samples 28 --out-dir scenes/vintage_old_school/renders/demo_frames

# 4. 批量渲染《精选摄影集》16 景（支持 --shots 1,3,5 或 1-6 与 --overwrite）
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/render_photo_portfolio.py -- `
  --shots all --width 1600 --height 1066 --samples 80 --out-dir scenes/vintage_old_school/renders/photo_portfolio

# 5. 批量渲染《逆光电影感 30 景》（支持独立日照角度/气溶胶/Glare 微调与断点续渲）
blender --background --factory-startup --python-exit-code 1 --python scenes/vintage_old_school/render_backlit_cinema30.py -- `
  --shots all --width 1600 --height 900 --samples 72 --out-dir scenes/vintage_old_school/renders/backlit_cinema30
```

---

<a id="3-分钟快速上手"></a>
## 3 分钟快速上手

### 1. 环境准备

- **Python 3.11+**（推荐使用 [`uv`](https://docs.astral.sh/uv/) 管理依赖与虚拟环境）
- **Blender 4.x / 5.x**（如需交互式实时观察建模，建议同步连接 **Blender-MCP**）
- **OpenAI 或兼容协议的 `gpt-image` API Key**（仅图像拆解阶段需要；离线建模、贴图派生与 Blender 渲染完全本地免费运行）

### 2. 安装依赖与配置环境变量

```powershell
git clone https://github.com/NanQiaoMi/ai-blender-scene-workflow.git
cd ai-blender-scene-workflow

Copy-Item .env.example .env
# 编辑 .env，填入你的 OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_IMAGE_MODEL

uv sync --extra dev
```

### 3. 运行本地质量门禁与测试（45 项单元与集成契约测试）

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

---

<a id="工程目录地图"></a>
## 工程目录地图

```text
├── README.md                          # 项目主文档、架构原理、接口手册与 82 图视觉画廊
├── LICENSE                            # MIT 开源协议
├── AGENTS.md                          # AI Agent 协作规范、常用命令与红线清单
├── pyproject.toml                     # Python 依赖（openai/pillow/numpy/jsonschema）、Ruff 与 Pytest 配置
├── .env.example                       # 环境变量脱敏模板
├── prompts/                           # 4 类标准化 gpt-image 拆解提示词模板
├── schemas/
│   └── scene_manifest.schema.json     # 场景单一真相源 JSON Schema (Draft 2020-12)
├── tools/                             # 纯 Python CLI 工具包（生图缓存 / 贴图派生 / 对比拼板 / 清单脚手架）
├── blender_lib/                       # Blender 模块库（4/5 兼容层 / 粘土转台 / 手绘着色器 / 总装 / 四层布光）
├── scenes/
│   ├── demo_cozy_corner/              # 最小端到端验证场景《暮色暖光街角小茶亭》
│   └── vintage_old_school/            # 旗舰山城小镇场景《1980s 红星小学与青山镇》（112 个独立 build.py）
├── docs/
│   ├── showcase/                      # README 网页优化 JPEG 画廊（82 张，13.94 MB）
│   ├── PRD.md                         # 需求定位与 MVP 范围定义
│   ├── ARCHITECTURE.md                # 四层解耦架构设计
│   ├── ARCH_GRID.md                   # v2 建筑模数网、PIVOT_* 与 SLOT_* 契约
│   ├── DECISIONS.md                   # 架构决策记录（ADR）
│   └── WORKFLOW_SOP.md                # 6 阶段端到端实操手册与 4 大闸门检查表
└── tests/                             # 45 项工具、Blender 模块契约与场景一致性测试
```

---

<a id="如何扩展一个全新场景"></a>
## 如何扩展一个全新场景

1. **编写清单**：在 `scenes/<your_scene>/scene_manifest.json` 写明风格、主相机、四层灯光与首批核心资产清单；
2. **校验并生成骨架**：运行 `uv run python -m tools.manifest_tool validate` 与 `scaffold` 自动生成各物件目录与 `build.py` 模板；
3. **Gate 1 概念与 Gate 2 灰盒对齐**：调用 `tools.image_gen generate` 生主概念图，在 Blender 调用 `blender_lib.scene_assembler.build_blockout()` 出灰盒，用 `tools.compare_sheet overlay` 叠图校准相机；
4. **Gate 3 单件白模闭环**：用 `tools.batch_image_gen` 批拆三视图，逐个完善 `assets/<id>/build.py` 并送入 `render_asset_clay_views()` 渲染四视图对比验收；
5. **Gate 4 手绘着材与四层布光**：调用 `tools.texture_maps derive` 派生 PBR 贴图，用 `assemble_scene()` + `bind_material_library()` + `lighting_env` 完成 Cycles AgX 终片渲染。

---

<a id="文档导航与开源协议"></a>
## 文档导航与开源协议

- 需求与范围定义：[docs/PRD.md](docs/PRD.md)
- 系统架构与模块边界：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- 建筑模数与 `SLOT_*` / `PIVOT_*` 契约：[docs/ARCH_GRID.md](docs/ARCH_GRID.md)
- 关键架构决策记录（ADR）：[docs/DECISIONS.md](docs/DECISIONS.md)
- 端到端实操 SOP 与闸门检查表：[docs/WORKFLOW_SOP.md](docs/WORKFLOW_SOP.md)
- `gpt-image` 拆解提示词模板库：[prompts/](prompts/)
- Agent 协作地图与红线：[AGENTS.md](AGENTS.md)

本项目基于 **[MIT License](LICENSE)** 开源，欢迎学习、复用与扩展。
