# 小小Y学习系统 · 1.0 预览版 20

[返回仓库](../README.md) · [学员手册](使用指南.md) · [Dot 与指导老师](Dot与指导老师使用指南.md) · [测试与更新](../CONTRIBUTING.md)

## 选一个入口

- **只想先体验**　下载并双击[小小Y图解体验.html](小小Y图解体验.html)。可以离线使用 21 个知识点的图解、实验、换条件任务和备课卡。关闭或刷新后不保留进度。
- **想保存练习**　在 Windows 安装 Python 3.12。双击[小小Y启动中心.cmd](小小Y启动中心.cmd)并选 1，或进入本目录运行 `python -B -X utf8 launch.py`。默认仅在本机 [127.0.0.1:8877](http://127.0.0.1:8877/) 打开。窗口中的「开发版」指本预览版。
- **想和老师一起练**　打开[教师备课卡示例](../docs/images/教师备课-390.png)，挑一个追问。请学员先说出理由，再一起决定下一题只检查哪一步。向 Dot 请教时，先看[提问卡](../docs/images/口述提问卡-390.png)，自己选择是否复制。程序不需要 AI 密钥。

![今日学习首页，展示建议的下一步和可选练习](../docs/images/今日学习-1280.png)

## 第一次登录

1. 保持启动窗口打开，用窗口里的激活码注册超级管理员。激活码 10 分钟内有效。若尚未注册且已过期，可重启服务。
2. 登录后选择邀请普通学员，生成一次性邀请码，点「在本机注册学员」。用另一个账号完成注册，妥善保管密码。
3. 用学员账号打开「今日学习」。先试「动手实验」，主动保存后再换条件练一次。想试隔天回忆，请到「看图记忆」预约还原。
4. 收尾时保存练习，回到启动窗口按 Ctrl+C 停止。下次用原来的学员账号登录。

## 给反馈时，保留看得见的依据

学员可以把老师说的「先检查第一盒还有几个空位」存成下次的检查动作。再练时先写判断，再对照建议，从自己的理由中选出依据。可以给出一句具体的肯定，例如「你先说出了第一盒最多放十支，再决定移几支」。

<p align="center">
  <img src="../docs/images/教师备课-390.png" width="29%" alt="备课卡和教师追问">
  <img src="../docs/images/指导动作-390.png" width="29%" alt="记录下一次要检查的动作">
  <img src="../docs/images/我的变化-390.png" width="29%" alt="回看自己在建议出现前写下的理由">
</p>

## 可选组件

基础学习使用 Python 标准库和 SQLite。以下命令均在**仓库根目录**执行。

- **课程制作与测试**需要本地 Node.js，已使用 Node.js 24 验证。内置讲义阅读和日常练习无需 Node.js。浏览器回归脚本另需 Windows 上的 Chrome。
- **FSRS 间隔复习**使用仓库根目录的[锁定依赖](../requirements-fsrs.txt)，两个版本共享该依赖目录，各自使用独立数据库。未安装时可进行普通错题复习。需要时运行下面的命令，该命令访问包索引。

```powershell
python -m pip install --require-hashes --only-binary=:all: --target "依赖" -r requirements-fsrs.txt
```

- **文字 PDF 导入**可在独立虚拟环境中按[锁定文件](../requirements-pdf.txt)安装 [pypdf 6.21.4](https://pypi.org/project/pypdf/6.21.4/)，并用同一环境的 Python 启动系统。缺少指定版本时会提示 PDF 待支持，仍可使用 TXT、Markdown 和常见 DOCX 正文。扫描版图片没有 OCR。以下安装命令也会访问包索引。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements-pdf.txt
.\.venv\Scripts\python.exe -B -X utf8 preview/launch.py
```

## 备份与手机访问

数据保存在 `preview/数据/`。超级管理员可在本机创建备份。恢复前先停止服务，启动中心选 2 打开独立恢复副本。副本的改动不会覆盖原库。选 4 仅用于 Windows 下的合成升级演练，需要完整仓库和根目录的 FSRS 依赖。

选 3 可尝试在可信私人 Wi-Fi 下续学，按提示确认后使用端口 8878。该模式使用明文 HTTP。不要在公共网络使用，不要向公网开放端口。详情见[学员手册](使用指南.md)。
