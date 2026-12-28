# Windows 迁移计划

> 写于 2026-12-25，2026-12-27 按「代码已推送、文件放移动硬盘」更新。目标：开发、预览、Cycles 成片和生图都在一台 Windows 机器上完成，不再分「Mac 写代码、Windows 渲染」。
> 照着第 2 节到第 5 节依次做；开发现状与下一步见 [HANDOFF_WINDOWS.md](HANDOFF_WINDOWS.md)。

## 1. 东西都在哪

代码在 GitHub；图片候选、`.blend`、诊断图和 Claude 记忆不适合进公开仓库，在移动硬盘 `My4TB` 的 `ai-blender-scene-workflow-windows/` 里。**硬盘包已经包含完整的 git 历史和代码**，所以在 Windows 上只解压、不用另外 clone。

| 包 | 内容 | 是否必需 |
|---|---|---|
| `1_main.zip` | 完整 git 历史（全部本地分支）、主工作区、已构建的 `asset.blend`、诊断图 `qa/`、`claude-config/`（项目记忆与全局 `CLAUDE.md`） | 必需 |
| `2_worktree_f4-light.zip` | `feat/hillside-f4-light` 工作区，含 39 张未选中的贴图候选和诊断图 | 接着做 F4 光影时需要 |
| `3_worktree_image-gen_1.zip`、`_2.zip` | 生图工作区：已生成的全部图片与候选、缓存标记、队列文件 | 续跑生图或选图时需要 |
| `4_optional_blend_files.zip` | `.blend1` 备份、工作区 2 的 `asset.blend`；`retired-assets/` 是已退役资产，**不要放回项目**，否则有 2 个测试会失败 | 可选 |
| `5_promo_images_from_documents.zip` | Mac「文稿」里的 v10 宣传图、竖屏分步卡片 | 可选，与开发无关 |

`SHA256SUMS.txt` 是各包的校验值。

**没有放进去的**

| 没放 | 原因 | 在 Windows 上怎么补 |
|---|---|---|
| `.env` | 可能含密钥 | 从 `.env.example` 复制后自己填 |
| `.venv`、各类缓存 | 里面是 Mac 程序，Windows 用不了 | `uv sync` 重建 |
| `chatgpt2api`（本机生图网关） | 是另一个项目 | 见第 5 节 |
| Codex、agy、`~/.agents` 的配置 | 含登录信息，且全局技能是 Mac 路径的软链接 | 在 Windows 上重新安装并登录 |

## 2. 准备 Windows 机器

1. 空间：压缩包约 10 GB，解压后再占约 10 GB，建议目标盘留 **40 GB**。`My4TB` 是 NTFS，Windows 可直接读。不要直接在移动硬盘上开发，解压到本机固态盘。
2. 安装工具（PowerShell）：

   ```powershell
   winget install Git.Git
   winget install GitHub.cli
   winget install astral-sh.uv
   winget install 7zip.7zip
   ```

3. Blender 用 **5.1.2**，与以往渲染机验收一致。文档记录的位置是 `D:\Blender 5.1\blender.exe`，装在别处就改下面的变量。
4. 设置环境变量，然后**重开 PowerShell**：

   ```powershell
   [Environment]::SetEnvironmentVariable("BLENDER_BIN", "D:\Blender 5.1\blender.exe", "User")
   [Environment]::SetEnvironmentVariable("BLENDER", "D:\Blender 5.1\blender.exe", "User")
   [Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")
   ```

   两个 Blender 变量都要设：`tools/replicate.py` 读 `BLENDER_BIN`，`tools/asset_loop.py` 读 `BLENDER`，后者的默认值是 Mac 路径。`PYTHONUTF8` 防止中文日志在中文版 Windows 上报解码错误。

## 3. 解压并修复

1. 先核对校验值，与 `SHA256SUMS.txt` 一致再继续：

   ```powershell
   Get-FileHash *.zip -Algorithm SHA256
   ```

2. 解压到短路径。**这台机器若已有旧的渲染机克隆，不要解压到它上面**，另放一个目录：

   ```powershell
   mkdir D:\dev
   Get-ChildItem [123]_*.zip | ForEach-Object { & "C:\Program Files\7-Zip\7z.exe" x $_.FullName "-oD:\dev" -aoa }
   ```

   4、5 号包可选；要用 4 号包时，解压后把 `D:\dev\retired-assets` 留在项目外面。

3. 重新登记两个附属工作区（它们记录的还是 Mac 路径；没解压 2 或 3 号包就去掉对应路径）：

   ```powershell
   cd D:\dev\ai-blender-scene-workflow
   git worktree repair .claude/worktrees/f1-honest-gates .claude/worktrees/image-gen-run
   git worktree list
   git fetch origin
   git status --short --branch
   ```

   若提示 `dubious ownership`，按提示把该目录加入 `safe.directory`。

包内仓库已写好 `core.autocrlf=false`、`core.filemode=false`、`core.longpaths=true`，避免 Windows 改换行符后出现大片假改动。**以后若重新 `git clone`，这三项要重新设**，直到第 6 节的 `.gitattributes` 合入。

4. 登录 GitHub：`gh auth login`，再 `git config --global user.name` / `user.email`。Mac 上的 `127.0.0.1:7897` 代理没有带过来，需要代理时按 Windows 的端口另设。

## 4. 验收（全过才算搬完）

```powershell
uv sync --extra dev --python 3.13
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
uv run python -c "from tools.replicate import find_blender; print(find_blender(None))"
```

Mac 基线（2026-12-27，`feat/shot-craft-refinement`，Python 3.14）：

- `ruff check` 与 `ruff format --check`：全过。
- `pytest`：1147 通过、1 跳过、2 失败，用时约 32 分钟。2 个失败（`test_vintage_exterior_kits`、`test_vintage_shell_kits` 各 1 个）只因 Mac 上残留着已退役资产的目录；这些目录没有放进 1 号包，**Windows 上应为 0 失败**。

再验 Blender。Mac 预览用的是 4.5.13，Windows 是 5.1.2，**两边分数不能直接比**，所以动代码前先在 Windows 上给三个山道机位各跑一轮，作为新基线：

```powershell
uv run python -m tools.replicate run scenes/hillside_approach/scene_manifest.json --camera Cam_01_StairsUp --note "Windows baseline"
uv run python -m tools.replicate run scenes/hillside_approach/scene_manifest.json --camera Cam_02_LandingDown --note "Windows baseline"
uv run python -m tools.replicate run scenes/hillside_approach/scene_manifest.json --camera Cam_03_Overview --note "Windows baseline"
uv run python -m tools.asset_loop run scenes/hillside_approach/scene_manifest.json --asset sando_lamp --note "Windows baseline"
```

第一轮会重建过期资产，比平时慢。最后一条同时验证 `BLENDER` 变量生效。

| 检查 | 通过标准 |
|---|---|
| `git status --short` | 主工作区只有 `promo/launch/`、`promo/tiktok/out/` 两行 `??`（已存在 `chore/promo-materials` 分支）；`f1-honest-gates` 没有改动；`image-gen-run` 只有 32 行 `??`（生成的图片，见交接文件） |
| `git log chore/image-gen-r26-run -1` | 能看到 `2e9f94b` |
| `git log feat/shot-replication-loop -1` | 能看到 `ced4c4b`（只在硬盘包里，没有推送） |
| lint / 测试 | 与上面的 Mac 基线一致 |
| 三个机位 + 一个资产 | 都能出图并写入台账，没有 `Blender not found` |

## 5. 恢复开发环境

1. **Claude Code**：在新目录打开一次项目，让它生成 `%USERPROFILE%\.claude\projects\` 下的项目文件夹，再把 `D:\dev\claude-config\memory\` 复制成该文件夹里的 `memory\`；把 `claude-config\CLAUDE.md` 放到 `%USERPROFILE%\.claude\`。其中外部模型子代理一节依赖的 Codex、agy、`orch` 要重装后才可用。
2. **`.env`**：`copy .env.example .env` 后自己填。生图工作区要单独放一份。
3. **生图网关**：队列此前连的是 Mac 上的 `http://127.0.0.1:8000/v1`（`chatgpt2api`）。要在 Windows 续跑，得先把那个项目也搬过去，或把 `OPENAI_BASE_URL` 换成别的接口。确认网关后再续跑：

   ```powershell
   cd D:\dev\ai-blender-scene-workflow\.claude\worktrees\image-gen-run
   uv sync --extra dev --python 3.13
   uv run python -m tools.batch_image_gen probe
   uv run python -m tools.image_queue status qa/image_queue.json
   ```

   状态应显示 `445/1643`。Mac 上防休眠的 `caffeinate` 在 Windows 没有，长跑前到电源设置里关掉睡眠。
4. **推广素材脚本**：`promo/*/render.sh` 写死了 zsh 和 Mac 版 Chrome 路径，在 Windows 不能直接用。成品图已在包里，要重新出图时再改。

## 6. 搬完后的工作顺序

见 [HANDOFF_WINDOWS.md](HANDOFF_WINDOWS.md) 第 3 节。

## 7. 切换规则与回退

- 打包之后，**Mac 上不要再改这个项目**，否则两边会分叉。万一改了，走分支推送，不要再拷文件。
- **第 4 节全过之前，不要删硬盘上的包**。Mac 原目录删除后，未推送的图片和旧分支就只剩硬盘这一份。
- Windows 上出问题时，重新解压一份即可；代码也可以从 GitHub 重新取。

## 8. 已知风险

| 风险 | 表现 | 处理 |
|---|---|---|
| 换行符被改成 CRLF | `git status` 冒出上千个改动 | 检查 `core.autocrlf` 是否为 `false` |
| Blender 4.5 → 5.1 | 分数、色调与 Mac 记录不同 | 只和 Windows 新基线比 |
| 路径过长 | 解压或 git 报找不到文件 | 根目录用 `D:\dev` 这类短路径（项目内最长约 160 字符） |
| 中文文件名乱码 | `promo/launch` 里的图名异常 | 用 7-Zip 解压，包内文件名是 UTF-8 |
| 全量测试没在 Windows 跑过 | CI 只有 Linux，可能出现 Windows 独有的失败 | 逐个记录，归入适配 PR |
