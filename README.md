# 轻记 · 事项提醒

一个用 Python + [Flet](https://flet.dev) 写的轻量事项提醒应用，支持桌面（Windows）和安卓。

把要做的事轻轻放下 —— 不打卡焦虑，不堆任务清单。

> **完整功能说明见 [功能介绍.docx](功能介绍.docx)**（v3.4，Word 版，含 AI 接入的两种方案）。

## 下载

不想折腾环境？直接拿成品：

[![download](https://img.shields.io/badge/download-v3.9.1-brightgreen.svg)](https://github.com/tanbowei575452/easyreminder/releases/latest)

- **便携版（推荐）**：[qingji-v3.9.1-portable.zip](https://github.com/tanbowei575452/easyreminder/releases/latest/download/qingji-v3.9.1-portable.zip)
  解压到任意目录，双击 `轻记.exe` 或 `Start.bat`
- **安装版**：[qingji-v3.9.1-setup.exe](https://github.com/tanbowei575452/easyreminder/releases/latest/download/qingji-v3.9.1-setup.exe)
  安装到本机，自动建桌面/开始菜单快捷方式，可在「设置 → 应用」里卸载

运行环境：Windows 10/11 x64，**不需要安装 Python**。数据存在程序同目录的 `.qingji_data/`，换机器整个目录拷走即可。

## 功能

| 类型 | 说明 |
|---|---|
| 待办 | 一次性事项，做完打勾 |
| 日常习惯 | 每天可打卡，带习惯分类 |
| 约束 | **每月/每周最多几次**，比如「每月只喝 1 次奶茶」；也可以设成 0 次（完全不做），破戒会被记下来 |
| 课程 | 每周固定时间的课程 |
| 比赛/项目 | 有起止时间 |
| 纪念日 | 看还剩多少天 |

其他：

- **四象限视图**：重要 × 紧急 2×2 面板，点击条目直接编辑
- **额度进度条**：约束类事项按月/周/日统计用量，一格一次，用掉变灰、超额变红
- **课表**：周视图 + 格子视图，Excel 导入 / AI 识别
- **专注**：番茄钟、专注记录、分心监督（可选 AI）
- **提醒**：独立浮窗进程 + 系统通知 + 任务栏闪动，浮窗位置/大小/吉祥物/快捷键可调
- **桌宠**：只保留爱莉希雅 / 奶龙两套形象，默认不显示，摸头、双击 AI 对话、拖拽吸附、全局热键
- **三套新美术主题**：A 宣纸清单 / B 云朵工作台 / C 奶油手账，统一 Things 3 式今日清单布局
- **自定义标签与字体**，竖屏布局
- **双通道存储**：JSON 文件 + 本地镜像，文件丢了还能从镜像恢复
- **导出/导入**：一键生成备份文件，也能从文件读回

## AI 接入（二选一）

1. **用现成服务**：设置 → AI 接入，选预设（DeepSeek / OpenAI / 通义千问 / 智谱 / Ollama / LM Studio / 自定义），填 Key。
2. **用 DSH 的模型**：装本仓库的 [`dsh-plugin-qingji-ai`](dsh-plugin-qingji-ai/README.md)，
   它在本机 `127.0.0.1:8731` 起一个 OpenAI 兼容网关，把请求转给 DeepSeek Harness 当前模型 ——
   不必再买第二份 Key。接线：`python dsh-plugin-qingji-ai/tools/wire_qingji.py`。

也可以自己写插件：把 `*.py` 放进 `plugins/`，实现 `chat(cfg, system, user)`。

## 运行

**必须使用项目自带的虚拟环境**（系统 Python 里可能装着 flet 1.x，与本项目不兼容）：

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install flet==0.24.1 debugpy
.venv\Scripts\python.exe src/main.py
```

数据保存在 `~/.qingji/qingji_data.json`（桌面）或应用私有目录（安卓），首次运行自动创建。
便携版则保存在 exe 同目录的 `.qingji_data/`。

### 在编辑器中调试

项目已带 `.vscode/launch.json`，用 VS Code 打开文件夹即可：

1. `Ctrl+Shift+P` → **Python: Select Interpreter** → 选 `.venv\Scripts\python.exe`
2. 按 `F5`，选择「**轻记：调试运行（flet）**」
3. 在 `src/main.py` 里点行号设断点

也可以 `Ctrl+Shift+B` 用任务运行，或从终端直接跑 `.venv\Scripts\python.exe src/main.py`。

> 若 VS Code 找不到解释器，用 `Ctrl+Shift+P` → Reload Window 重启窗口让它重新扫描 `.venv`。

## 打包

### Windows exe

```bash
pip install pyinstaller==6.22.3
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean 轻记.spec
```

产物在 `dist/轻记/轻记.exe`（onedir）。再执行发布组装：

```bash
.venv\Scripts\python.exe tools\build_release.py
```

会生成 `dist/轻记-便携版-v3.4.zip`（含插件，功能文档 `功能介绍.docx` 放在 zip 同级）+ `dist/功能介绍.docx`。

### 安卓 APK

```bash
flet build apk
```

需要 JDK 17 与 Android SDK。

## 项目结构

```
src/main.py             主程序（界面 / 事项 / 设置）
src/ai_providers.py     AI 统一接入（预设 + 插件协议 + 配置读取）
src/ai_client.py        OpenAI 兼容请求
src/focus.py            番茄钟
src/course.py           课表解析
src/bubble.py           提醒浮窗（独立进程）
src/pet_app.py          桌宠
src/app_guard.py        应用守护 / 黑白名单
src/killfeed.py         击杀提示
plugins/                轻记 AI 插件目录（如 dsh_ai.py）
dsh-plugin-qingji-ai/   DSH AI 网关插件（Node，零依赖）
轻记.spec               PyInstaller 打包配置
tools/                  版本资源、发布组装、一键推送
功能介绍.docx           完整功能文档（Word）
```

## 已知问题

- 应用内「本地镜像」通道（`client_storage`）在部分环境会超时，不影响文件存储，只是少一层备份。
- 安卓打包依赖 Gradle 拉取依赖，国内网络需配置镜像。

## License

MIT
