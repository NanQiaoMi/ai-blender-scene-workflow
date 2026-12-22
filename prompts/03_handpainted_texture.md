# 03 — 真实世界尺度无缝 PBR 反照率贴图模板（Physical Seamless Albedo v3）

用于 **Stage 4**，**必须传入材质风化板或主概念图作为风格锚点**。严格遵守 **PBR 反照率物理能量守恒（sRGB 30–240，无死黑阴影、无纯白过曝、无方向性太阳投影）** 与 **真实米制物理尺度**。

---

## 模板 A：无缝平铺物理反照率贴图（Seamless Tileable Albedo — 用于 `box_seamless` / `uv_pbr`）

适用对象：清水红砖、水刷石、老灰泥墙、绿油漆墙裙、水磨石地面、磨损木地板、风化水泥地、粘土瓦片、铁艺漆面、树皮。

```text
Using the attached material board / concept image strictly as the color-palette, era patina, and brushwork anchor, generate a flat, top-down, SEAMLESSLY TILEABLE 2D PBR albedo texture map for: {material_name} ({material_description}).

Physical PBR & Tiling Rules (CRITICAL):
- Strictly orthographic flat 2D surface filling 100% of the square frame edge-to-edge (zero borders, zero perspective tilt, zero vignette).
- Seamlessly tileable on all 4 edges (left-to-right and top-to-bottom) with balanced organic frequency and zero obvious repeating hotspots.
- PURE DIFFUSE ALBEDO ONLY: flat, even, shadowless 360-degree studio diffuse illumination — NO directional cast shadows, NO ambient occlusion black blobs, NO glossy specular highlights baked into the image.
- Calibrated real-world PBR luminance bounds (equivalent to sRGB 30..240): avoid crushed 0 pure black crevices and avoid blown 255 pure white highlights so Cycles path tracing preserves energy conservation.
- Rich micro-detail for Bump/Normal/Roughness derivation: tactile paint flecks, wood fibers, aggregate chips, pits, or patina grain. Draw mortar joints, plank gaps or tile outlines ONLY if the material description asks for them; otherwise they are modelled in 3D and must not appear.
- Exact real-world physical patch represented by one tile: {tile_size_m} meters x {tile_size_m} meters.
```

---

## 模板 B：薄纱 / 织物微孔半透贴图（Sheer Fabric / Cotton Weave — 用于 `sheer_fabric`）

适用对象：窗帘薄纱、亚麻棉布、旗帜布料、床单衣物。

```text
Using the attached concept image as the color and era fabric anchor, generate a flat, seamlessly tileable, macro orthographic albedo texture of {material_name} ({material_description}).

Rules:
- Crisp woven textile thread grid with subtle natural slub variations and soft warm-ivory off-white threads (never clipped 255 white — stay within sRGB 195..235 so backlit translucency does not clip in Cycles).
- Even shadowless flat illumination, zero folds or perspective wrinkles (3D folds are modeled in geometry).
- Real-world patch size: {tile_size_m} meters x {tile_size_m} meters.
```
