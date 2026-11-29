# 00 — 环境分析与主概念图生成模板（Master Concept）

用于 **Stage 0**（当起点是一句话想法而非现成参考图时），调用 `gpt-image` 生成一张**适合 3D 建模拆解**的高可读性主场景概念图。

> 关键原则：为了让后续容易还原为 3D，概念图必须避免极端鱼眼畸变、过度糊成一团的景深以及结构物理上不可能存在的透视错觉。

## Prompt 模板（英文发送给 `gpt-image`）

```text
Create a highly detailed stylized 3D diorama / storybook environment concept art of {scene_subject}.

Style & Brushwork:
- {art_style} (e.g., cozy hand-painted semi-realistic 3D animated film aesthetic, rich tactile brushwork, soft painterly wood, plaster, stone, and fabric textures, cohesive color harmony).

Composition & Camera (3D-Modeling Friendly):
- {camera_framing} (e.g., 3/4 establishing view, natural 35mm-50mm lens feel, clear ground plane, readable spatial depth with foreground, midground, and background layers).
- No extreme fisheye distortion, no heavy motion blur, no text watermarks or UI borders.
- Every major architectural piece and prop must have physically plausible 3D proportions and clear silhouettes so it can be modeled in Blender.

Lighting & Atmosphere:
- {time_of_day_and_weather}
- Clear primary key light direction casting soft readable shadows, warm vs. cool color contrast between ambient sky light and localized practical lights ({practical_lights}), gentle atmospheric depth haze and subtle dust motes.

Key Elements to Include Clearly:
{key_elements_bullet_list}
```

## 占位符说明

| 占位符 | 填写示例 |
| --- | --- |
| `{scene_subject}` | a cozy twilight street-corner wooden tea kiosk and small reading bench |
| `{art_style}` | Ghibli-inspired hand-painted stylized 3D film look, warm matte textures |
| `{camera_framing}` | three-quarter eye-level view, clean 40mm focal length perspective |
| `{time_of_day_and_weather}` | late golden hour transitioning into blue twilight, calm clear evening |
| `{practical_lights}` | glowing warm paper lantern and amber interior window light |
| `{key_elements_bullet_list}` | 逐条列出 4~8 个核心大件与故事道具 |
