# 交接文档：ai-blender-scene-workflow → Antigravity

> **历史文档**：以下是 2026-12-13 的状态，其中的 PR 和计划多已完成。当前状态见 [HANDOFF_WINDOWS.md](HANDOFF_WINDOWS.md)。
>
> 写于 2026-12-13，交接人 Claude Code。接手前先读仓库根目录的 [AGENTS.md](../AGENTS.md)（项目地图、命令、禁忌），本文只补「现在走到哪、手上有什么没收尾、下一步做什么」。

## 0. 先知道的规矩（不遵守会出事）

1. **不直推 `main`**。每个改动：从最新 `origin/main` 切分支 → 本地 `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` 全绿 → 开 PR → CI 全绿 → **由用户确认后才合并**。不 force push、不 `reset --hard`、不 `--no-verify`。
2. **不提交**：`.env`、API Key、`.blend`、`scenes/*/renders/*.png`、生图候选 `__v*`。`OPENAI_API_KEY` 由用户自己填进 `.env`，只能检查「有没有设置」，不要读出、打印或索要。
3. **机器分工**：
   - 这台 Mac：写代码、纯 Python 检查、**Blender EEVEE 低分辨率预览**（`/Applications/Blender.app/Contents/MacOS/Blender`，跑之前告诉用户「EEVEE 预览」）、**gpt-image 生图**（2026-12-12 起改在 Mac 上跑，用 `caffeinate` 在终端里长跑）。
   - Windows 渲染机（Blender 5.1 + RTX 4060）：Cycles 成片与最终验收。给它的任务写进 [docs/RENDER_MACHINE_TESTING.md](RENDER_MACHINE_TESTING.md) 新的一节（R 编号），它回传报告 PR。
4. **网络**：Mac 走本地代理 127.0.0.1:7897，`git push/fetch` 到 github.com 时常报 SSL/HTTP2 错误，而 `gh`（api.github.com）通常能用。办法：重试几次；不行就用 GitHub git-data API 推（blobs → tree(base_tree) → commit（作者/提交者日期保持一致，SHA 才对得上）→ 更新 ref）。
5. **CI 只在「目标为 main 的 PR」上自动触发**。叠在别的分支上的 PR，要手动 `gh workflow run ci.yml --ref <分支>`。改目标分支（retarget）不会重跑 CI。
6. 用户用中文沟通，说明要讲人话（体验差异、后续维护成本），有推荐方案放第一个。

## 1. 项目一句话

用 gpt-image 生参考图 + 程序化 Blender 建模，复刻「风格化/半写实电影级 3D 场景」。三个场景：`vintage_old_school`（老校园，8 机位）、`demo_cozy_corner_v4`（街角茶亭，1 机位）、`hillside_approach`（山脚参道石阶牌坊，3 机位），共 12 个机位。每个机位有 `shot_spec`（必须出现的元素、区域框、工艺清单、灯光目标），由 `tools/replicate.py` 渲染粘土图 → 打分 → 记台账 → 给修复清单，按「白模 → 大形 → 中形 → 小形 → 材质 → 光影」六阶段推进。详见 [REPLICATION_LOOP.md](REPLICATION_LOOP.md)。

**用户当前最大的不满**：模型像方块拼装、光影平。2026-12-12 审计：12 个机位里有分数的 9 个**一个都没过线**（structure 0.03–0.26）；78 个资产闭环的台账 `reference: null`（参考图包从没生成过），实际在空跑。为此定了 **E1–E7 计划**（见第 3 节）。

## 2. 未合并的 PR（截至 2026-12-13，`main` = `9af930b`，#92 已合并）

| PR | 内容 | 分支 → 目标 | 状态 | 要做什么 |
|---|---|---|---|---|
| [#87](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/87) | 成片（Cycles lookdev）也先跑太阳搜索再调色，修 R25：Cam_04/05 太阳被挡导致天光撞上限、色温撞 2000K | `fix/lookdev-sun-search` → `main` | CI 绿，**与 main 冲突**；Auto-fix 已开 | 合并 `origin/main` 解冲突（不要 rebase/force push），跑测试推上去；合并后给渲染机发 R26 复测（RENDER_MACHINE_TESTING.md 第 30 节，已在该分支里写好） |
| [#88](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/88) | hillside 三机位 shot_spec + 相机反求（Cam_01 RMS 4.1px、Cam_02 9.7px、Cam_03 强制 17.6px） | `feat/hillside-shot-specs` → `main` | **CI 红** | 见下方「#88 失败原因」 |
| [#89](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/89) | 粘土雾（world volume）在 EEVEE 下把整帧渲黑的修复 | `fix/clay-haze-black-frame` → `main` | CI 绿 | 等用户确认合并；合并后可给 hillside Cam_03 加回 `aerial_perspective`（参考图左侧远山有雾） |
| [#90](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/90) | E1：可实测的构件清单 `breakdown.features`，资产闭环不再空跑 | `feat/e1-feature-checklist` → `main` | CI 绿 | 等用户确认合并 |
| [#91](https://github.com/NanQiaoMi/ai-blender-scene-workflow/pull/91) | E2：从参考图阴影反求太阳方向 + 树影碎光 + 色温护栏 | `feat/e2-golden-hour-sun` → `fix/lookdev-sun-search`（叠在 #87 上） | 本地 990 测试全过，CI 需手动触发 | #87 合并后把目标改成 `main`，手动跑一次 CI |

**建议合并顺序**：#89 → #90 → #87（先解冲突）→ #91（改目标到 main）→ #88（先修红）。每一个都要用户点头。

### #88 失败原因（已查明，未修）

`tests/test_hillside_kit.py::test_hillside_scene_assets_meet_their_camera_derived_budget` 失败。原因：相机反求把三个机位都挪近了，`screen_budget` 按「离最近机位多近」推算档位，一些町屋部件（`shop2_pilaster`、`shop2_steps`、`shop3_roof`、`shop4_wall_*`、`shop3_gutter_long` 等）因此升为 hero/mid 档，新的细节预算不达标（倒角太细、零件尺寸太均匀、屋面不是逐片瓦、面数不够）。这不是 bug，是**机位对了之后暴露的真实细节缺口**。

两条路（要用户选）：
- A（推荐）：#88 只保留 shot_spec 与相机，测试里对这批资产记入已知缺口（照现有 exemptions 机制，写清理由与回收计划），细节留给 E4 建筑套件 v2 统一重做；
- B：在 #88 里直接把这些部件按预算补细节（工作量大，且 E4 会重做）。

另：交接人当时本地只跑了相关子集测试（130 个），没跑全量，所以没在推送前发现——以后改了机位/清单一定跑全量 `pytest`。

## 3. E1–E7 计划（用户 2026-12-12 已确认）

两个样板机位先行：**vintage `Cam_04_ExteriorFacadeWide`（外立面）+ hillside `Cam_01_StairsUp`（石阶牌坊）**。参考图特征直接从现有镜头参考图读（不等生图）；验收 = 分数过线 + 用户并排看图签字；建模线与光影线并行。

| 步 | 内容 | 状态 |
|---|---|---|
| E1 | `breakdown.features` 可实测构件清单 | PR #90，未合并。基线：样板 11 个资产只有 3 个过；真实缺口：门廊应是方石柱（现为 0.36m 圆柱）、雨棚 6–8m（现 3.4m）、入口台阶 2 级、缺 0.6–1.4m 石勒脚、花池 0.4m、主角梧桐叶卡约 1.07m 偏大、石阶 19 级（应约 28）、挡土墙 3.0m（应 ≥ 3.9m） |
| E2 | 金色时刻灯光：从参考阴影反求太阳、真树树影 + gobo、太阳颜色不用 Nishita 色温、太阳可见性预检 | PR #91，未合并 |
| E3 | 细节预算 v4：材质 × 屏幕档位；「平板墙」检测器要标定到**当前 Cam_04 判不过** | 未开始，**下一个** |
| E4 | 建筑套件 v2 + 重建主楼 | 未开始 |
| E5 | 自然套件 v2（分枝层级树、单片叶、森林覆盖率、岩石）+ 重建 hillside | 未开始 |
| E6 | replicate v4：分阶段锁定 + 停止规则（3 轮涨幅 < 0.02 就停下并给诊断、每阶段 ≤ 8 轮、退步回滚、每轮只改一处） | 未开始 |
| E7 | 在 Mac EEVEE 上迭代两个样板机位；Cycles 成片 + 参考图包作为 R 任务交渲染机 | 未开始 |

## 4. hillside_approach 的已知设计差距（#88 设计备注里有原文）

相机反求解出的未知量说明参考图和现布局不一样，**改布局要用户拍板**（影响三个机位）：
- 町屋整排应向北（石阶方向）挪约 9m：参考图门廊前柱紧挨石阶脚（y≈0.1–6.3），现町屋止于 y=-3；所以 Cam_01 现在两侧还看不到町屋。
- 石阶更宽更陡：参考约 7m 宽、平台高 ≈2.3m、顶沿 y≈11.5；现为 4.18m 宽、18 级、平台 2.88m、顶沿 y=14.5。E1 也量出应约 28 级。
- 缺：行道树、町屋前花池、院落矮墙（spec-check 的 4 个 DESIGN_GAP）；参道南端没有山（地形只在北/东/西起坡）；shop2、shop3 是双坡顶，参考全是四坡顶；路灯间距 12m 偏稀（参考约 6–10 根可见）。
- Cam_03 概念图本身透视不自洽，反求只能到 17.6px，已强制写入并在备注说明。

## 5. 生图队列（R26，在 Mac 上跑）

- 工作区：`.claude/worktrees/image-gen-run`（分支 `chore/image-gen-r26-run`），队列文件 `qa/image_queue.json`。
- 现状：`uv run python -m tools.image_queue status qa/image_queue.json` → **0/7462 张已生成**（1 级目标图 66 张 → 2 级分区风格图 → 3 级资产参考包 → …）。没在跑。
- 跑法：`caffeinate -i uv run python -m tools.image_queue run qa/image_queue.json`（队列会在网关 503 时暂停重试；本地回环网关自动单并发）。只提交选定图、任务单和对比卡，不提交 `__v*` 候选。
- **注意**：hillside 三个机位的 1 级目标图是「粘土图定构图」生成的，而 #88 改了机位，`scenes/hillside_approach/refs/_layout/*_clay.png` 已作废。**先重渲 hillside 粘土图再跑这 18 张**（命令见 RENDER_MACHINE_TESTING.md 第 26 节 R22b；Mac 上可用 EEVEE 预览：`blender_shot_probe.py ... --assemble --rebuild-stale --render ... --mode clay --res 1536`）。
- 选图流程：`replicate candidates` 出对比卡 → 用户说「Cam_xx 选 v3」→ `replicate pick-ref`；选定的图永不覆盖（换就出 `t<v+1>`）。

## 6. 其他悬而未决

- **Cam_01 教室（vintage）太阳照不进来**：窗帘、窗扇、窗外大树全挡，搜索 39 个角度都是 0；曝光被推到 +5.8，室内出现暗斑。三种做法待用户选：大树/窗帘对该镜头不投影、拉开窗帘、改成窗外主光。
- **Nishita 物理天空下 sky_kelvin 被忽略**，调暖力度弱（E2 部分处理了，等 R26 复测确认）。
- **EEVEE 预览颜色分偏低**（0.02–0.11，Cycles 0.36–0.62）：材质阶段只看预览分会误判，需改成材质/光影阶段用成片打分或预览不计颜色分。
- **本地 2 个测试失败只是本机残留**：`test_vintage_shell_kits` / `test_vintage_exterior_kits` 因 5 个已退役资产目录（只剩被忽略的 `asset.blend` 和 `__pycache__`）还在本机；CI 上是绿的。删除要用户同意。
- Cam_02（vintage）在等新参考图 02b，R22 按计划跳过它。

## 7. 工作区现状

- 主检出：`~/Projects/ai-blender-scene-workflow`，当前在 `feat/hillside-shot-specs`（#88 分支），干净（只有无关的 `promo/tiktok/out/` 未跟踪）。本地 `main` 落后 origin 2 个提交，用前先 `git fetch`。
- 其他 worktree（都在 `.claude/worktrees/` 下）：`image-gen-queue`（#92 已合并，可清理）、`image-gen-run`（生图队列）、`sweet-boyd-3644ed`（E2，#91）、`zealous-ardinghelli-3604f9`（#89）。清理前问用户。
- 刻意保留未合并的旧分支：`feat/shot-replication-loop`。

## 8. 常用命令速查

```bash
uv sync --extra dev
uv run ruff check . && uv run ruff format --check . && uv run pytest -q          # 全量约 10 分钟
uv run python -m tools.replicate board scenes/vintage_old_school/scene_manifest.json scenes/demo_cozy_corner_v4/scene_manifest.json scenes/hillside_approach/scene_manifest.json
uv run python -m tools.replicate spec-check scenes/<scene>/scene_manifest.json
uv run python -m tools.replicate match-camera scenes/<scene>/scene_manifest.json --camera <Cam> --overlay /tmp/x.png [--write]
uv run python -m tools.replicate run scenes/<scene>/scene_manifest.json --camera <Cam> --note "<本轮改了什么>"
uv run python -m tools.asset_loop run scenes/<scene>/scene_manifest.json --asset <id> --note "..."
uv run python -m tools.manifest_tool screen-budget scenes/<scene>/scene_manifest.json
```

## 9. 建议的第一步

1. 和用户确认 #88 走 A 还是 B，修红；同时把 #87 的冲突解掉。
2. 请用户依次确认合并 #89、#90、#87、#91、#88。
3. 开 E3（细节预算 v4），先把检测器标定到「当前 Cam_04 判不过」。
4. 用户同意后，重渲 hillside 粘土图，再启动生图队列。
