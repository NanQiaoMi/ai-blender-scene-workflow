# 00 — 环境分析与主概念图生成模板（Master Concept v3）

用于 **Stage 0**（当起点是一句话想法而非现成参考图时），调用 `gpt-image` 生成一张**兼具电影级物理光影、真实建筑构造深度与高 3D 可拆解性**的主场景概念图。

> 关键原则：为了让后续完美还原为精细 3D 资产与真实物理光影，主概念图必须展示清晰的 **大-中-小形体阶梯、真实窗洞/檐口进深、自然风化层次以及合理的透视构图**，避免极端鱼眼畸变或纯靠模糊糊弄细节。

## Prompt 模板（英文发送给 `gpt-image`）

```text
Create a highly detailed, physically grounded cinematic 3D film environment concept art of {scene_subject}.

Art Direction & Material Realism:
- {art_style} (e.g., Makoto Shinkai / Ghibli-inspired semi-realistic 3D animated cinema aesthetic, physically believable materials, subtle edge wear, micro-imperfections, realistic wood grain, weathered plaster, brick mortar depth, crisp specular/roughness separation, zero plastic look).
- Avoid flat unweathered blocks: include authentic architectural reveals (recessed window frames, sloped sills with drip edges, overhanging eaves with exposed rafters, plinths, and grounded wall-to-floor transitions).

Composition, Scale Hierarchy & Camera (3D-Modeling Friendly):
- {camera_framing} (e.g., 3/4 establishing view, natural 32mm-45mm cinema lens feel, clear foreground / midground / background depth planes).
- Strict Big-Medium-Small (70/20/10) detail hierarchy with logical lived-in prop clusters (vignettes) rather than empty floors or random clutter.
- Physically plausible 3D proportions and crisp readable silhouettes for every building, tree, and prop; no fisheye distortion, no motion blur, no text watermarks or UI borders.

Physical Lighting & Atmosphere:
- {time_of_day_and_weather}
- Real-world sun-to-sky irradiance ratio with clear key light direction, natural soft shadows, warm practical light pockets ({practical_lights}) contrasting against cool sky ambient bounce, subtle volumetric depth haze, and crisp optical clarity.

Key Architectural Zones, Structural Details & Story Props:
{key_elements_bullet_list}
```

## 占位符说明

| 占位符 | 填写示例 |
| --- | --- |
| `{scene_subject}` | a nostalgic 1980s Chinese hillside old school classroom overlooking a sycamore courtyard |
| `{art_style}` | Semi-realistic 3D animated film aesthetic with rich tactile PBR weathering and crisp brushwork |
| `{camera_framing}` | three-quarter eye-level establishing shot, natural 35mm cinema lens, clear FG/MG/BG layers |
| `{time_of_day_and_weather}` | late golden hour low sun at 18 degrees casting warm diagonal rays, crisp autumn air |
| `{practical_lights}` | warm 2700K enamel pendant lamps and glowing wooden porch lanterns |
| `{key_elements_bullet_list}` | 逐条列出 L0 核心结构、中型家具构造、窗外 L1 过渡与故事聚落道具 |
