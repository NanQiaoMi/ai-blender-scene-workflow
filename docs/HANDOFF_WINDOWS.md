# 交接文件：Mac → Windows

> 写于 2026-12-27。接手前先读根目录 [AGENTS.md](../AGENTS.md)；搬文件、装环境、验收照 [WINDOWS_MIGRATION.md](WINDOWS_MIGRATION.md) 做。本文只写「做到哪、有什么没收尾、下一步」。

## 1. 分支现状

| 分支 | 内容 | 状态 |
|---|---|---|
| `main`（`4551eb4`） | F1–F3c 已合并（PR #101–#106） | 起点 |
| `feat/shot-craft-refinement` | 石材、店面、树形、按区域测直射光、Gate 3 实测零件细节 | 已推送，有 PR 等确认合并 |
| `feat/hillside-f4-light` | F4a：三个机位各用从参考图反求的太阳、路面树影、13 张校准贴图、台账 | 已推送，进行中，没有 PR |
| `chore/image-gen-r26-run` | 参考图任务单更新（3 个提交） | 已推送；图片只在硬盘包里 |
| `chore/promo-materials` | 宣传卡片与文案 | 已推送，只作存放，不用合并 |
| `feat/shot-replication-loop` | 早期旧分支，历史里有 Mac 本机路径 | **没有推送**，只在硬盘包的 git 历史里 |

## 2. 做到哪了

**山道场景 `hillside_approach`** 是当前主线，三个机位都还没有走完六个阶段。

| 机位 | `main` | `feat/hillside-f4-light` |
|---|---|---|
| Cam_01 石阶仰拍 | 白模 0.8124 未过；材质预览 0.6314 | 白模 0.8142 **已过**；材质预览 0.7198 未过 |
| Cam_02 平台俯拍 | 0.5929 未过 | 0.6021 未过 |
| Cam_03 全景 | 0.5751 未过 | 0.5996 未过 |

`feat/shot-craft-refinement` 单独复查 Cam_01 得综合 0.7608（目标 0.82，未过），主要差在挡土墙和左右店面，细节见 `qa/shot_craft/README.md`（该目录不进 git，在 1 号包里）。以上都是 Mac 上 Blender 4.5.13 的分数，不能和 Windows 的 5.1.2 直接比。

**生图**：1643 个任务完成 445 个，没有在运行。12 个机位的目标图已全部生成；山道试点的参考图还差 77 个。

## 3. 下一步，按顺序

1. **环境验收**：照迁移计划第 4 节，给三个山道机位各跑一轮，作为 Windows 新基线。
2. **合并 `feat/shot-craft-refinement` 的 PR**（由用户确认）。
3. **Windows 适配 PR**（`chore/windows-dev-baseline`，涉及 CI，走完整流程）：
   - `tools/asset_loop.py` 改用 `replicate.find_blender`，只保留 `BLENDER_BIN` 一个变量，并用 UTF-8 解码 Blender 输出；
   - 新增 `.gitattributes`：文本统一 LF，图片与 `.blend` 标为二进制；
   - `.env.example` 里的 `BLENDER_EXECUTABLE` 没有代码读取，改成 `BLENDER_BIN`；
   - CI 增加 `windows-latest`，现在只测 Linux；
   - 更新 `AGENTS.md` 里的机器分工。
4. **继续 F4 光影**：把 `main` 合进 `feat/hillside-f4-light`，先解决第 4 节的太阳冲突，再往下调。
5. **生图**：先补山道试点的 77 个，再跑其余的；然后请用户看对比卡选图。

## 4. 要先定的事：Cam_01 的太阳

两个分支对同一镜头给了不同做法，合并时 `scenes/hillside_approach/scene_manifest.json` 会冲突：

| | `feat/shot-craft-refinement` | `feat/hillside-f4-light` |
|---|---|---|
| 太阳方向 | 135° 起，±45° 内搜索，选中 140° / 高 32° | 固定 85.6° / 高 18.7°，由参考图树影反求 |
| 挡光处理 | 不改投影 | 三栋右侧店铺不投影，路面另挂 12 棵只投影的树 |
| 检查方式 | 五个画面区域的直射光占比 | 与参考图反求结果一致 |

建议以 F4 的反求方向为准，因为它直接来自参考图，而且白模已过线；同时保留另一边的五区域直射光检查，并按新太阳重新标定范围。这会改变画面，合并前请用户看并排图。

## 5. 没进 git、只在硬盘包里的东西

- **生图工作区的图片**：483 张已初筛的图（约 1.4 GB）和 3,343 张候选（约 3.8 GB）。仓库是公开的，已约 0.8 GB，全推上去会让每次下载都变慢，而且删不掉；**用户选定后，只提交选中的图**。
- 39 张未选中的山道贴图候选、`qa/` 诊断图、所有 `asset.blend`（可由 `build.py` 重建）。
- Claude 项目记忆与全局 `CLAUDE.md`（`claude-config/`）。

## 6. 规矩

- 不直推 `main`；PR 由用户确认后才合并；不 force push、不 `reset --hard`、不 `--no-verify`。
- 不提交 `.env`、密钥、`.blend`、临时渲染和 `__v*` 候选图。
- 已选定的图永不覆盖，要换就出新版本。
- 参考图互相矛盾时，以山道 Cam_01 为准。
