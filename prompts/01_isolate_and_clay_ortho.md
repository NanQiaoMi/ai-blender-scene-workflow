# 01 — 单物体去遮挡彩图与正/侧/背/3/4 粘土白模四视图模板（v3）

用于 **Stage 2**，**必须将主概念图或对应区域视觉圣经图作为输入参考图调用 `gpt-image` Image Edit 接口**，严禁脱离参考图凭空盲写。
在 v3 中，**100% 的 `hero` 与 `mid` 资产均须生成「孤立去遮挡彩图」+「严格粘土白模多视图」**，从源头彻底杜绝“一面建模、背面空白、结构粗糙”。

---

## 模板 A：单物体去遮挡孤立彩色图（Hero / Mid — `isolated_color`）

用于补全被遮挡面结构、真实材质分割（`SLOT_*`）、五金配饰与风化磨损分布。

```text
Using the attached scene concept image as the strict visual reference, isolate ONLY the single complete object: {asset_name} ({asset_description}).

Construction & Material Clarity Requirements:
- Keep the exact silhouette, proportions, architectural reveals, bevels, and tactile material patina from the reference scene.
- Reconstruct all occluded sides, back panels, underside supports, and hardware joints in a physically believable construction way.
- Clearly distinguish separate material zones (e.g., painted wood vs bare brass latch vs translucent glass pane vs aged plaster).
- Present the single complete object centered at a clean 3/4 hero angle on a solid neutral mid-light gray studio background (#E4E4E4) with generous margin, subtle contact shadow underneath, zero other scene props, zero text.
```

---

## 模板 B：严格 4 视角粘土白模转台板（Hero / Mid — `clay_ortho` / `clay_turnaround_4view`）

专门用于 Agent 在 Blender 中精准量取 **比例、窗洞/框体进深（Reveals）、倒角厚度、构造接缝、对称性与背面形态**。采用与 `blender_lib/clay_turntable.py` 完全对应的 **4 视图布局（Front | Right Side | Back/Top | 3/4）**，比对一目了然。

```text
Using the attached reference image, generate a precision 3D modeling turnaround reference sheet of ONLY the single object: {asset_name} ({asset_description}), rendered as an UNTEXTURED MATTE LIGHT-GRAY CLAY MODEL (3D sculpt clay maquette).

Layout & Projection Rules (CRITICAL):
- Clean 2x2 grid (or 4-panel horizontal strip) on a pure solid mid-gray background (#888888 or #E8E8E8) with crisp separation:
  [Panel 1]: Strict orthographic FRONT view (facing -Y)
  [Panel 2]: Strict orthographic RIGHT SIDE view (showing depth, reveals, overhangs, and profile)
  [Panel 3]: Strict orthographic {third_view} view (reconstructing rear panels, fasteners, and structural bracing)
  [Panel 4]: Clean 3/4 perspective clay maquette view showing full 3D volume
- ZERO perspective distortion on the orthographic views; all orthographic panels MUST share identical scale and aligned ground/top baselines.

Geometry & Clay Lighting Rules:
- Uniform smooth matte light-gray clay material (#C8C8C8) across ALL parts — NO color tints, NO painted wood grain, NO posters/text prints, NO shiny chrome glare.
- Soft studio ambient occlusion lighting that sharply reveals architectural reveals, shadow gaps, panel seams, chamfer bevels, hinges, brackets, and thickness.
- Strictly exclude other props, unrelated ground slabs, text annotations, arrows, or dimension lines.
```

---

## 模板 C：带可动枢轴提示的结构白模板（Articulated Asset — `PIVOT_*`）

适用：双开门、推拉/平开窗扇、吊扇、落地扇、秋千、闸门、带抽屉讲台等含 `rig_pivots` 资产。

```text
Using the attached reference image, create a clean 4-view matte light-gray clay modeling sheet (Front, Side, Back, 3/4) of ONLY {asset_name} ({asset_description}), clearly articulating its movable parts ({pivot_parts_summary}) slightly ajar/offset at natural resting angles so hinges, tracks, frames, and interior recesses are fully visible.

Requirements:
- Uniform matte clay (#C8C8C8), soft studio ambient occlusion, crisp bevels and joint clearances (2-4mm shadow gaps).
- No textures, no color, no text labels, no arrows.
```
