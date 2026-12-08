# 渲染机补测报告 R13b（山脚石阶参道 `scenes/hillside_approach` 4 张参考图补齐）

- **测试分支**：`chore/render-machine-verify-r13b-2026-12-08`（基于 `origin/feat/outdoor-scene` @ `a53e6d6`）
- **关联前置报告**：PR #63 已将 R13a/R13c–R13f 记录于 `docs/RENDER_MACHINE_REPORT_R5_2026-12-07.md`（合入 `feat/vintage-shell-interior`），此前仅 R13b 因中转服务 HTTP 503 跳过

## 一行回报摘要（R13b 补齐版）

```text
R13b：生图 4/4 张（00/01/02/03 全部 1536×1024，无人/车/文字/水印；03_overview 视角较东南侧斜俯视略偏向正中轴高机位，其余构图与套件要素均吻合）；R13f 对照卡已生成并记录构图/山林覆盖差异
```

---

## 1. 生图执行记录

按 `docs/RENDER_MACHINE_TESTING.md` §17 **R13b** 单并发顺序执行（未修改任何提示词或参数）：

```powershell
uv run python -m tools.batch_image_gen run scenes/hillside_approach/refs/visual_bible_jobs.json --workers 1
```

- 首次执行：`00_master_concept`、`02_landing_down` 成功生成并写入本地缓存；`01_stairs_up`、`03_overview` 遇到一次间歇性 `HTTP 401 ("The image generation tool encountered an error. Please try again.")`。
- 按 R13b 手册提示直接重跑同一条命令：`00` / `02` 命中缓存未重复计费，`01_stairs_up`、`03_overview` 一次性生成成功，最终汇总：`[SUMMARY] total=4, generated=2, cached=2, failed=0`。

---

## 2. 分辨率与逐张目视验收

| 任务 ID | 输出文件 | 分辨率 / 大小 | 目视验收 |
| --- | --- | --- | --- |
| `00_master_concept` | `refs/00_master_concept.png` | `1536×1024` (`3,475,565` bytes) | **通过**：参道街道尽头 18 级石阶与抱鼓石、两侧带扶壁与压顶的毛石挡土墙、石灯笼、三间石牌坊与背后浓密山林完整，西南侧傍晚金光与阴影方向一致；无人、无车、无文字、无水印。 |
| `01_stairs_up` | `refs/01_stairs_up.png` | `1536×1024` (`3,322,190` bytes) | **通过**：街道人眼高度仰视中轴，两侧两层町屋门廊与花坛框景对称紧凑，石阶、挡土墙、石灯笼、牌坊与山坡林带衔接自然；无人、无车、无文字、无水印。 |
| `02_landing_down` | `refs/02_landing_down.png` | `1536×1024` (`3,449,134` bytes) | **通过**：石阶半高平台回望俯视，前缘踏步、抱鼓石、两侧鹅颈路灯、人行道石板与成排町屋顺着参道延伸，远端青山收口，斜射金光与长树影落位合理；无人、无车、无文字、无水印。 |
| `03_overview` | `refs/03_overview.png` | `1536×1024` (`3,578,560` bytes) | **通过（附角度说明）**：高机位俯瞰全镇，参道两侧共 4 栋町屋（每侧 2 栋）、石阶、挡土墙、石灯笼、三间牌坊与环抱山林齐全且未多出宝塔/桥梁等套件外大件，无人/车/文字/水印。（注：机位更偏街道南端高空微斜视角，略低于东南 45 m 侧斜俯视。） |

---

## 3. R13f 成片与 `01_stairs_up.png` 并排对照（本地查看，未提交对照图）

使用 R13f 已产出的 Cycles 成片 `scenes/hillside_approach/renders/final_Cam_01_StairsUp.png` 生成 `tools.compare_sheet side-by-side` 并排对照卡：

- **已对齐部分**：中轴路面、人行石板路缘、带抱鼓石的多级石阶、扶壁挡土墙、一对石灯笼与三间石牌坊的主体结构关系与 `01_stairs_up.png` 基本一致。
- **主要待补差距**：
  1. 当前 `Cam_01_StairsUp` 机位距石阶较近/视野偏开阔或町屋摆放未卡入左右画框边缘，导致画面左右保留较大面积草地而未形成两侧町屋夹景；
  2. 山坡地形大面仍为灰绿色光面，成片针阔叶森林尚未覆盖坡面（仅山脊零星见树）；
  3. 路面、墙石与建筑立面尚待后续材质纹理、傍晚低角度暖光与树影 Gobo 落地。

---

## 4. 本地检查与提交清单

- `uv run ruff check .`：通过
- `uv run ruff format --check .`：通过
- `uv run pytest tests/test_hillside_kit.py -q`：`21 passed`
- `uv run python -m tools.manifest_tool validate scenes/hillside_approach/scene_manifest.json`：`[OK] Valid scene manifest`
- 显式提交文件（按要求仅含 4 张参考图与本补测报告；不提交 `.env`、`*.meta.json`、`.image_gen_log.jsonl`、`renders/`、`qa/`，亦不重复修改上游已合入的 `*.shot_spec.draft.json`）：
  - `docs/RENDER_MACHINE_REPORT_R13B_2026-12-08.md`
  - `scenes/hillside_approach/refs/00_master_concept.png`
  - `scenes/hillside_approach/refs/01_stairs_up.png`
  - `scenes/hillside_approach/refs/02_landing_down.png`
  - `scenes/hillside_approach/refs/03_overview.png`
