// dsh-plugin-qingji —— 轻记数据互通 MCP server（stdio）
//
// 设计原则：
// - 只做数据互通：读写轻记的 qingji_data.json，不改轻记本体、不重新打包。
// - 纯 Node 内置模块 + MCP SDK，不依赖 Python/flet。
// - 所有写入走「备份 + 临时文件 + 原子 rename」，避免半写损坏数据。
// - 数据文件可用环境变量 QINGJI_DATA_FILE 覆盖（便携版 / 自测用）。
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PLUGIN_DIR = path.resolve(__dirname, '..');

// ───────────────────────────── 数据文件定位 ─────────────────────────────
function findDataFile() {
  const env = (process.env.QINGJI_DATA_FILE || '').trim();
  if (env) return path.resolve(env);
  const local = process.env.LOCALAPPDATA || path.join(process.env.USERPROFILE || '', 'AppData', 'Local');
  const candidates = [
    // 不写死任何本机盘符：按主程序真实落点顺序找
    path.join(local, '轻记', '.qingji_data', 'qingji_data.json'),
    path.join(local, '轻记', 'data', 'qingji_data.json'),
    path.join(PLUGIN_DIR, '..', '.qingji_data', 'qingji_data.json'),
    path.join(process.cwd(), '.qingji_data', 'qingji_data.json'),
  ];
  for (const c of candidates) {
    try { if (fs.existsSync(c)) return path.resolve(c); } catch { /* ignore */ }
  }
  return path.resolve(candidates[0]);
}

function readData() {
  const file = findDataFile();
  if (!fs.existsSync(file)) {
    throw new Error(`轻记数据文件不存在：${file}（可设 QINGJI_DATA_FILE 指定）`);
  }
  let raw = fs.readFileSync(file, 'utf8');
  if (raw.charCodeAt(0) === 0xFEFF) raw = raw.slice(1);
  const data = JSON.parse(raw);
  if (!data || typeof data !== 'object') throw new Error('数据文件内容不是对象');
  if (!Array.isArray(data.items)) data.items = [];
  if (!Array.isArray(data.trash)) data.trash = [];
  if (!Array.isArray(data.tags)) data.tags = [];
  if (!Array.isArray(data.courses)) data.courses = [];
  if (!Array.isArray(data.focus_records)) data.focus_records = [];
  return data;
}

let _wroteThisCall = false;
function writeData(data) {
  const file = findDataFile();
  const dir = path.dirname(file);
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
  try { fs.copyFileSync(file, file + '.dsh-bak'); } catch { /* 首次写入无备份 */ }
  const tmp = file + '.dsh-tmp';
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2), 'utf8');
  fs.renameSync(tmp, file);
  _wroteThisCall = true;
}

// ───────────────────────────── 工具函数 ─────────────────────────────
const TYPE_VALUES = ['todo', 'habit', 'limit', 'course', 'contest', 'anniversary'];
const TYPE_NAMES = {
  todo: '待办', habit: '日常习惯', limit: '约束', course: '课程',
  contest: '比赛事项', anniversary: '纪念日',
};
const QUAD = {
  q1: { important: true, urgent: true, name: '重要且紧急' },
  q2: { important: true, urgent: false, name: '重要不紧急' },
  q3: { important: false, urgent: true, name: '不重要但紧急' },
  q4: { important: false, urgent: false, name: '不重要不紧急' },
};
function quadrantOf(it) {
  const imp = it.important !== false;
  const urg = it.urgent === true;
  for (const k of ['q1', 'q2', 'q3', 'q4']) {
    if (QUAD[k].important === imp && QUAD[k].urgent === urg) return k;
  }
  return 'q2';
}
function setQuadrant(it, q) {
  const meta = QUAD[q];
  if (!meta) return;
  it.important = meta.important;
  it.urgent = meta.urgent;
  it.prio = q;
}
function uid() {
  return `i${Date.now()}${Math.floor(1000 + Math.random() * 9000)}`;
}

// ── 与轻记 v3.0 主程序对齐的完成/打卡语义 ──
// 主程序里 habit/limit 只写 checkinDays 的当天格，绝不写永久 done；
// 普通事项写 done + doneAt（毫秒时间戳，统计热力图要用）。
function todayKey() {
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
function isHabitLike(it) {
  return !!it && (it.type === 'habit' || it.type === 'limit');
}
function setCheckin(it, ds, on) {
  if (!Array.isArray(it.checkinDays)) it.checkinDays = [];
  if (on) {
    if (!it.checkinDays.includes(ds)) {
      it.checkinDays.push(ds);
      it.checkinDays.sort();
    }
  } else {
    it.checkinDays = it.checkinDays.filter((x) => x !== ds);
  }
}
function applyDone(it, done) {
  if (isHabitLike(it)) {
    setCheckin(it, todayKey(), !!done);
    // 清掉历史误写的永久完成态，否则轻记加载时会当成"已完成"隐藏掉
    it.done = false;
    delete it.doneAt;
  } else {
    it.done = !!done;
    if (done) it.doneAt = Date.now();
    else delete it.doneAt;
  }
}
function isDoneToday(it) {
  if (isHabitLike(it)) return (it.checkinDays || []).includes(todayKey());
  return !!it.done;
}

// 轻记客户端是否正在运行（用于提示外部写入可能被内存态覆盖）
let _runningCheckedAt = 0;
let _clientRunningCache = false;
function qingjiRunning() {
  const now = Date.now();
  if (now - _runningCheckedAt < 10000) return _clientRunningCache;
  _runningCheckedAt = now;
  try {
    const out = execFileSync(
      'tasklist',
      ['/FI', 'IMAGENAME eq 轻记.exe', '/FO', 'CSV', '/NH'],
      { encoding: 'utf8', timeout: 3000, windowsHide: true },
    );
    _clientRunningCache = /轻记\.exe/i.test(out);
  } catch {
    _clientRunningCache = false;
  }
  return _clientRunningCache;
}

function itemView(it) {
  return {
    id: it.id,
    title: it.title || it.name || '',
    type: it.type || 'todo',
    typeName: TYPE_NAMES[it.type || 'todo'] || it.type,
    done: !!it.done,
    pinned: !!it.pinned,
    quadrant: quadrantOf(it),
    quadrantName: QUAD[quadrantOf(it)].name,
    remindAt: it.remindAt || '',
    reminderTime: it.reminderTime || '',
    tagIds: it.tagIds || [],
    weekdays: it.weekdays || [],
    durationNum: it.durationNum ?? 1,
    durationUnit: it.durationUnit || 'day',
    repeatYearly: !!it.repeatYearly,
    createdAt: it.createdAt || null,
    checkinDays: Array.isArray(it.checkinDays) ? it.checkinDays : [],
    doneAt: it.doneAt || null,
    doneToday: isDoneToday(it),
  };
}
function findItem(data, id) {
  return data.items.find((x) => x.id === id) || null;
}
function matchItem(it, query) {
  if (!query) return true;
  const q = String(query).toLowerCase();
  return String(it.id || '').toLowerCase().includes(q) ||
         String(it.title || it.name || '').toLowerCase().includes(q);
}

const ok = (obj) => ({
  content: [{ type: 'text', text: typeof obj === 'string' ? obj : JSON.stringify(obj, null, 2) }],
});
const fail = (msg) => ({
  content: [{ type: 'text', text: `轻记操作失败：${msg}` }],
  isError: true,
});
function guard(fn) {
  return async (...args) => {
    _wroteThisCall = false;
    try {
      const r = await fn(...args);
      // 写入成功且轻记客户端在跑：在返回里明确提示可能被内存态覆盖
      if (_wroteThisCall && qingjiRunning() && r && !r.isError &&
          r.content?.[0]?.type === 'text') {
        try {
          const o = JSON.parse(r.content[0].text);
          o.note = '轻记客户端正在运行：外部写入可能被它下次保存覆盖，建议改完重启轻记再看。';
          r.content[0].text = JSON.stringify(o, null, 2);
        } catch { /* 非 JSON 文本不注入 */ }
      }
      return r;
    } catch (e) { return fail(e?.message || String(e)); }
  };
}

// ───────────────────────────── MCP server ─────────────────────────────
const server = new McpServer({ name: 'qingji', version: '1.1.0' });

server.tool(
  'qingji_status',
  '查看轻记数据桥接状态：数据文件路径、是否存在、事项/课表/标签/专注记录数量。用来自检连接是否正常。',
  {},
  guard(async () => {
    const file = findDataFile();
    const exists = fs.existsSync(file);
    let counts = null;
    if (exists) {
      const d = readData();
      counts = {
        items: d.items.length,
        undone: d.items.filter((x) => !x.done).length,
        courses: (d.courses || []).length,
        tags: (d.tags || []).length,
        focusRecords: (d.focus_records || []).length,
        trash: (d.trash || []).length,
      };
    }
    const clientRunning = qingjiRunning();
    return ok({
      connected: exists,
      dataFile: file,
      clientRunning,
      note: !exists
        ? '数据文件不存在，请确认已安装轻记，或设置环境变量 QINGJI_DATA_FILE 指向 qingji_data.json。'
        : clientRunning
          ? '轻记客户端正在运行：外部写入可能被它下次保存覆盖，改完建议重启轻记再看。'
          : '轻记客户端未运行，此时通过本插件写入最安全。',
      counts,
    });
  })
);

server.tool(
  'qingji_list_items',
  '列出轻记事项。可按类型/完成状态/象限/关键词过滤，返回精简字段（含 id，供后续操作使用）。类型：todo待办 habit习惯 limit约束 course课程 contest比赛 anniversary纪念日；象限：q1重要紧急 q2重要不紧急 q3不重要紧急 q4不重要不紧急。',
  {
    type: z.enum(TYPE_VALUES).optional().describe('按类型过滤，不填则全部'),
    done: z.boolean().optional().describe('按完成状态过滤，不填则全部'),
    quadrant: z.enum(['q1', 'q2', 'q3', 'q4']).optional().describe('按四象限过滤'),
    keyword: z.string().optional().describe('标题或 id 关键词（模糊）'),
    limit: z.number().int().min(1).max(500).optional().describe('最多返回条数，默认 100'),
  },
  guard(async ({ type, done, quadrant, keyword, limit }) => {
    const d = readData();
    let rows = d.items.slice();
    if (type) rows = rows.filter((x) => (x.type || 'todo') === type);
    // 习惯/约束按"今天是否打卡"判断，普通事项按 done 判断（与轻记一致）
    if (done !== undefined) rows = rows.filter((x) => isDoneToday(x) === done);
    if (quadrant) rows = rows.filter((x) => quadrantOf(x) === quadrant);
    if (keyword) rows = rows.filter((x) => matchItem(x, keyword));
    const total = rows.length;
    rows = rows.slice(0, limit || 100);
    return ok({ total, returned: rows.length, items: rows.map(itemView) });
  })
);

server.tool(
  'qingji_get_item',
  '按 id 或标题关键词查看一条事项的完整字段（含所有原始字段），用于精确修改前先读取。',
  { query: z.string().min(1).describe('事项 id 或标题关键词') },
  guard(async ({ query }) => {
    const d = readData();
    let it = findItem(d, query);
    if (!it) {
      const hits = d.items.filter((x) => matchItem(x, query));
      if (hits.length === 1) it = hits[0];
      else if (hits.length > 1) {
        return ok({ matches: hits.map(itemView), hint: '匹配到多条，请用 id 精确指定' });
      }
    }
    if (!it) return fail(`未找到事项：${query}`);
    // 原始字段全保留，同时带上 itemView 的计算字段（quadrant/doneToday 等）
    return ok({ ...it, ...itemView(it) });
  })
);

server.tool(
  'qingji_add_item',
  '新增一条轻记事项。至少给 title。type 默认 todo。注意 habit/limit 是每日习惯/约束，完成状态按当天打卡记录算，不会永久标记完成。remindAt 格式 YYYY-MM-DD HH:MM（如 2026-11-30 09:00），留空表示不提醒。quadrant 用四象限键，会自动换算 important/urgent。',
  {
    title: z.string().min(1).describe('事项标题（必填）'),
    type: z.enum(TYPE_VALUES).optional().describe('类型，默认 todo'),
    quadrant: z.enum(['q1', 'q2', 'q3', 'q4']).optional().describe('四象限，默认 q2'),
    remindAt: z.string().optional().describe('提醒时间 YYYY-MM-DD HH:MM，留空不提醒'),
    durationNum: z.number().min(0).optional().describe('持续数量（习惯/约束用），默认 1'),
    durationUnit: z.string().optional().describe('持续单位 day/week/month，默认 day'),
    tagIds: z.array(z.string()).optional().describe('标签 id 列表'),
    weekdays: z.array(z.number().int()).optional().describe('星期列表，1=周一…7=周日（课程/习惯用）'),
    repeatYearly: z.boolean().optional().describe('是否每年重复（纪念日/比赛用）'),
    limitPeriod: z.enum(['day', 'week', 'month']).optional().describe('约束周期，默认 month'),
    limitCount: z.number().int().min(0).optional().describe('约束周期最多次数，默认 1'),
  },
  guard(async (args) => {
    const d = readData();
    const it = {
      id: uid(), done: false, pinned: false,
      createdAt: Date.now(),
      title: args.title,
      type: args.type || 'todo',
      remindAt: args.remindAt || '',
      firedAt: '',
      durationNum: args.durationNum ?? 1,
      durationUnit: args.durationUnit || 'day',
      tagIds: args.tagIds || [],
      weekdays: args.weekdays || [],
      repeatYearly: !!args.repeatYearly,
    };
    setQuadrant(it, args.quadrant || 'q2');
    if (args.type === 'habit' || args.type === 'limit') {
      it.checkinDays = [];
    }
    if ((args.type || 'todo') === 'limit') {
      it.limitPeriod = args.limitPeriod || 'month';
      it.limitCount = args.limitCount ?? 1;
      it.limitUsages = {};
    }
    d.items.unshift(it);
    writeData(d);
    return ok({ added: true, item: itemView(it) });
  })
);

const PATCH_FIELDS = [
  'title', 'type', 'remindAt', 'reminderTime', 'durationNum', 'durationUnit',
  'repeatYearly', 'pinned', 'weekdays', 'tagIds', 'limitPeriod', 'limitCount',
];
server.tool(
  'qingji_update_item',
  '修改一条已有事项的字段。先用 qingji_get_item 看当前值，再传要改的字段。可用 quadrant 改象限（自动换算 important/urgent）。',
  {
    id: z.string().min(1).describe('事项 id（必填）'),
    title: z.string().optional(),
    type: z.enum(TYPE_VALUES).optional(),
    quadrant: z.enum(['q1', 'q2', 'q3', 'q4']).optional(),
    remindAt: z.string().optional().describe('YYYY-MM-DD HH:MM，传空串表示清除提醒'),
    reminderTime: z.string().optional().describe('提醒时间点（如 09:00），传空串表示清除'),
    durationNum: z.number().optional(),
    durationUnit: z.string().optional(),
    repeatYearly: z.boolean().optional(),
    pinned: z.boolean().optional(),
    weekdays: z.array(z.number().int()).optional(),
    tagIds: z.array(z.string()).optional(),
    limitPeriod: z.enum(['day', 'week', 'month']).optional(),
    limitCount: z.number().int().min(0).optional(),
  },
  guard(async (args) => {
    const d = readData();
    const it = findItem(d, args.id);
    if (!it) return fail(`未找到事项：${args.id}`);
    for (const k of PATCH_FIELDS) {
      if (Object.prototype.hasOwnProperty.call(args, k)) it[k] = args[k];
    }
    if (args.quadrant) setQuadrant(it, args.quadrant);
    writeData(d);
    return ok({ updated: true, item: itemView(it) });
  })
);

server.tool(
  'qingji_complete_item',
  '把事项标记为完成或未完成（不删除，仍留在列表里）。habit/limit 按轻记语义只打卡今天、不写永久 done；其余事项写 done + doneAt（统计热力图要用）。',
  {
    id: z.string().min(1).describe('事项 id'),
    done: z.boolean().describe('true=完成/打卡今天，false=取消完成/取消今天打卡'),
  },
  guard(async ({ id, done }) => {
    const d = readData();
    const it = findItem(d, id);
    if (!it) return fail(`未找到事项：${id}`);
    applyDone(it, done);
    writeData(d);
    return ok({
      id,
      done: isDoneToday(it),
      title: it.title || it.name || '',
      kind: isHabitLike(it) ? 'checkin' : 'done',
      note: isHabitLike(it)
        ? `已${done ? '打卡' : '取消打卡'} ${todayKey()}；习惯/约束不会永久标记完成。`
        : '',
      item: itemView(it),
    });
  })
);

server.tool(
  'qingji_delete_item',
  '删除事项（与轻记一致：移入回收站，不是硬删除，可在回收站恢复）。',
  { id: z.string().min(1).describe('事项 id') },
  guard(async ({ id }) => {
    const d = readData();
    const idx = d.items.findIndex((x) => x.id === id);
    if (idx < 0) return fail(`未找到事项：${id}`);
    const [it] = d.items.splice(idx, 1);
    it.deletedAt = Date.now();
    d.trash.unshift(it);
    // 与轻记主程序 TRASH_LIMIT 保持一致（5），避免外部写入后加载时被截断
    d.trash = d.trash.slice(0, 5);
    writeData(d);
    return ok({ deleted: true, id, title: it.title || it.name || '' });
  })
);

server.tool(
  'qingji_list_trash',
  '查看回收站里的事项（可据此用 qingji_restore_item 恢复）。',
  { limit: z.number().int().min(1).max(200).optional().describe('最多返回条数，默认 50') },
  guard(async ({ limit }) => {
    const d = readData();
    const rows = (d.trash || []).slice(0, limit || 50);
    return ok({
      total: (d.trash || []).length,
      items: rows.map((x) => ({ id: x.id, title: x.title || x.name || '', deletedAt: x.deletedAt || null })),
    });
  })
);

server.tool(
  'qingji_restore_item',
  '从回收站恢复一条事项回列表。',
  { id: z.string().min(1).describe('回收站里的事项 id') },
  guard(async ({ id }) => {
    const d = readData();
    const idx = (d.trash || []).findIndex((x) => x.id === id);
    if (idx < 0) return fail(`回收站里未找到：${id}`);
    const [it] = d.trash.splice(idx, 1);
    delete it.deletedAt;
    d.items.unshift(it);
    writeData(d);
    return ok({ restored: true, item: itemView(it) });
  })
);

// ── 课表 ──
server.tool(
  'qingji_list_courses',
  '查看课表。day=1..7 表示周一到周日；不填返回全部课程。start/end 是浮点小时（如 8.5 表示 8:30）。',
  { day: z.number().int().min(1).max(7).optional().describe('按星期过滤，1=周一…7=周日') },
  guard(async ({ day }) => {
    const d = readData();
    let rows = (d.courses || []).slice();
    if (day) rows = rows.filter((c) => Number(c.day) === day);
    rows.sort((a, b) => (a.day - b.day) || (a.start - b.start));
    return ok({ total: rows.length, courses: rows });
  })
);

server.tool(
  'qingji_add_course',
  '添加一节课到课表。day 1=周一…7=周日，start/end 用浮点小时（8.5=8:30，14=14:00）。',
  {
    name: z.string().min(1).describe('课程名（必填）'),
    day: z.number().int().min(1).max(7).describe('星期 1=周一…7=周日'),
    start: z.number().min(0).max(24).describe('开始时间，浮点小时，如 8.5'),
    end: z.number().min(0).max(24).describe('结束时间，浮点小时，如 10.0'),
    teacher: z.string().optional().describe('老师'),
    place: z.string().optional().describe('地点'),
    weeks: z.string().optional().describe('周次说明，如「1-16周」'),
    color: z.string().optional().describe('颜色 #RRGGBB'),
  },
  guard(async (args) => {
    if (args.end <= args.start) return fail('结束时间必须晚于开始时间');
    const d = readData();
    const c = {
      id: uid(), name: args.name, day: args.day,
      start: args.start, end: args.end,
      teacher: args.teacher || '', place: args.place || '',
      weeks: args.weeks || '',
      color: args.color || '#4AAFA6',
    };
    d.courses.push(c);
    writeData(d);
    return ok({ added: true, course: c });
  })
);

server.tool(
  'qingji_update_course',
  '修改一节课。先查 qingji_list_courses 拿 id，再传要改的字段。',
  {
    id: z.string().min(1).describe('课程 id'),
    name: z.string().optional(),
    day: z.number().int().min(1).max(7).optional(),
    start: z.number().min(0).max(24).optional(),
    end: z.number().min(0).max(24).optional(),
    teacher: z.string().optional(),
    place: z.string().optional(),
    weeks: z.string().optional(),
    color: z.string().optional(),
  },
  guard(async (args) => {
    const d = readData();
    const c = (d.courses || []).find((x) => x.id === args.id);
    if (!c) return fail(`未找到课程：${args.id}`);
    const start = args.start ?? c.start;
    const end = args.end ?? c.end;
    if (end <= start) return fail('结束时间必须晚于开始时间');
    for (const k of ['name', 'day', 'start', 'end', 'teacher', 'place', 'weeks', 'color']) {
      if (Object.prototype.hasOwnProperty.call(args, k)) c[k] = args[k];
    }
    writeData(d);
    return ok({ updated: true, course: c });
  })
);

server.tool(
  'qingji_delete_course',
  '删除一节课。',
  { id: z.string().min(1).describe('课程 id') },
  guard(async ({ id }) => {
    const d = readData();
    const before = (d.courses || []).length;
    d.courses = (d.courses || []).filter((x) => x.id !== id);
    if (d.courses.length === before) return fail(`未找到课程：${id}`);
    writeData(d);
    return ok({ deleted: true, id });
  })
);

// ── 标签 ──
server.tool(
  'qingji_list_tags',
  '查看所有标签（新增事项时用 tagIds 关联标签 id）。',
  {},
  guard(async () => {
    const d = readData();
    return ok({ tags: d.tags || [] });
  })
);

server.tool(
  'qingji_add_tag',
  '新增一个标签。',
  {
    name: z.string().min(1).describe('标签名'),
    color: z.string().optional().describe('颜色 #RRGGBB'),
  },
  guard(async ({ name, color }) => {
    const d = readData();
    // 加随机尾数，避免同一毫秒连加两个标签时 id 撞车
    const tag = {
      id: `t_${Date.now()}_${Math.floor(1000 + Math.random() * 9000)}`,
      name, color: color || '#6E9DD1',
    };
    d.tags.push(tag);
    writeData(d);
    return ok({ added: true, tag });
  })
);

// ── 专注 ──
server.tool(
  'qingji_list_focus',
  '查看最近的专注记录（番茄钟），含时长与状态。',
  { limit: z.number().int().min(1).max(200).optional().describe('最多返回条数，默认 20') },
  guard(async ({ limit }) => {
    const d = readData();
    const rows = (d.focus_records || []).slice(-(limit || 20)).reverse();
    return ok({ total: (d.focus_records || []).length, records: rows });
  })
);

// ── 设置 ──
const SETTING_FIELDS = [
  'theme', 'font', 'mascot', 'ui_size', 'focus_min', 'break_min',
  'focus_goal', 'remind_front', 'sys_toast', 'killfeed', 'bubble_pos',
  'bubble_size', 'grid_cols', 'schedule_term',
  // v2.23+ 完整主题 / 自定义主题字段
  'custom_color', 'active_theme_id', 'popup_accent', 'popup_title', 'popup_bg',
  'bubble_accent', 'bubble_bg',
  // v2.21+ 专注完成自动断网
  'disconnect_on_focus_done',
];
const VALID_THEMES = ['paper_ink', 'cloud_desk', 'cream_note'];
server.tool(
  'qingji_get_settings',
  '查看轻记的设置（主题/字体/吉祥物/专注时长/目标/提醒开关等）。出于安全，API Key 不会返回明文，只显示是否已配置。',
  {},
  guard(async () => {
    const d = readData();
    const settings = {};
    for (const k of SETTING_FIELDS) {
      if (Object.prototype.hasOwnProperty.call(d, k)) settings[k] = d[k];
    }
    return ok({
      settings,
      myThemes: (d.my_themes || []).map((t) => ({ id: t.id, name: t.name })),
      ai: {
        preset: d.ai_preset || '',
        model: d.ai_model || '',
        baseUrl: d.ai_base_url || '',
        apiKeyConfigured: !!(d.ai_api_key && String(d.ai_api_key).trim()),
      },
    });
  })
);

server.tool(
  'qingji_update_settings',
  '修改轻记设置。可改字段：theme主题 font字体 mascot吉祥物 ui_size界面大小 focus_min专注分钟 break_min休息分钟 focus_goal专注目标 remind_front前台提醒 sys_toast系统通知 killfeed击杀提示 bubble_pos气泡位置 bubble_size气泡大小 grid_cols列数，以及 custom_color自定义主色/active_theme_id我的主题ID/popup_accent完成弹窗色/popup_title完成弹窗文案/popup_bg完成弹窗底色/bubble_accent提示浮窗色/bubble_bg提示浮窗底色/disconnect_on_focus_done专注完成自动断网。可用主题：paper_ink（A 宣纸清单） cloud_desk（B 云朵工作台） cream_note（C 奶油手账）。旧主题已删除，桌宠只保留爱莉希雅与奶龙，默认不显示。active_theme_id 需先由 qingji_get_settings 的 myThemes 获取。其他字段不动。',
  {
    settings: z.record(z.union([z.string(), z.number(), z.boolean()]))
      .describe('要修改的设置项，键名见描述，值为字符串/数字/布尔'),
  },
  guard(async ({ settings }) => {
    const d = readData();
    const changed = {};
    for (const [k, v] of Object.entries(settings || {})) {
      if (!SETTING_FIELDS.includes(k)) continue;
      // 校验避免写进非法值后被轻记启动时重置，用户以为改成功了
      if (k === 'theme' && !VALID_THEMES.includes(String(v))) {
        return fail(`theme 只能是：${VALID_THEMES.join(', ')}`);
      }
      if ((k === 'focus_min' || k === 'break_min') &&
          (!Number.isFinite(v) || v < 1 || v > 180)) {
        return fail(`${k} 需为 1~180 的数字`);
      }
      if (['custom_color', 'popup_accent', 'popup_bg', 'bubble_accent', 'bubble_bg'].includes(k) &&
          v !== '' && !/^#[0-9A-Fa-f]{6}$/.test(String(v))) {
        return fail(`${k} 需为 #RRGGBB 色值或空串`);
      }
      if (k === 'active_theme_id' && v &&
          !(d.my_themes || []).some((t) => t.id === v)) {
        return fail(`active_theme_id「${v}」不在我的主题里；先由 qingji_get_settings 的 myThemes 取 id`);
      }
      d[k] = v;
      changed[k] = v;
    }
    if (!Object.keys(changed).length) {
      return fail('没有可修改的字段。允许字段：' + SETTING_FIELDS.join(', '));
    }
    writeData(d);
    return ok({ updated: true, changed });
  })
);

// ───────────────────────────── 启动 ─────────────────────────────
const transport = new StdioServerTransport();
await server.connect(transport);
