# 00c — 参考图复刻盘点（Replication Inventory）提取模板

**用途**：Gate 1 定稿主图与各镜头参考图后，把「图里到底有什么、有多少、各表面是什么材质」逐项读出来，写进 `scene_manifest.json` 的 `inventory` 块。之后每次改清单都运行：

```bash
uv run python -m tools.manifest_tool inventory scenes/<scene>/scene_manifest.json
```

它检查两件事：
- **道具数量**：参考图里的每类可数道具（书包、铅笔盒、课本、桌椅、灯、风扇……），清单至少要摆放 `count_min` 份。摆放数按「资产本体 1 份 + `instances` + `override_instances` + 散布系统」计算。
- **表面材质**：地面、墙裙、上墙、窗框、屋面等每块大面积表面，所在区域内必须有资产在 `materials` 里用到对应材质。

结果是「复刻缺口」告警：图里有的东西，清单里却漏了或数量不够。这正是成片看起来「东西少、材质不对」的主要来源。

> 本模板交给多模态大模型（ChatGPT / Claude 等）**看图读数**，不是生图提示词。数量请取**保守下限**：只数画面里能明确看清的部分，看不清的不算。

---

## 提示词

```text
You are auditing a 3D environment reference image for a modelling team. The attached
image is the target shot `{source_ref}` for zone `{zone_id}` ({zone_name}).

Existing manifest asset ids for this zone (id — name):
{asset_id_list}

Existing material/texture ids:
{material_id_list}

Return ONLY a JSON object with two arrays, `props` and `surfaces`, following these rules:

1. `props`: every COUNTABLE object type clearly visible in the image (furniture, small props,
   lamps, fans, bags, books, plants, signs...). For each:
   {"id": "inv_<snake_case>", "label": "<short English description as seen>",
    "zone": "{zone_id}", "asset_id": "<best matching existing asset id, or NEW:<proposed_id>>",
    "count_min": <conservative lower-bound count of clearly visible instances>,
    "source_ref": "{source_ref}"}
   - Count only instances you can actually see; partially visible ones count if identifiable.
   - Use NEW:<proposed_id> when no existing asset matches — these are missing assets.

2. `surfaces`: every large surface that defines the look (floor, lower wall/dado, upper wall,
   ceiling, window frames, doors, roof, ground, paving...). For each:
   {"id": "surf_<snake_case>", "zone": "{zone_id}",
    "surface": "<surface name (material as seen, e.g. 'floor (worn warm wooden planks)')>",
    "material": "<best matching existing material id, or NEW:<proposed_id>>",
    "color_hex": "<dominant mid-tone sRGB hex sampled by eye, e.g. #8A5A32>",
    "source_ref": "{source_ref}"}

Do not invent objects that are not visible. Do not merge different object types.
```

---

## 落地步骤

1. 把模型返回的 JSON 合并进清单的 `inventory.props` / `inventory.surfaces`。
2. 遇到 `NEW:` 开头的条目时，先在 `assets` 或 `textures` 中补齐对应资产或材质，再把 id 改成正式 id。`validate` 会拒绝不存在的引用。
3. 运行 `manifest_tool inventory`。出现 `INVENTORY_UNDERCOUNT` 时补 `instances`；出现 `SURFACE_MATERIAL_UNUSED` 时修正对应资产的 `materials`。
4. 渲染后再运行 `tools.fidelity compare`（或 `scene_qa check-render --ref`），用分区色差核对材质在画面里的实际效果。比如清单写的是木地板，渲染却出成了浅色瓷砖，这一步会把偏差标出来。
