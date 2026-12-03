// dsh-plugin-qingji-ai —— 轻记 · 本地 AI 网关（OpenAI 兼容）
//
// 职责：
// - 在 127.0.0.1 起一个带 token 鉴权的本地 HTTP 服务（默认 :8731）。
// - 暴露 OpenAI 兼容端点：POST /v1/chat/completions、GET /v1/models、GET /health。
// - 「大脑」= DSH 当前配置的模型：通过 ctx.llm.stream 直接调用，复用 DSH 的
//   服务商/Key/配额，轻记侧不必再填自己的 API Key。
// - 把 { url, token, port } 写进 bridge 文件，供轻记的 Python 插件/一次性脚本发现。
//
// 设计原则：
// - 纯 Node 内置 + DSH 自带 @deepseek-ai/*（随 dsh 安装解析，不进 profile 依赖）。
// - 鉴权走 Bearer token（与轻记 ai_client 的 Authorization: Bearer 完全对齐）。
// - token 首次生成后写进 bridge 文件并跨重启复用，保证轻记里保存的 ai_api_key 长期有效。
// - 任何 LLM 失败都返回结构化 5xx + { error: { message } }，绝不把异常抛进宿主。
import http from "node:http";
import { randomBytes } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

export const name = "dsh-plugin-qingji-ai";

export const inject = ["llm", "agentDefaultModel"];

// ─────────────────── 可移植性：不写死任何本机路径 ───────────────────
// bridge 文件落在「用户级目录」，DSH 侧负责写、轻记侧脚本按同样规则算出来读：
//   Windows: %LOCALAPPDATA%\dsh-qingji-ai\bridge.json
//   macOS/Linux: $XDG_DATA_HOME/dsh-qingji-ai/bridge.json（默认 ~/.local/share）
// 想换位置：环境变量 QINGJI_AI_BRIDGE_DIR，或插件 config.bridgeFile。
function defaultBridgeDir() {
  if (process.env.QINGJI_AI_BRIDGE_DIR) return process.env.QINGJI_AI_BRIDGE_DIR;
  if (process.platform === "win32") {
    return path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData", "Local"), "dsh-qingji-ai");
  }
  return path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share"), "dsh-qingji-ai");
}
function defaultBridgeFile() {
  return path.join(defaultBridgeDir(), "bridge.json");
}

// 配置归一化：插件不依赖 Config schema（Loader 的 Config 是可选的），
// 没有 schema 时也能工作；有 schema 时同样兼容。
// 环境变量兜底，方便不改 YAML 就换端口/地址。
function readConfig(config) {
  const c = config || {};
  const num = (v) => (v === "" || v === null || v === undefined ? null : Number(v));
  return {
    enabled: c.enabled !== false,
    host: (c.host || process.env.QINGJI_AI_HOST || "127.0.0.1").trim(),
    port: Number(c.port ?? process.env.QINGJI_AI_PORT ?? 8731),
    token: (c.token || "").trim(),
    bridgeFile: (c.bridgeFile || "").trim() || defaultBridgeFile(),
    provider: (c.provider || "").trim(),
    model: (c.model || "").trim(),
    maxTokens: num(c.maxTokens),
    temperature: num(c.temperature),
  };
}

function log(...a) {
  try {
    console.log("[qingji-ai]", ...a);
  } catch {
    /* 宿主日志不可用时静默 */
  }
}
function warn(...a) {
  try {
    console.warn("[qingji-ai]", ...a);
  } catch {
    /* 宿主日志不可用时静默 */
  }
}

// ───────────────────────────── 工具函数 ─────────────────────────────
function sendJson(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Content-Length": Buffer.byteLength(body),
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    "Access-Control-Allow-Headers": "Authorization,Content-Type",
  });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on("data", (c) => {
      size += c.length;
      if (size > 1_000_000) {
        reject(new Error("request body too large"));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    req.on("error", reject);
  });
}

function flattenContent(content) {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content.map((p) => (typeof p === "string" ? p : (p && p.text) || "")).join("");
  }
  return "";
}

function resolveTarget(ctx, config) {
  let provider = config.provider;
  let model = config.model;
  if ((!provider || !model) && ctx.agentDefaultModel) {
    try {
      const sel = ctx.agentDefaultModel.currentSelection() || {};
      provider = provider || sel.provider;
      model = model || sel.model;
    } catch (e) {
      warn("agentDefaultModel.currentSelection() 失败：", e && e.message);
    }
  }
  return { provider, model };
}

// 轻量流收集器：只关心「文本」，等价于 BlockAssembler 的文本子集。
// 协议约定（见 dsh-llm）：text-delta 累积文本；block-end 携带最终块；
// usage/finish 为终止信息。reasoning/tool-call 块对网关无意义，直接忽略。
function collectStream() {
  const texts = new Map();
  let usage;
  let finish;
  return {
    push(chunk) {
      if (!chunk || typeof chunk.type !== "string") return;
      switch (chunk.type) {
        case "text-delta":
          texts.set(chunk.index, (texts.get(chunk.index) || "") + (chunk.text || ""));
          return;
        case "block-end":
          if (chunk.block && chunk.block.type === "text") texts.set(chunk.index, chunk.block.text || "");
          return;
        case "usage":
          usage = chunk.usage;
          return;
        case "finish":
          finish = chunk.reason;
          return;
        default:
          return;
      }
    },
    text() {
      return [...texts.entries()]
        .sort((a, b) => a[0] - b[0])
        .map(([, t]) => t)
        .join("");
    },
    get usage() {
      return usage;
    },
    get finish() {
      return finish || { kind: "stop" };
    },
  };
}

async function complete(ctx, config, llmMessages, extra) {
  const { provider, model } = resolveTarget(ctx, config);
  if (!provider || !model) {
    const err = new Error("无法解析 provider/model：请在插件 config 里填 provider+model，或先选定 DSH 默认模型");
    err.code = "NO_TARGET";
    throw err;
  }
  const options = { provider, model, messages: llmMessages, purpose: "qingji-gateway" };
  if (extra && extra.maxTokens) options.maxTokens = Number(extra.maxTokens);
  else if (config.maxTokens) options.maxTokens = Number(config.maxTokens);
  const rawTemperature =
    extra && extra.temperature != null ? Number(extra.temperature) : config.temperature != null ? Number(config.temperature) : 0.3;
  // 非数字会变成 NaN 直接把底层模型调用打挂，统一回落到 0.3
  options.temperature = Number.isFinite(rawTemperature) ? rawTemperature : 0.3;

  const stream = collectStream();
  for await (const chunk of ctx.llm.stream(options)) stream.push(chunk);
  const finish = stream.finish;
  if (finish && (finish.kind === "error" || finish.kind === "aborted")) {
    const failure = finish.failure;
    const msg = (failure && failure.message) || "llm 调用终止：" + finish.kind;
    const err = new Error(msg);
    err.code = (failure && failure.code) || "LLM_" + String(finish.kind).toUpperCase();
    throw err;
  }
  return { text: stream.text(), provider, model, usage: stream.usage };
}

// ───────────────────────────── 主流程 ─────────────────────────────
export function apply(ctx, rawConfig) {
  const config = readConfig(rawConfig);
  if (!config.enabled) {
    log("已通过 config 禁用，不启动网关");
    return;
  }

  const host = config.host;
  const port = config.port;
  const bridge = config.bridgeFile;

  // token：优先 config，其次 bridge 文件里已存的（跨重启稳定），最后新生成
  let token = (config.token || "").trim();
  if (bridge) {
    try {
      if (fs.existsSync(bridge)) {
        const b = JSON.parse(fs.readFileSync(bridge, "utf8"));
        if (!token && b && b.token) token = String(b.token);
      }
    } catch {
      /* bridge 损坏则忽略，重新生成 */
    }
  }
  if (!token) {
    token = randomBytes(18).toString("hex");
    log("生成了新的网关 token（bridgeFile 已设置则会持久化）");
  }

  const publicHost = host === "0.0.0.0" ? "127.0.0.1" : host;
  const url = `http://${publicHost}:${port}`;

  async function handleChatCompletions(req, res, body) {
    let parsed;
    try {
      parsed = JSON.parse(body || "{}");
    } catch {
      sendJson(res, 400, { error: { message: "请求体不是合法 JSON", type: "invalid_request" } });
      return;
    }
    const messages = Array.isArray(parsed.messages) ? parsed.messages : [];
    const llmMessages = [];
    for (const m of messages) {
      const text = flattenContent(m && m.content);
      const role = m && m.role === "system" ? "system" : m && m.role === "assistant" ? "assistant" : "user";
      if (!text && role !== "system") continue;
      llmMessages.push({ role, content: [{ type: "text", text }] });
    }
    if (llmMessages.length === 0) {
      sendJson(res, 400, { error: { message: "messages 为空", type: "invalid_request" } });
      return;
    }
    try {
      const extra = {};
      if (parsed.max_tokens) extra.maxTokens = Number(parsed.max_tokens);
      if (parsed.temperature !== undefined) extra.temperature = Number(parsed.temperature);
      const { text, model, usage } = await complete(ctx, config, llmMessages, extra);
      sendJson(res, 200, {
        id: "chatcmpl-qingji-" + Date.now(),
        object: "chat.completion",
        model: model || "qingji-dsh",
        choices: [{ index: 0, message: { role: "assistant", content: text }, finish_reason: "stop" }],
        ...(usage ? { usage } : {}),
      });
    } catch (e) {
      warn("complete 失败：", e && e.message, e && e.code);
      const status = e && e.code === "NO_TARGET" ? 503 : 502;
      sendJson(res, status, { error: { message: (e && e.message) || String(e), type: "gateway_error" } });
    }
  }

  function route(req, res) {
    const u = (req.url || "/").split("?")[0];
    const auth = (req.headers["authorization"] || "").toString();
    const bearer = auth.replace(/^Bearer\s+/i, "").trim();

    // CORS 预检
    if (req.method === "OPTIONS") {
      res.writeHead(204, {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
        "Access-Control-Allow-Headers": "Authorization,Content-Type",
      });
      return res.end();
    }

    // 公开端点（用于发现/自检）
    if (req.method === "GET" && u === "/health") {
      const { provider, model } = resolveTarget(ctx, config);
      return sendJson(res, 200, {
        ok: true,
        service: "dsh-plugin-qingji-ai",
        url,
        port,
        provider: provider || "",
        model: model || "",
      });
    }
    if (req.method === "GET" && u === "/v1/models") {
      const { provider, model } = resolveTarget(ctx, config);
      return sendJson(res, 200, {
        object: "list",
        data: [{ id: model || "qingji-dsh", object: "model", owned_by: "dsh", provider: provider || "" }],
      });
    }

    // 其余端点一律要 token
    if (bearer !== token) {
      return sendJson(res, 401, { error: { message: "未授权：token 不匹配", type: "unauthorized" } });
    }

    if (req.method === "POST" && u === "/v1/chat/completions") {
      return readBody(req)
        .then((body) => handleChatCompletions(req, res, body))
        .catch((e) => sendJson(res, 400, { error: { message: e && e.message ? e.message : "读取请求体失败", type: "invalid_request" } }));
    }

    // 兼容：轻记 Python 插件可走的简单入口
    if (req.method === "POST" && u === "/chat") {
      return readBody(req)
        .then((body) => {
          let parsed;
          try {
            parsed = JSON.parse(body || "{}");
          } catch {
            return sendJson(res, 400, { error: { message: "请求体不是合法 JSON", type: "invalid_request" } });
          }
          const llmMessages = [];
          if (parsed.system) llmMessages.push({ role: "system", content: [{ type: "text", text: String(parsed.system) }] });
          const userText = flattenContent(parsed.user !== undefined ? parsed.user : parsed.message);
          llmMessages.push({ role: "user", content: [{ type: "text", text: userText }] });
          const extra = {};
          if (parsed.max_tokens) extra.maxTokens = Number(parsed.max_tokens);
          if (parsed.temperature !== undefined) extra.temperature = Number(parsed.temperature);
          return complete(ctx, config, llmMessages, extra)
            .then(({ text }) => sendJson(res, 200, { text, ok: true }))
            .catch((e) => sendJson(res, 502, { ok: false, error: (e && e.message) || String(e) }));
        })
        .catch((e) => sendJson(res, 400, { ok: false, error: e && e.message ? e.message : "读取请求体失败" }));
    }

    return sendJson(res, 404, { error: { message: `未知端点 ${req.method} ${u}`, type: "not_found" } });
  }

  const server = http.createServer(route);

  function writeBridge() {
    if (!bridge) return;
    try {
      const dir = path.dirname(bridge);
      if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(
        bridge,
        JSON.stringify({ service: "dsh-plugin-qingji-ai", url, host: publicHost, port, token, writtenAt: new Date().toISOString() }, null, 2),
        "utf8"
      );
      log("bridge 文件已写入：", bridge);
    } catch (e) {
      warn("bridge 文件写入失败：", e && e.message);
    }
  }

  function removeBridge() {
    if (!bridge) return;
    try {
      if (fs.existsSync(bridge)) fs.unlinkSync(bridge);
    } catch {
      /* ignore */
    }
  }

  return ctx.effect(() => {
    server.on("error", (e) => {
      const code = e && e.code;
      if (code === "EADDRINUSE") {
        // 端口被占用时网关没起来，必须删掉旧 bridge，
        // 否则轻记会以为已经连上，请求全打到别的进程上。
        warn(`端口 ${port} 被占用，网关未启动；请在 config.port 换端口`);
        removeBridge();
      } else {
        warn("HTTP 服务错误：", e && e.message);
      }
    });
    server.listen(port, host, () => {
      // 必须在 listen 成功之后再写 bridge，端口失败时不能留下「已连通」假象
      writeBridge();
      log(`轻记 AI 网关已启动：${url}（Bearer token 已就绪${bridge ? "，bridge 文件已写" : ""}）`);
    });
    return () => {
      try {
        server.close();
      } catch {
        /* ignore */
      }
      log("网关已停止");
    };
  }, "qingji-ai: http gateway");
}
