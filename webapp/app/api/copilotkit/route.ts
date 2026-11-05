import { randomUUID } from "node:crypto";
import Anthropic from "@anthropic-ai/sdk";
import { mergeTextStreamResponse } from "@/lib/anthropic-sse";
import {
  AnthropicAdapter,
  CopilotRuntime,
  copilotRuntimeNextJSAppRouterEndpoint,
} from "@copilotkit/runtime";

export const dynamic = "force-dynamic";

const runtime = new CopilotRuntime();

// @ai-sdk/anthropic appends `/messages` to the base URL, so it must end in /v1.
// Accept full endpoint URLs too and reduce them to the API root.
function anthropicBase(raw?: string) {
  const input = (raw || "http://127.0.0.1:15721").trim();
  try {
    const parsed = new URL(input);
    let path = parsed.pathname.replace(/\/+$/, "");
    for (const suffix of ["/v1/messages", "/messages", "/chat/completions"]) {
      if (path.endsWith(suffix)) {
        path = path.slice(0, -suffix.length);
        break;
      }
    }
    if (!path.endsWith("/v1")) path = `${path}/v1`;
    parsed.pathname = path.replace(/\/{2,}/g, "/");
    parsed.search = "";
    return parsed.toString().replace(/\/+$/, "");
  } catch {
    return input;
  }
}

// 本地代理把回复拆成多个 text block；在这里合并成一段，避免界面被切成碎片。
// 同时关闭 thinking：推理模型的 thinking 块会被前端丢弃，等待期间界面看起来“一直加载不出字”。
const mergedFetch: typeof fetch = async (input, init) => {
  if (init?.body && typeof init.body === "string") {
    try {
      const body = JSON.parse(init.body);
      if (body && typeof body === "object" && body.stream && !body.thinking) {
        body.thinking = { type: "disabled" };
        init = { ...init, body: JSON.stringify(body) };
      }
    } catch {
      /* 非 JSON 请求保持原样 */
    }
  }
  const res = await fetch(input as RequestInfo, init);
  return mergeTextStreamResponse(res);
};

const serviceAdapter = new AnthropicAdapter({
  anthropic: new Anthropic({
    apiKey: process.env.ANTHROPIC_API_KEY || "local-proxy",
    fetch: mergedFetch,
    baseURL: anthropicBase(process.env.LLM_BASE_URL),
    defaultHeaders: {
      "user-agent": "claude-cli/1.0 (external)",
      // OpenCode proxy refuses requests without a session id.
      "x-opencode-session": process.env.LLM_SESSION_ID || randomUUID(),
    },
  }),
  model: process.env.LLM_MODEL || "claude-sonnet-4-6[1M]",
});

const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
  runtime,
  serviceAdapter,
  endpoint: "/api/copilotkit",
});

export const POST = handleRequest;
