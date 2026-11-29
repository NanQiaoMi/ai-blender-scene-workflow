# 03 — AI 手绘笔触贴图模板（无缝基底 & 正交贴花）

用于 **Stage 4**（AI 手绘贴图优先流），均建议传入 `00_master_concept.png` 作为风格锚点，确保全场景笔触颗粒、饱和度与色彩温度高度一致。

---

## 模板 A：无缝平铺手绘反照率贴图（Seamless Tileable Albedo — 用于 Box Projection）

适用对象：墙面灰泥、木板、瓦片、石砖地面、织物布料、金属漆面。

```text
Using the attached scene concept image strictly as the brushwork and color-palette reference, generate a flat, top-down, SEAMLESSLY TILEABLE hand-painted stylized texture map for: {material_name} ({material_description}).

Technical Texture Rules (CRITICAL):
- Strictly orthographic flat 2D albedo texture filling 100% of the square frame edge-to-edge (no borders, no frames, no vignette).
- Seamlessly tileable on both horizontal (left-to-right) and vertical (top-to-bottom) edges with no visible repeating seams or focal hotspots.
- EVEN, FLAT, SHADOWLESS DIFFUSE LIGHTING (pure albedo/base color): NO directional sun shadows, NO strong specular highlights, NO perspective tilt.
- Preserve rich hand-painted brushwork, subtle color variation, gentle wear, and tactile grain matching the reference art style.
- Real-world physical patch size represented: approximately {tile_size_m} meters x {tile_size_m} meters.
```

---

## 模板 B：正面正交彩绘/招牌/地毯贴图（Orthographic Decal — 用于 Project from View）

适用对象：店铺招牌、手绘海报、彩绘门板、花纹地毯、书架书脊正面。

```text
Using the attached scene concept image as the strict design and brushwork reference, render a strictly flat FRONT ORTHOGRAPHIC 2D graphic texture of: {decal_name} ({decal_description}).

Technical Rules:
- Zero perspective distortion, perfectly straightened rectangular alignment facing the camera straight-on.
- Flat even diffuse lighting without harsh cast shadows or glossy glare so it can be cleanly UV-projected onto a 3D mesh in Blender.
- Match the exact hand-painted colors, weathered edges, and brushstroke charm of the reference scene.
- Fill the frame cleanly (or isolate on a pure flat neutral background if non-rectangular).
```
