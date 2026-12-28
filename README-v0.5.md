# XiaoY-Learning · v0.5.0

[返回项目首页](README.md) · [1.0 预览版](preview/README.md)

一个本地优先、无在线 AI API 依赖的多学科学习与复习系统。以真实作答为依据，支持家庭或个人的多账户学习；不需要购买云端服务，也不是在线监考系统。

**版本：v0.5.0（早期预览）** · Python 3.12 · SQLite · 原生 HTML/CSS/JavaScript · 可选 FSRS

## 能做什么

- 课程讲义、章节题库、自由练习、每日作业、错题复习、限时模拟考试；单选、多选、判断自动评分，简答题等待人工评阅。
- 根据实际答案统计学习进展，不把未答题、未评分、计时或签到当作掌握度。
- 可选 [FSRS](https://github.com/open-spaced-repetition/py-fsrs) 安排复习；未安装时明确降级为普通错题复习。
- 独立账号、首位管理员激活与一次性邀请码；管理员维护公共题库，个人记录、FSRS、离线包和回传独立存储。电脑、手机均须登录。
- JSON 题库/记录交换；可生成无答案键的自包含 HTML/TXT/JSON 离线练习包，显式回传；支持重复回传幂等和版本验证。手机本地 HTML 是否能执行取决于浏览器，可使用 TXT 备选。

## 快速启动

要求：Python 3.12（Windows CMD 双击启动器；其他系统可尝试终端本机模式，未做完整跨平台认证）。无需 Node.js 运行系统；前端自动化测试需要 Node.js。

1. 下载或克隆本仓库到独立目录，打开项目目录。公开版示例经过通用化，建议从新数据库开始；不要将其他系统的私有库直接拷入。
2. 默认本机模式：Windows 双击 **启动学习系统.cmd**，或执行：
   ~~~sh
   python -B launch.py
   ~~~
3. 浏览器访问 http://127.0.0.1:8765/ 。首次启动窗口显示一次性激活码（10 分钟有效）；在网页注册首位管理员，设置独立密码（至少12字符）。之后直接登录。管理员可在「资料与备份 / 个人账户」生成短期邀请码，其他学员持码注册。
4. Ctrl+C 停止。不要关闭需要运行的窗口。

### 可选：真实 FSRS

无需安装任何依赖即可使用基本功能。要启用 FSRS，在项目目录中执行以下命令，将固定版本依赖安装到项目内，不改全局 Python 环境：

~~~sh
python -m pip install --require-hashes --only-binary=:all: --target "依赖" -r requirements-fsrs.txt
~~~

该安装命令会访问包索引。若离线安装，请自备匹配 requirements 的已核验 wheel，使用 pip 的 --no-index --find-links 指向本地 wheel 目录。仓库本身不分发 wheel 或第三方源码。

### 可选：手机同一可信 Wi-Fi（Windows）

双击 **手机同WiFi启动.cmd**，或执行：

~~~sh
python -B launch.py --lan-auto --no-browser
~~~

仅当找到唯一可信私有、已连接的物理 Wi-Fi IPv4 时才开启局域网监听，并在控制台显示访问地址。无法唯一确认则安全停止，不会退回到公网或全部网络接口。可用以下显式命令替代（参数请填本机实际值）：

~~~sh
python -B launch.py --lan-interface "网卡名称" --lan-ip "实际私有IPv4" --no-browser
~~~

手机连接同一可信 Wi-Fi 后打开控制台显示的地址，使用账号密码登录。默认不修改防火墙，不开放路由器端口。**LAN 是未加密 HTTP，仅限可信私有网络；请勿公网部署，勿使用公共/访客 Wi-Fi，也勿重用其他网站密码。** 公网服务器需另行设计 HTTPS、会话/限速、访问控制及安全审计。

## 数据与学习内容

| 位置 | 内容 |
| --- | --- |
| 界面/ | 原生网页界面和本地资源 |
| 内容/ | 原创通用示例题库、课程目录、AI 素养示例讲义和题库 |
| 数据/ | 运行后生成的本地数据库、各账户学习库；不会跟踪到 Git |
| requirements-fsrs.txt | 可选依赖版本和安装哈希 |

题库 JSON 使用 schema_version=1、type="questions"、唯一 batch_id、records。每题稳定 id、递增 version、course、chapter、skill、difficulty、prompt、type、options、answer、points、source、explanation、prerequisites、rubric。请参考内容/示例题库.json。客观答案按类型为 0 起始选项编号、编号数组或布尔值；简答答案为 null，rubric 为评价依据。管理员可以导入课程题库；题库版本不可覆盖。普通账户只能导入自身批改/离线回传资料，不能维护公共题库。

个人记录可导出 JSON 供独立分析及人工评阅。仅在服务已停止时备份**完整数据目录**；切勿上传数据库、账号/邀请码/会话、个人记录或私有课程资料。密码与邀请码哈希存入本地数据库，密码不存明文；不支持在线密码重置。所有使用者仍须信任持有操作系统文件权限的人。

## 开发与测试

应用仅使用 Python 标准库、SQLite（Python 自带）、浏览器原生技术；可选 FSRS 依赖位于项目本地。测试使用临时 SQLite 和随机端口，无须现有数据：

~~~sh
python -B 测试学习系统.py
python -B 测试学习反馈.py
python -B 测试课程离线.py
python -B 测试桌面界面.py
~~~

另有 Windows 私有 Wi-Fi 双账户安全回归：python -B 测试局域网.py "本机物理Wi-Fi网卡名" "实际私有IPv4" 。测试包含账户注册、并发邀请码、服务端数据隔离、角色和跨 Origin 检查。Node.js 用于 JavaScript 语法与模拟 DOM 测试；不要求在线服务。iOS/Android 真机外观和离线文件兼容性仍待更多验证。

## 实际使用的开源依赖与资料

| 实际依赖 | 版本 / 官方资源 | 许可证 |
| --- | --- | --- |
| Py-FSRS / fsrs（可选，真实间隔重复算法） | [源码](https://github.com/open-spaced-repetition/py-fsrs) · [PyPI 6.3.4](https://pypi.org/project/fsrs/6.3.4/) | MIT |
| typing-extensions（可选 FSRS 的依赖） | [源码](https://github.com/python/typing_extensions) · [PyPI 4.15.0](https://pypi.org/project/typing-extensions/4.15.0/) | PSF License |
| Python 标准库、SQLite | [Python 文档](https://docs.python.org/3/library/) · [SQLite](https://www.sqlite.org/) | Python / SQLite 原有许可，系统环境提供，不随本仓库分发 |

**学习设计与架构参考（未集成、未复制这些项目的代码）：**

- [Moodle GIFT 格式文档](https://docs.moodle.org/en/GIFT_format)：题库文本交换的参考；当前使用独立 JSON，不声称支持 GIFT。
- [Frappe Learning](https://github.com/frappe/lms)：课程 / 章节 / 课时组织方式参考；未运行 Frappe 框架。
- [Kolibri](https://learningequality.org/kolibri/) · [源码](https://github.com/learningequality/kolibri)：本地优先、学习进度与教练反馈的参考；本项目未集成 Kolibri。

本项目程序、界面和通用示例独立编写。运行依赖与参考项目各自保留原许可；详见 [NOTICE.md](NOTICE.md) 及 [第三方许可证](第三方许可证/)。

## 许可证

本项目自有源代码与通用原创示例采用 [MIT](LICENSE)。该许可不适用于使用者添加的私有材料、学习记录，也不重新许可外部项目。欢迎通过 Issues/PR 报告问题；发布问题时请提供去标识化复现步骤，不要提供任何数据库或凭据。
