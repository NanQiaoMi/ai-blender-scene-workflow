# 01b — 近景小物件独立出图与高密拼板/结构分解模板（1+3 结合策略）

本模板落实 **「1+3 结合」极致细拆标准**：
- 任何在近景镜头中可见的精细小装饰物（`closeup_visible: true`，如地球仪、保温瓶、搪瓷杯、煤炉、鸟笼、台灯、自行车、指示牌、盆栽等），**必须逐件独立生成彩色图与粘土白模**，拒绝大锅饭拼板；
- 仅用于海量重复微杂物（如落叶、碎石、草丛、零散砖块），按主题打包成 **每张严格不超过 6 件的高清设定板**；
- 多部件复杂构造体（如自行车、门窗框扇、水塔、街边推车）额外输出 **子部件分解图（`subpart_exploded`）**。

---

## 模板 A：近景 Small 小件独立全套参考（`closeup_visible: true`）

### A1. 独立精细彩图（`isolated_color`）

```text
Using the attached scene concept or prop board as the style and era anchor, render a dedicated studio close-up reference of ONLY ONE single small prop: {asset_name} ({asset_description}).

Requirements:
- Capture crisp real-world micro-craftsmanship: rolled metal rims, ceramic glaze sheen, solder seams, handles, screws, woven straps, ink prints, and subtle surface wear.
- Centered 3/4 close-up view filling ~75% of the frame on a clean neutral studio gray background (#E6E6E6) with soft contact shadow.
- Zero other props, zero text labels.
```

### A2. 独立三视图粘土白模（`clay_ortho`）

```text
Using the attached reference image, render a dedicated matte light-gray clay 3-view modeling sheet (Orthographic Front | Orthographic Side | 3/4 Close-up) of ONLY ONE small prop: {asset_name} ({asset_description}).

Requirements:
- Pure untextured matte clay (#C8C8C8) with soft ambient occlusion lighting revealing wall thickness, hollow interiors, handle attachment joints, base rings, and micro-bevels.
- Identical scale and aligned ground baseline across Front and Side orthographic views.
- Zero color, zero textures, zero text labels.
```

---

## 模板 B：重复微杂物高密设定拼板（每板严格 `<= 6` 件 — `prop_sheet`）

适用：`closeup_visible: false` 的重复散落微件（树叶簇、墙根杂草、鹅卵石、砖石碎块、散装小纸张等）。

```text
Using the attached scene concept image as the strict style and era patina anchor, create a clean organized 2x3 studio reference sheet containing ONLY the following {item_count} distinct small scatter/detail items (maximum 6 items, one item per grid cell, zero overlap):
{numbered_item_list}

Requirements:
- Render each cell as a crisp 3/4 view showing both clear 3D silhouette/thickness and authentic surface wear/color on a uniform neutral gray background (#E5E5E5).
- Leave generous clean margin inside every cell; zero text numbers, zero labels, zero callout lines.
```

---

## 模板 C：复杂构造体子部件分解图（`subpart_exploded`）

用于确保 `subparts[]` 的构造逻辑（门框/洞口/压条、屋顶椽条/瓦片/天沟、器械骨架/轮辐/支架）被 100% 拆解还原，避免做成实心一整块。

```text
Using the attached reference image, render a clean orthographic/3/4 structural breakdown (cleanly separated sub-assemblies) in matte light-gray clay (#C8C8C8) of {asset_name}, clearly separating its distinct construction layers:
{subparts_bullet_list}

Requirements:
- Show each structural component separated cleanly along natural assembly axes so thickness, recesses, rebates, brackets, and joinery tolerances are unmistakable for Blender bmesh modeling.
- Uniform matte clay with soft ambient occlusion, solid light-gray background (#EAEAEA), zero text annotations or arrows.
```
