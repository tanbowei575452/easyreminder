# dsh-plugin-qingji-ai · 轻记 AI 网关

把 **DeepSeek Harness（DSH）当前选中的模型** 变成「轻记」（Easyreminder）的 AI 后端。
零依赖、无硬编码路径，装到任何 Windows / macOS / Linux 机器上都用同一套流程。

轻记的 AI 功能（专注监督、AI 复盘、黑白名单推荐、课表识别、桌宠对话）都要一个 OpenAI 兼容接口。
本插件在 `127.0.0.1` 起一个带令牌的本地网关，把请求转给 DSH 正在用的模型。

```
轻记 ──HTTP──▶ 127.0.0.1:8731 (dsh-plugin-qingji-ai) ──ctx.llm.stream──▶ DSH 当前模型
```

## 两种接入方式（用户二选一）

### 方式 A：走轻记内置 AI 通道（推荐，零改代码）

轻记「设置 → AI 接入」三个字段指向本机网关即可。二选一：

**A-1 一键脚本**（会先备份，用无 BOM 的 UTF-8 写入）：

```bash
python tools/wire_qingji.py              # 自动找轻记数据文件并写入
python tools/wire_qingji.py --print      # 只打印三个值，手动贴进设置
python tools/wire_qingji.py --selftest   # 不写文件，只测网关和模型
python tools/wire_qingji.py --restore    # 用最近备份回滚
```

自动查找位置：当前目录 / `~/Easyreminder` / `~/Desktop/Easyreminder` / `%LOCALAPPDATA%\Programs\轻记` 下的
`.qingji_data/qingji_data.json`；找不到就用 `--data "D:\轻记\.qingji_data\qingji_data.json"` 指定。

**A-2 手动填**（`--print` 输出的就是这三个值）：

| 字段 | 值 |
|---|---|
| 接口地址 base_url | `http://127.0.0.1:8731` |
| API Key | bridge 文件里的 `token` |
| 模型名 model | 任意（网关忽略，跟随 DSH 当前模型） |

### 方式 B：走轻记 `plugins/` 扩展协议（进阶）

把 [`plugins/dsh_ai.py`](#) 放进轻记的 `plugins` 目录，它自己读 bridge 文件、POST `/chat`。
适合想把「取 AI」这件事自己接管的人（按功能分流、加日志、换 prompt）。

> 注意：轻记当前面板只**列出** `plugins/*.py`，没有「选中插件」的入口，
> `unified_chat` 只在 `cfg["ai_plugin"]` 非空时才走插件。所以 B 需要调用方显式设置
> `ai_plugin="dsh_ai.py"`，或直接 `import dsh_ai; dsh_ai.chat(cfg, system, user)`。
> 普通用户请用方式 A。

### 另外：你完全不用本插件

轻记原生支持任何 OpenAI 兼容服务（DeepSeek 官方、OpenAI、通义、Ollama…），
在设置里选预设、填自己的 Key 即可 —— 那就是「软件内部通道」，与本插件无关。
本插件的价值只有一个：**让 DSH 里已经付过费的模型给轻记用，不用再养第二个 Key。**

## 安装

```text
plugin_manager → install_bundle → target = 本目录绝对路径
```

- 零依赖：不需要 `npm install`，没有 `node_modules`，离线可装。
- 新装即生效（`application: applied`）；改代码后要 `remove_bundle` → `install_bundle` 才会重新加载。

## 端点

| 方法 | 路径 | 鉴权 | 说明 |
|---|---|---|---|
| GET | `/health` | 否 | `{ok, service, url, port, provider, model}` |
| GET | `/v1/models` | 否 | OpenAI 模型列表（暴露当前 DSH 模型） |
| POST | `/v1/chat/completions` | 是 | OpenAI 兼容，`messages` 支持 system/assistant/user |
| POST | `/chat` | 是 | 简化版 `{system, user, max_tokens?, temperature?}` → `{text, ok}` |

鉴权：`Authorization: Bearer <token>`。

## 配置

行配置（`cordis.patch.yml`）全部可留空；也可用环境变量免改 YAML：

| 键 | 默认 | 环境变量 | 说明 |
|---|---|---|---|
| `enabled` | `true` | — | 关掉即不监听端口 |
| `host` | `127.0.0.1` | `QINGJI_AI_HOST` | 不要改成 `0.0.0.0` |
| `port` | `8731` | `QINGJI_AI_PORT` | 被占用时换（同步改轻记 base_url） |
| `token` | 空 | — | 空 = 首次自动生成并持久化，跨重启不变 |
| `bridgeFile` | 空 | `QINGJI_AI_BRIDGE_DIR` | 空 = 用户级目录 `bridge.json` |
| `provider` / `model` | 空 | — | 空 = 跟随 DSH 默认模型 |
| `maxTokens` | 空 | — | 请求未带 `max_tokens` 时使用 |
| `temperature` | 空（兜底 0.3） | — | 请求未带 `temperature` 时使用 |

bridge 文件位置规则（两侧算法一致，所以不用互相传路径）：

| 平台 | 默认 |
|---|---|
| Windows | `%LOCALAPPDATA%\dsh-qingji-ai\bridge.json` |
| macOS / Linux | `$XDG_DATA_HOME/dsh-qingji-ai/bridge.json`（默认 `~/.local/share`） |

## 排错

- **503 `NO_TARGET`**：DSH 没选默认模型 → 在 DSH 里选一个，或在 config 写死 `provider`+`model`。
- **502 `gateway_error`**：模型调用失败（额度/网络/服务商），响应里带原因。
- **401**：轻记里的 Key 与 bridge 里的 token 不一致 → 重跑 `python tools/wire_qingji.py`。
- **端口占用**：`QINGJI_AI_PORT=8732` 或改 config，并同步轻记 base_url。
- **界面提示「未填写 API Key」但配置明明有**：数据文件带 BOM，`json.loads` 直接抛异常。
  用无 BOM 的 UTF-8 重写（`wire_qingji.py` 已经这么写）。
- **插件 B 找不到 bridge**：脚本会列出所有查找过的路径，先跑 `--selftest` 确认网关活着。

## 安全

- 只监听 `127.0.0.1`，局域网与公网都访问不到。
- 每个业务请求都要 Bearer 令牌；令牌只存本地 bridge 文件。
- 不向第三方转发轻记数据，只把 prompt 交给 DSH 已配置的模型。
