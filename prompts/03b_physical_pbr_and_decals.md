# 03b — 物理双面标牌贴花与植物 Alpha 镂空叶簇模板（Decals & Botanical Sprites）

本模板专门根治历史场景中 **「标牌留白边导致文字压扁」、「标牌背面空白或镜像」** 以及 **「树木呈现土豆球/圆锥块」** 两大顽疾。

---

## 模板 A：全出血正交标牌/黑板/挂图贴花（Full-Bleed Ortho Decal — `ortho_project` / `decal_double_sided`）

适用对象：校门牌匾、横幅标语、黑板报/粉笔痕迹、报刊亭招牌、商店门头、课堂挂图、钟面表盘（**表盘必须无指针，指针用独立 3D `PIVOT_*` 实体**）。

```text
Using the attached scene concept image as the strict era typography, color, and weathering anchor, render a strictly flat FRONT ORTHOGRAPHIC 2D graphic texture of: {decal_name} ({decal_description}).

CRITICAL Full-Bleed & UV Rules:
- FULL-BLEED EDGE-TO-EDGE: the sign board / paper / dial / slate background MUST fill 100% of the canvas right to all four edges with ZERO surrounding white borders, ZERO studio background margins, and ZERO perspective tilt.
- Flat even shadowless diffuse lighting with zero specular glare and physically realistic aged ink/paint luminance (sRGB 30..235).
- Any lettering/calligraphy must be crisp, properly spaced, upright, and un-mirrored (facing straight forward).
- Include subtle real-world surface wear (faded paint edges, wood/enamel grain, faint chalk dust) without obscuring legibility.
```

---

## 模板 B：纯白底植物 Alpha 镂空枝叶簇（Botanical Alpha-Cutout Sprig — `alpha_foliage`）

配合 `uv run python -m tools.texture_maps derive ... --alpha-cutout --normal` 一键提取干净 Alpha 蒙版与叶片法线，用于打造轻盈透光的真 3D 树冠与墙面爬山虎。

```text
Render a clean, flat, top-down orthographic botanical texture sprite of a single {species_name} twig/leaf sprig cluster ({foliage_description}) for 3D alpha-cutout foliage cards.

CRITICAL Cutout Rules:
- Center one natural woody twig bearing 10-16 overlapping, crisp-edged botanical leaves with distinct leaf veins, serrated/lobed silhouettes, and natural warm-green/olive/sun-kissed color variation.
- Place on a 100% pure uniform flat solid white (#FFFFFF) background with ZERO drop shadows, ZERO gray gradients, and generous clean white margin on all four edges so nothing touches the frame border.
- Flat even shadowless lighting so Cycles Translucent BSDF handles all real sunlight transmission in 3D.
- Zero text, zero watermarks.
```
