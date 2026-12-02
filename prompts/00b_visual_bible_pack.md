# 00b — 全场景视觉圣经包模板（Visual Bible Pack — 10~14 张）

用于 **Stage 0**，**必须传入 `00_master_concept.png` 作为条件参考图调用 `gpt-image` Image Edit**。严禁只凭 1 张概念图就开建复杂环境；开工前必须一次性补全 **L0 核心 → L1 过渡 → L2 周边街区 → L3 360° 鸟瞰与远景 → 多时段光影脚本 → 材质风化板 → 道具风貌板**。

---

## 模板 A：多圈层空间机位延伸图（L0 / L1 / L2 / L3）

适用：`establishing` / `zone_angle`（如窗外走廊、外立面全景、庭院校门、周边街区生活区、高空鸟瞰总图）。

```text
Using the attached master concept art strictly as the architectural style, material patina, and lighting anchor, render a clear 3D-modeling-ready {zone_ring_label} view showing {zone_camera_subject}.

Architectural & Environmental Continuity:
- Maintain 100% consistent building materials, window reveal depths, roof tile profiles, color palette, and era-accurate proportions with the anchor image.
- Show complete 360-degree architectural enclosure: finished gables, rear facades, plinths, curbs, rain gutters, utility poles/wires, foliage clusters, and distant 3D tree-covered terrain ridges (zero empty void ground planes or flat 2D backdrop cutouts).
- Frame clearly with a natural {lens_mm}mm cinema lens, crisp architectural readability, zero people, zero text labels or watermarks.
```

---

## 模板 B：高空 3/4 鸟瞰总平面规划图（Aerial Siteplan — L3）

用于锁定全场景空间拓扑、道路衔接、屋顶朝向、四圈层边界与体量关系，直接指导 `scene_manifest.json` 坐标布局。

```text
Using the attached master concept art as the strict architectural style anchor, render a crisp high-angle 3/4 aerial establishing site-plan view covering the entire environment from core hero zone out to surrounding street context and 3D forested hills: {siteplan_layout_summary}.

Requirements:
- Every roof pitch direction, courtyard boundary, gate alignment, street intersection, tree placement, and surrounding neighborhood block must be unmistakably clear for 3D layout planning.
- Golden afternoon sunlight with readable shadows revealing ground elevation and building heights.
- Zero text annotations, zero arrows, zero people.
```

---

## 模板 C：多时段光影与曝光色彩脚本（Lighting & Color Script）

用于锁定 **蓝调暮色 / 逆光电影星芒 / 柔漫射** 等非默认时段的光比、暗部故事补光点位与冷暖对比。

```text
Using the attached master concept art as the exact 3D geometry and camera layout reference, re-light the EXACT same scene for {lighting_mood_name}: {lighting_mood_description}.

Physical Optical Rules:
- Preserve exact geometry, proportions, and surface materials while transforming only sky irradiance, sun angle, shadow contrast, and motivated practical fixtures ({practical_fixtures}).
- Maintain balanced highlight roll-off and rich shadow detail (no blown-out neon clipping, no crushed featureless black silhouettes).
- Cinematic 3D animated film color grading, zero people.
```

---

## 模板 D：2×3 材质与自然风化样本板（Material & Weathering Swatch Board）

用于为 Stage 4 贴图生成提供统一的风化尺度、反照率明度边界与凹凸质感锚点。

```text
Using the attached master concept art strictly as the brushwork, color palette, and era patina anchor, create a clean 2x3 studio material & weathering reference swatch board (six equal square flat swatches separated by thin dark dividers, zero text labels):
(1) {swatch_1}
(2) {swatch_2}
(3) {swatch_3}
(4) {swatch_4}
(5) {swatch_5}
(6) {swatch_6}

Technical Rules:
- Even shadowless diffuse studio lighting showing authentic physical roughness variation, subtle edge wear, micro-scratches, mortar recesses, and weather patina.
- Physically calibrated albedo luminance (no pure 0 black shadows baked in, no pure 255 blown white highlights).
```

---

## 模板 E：故事道具与生活装饰风格板（Storytelling Vignette & Prop Board）

用于对齐室内外细节小件的时代特征、真实尺度感与材质细节，指导 `vignettes[]` 细化拆分。

```text
Using the attached master concept art as the strict era, color, and material style anchor, render a clean organized studio showcase board of {prop_board_count} distinct lived-in storytelling props and architectural micro-details for {zone_name}:
{prop_board_list}

Requirements:
- Arrange items cleanly in well-spaced rows on a neutral light-gray studio background (#DCDCDC) with soft contact shadows.
- Show crisp construction details (rims, hinges, handles, fasteners, fabric folds, wear marks) so every small item can be modeled individually without guesswork.
- Zero text labels, zero arrows, zero overlapping props.
```
