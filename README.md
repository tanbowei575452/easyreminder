# 轻记 · 事项提醒

一个用 Python + [Flet](https://flet.dev) 写的轻量事项提醒应用，支持桌面（Windows）和安卓。

把要做的事轻轻放下 —— 不打卡焦虑，不堆任务清单。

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
- **多主题配色**：薄荷绿 / 天空蓝 / 樱花粉 / 暖阳橙 / 薰衣草 / 森林绿
- **自定义标签与字体**
- **双通道存储**：JSON 文件 + 本地镜像，文件丢了还能从镜像恢复
- **导出/导入**：一键生成备份文件（存到手机「下载」目录），也能从文件读回

## 运行

**必须使用项目自带的虚拟环境**（系统 Python 里可能装着 flet 1.x，与本项目不兼容）：

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install flet==0.24.1 debugpy
.venv\Scripts\python.exe src/main.py
```

数据保存在 `~/.qingji/qingji_data.json`（桌面）或应用私有目录（安卓），首次运行自动创建。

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
pyinstaller --noconfirm --clean 轻记.spec
```

产物在 `dist/轻记.exe`。

### 安卓 APK

```bash
flet build apk
```

需要 JDK 17 与 Android SDK。

## 项目结构

```
src/main.py        应用全部代码（单文件）
轻记.spec          PyInstaller 打包配置
pyproject.toml     项目元信息 + Flet 构建配置
assets/            图标资源
```

## 已知问题

- 应用内「本地镜像」通道（`client_storage`）在部分环境会超时，不影响文件存储，只是少一层备份。
- 安卓打包依赖 Gradle 拉取依赖，国内网络需配置镜像。

## License

MIT
