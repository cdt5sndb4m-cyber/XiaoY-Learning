# 维护与验证

默认分支为 `main`。根目录保留 v0.5 的启动器和源码，当前 1.0 预览版在 `preview/`。两者各自使用自己的数据目录，共用可选的 `依赖/`。以下命令从仓库根目录执行。

## 更新本机副本

已有 Git 副本可先查看 `git status --short`，保留未提交的修改。停止两个版本的服务，备份各自完整的数据目录，再运行 `git pull --ff-only`。若使用 ZIP 下载，请解压到新目录。不要用解压覆盖的方式合并两个版本，也不要把学习记录提交到 GitHub。

## 创建可复现的问题

报告问题请提供版本、操作系统、Python 和浏览器版本、最短步骤、期望与实际结果。用临时账号和虚构题目复现。截图前检查姓名、答卷、二维码、激活码和本机路径。若涉及账号或数据泄露，请避免在公开 Issue 中贴出细节。

## 核对一次修改

在独立目录操作。检查差异，只暂存确认过的文件，然后检查 Git 暂存区。

```powershell
git status --short
git diff --cached --stat
python -B -X utf8 检查仓库.py
python -B -X utf8 测试仓库.py
node preview/构建路径.js --check
node preview/构建图解体验.js --check
python -B -X utf8 preview/构建资料库.py --check
```

- `检查仓库.py` 只读取 Git 索引中的版本。文件改动后需重新暂存。工具检查常见私有文件名与密钥格式、公开课程清单、合成附件的 SHA-256、Python 与 JSON 语法、文档相对链接和空白错误。它无法判断一段自由文本或一张截图是否含有个人资料，发布前需人工逐项复核。
- `测试仓库.py` 用虚构的路径和内容检查忽略规则、误提交拦截和链接校验。忽略规则测试读取工作目录中的 Git 规则。请先暂存规则改动，确保与即将提交的版本一致。
- `preview/路径依据.json` 记录已核对的讲义和题库摘要、版本、知识点与先修关系。修改课程时先复核教学目标、题目出处与旧题版本，再更新依据。运行 `node preview/构建路径.js` 重建学习路径。只更改生成结果会导致检查失败。
- 修改图解或实验时，运行 `node preview/构建图解体验.js` 更新离线单文件、图解索引和界面实验数据。目标或判定规则变化时同步更新实验版本。
- 默认忽略 JSON、TXT 和 HTML 导出文件，即使文件已经改名。加入新的程序资源和通用课程时，需要在对应的 `.gitignore` 中逐个列出审核过的例外路径。新截图和讲义样例需使用合成内容，检查可见内容与文件元数据，再更新忽略规则和 [示例清单](docs/示例校验.sha256)。不要为真实资料添加例外。

## 维护自学资料库

- `preview/资料库/` 中的 16 份年级清单、读本、路线和来源是公开内容。每节短课用稳定的编号，对应一个通俗解释、三步例子、一处易错点、两道不同情境的题与解析，以及一个可以交给指导者的追问。每课关联读本或来源，路线允许跨学段跳读。
- 改动英文资料时给出中文节译或要点转述，提供至少两组英汉词义对照，明确作者或机构和可访问的 HTTPS 原页。复查外部来源、所选段落和使用条件。给每份材料加一条具体的阅读任务和原创参考解答，保证离线时也能核对。不要打包站外教材、媒体或需要账号访问的内容。
- 图解在 `preview/界面/shelf-models.js`，服务端和离线版共用读者界面。执行 `python -B -X utf8 preview/构建资料库.py`，同步生成 HTML、[中文读本](preview/从小学到大学的自学读本.md)和[来源索引](preview/自学资料索引.md)。只修改生成文件会在检查时失败。
- 切勿把旧课编号分给无关的新课。正文、题目等内容版本变化时，旧版事件仍在历史周报，当前版重新自查。个人收藏与笔记跟随原编号保留。只改来源链接、补课链接、图解或路线不重置短课作答。
- 用 `python -B -X utf8 preview/测试资料库.py` 测试目录、题目、版本和备份。浏览器测试另行检查不同屏宽、来源及中译检索、所有图解位置、页面切换、隐私和次日换题。测试不访问来源网站，发布前人工确认新增链接。

## 运行回归测试

完整回归使用 Windows、Python 3.12 和 Node.js 24。测试使用临时目录和本机回环服务。请保持 Python 断言开启。未安装可选依赖时，测试输出会说明哪些项目跳过。

```powershell
python -B -X utf8 preview/测试全部.py
```

[安装 FSRS](preview/README.md) 后可以要求执行合成升级、回滚和复习调度。合成演练需要完整仓库中的旧版源码。演练不接受真实数据路径。文字 PDF 专项需用安装了 pypdf 6.21.4 的 Python 运行 `preview/测试制作.py`。

```powershell
python -B -X utf8 preview/测试全部.py --require-fsrs
```

界面变更需额外运行 Chrome 测试，使用独立配置和合成数据库。以下命令覆盖离线体验、备课、动手实验和指导。其他场景见[使用指南](preview/使用指南.md)末尾。

```powershell
python -B -X utf8 preview/测试资料库浏览器.py
python -B -X utf8 preview/测试图解体验.py
python -B -X utf8 preview/测试图解体验.py --prep
python -B -X utf8 preview/测试浏览器.py --lab
python -B -X utf8 preview/测试浏览器.py --coach
```

若改动共用依赖或根目录程序，按 [v0.5 说明](README-v0.5.md)复测旧版。发布前从干净副本重新运行检查，核对版本记录、截图和使用说明，确认没有依赖本机其他项目的路径。

### Linux 快速回归

在独立的干净 Git 副本中，从仓库根目录运行。使用 Python 3.12、Node.js 24 和 Bash。下面只跑预览版核心流程，路径测试仅调用日常学习部分，跳过旧结构升级。此组合不含升级演练和备份恢复专项，不能替代完整回归。留意输出中的 FSRS 和 PDF 跳过提示。

```bash
(
  set -e
  unset PYTHONOPTIMIZE
  python3 -B -X utf8 检查仓库.py
  python3 -B -X utf8 测试仓库.py
  node preview/构建路径.js --check
  node preview/构建图解体验.js --check
  cd preview
  for suite in 学习系统 续学 知识点 学习反馈 课程离线 制作 桌面界面; do
    python3 -B -X utf8 "测试${suite}.py"
  done
  python3 -B -X utf8 -c 'import 测试路径; 测试路径.main()'
)
```

界面回归需要能以普通用户启用沙箱、支持 `--dump-dom` 和截图的浏览器，以及中文字体。Linux 优先在 PATH 查找 `chrome-headless-shell`，再查找 Chromium 和 Google Chrome。Windows 默认使用 Program Files 下的 Chrome。也可用 `CHROME_BIN` 指定可执行文件的绝对路径。若系统浏览器导出 DOM 超时，可选用本次验证的 Chrome Headless Shell 151.0.7922.34（Playwright 1.62.0 的 `python3 -m playwright install --only-shell chromium` 可下载，测试本身无需 Playwright）。

```bash
(
  set -e
  unset PYTHONOPTIMIZE
  # 未放入 PATH 时，取消下一行注释并填入实际路径
  # export CHROME_BIN=/path/to/chrome-headless-shell
  python3 -B -X utf8 preview/测试图解体验.py
  python3 -B -X utf8 preview/测试浏览器.py --lab
  python3 -B -X utf8 preview/测试浏览器.py --coach
)
```

离线入口已包含备课卡，单独复查时可加 `--prep`。另两项使用临时合成库和本机回环服务。截图会写入 `preview/`，同名文件会被覆盖，请勿将测试输出提交到仓库。
