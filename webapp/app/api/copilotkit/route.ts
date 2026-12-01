import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import path from "node:path";
import Anthropic from "@anthropic-ai/sdk";
import OpenAI from "openai";
import { mergeTextStreamResponse } from "@/lib/anthropic-sse";
import {
  AnthropicAdapter,
  CopilotRuntime,
  OpenAIAdapter,
  copilotRuntimeNextJSAppRouterEndpoint,
} from "@copilotkit/runtime";

export const dynamic = "force-dynamic";

type RuntimeConfig = {
  provider: "proxy" | "openai" | "anthropic" | string;
  base_url: string;
  model: string;
  temperature?: number;
  api_key?: string;
};

const runtime = new CopilotRuntime({ threads: { access: "open" } });
const PY_API = (process.env.PY_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

function stripEndpoint(raw: string, suffixes: string[]) {
  const input = raw.trim();
  try {
    const parsed = new URL(input);
    let pathname = parsed.pathname.replace(/\/+$/, "");
    for (const suffix of suffixes) {
      if (pathname.endsWith(suffix)) {
        pathname = pathname.slice(0, -suffix.length);
        break;
      }
    }
    parsed.pathname = pathname.replace(/\/{2,}/g, "/");
    parsed.search = "";
    return parsed.toString().replace(/\/+$/, "");
  } catch {
    return input.replace(/\/+$/, "");
  }
}

function anthropicBase(raw: string) {
  const base = stripEndpoint(raw || "http://127.0.0.1:15721", [
    "/v1/messages",
    "/messages",
    "/chat/completions",
  ]);
  return base.endsWith("/v1") ? base : `${base}/v1`;
}

function openAIBase(raw: string) {
  return stripEndpoint(raw || "https://api.openai.com/v1", [
    "/chat/completions",
    "/v1/messages",
    "/messages",
  ]);
}

async function loadRuntimeConfig(): Promise<RuntimeConfig> {
  const tokenPath = path.resolve(process.cwd(), "..", "data", "runtime-token");
  try {
    const token = (await readFile(tokenPath, "utf8")).trim();
    if (!token) throw new Error("runtime_token_missing");
    const response = await fetch(`${PY_API}/api/internal/runtime-config`, {
      cache: "no-store",
      headers: { "X-VeriSpec-Internal": token },
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) throw new Error(`runtime_config_http_${response.status}`);
    return (await response.json()) as RuntimeConfig;
  } catch (error) {
    // 支持没有 Python 配置桥的独立部署；本地工作台正常运行时不会走这里。
    if (process.env.LLM_BASE_URL || process.env.LLM_MODEL || process.env.LLM_PROVIDER) {
      return {
        provider: process.env.LLM_PROVIDER || "proxy",
        base_url: process.env.LLM_BASE_URL || "http://127.0.0.1:15721",
        model: process.env.LLM_MODEL || "Codex-opus-4-8[1M]",
        api_key: process.env.LLM_API_KEY || process.env.ANTHROPIC_API_KEY || "",
      };
    }
    throw error;
  }
}

// 本地代理把回复拆成多个 text block；合并后再交给 CopilotKit。
// 同时关闭 thinking，避免推理块被前端丢弃后界面一直没有可见文本。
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
  const response = await fetch(input as RequestInfo, init);
  return mergeTextStreamResponse(response);
};

function createAdapter(config: RuntimeConfig) {
  if (config.provider === "openai") {
    return new OpenAIAdapter({
      openai: new OpenAI({
        apiKey: config.api_key || "missing-key",
        baseURL: openAIBase(config.base_url),
        timeout: 60_000,
        maxRetries: 1,
      }),
      model: config.model || "gpt-4.1-mini",
      keepSystemRole: true,
      disableParallelToolCalls: true,
    });
  }

  return new AnthropicAdapter({
    anthropic: new Anthropic({
      apiKey: config.api_key || (config.provider === "proxy" ? "local-proxy" : "missing-key"),
      fetch: mergedFetch,
      baseURL: anthropicBase(config.base_url),
      timeout: 60_000,
      maxRetries: 1,
      defaultHeaders:
        config.provider === "proxy"
          ? {
              "user-agent": "claude-cli/1.0 (external)",
              "x-opencode-session": process.env.LLM_SESSION_ID || randomUUID(),
            }
          : undefined,
    }),
    model: config.model || "claude-sonnet-4-5",
  });
}

export async function POST(request: Request) {
  try {
    const config = await loadRuntimeConfig();
    const { handleRequest } = copilotRuntimeNextJSAppRouterEndpoint({
      runtime,
      serviceAdapter: createAdapter(config),
      endpoint: "/api/copilotkit",
    });
    return handleRequest(request);
  } catch (error) {
    console.error("[VeriSpec] 无法读取模型运行配置", error);
    return Response.json(
      { error: "runtime_config_unavailable", message: "模型配置服务不可用，请确认 Python 后端已启动。" },
      { status: 503 }
    );
  }
}
