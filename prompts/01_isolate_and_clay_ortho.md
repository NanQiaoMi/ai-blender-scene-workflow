# 01 — 单物体去遮挡与粘土白模正/侧/顶三视图模板

用于 **Stage 2**，**必须将 `00_master_concept.png` 作为输入参考图调用 `gpt-image` Image Edit 接口**，严禁脱离原图凭空生成。

---

## 模板 A：单物体去遮挡孤立彩色图（Hero / Mid）

用于补全原图中被其他物体遮挡的结构与背面纹理细节，作为后续贴图和视觉基准。

```text
Using the attached scene concept image as the strict visual reference, isolate ONLY the single object: {asset_name} ({asset_description}).

Requirements:
- Keep the exact silhouette, proportions, design details, colors, and hand-painted brushwork from the reference scene.
- Reconstruct any parts that were occluded in the original scene in a physically consistent way.
- Present the single complete object centered on a clean solid neutral light-gray studio background (#E8E8E8) with a subtle contact shadow underneath.
- 3/4 hero viewing angle, full object visible with generous margin around all edges, no other scene props, no text, no labels.
```

---

## 模板 B：严格正交粘土白模三视图（Clay Orthographic Sheet — Hero 核心大件）

专门用于给 Agent 在 Blender 中精准量取长/宽/高比例、倒角厚度与结构凹凸。**去掉颜色与图案干扰，只保留纯几何体块！**

```text
Using the attached reference image, generate a professional 3D modeling reference sheet of ONLY the single object: {asset_name} ({asset_description}), rendered as an UNTEXTURED MATTE LIGHT-GRAY CLAY MODEL (3D sculpt clay maquette).

Layout & Projection Rules (CRITICAL):
- Clean horizontal 3-panel orthographic turnaround sheet on a pure uniform white background (#FFFFFF):
  [Left panel]: Exact FRONT orthographic view
  [Center panel]: Exact RIGHT SIDE orthographic view
  [Right panel]: Exact BACK (or TOP if specified: {third_view}) orthographic view
- STRICT ORTHOGRAPHIC PROJECTION with ZERO perspective foreshortening.
- All three views MUST share the exact same scale and align horizontally along the same invisible ground baseline and top height line.

Clay Material & Lighting:
- Uniform smooth matte light-gray clay material (#C8C8C8) across the entire object — NO colors, NO painted textures, NO wood grain prints, NO specular chrome glare.
- Soft neutral studio ambient occlusion lighting that clearly reveals bevels, recesses, panel seams, trims, and geometric depth.
- Strictly exclude all other objects, ground bases not belonging to this asset, text, arrows, dimensions, or watermarks.
```

---

## 模板 C：中景道具二合一白模板（Front + Side + 3/4 — Mid 配角）

节省一次 API 调用，单张图即可同时看到正交比例与立体体块。

```text
Using the attached reference image, create a clean 3D clay modeling sheet of ONLY {asset_name} ({asset_description}) in uniform matte light-gray untextured clay (#C8C8C8) on a pure white background (#FFFFFF).

Layout:
- Three clean views arranged side by side at identical scale and aligned ground plane:
  1) Strict orthographic FRONT view
  2) Strict orthographic SIDE view
  3) Clean 3/4 perspective clay view
- Soft studio ambient occlusion lighting revealing clear geometry, bevels, and thickness.
- No colors, no painted textures, no text labels, no other scene objects.
```
