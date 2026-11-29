# 02 — 局部结构特写拆解模板（Detail Closeup）

仅用于 **Hero 核心大件** 中结构复杂、在全景里看不清细节的局部区域（如雕花门框、屋檐斗拱、机械锁扣、提灯骨架等）。同样必须传入原概念图或孤立图调用 `gpt-image` Image Edit。

## Prompt 模板

```text
Using the attached reference image, render a close-up 3D modeling detail study focused strictly on the {detail_region} of {asset_name} ({detail_description}).

Requirements:
- Show two clean panels side by side on a solid light-gray background (#EAEAEA):
  [Left panel]: Detailed untextured matte light-gray clay render showing exact geometric layers, bevel thickness, joints, and relief depth.
  [Right panel]: Matching hand-painted color & surface wear view faithful to the original scene brushwork.
- Crisp neutral studio lighting, sharp focus across the whole detail area, zero depth-of-field blur, no text annotations or callout lines.
```
