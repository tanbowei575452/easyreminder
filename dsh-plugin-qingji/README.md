# dsh-plugin-qingji v1.2.0

让 DeepSeek Harness（DSH）里的 Agent 直接读写「轻记」桌面应用的数据：**待办 / 习惯 / 约束 / 比赛 / 纪念日、课表、专注记录、标签、主题设置**。纯数据互通，不改轻记本体、不重新打包轻记。

## 原理

- 本体是一个 stdio **MCP server**，通过 DSH 的 `@deepseek-ai/dsh-mcp-client` 挂载成 18 个工具。
- 数据直接在轻记的 `qingji_data.json` 上读写，采用「备份 `.dsh-bak` + 临时文件 + 原子 rename」写入，避免半写损坏。
- 默认数据文件依次尝试：`D:\轻记\.qingji_data\qingji_data.json`、安装目录下的 `%LOCALAPPDATA%\轻记\.qingji_data\qingji_data.json`、当前工作目录/插件目录。
- 便携版或自定义位置：设环境变量 `QINGJI_DATA_FILE` 指向你的 `qingji_data.json` 即可。

## 本机已接入

本插件已挂载到 DSH 的 desktop profile（`~/.dsh/profiles/desktop/cordis.patch.yml`，区块 `qingji MCP BEGIN/END`）。**重启 DSH 后生效**，Agent 会自动看到 `qingji_*` 工具。

> 撤销：删掉 `cordis.patch.yml` 里的 `qingji MCP BEGIN/END` 区块，重启 DSH。原配置已备份为 `cordis.patch.yml.bak-qingji-*`。

## 通用安装（其他机器 / 其他 profile）

1. 装好 Node.js（>=18）与轻记。
2. 把本目录放到任意位置，进入目录执行 `npm install`。
3. 挂载方式二选一：
   - **命令行**：在目标 profile 下执行 `dsh plugin add <本目录路径>`（bundle 的 `cordis.patch.yml` 会自动挂载）。
   - **手工**：在 profile 的 `cordis.patch.yml` 追加下面这段，并按需改路径：

     ```yaml
     - insert:
         - id: mcp-qingji
           name: '@deepseek-ai/dsh-mcp-client'
           config:
             serverName: qingji
             transport: stdio
             command: 'D:\Program Files\node.exe'
             args:
               - 'C:\Users\SCEACE\Easyreminder\dsh-plugin-qingji\lib\index.js'
             toolCallTimeoutMs: 30000
     ```

4. 重启 DSH。

## 工具一览（18 个）

| 工具 | 作用 |
|---|---|
| `qingji_status` | 连接状态、数据文件、各类数量 |
| `qingji_list_items` | 列事项，支持类型/完成/象限/关键词过滤 |
| `qingji_get_item` | 按 id 或标题看完整字段 |
| `qingji_add_item` | 新增事项（标题/类型/象限/提醒时间…） |
| `qingji_update_item` | 修改事项字段 |
| `qingji_complete_item` | 完成/打卡：habit/limit 只打卡当天，普通事项写 done + doneAt |
| `qingji_delete_item` | 删除（移入回收站） |
| `qingji_list_trash` | 回收站 |
| `qingji_restore_item` | 从回收站恢复 |
| `qingji_list_courses` | 课表（可按星期过滤） |
| `qingji_add_course` | 加课（星期/起止时间/老师/地点） |
| `qingji_update_course` | 改课 |
| `qingji_delete_course` | 删课 |
| `qingji_list_tags` | 标签列表 |
| `qingji_add_tag` | 新增标签 |
| `qingji_list_focus` | 最近专注记录 |
| `qingji_get_settings` | 读设置 + 我的主题列表（API Key 只显示是否已配置） |
| `qingji_update_settings` | 改主题/字体/吉祥物/弹窗样式/专注断网等，带值校验 |

**象限键**：`q1` 重要紧急、`q2` 重要不紧急、`q3` 不重要紧急、`q4` 不重要不紧急。

**类型键**：`todo` 待办、`habit` 习惯、`limit` 约束、`course` 课程、`contest` 比赛、`anniversary` 纪念日。

**完成语义（与轻记 v3.0 完全一致）**：`habit`/`limit` 用 `qingji_complete_item(done=true)` 只会给 `checkinDays` 加上今天（`YYYY-MM-DD`），绝不写永久 `done`，所以每天都能重新打卡；`done=false` 则取消今天的打卡。其余类型写 `done` 与毫秒时间戳 `doneAt`，统计热力图靠它归集。`qingji_list_items(done=…)` 对习惯/约束按"今天是否打卡"过滤。事项详情里的 `doneToday`、`checkinDays`、`doneAt` 可直接读取。

**提醒时间**格式：`YYYY-MM-DD HH:MM`，如 `2026-11-30 09:00`。

## 使用示例（在 DSH 里对 Agent 说）

- “帮我看看轻记里有哪些没完成的事” → `qingji_list_items(done=false)`
- “加一个明天下午 3 点交报告的待办，重要且紧急” → `qingji_add_item(title=交报告, remindAt=…, quadrant=q1)`
- “把‘写周报’标记完成” → 先 `qingji_get_item(query=写周报)` 拿 id，再 `qingji_complete_item`
- “今天背单词打卡” → `qingji_complete_item(id=…, done=true)`，习惯只打卡今天，不会永久完成
- “周一上午 8:30 到 10:00 加一节高数，王老师，A101” → `qingji_add_course`
- “把轻记主题换成宣纸清单” → `qingji_update_settings(settings={theme: paper_ink})`
- “换成我的主题并改完成弹窗文案” → 先 `qingji_get_settings` 取 `myThemes` 里的 id，再 `qingji_update_settings(settings={active_theme_id: …, popup_title: …})`

## 注意事项

- **轻记正开着时**：`qingji_status` 的 `clientRunning` 会显示运行状态，写操作的返回里也会自动带上覆盖提醒。轻记内存里的数据在保存时仍可能覆盖外部写入，用 DSH 改完数据后建议**重启轻记**再看；或改之前先关掉轻记。
- API Key 不会通过工具返回明文，只显示是否已配置，避免泄露。
- 写入前会生成 `qingji_data.json.dsh-bak` 备份，需要时可手动回滚。

## 自测

```bash
node lib/self-test.mjs
```

会用临时数据文件跑通全部 18 个工具，不碰真实数据。
