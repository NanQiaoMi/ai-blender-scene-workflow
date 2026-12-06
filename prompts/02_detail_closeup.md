# 02 — 局部构造与五金细节特写拆解模板（Detail Closeup v3）

用于 **Hero（及高精 Mid）** 资产的 `detail_regions[]` 局部特写。每个 Hero 资产推荐配置 **2～4 个特写区域**（例如：`window_reveal_and_sill` 窗洞进深与斜坡滴水台、`roof_eaves_and_gutter` 屋檐椽头与落水管、`door_hinge_and_latch` 门扇合页与锁扣、`plinth_grounding_and_steps` 建筑勒脚与台阶阴影缝），彻底消灭放大看穿帮的粗糙局部。

同样必须传入 `00_master_concept.png` 或该资产的 `isolated_color.png` 调用 `gpt-image` Image Edit。

## Prompt 模板

```text
Using the attached reference image, render a crisp macro close-up 3D modeling detail study focused strictly on the {detail_region} of {asset_name} ({detail_description}).

Requirements:
- Present two perfectly matched panels side by side on a solid light-gray studio background (#EAEAEA):
  [Left panel]: Detailed untextured matte light-gray clay render (#C8C8C8) revealing exact construction geometry — recessed reveals, 2-4mm shadow gaps, bevel chamfers, brackets, rivets, fasteners, overlap thickness, and joinery tolerances.
  [Right panel]: Matching physically accurate color, roughness separation, and directional weathering view (micro-scratches, edge wear, crevice grime, subtle moisture streaks) faithful to the reference scene.
- Sharp focus edge-to-edge across the entire detail area, zero depth-of-field blur, zero text annotations or callout lines.
```
