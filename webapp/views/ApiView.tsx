"use client";

import * as React from "react";
import {
  ArrowRight,
  CheckCircle2,
  Cloud,
  Cpu,
  KeyRound,
  LoaderCircle,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  TriangleAlert,
  Zap,
} from "lucide-react";
import { AsyncState } from "@/components/AsyncState";
import { api, ApiError, type ModelsResp, type Settings } from "@/lib/api";
import { cn } from "@/lib/cn";
import { Button, Chip, Field, inputCls, useToast } from "../ui";

type Provider = "proxy" | "openai" | "anthropic";

const PROVIDERS: {
  id: Provider;
  name: string;
  description: string;
  note: string;
  Icon: typeof Cpu;
  base_url: string;
  model: string;
}[] = [
  {
    id: "openai",
    name: "OpenAI 兼容",
    description: "连接 OpenAI 或任意兼容 Chat Completions 的服务",
    note: "支持 OpenAI、DeepSeek、硅基流动、vLLM",
    Icon: Sparkles,
    base_url: "https://api.openai.com/v1",
    model: "gpt-4.1-mini",
  },
  {
    id: "proxy",
    name: "localhost 网关",
    description: "连接 localhost 或私有兼容网关",
    note: "默认端口 15721",
    Icon: Cpu,
    base_url: "http://127.0.0.1:15721",
    model: "Codex-opus-4-8[1M]",
  },
  {
    id: "anthropic",
    name: "Anthropic",
    description: "连接 Anthropic 官方接口",
    note: "需要 API Key",
    Icon: Cloud,
    base_url: "https://api.anthropic.com",
    model: "claude-sonnet-4-5",
  },
];

const DEFAULTS = Object.fromEntries(PROVIDERS.map((p) => [p.id, p])) as Record<Provider, (typeof PROVIDERS)[number]>;

type TestResult = {
  ok: boolean;
  text: string;
  latency?: number;
  seen?: string;
  preview?: string;
};

export function ApiView() {
  const toast = useToast();
  const [settings, setSettings] = React.useState<Settings | null>(null);
  const [provider, setProvider] = React.useState<Provider>("openai");
  const [baseUrl, setBaseUrl] = React.useState(DEFAULTS.openai.base_url);
  const [model, setModel] = React.useState(DEFAULTS.openai.model);
  const [temperature, setTemperature] = React.useState(0);
  const [apiKey, setApiKey] = React.useState("");
  const [models, setModels] = React.useState<ModelsResp | null>(null);
  const [fetching, setFetching] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const [testing, setTesting] = React.useState(false);
  const [testResult, setTestResult] = React.useState<TestResult | null>(null);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [saveError, setSaveError] = React.useState<string | null>(null);

  const applySettings = React.useCallback((value: Settings) => {
    const next = (value.provider as Provider) || "openai";
    setSettings(value);
    setProvider(next);
    setBaseUrl(value.base_url || DEFAULTS[next].base_url);
    setModel(value.model || DEFAULTS[next].model);
    setTemperature(typeof value.temperature === "number" ? value.temperature : 0);
  }, []);

  const load = React.useCallback(() => {
    setLoadError(null);
    api.getSettings().then(applySettings).catch((error) => setLoadError(messageOf(error)));
  }, [applySettings]);

  React.useEffect(() => load(), [load]);

  const fetchModels = React.useCallback((nextProvider: Provider, nextBase: string) => {
    setFetching(true);
    api
      .models(nextProvider, nextBase)
      .then((response) => {
        setModels(response);
        if (response.models?.length === 1) setModel(response.models[0]);
      })
      .catch((error) => setModels({ models: [], source: "error", note: messageOf(error) }))
      .finally(() => setFetching(false));
  }, []);

  React.useEffect(() => {
    if (settings) fetchModels(provider, baseUrl);
    // 初次载入只拉一次，避免用户编辑 Base URL 时重复请求。
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [settings]);

  const payload = React.useMemo(() => {
    const value: Record<string, unknown> = {
      provider,
      base_url: baseUrl.trim(),
      model: model.trim(),
      temperature: Number(temperature),
    };
    if (apiKey.trim()) value.api_key = apiKey.trim();
    return value;
  }, [apiKey, baseUrl, model, provider, temperature]);

  function chooseProvider(next: Provider) {
    const preset = DEFAULTS[next];
    setProvider(next);
    setBaseUrl(preset.base_url);
    setModel(preset.model);
    setModels(null);
    setTestResult(null);
    setSaveError(null);
  }

  const runTest = React.useCallback(async (value: Record<string, unknown>) => {
    setTesting(true);
    setTestResult(null);
    try {
      const response = await api.test(value);
      if (!response.ok) throw new ApiError(400, response.error || "连接失败", response.error);
      setTestResult({
        ok: true,
        text: "服务已响应，可以用于对话",
        latency: response.latency_ms,
        seen: response.model_seen,
        preview: response.text,
      });
      return true;
    } catch (error) {
      const apiError = error as ApiError;
      setTestResult({
        ok: false,
        text:
          apiError.code === "no_credential"
            ? "缺少 API Key。填写后点击“保存并验证”。"
            : apiError.code === "no_model"
              ? "尚未选择模型。"
              : connectionMessage(messageOf(error), provider, baseUrl),
      });
      return false;
    } finally {
      setTesting(false);
    }
  }, [baseUrl, provider]);

  async function saveAndTest() {
    setSaving(true);
    setSaveError(null);
    setTestResult(null);
    try {
      await api.saveSettings(payload as never);
      const current = await api.getSettings();
      applySettings(current);
      setApiKey("");
      const ok = await runTest(payload);
      if (ok) {
        toast("配置已保存并验证");
        fetchModels(provider, baseUrl.trim());
      }
    } catch (error) {
      setSaveError(messageOf(error));
    } finally {
      setSaving(false);
    }
  }

  if (!settings && !loadError) {
    return <PageState><AsyncState state="loading" title="正在读取模型配置…" /></PageState>;
  }
  if (loadError) {
    return <PageState><AsyncState state="error" title="配置服务不可用" message={loadError} onRetry={load} /></PageState>;
  }

  const needsKey = provider !== "proxy";
  const keyReady = !needsKey || Boolean(apiKey.trim()) || Boolean(settings?.key_set);
  const currentPreset = DEFAULTS[provider];
  const options = [...new Set([model, ...(models?.models ?? [])].filter(Boolean))];
  const busy = saving || testing;

  return (
    <div className="h-full min-w-0 overflow-y-auto scroll-thin">
      <div className="mx-auto min-w-0 max-w-[1120px] px-4 pb-16 pt-20 sm:px-8 sm:pt-7">
        <header className="flex flex-col items-stretch gap-4 border-b border-ink pb-6 sm:flex-row sm:flex-wrap sm:items-end">
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-semibold tracking-[-0.025em] text-ink">模型连接</h1>
            <p className="mt-2 max-w-[64ch] text-sm leading-6 text-muted">
              选择服务、填写凭据并完成一次真实请求。验证成功后，对话会立即使用这套配置，无需重启。
            </p>
          </div>
          <ConnectionBadge result={testResult} provider={currentPreset.name} model={model} />
        </header>

        <section className="mt-7">
          <h2 className="text-sm font-semibold text-ink">选择模型服务</h2>
          <div className="mt-3 grid gap-2 md:grid-cols-3">
            {PROVIDERS.map(({ id, name, description, note, Icon }) => {
              const active = provider === id;
              return (
                <button
                  key={id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => chooseProvider(id)}
                  className={cn(
                    "flex min-h-24 items-start gap-3 rounded-lg border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40",
                    active ? "border-accent bg-accent/5" : "border-line bg-canvas hover:bg-surface"
                  )}
                >
                  <span className={cn("mt-0.5 rounded-md p-2", active ? "bg-accent/10 text-accent-ink" : "bg-surface text-muted")}>
                    <Icon className="h-4 w-4" aria-hidden />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold text-ink">{name}</span>
                    <span className="mt-1 block text-xs leading-5 text-muted">{description}</span>
                    <span className="mt-1 block text-[11px] text-muted">{note}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        <section className="mt-6 overflow-hidden rounded-xl border border-line bg-canvas lg:grid lg:grid-cols-[minmax(0,1.25fr)_minmax(18rem,0.75fr)]">
          <div className="p-5 sm:p-7">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-ink">连接配置</h2>
                <p className="mt-1 text-xs text-muted">密钥经系统加密存储，页面不会回显明文。</p>
              </div>
              <ShieldCheck className="h-5 w-5 text-ok" aria-label="服务端安全存储" />
            </div>

            <div className="mt-6 space-y-5">
              {needsKey && (
                <Field
                  label="API Key"
                  htmlFor="api_key"
                  hint={settings?.key_set ? "已保存密钥；留空表示继续使用当前密钥" : "仅保存在服务端安全存储中"}
                >
                  <div className="relative">
                    <KeyRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden />
                    <input
                      id="api_key"
                      type="password"
                      autoComplete="off"
                      className={cn(inputCls, "pl-9")}
                      value={apiKey}
                      placeholder={settings?.key_masked ? `已保存 ${settings.key_masked}` : "粘贴服务商提供的 Key"}
                      onChange={(event) => setApiKey(event.target.value)}
                    />
                  </div>
                </Field>
              )}

              <Field label="模型" htmlFor="model" hint={provider === "openai" ? "填写服务商支持的模型 ID；切换 Base URL 即可连接其他 OpenAI 兼容服务。" : "选择当前服务支持的模型。"}>
                <div className="flex gap-2">
                  <select id="model" className={cn(inputCls, "min-w-0 flex-1 cursor-pointer")} value={model} onChange={(event) => setModel(event.target.value)}>
                    <option value="">请选择模型</option>
                    {options.map((item) => <option key={item} value={item}>{item}</option>)}
                  </select>
                  <Button variant="ghost" onClick={() => fetchModels(provider, baseUrl.trim())} disabled={fetching} title="刷新模型列表">
                    <RefreshCw className={cn("h-4 w-4", fetching && "animate-spin")} aria-hidden />
                    <span className="hidden sm:inline">刷新模型</span>
                  </Button>
                </div>
                {models?.source === "error" && <p className="mt-1 text-xs text-bad-ink">模型列表不可用：{models.note}</p>}
              </Field>

              <details className="group border-t border-line pt-4">
                <summary className="cursor-pointer list-none text-sm font-medium text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40">
                  高级连接设置 <span className="ml-1 text-xs font-normal text-muted">Base URL 与温度</span>
                </summary>
                <div className="mt-4 space-y-4">
                  <Field label="Base URL" htmlFor="base_url" hint={provider === "openai" ? "填写兼容服务的 /v1 根地址，不要附加 /chat/completions。" : "填写服务根地址，不要附加 /chat/completions 或 /messages。"}>
                    <input id="base_url" className={inputCls} value={baseUrl} spellCheck={false} onChange={(event) => setBaseUrl(event.target.value)} />
                  </Field>
                  <Field label="温度" htmlFor="temperature" hint="评测建议保持 0，输出更稳定。">
                    <div className="flex items-center gap-3">
                      <input id="temperature" type="range" min={0} max={1} step={0.1} value={temperature} onChange={(event) => setTemperature(Number(event.target.value))} className="min-w-0 flex-1 accent-[rgb(var(--accent-solid))]" />
                      <span className="num w-8 text-right text-xs text-muted">{temperature.toFixed(1)}</span>
                    </div>
                  </Field>
                </div>
              </details>
            </div>

            <div className="mt-7 flex flex-wrap items-center gap-2 border-t border-line pt-5">
              <Button variant="primary" onClick={() => void saveAndTest()} disabled={busy || !model || !keyReady}>
                {busy ? <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden /> : <Save className="h-4 w-4" aria-hidden />}
                {busy ? "正在验证" : "保存并验证"}
              </Button>
              <Button variant="ghost" onClick={() => void runTest(payload)} disabled={busy || !model || !keyReady}>
                <Zap className="h-4 w-4" aria-hidden /> 仅测试连接
              </Button>
              <a href="/" className="ml-auto inline-flex h-9 items-center gap-1 rounded-md px-2 text-xs text-accent-ink hover:bg-accent/10">
                前往对话 <ArrowRight className="h-3.5 w-3.5" aria-hidden />
              </a>
            </div>

            {saveError && <InlineMessage ok={false} title="配置未保存" text={saveError} />}
          </div>

          <aside className="border-t border-line bg-surface/70 p-5 sm:p-7 lg:border-l lg:border-t-0">
            <h2 className="text-base font-semibold text-ink">连接诊断</h2>
            <p className="mt-1 text-xs leading-5 text-muted">这里显示真正影响对话回复的服务端配置，而不是当前表单的未保存内容。</p>
            <div className="mt-6 divide-y divide-line border-y border-line">
              <DiagnosticRow label="服务" value={currentPreset.name} ok />
              <DiagnosticRow label="凭据" value={keyReady ? (settings?.key_set ? "已安全保存" : "已填写，尚未保存") : "尚未配置"} ok={keyReady} />
              <DiagnosticRow label="模型" value={model || "尚未选择"} ok={Boolean(model)} mono />
              <DiagnosticRow label="服务地址" value={baseUrl || "尚未填写"} ok={Boolean(baseUrl)} mono />
            </div>

            {testResult ? (
              <div className="mt-5">
                <InlineMessage ok={testResult.ok} title={testResult.ok ? "验证通过" : "验证失败"} text={testResult.text} />
                {testResult.ok && (
                  <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
                    <div><dt className="text-muted">实际模型</dt><dd className="mt-1 break-all font-mono text-ink">{testResult.seen || model}</dd></div>
                    <div><dt className="text-muted">响应耗时</dt><dd className="num mt-1 text-ink">{testResult.latency != null ? `${testResult.latency} ms` : "—"}</dd></div>
                    {testResult.preview && <div className="col-span-2"><dt className="text-muted">回复预览</dt><dd className="mt-1 rounded-md border border-line bg-canvas p-2 text-ink">{testResult.preview}</dd></div>}
                  </dl>
                )}
              </div>
            ) : (
              <div className="mt-5 rounded-lg border border-dashed border-line bg-canvas p-4 text-xs leading-5 text-muted">
                点击“保存并验证”后，将依次检查凭据、模型和真实回复。成功后对话立即切换到当前服务。
              </div>
            )}
          </aside>
        </section>
      </div>
    </div>
  );
}

function PageState({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto w-full max-w-[1120px] px-5 py-8 sm:px-8">{children}</div>;
}

function ConnectionBadge({ result, provider, model }: { result: TestResult | null; provider: string; model: string }) {
  const ok = result?.ok === true;
  const bad = result?.ok === false;
  return (
    <div className="flex w-full items-center gap-3 self-start rounded-full border border-line bg-canvas px-3 py-2 text-xs shadow-sm sm:w-auto">
      <span className={cn("h-2 w-2 rounded-full", ok ? "bg-ok" : bad ? "bg-bad" : "bg-warn")} aria-hidden />
      <span><b className="font-medium text-ink">{ok ? "已验证" : bad ? "需要处理" : "待验证"}</b><span className="ml-2 text-muted">{provider} · {model || "未选模型"}</span></span>
    </div>
  );
}

function DiagnosticRow({ label, value, ok, mono = false }: { label: string; value: string; ok: boolean; mono?: boolean }) {
  return (
    <div className="flex items-start gap-3 py-3 text-xs">
      {ok ? <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ok" aria-hidden /> : <TriangleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" aria-hidden />}
      <span className="w-16 shrink-0 text-muted">{label}</span>
      <span className={cn("min-w-0 flex-1 break-all text-right text-ink", mono && "font-mono text-[11px]")}>{value}</span>
    </div>
  );
}

function InlineMessage({ ok, title, text }: { ok: boolean; title: string; text: string }) {
  return (
    <div role={ok ? "status" : "alert"} className={cn("mt-4 flex items-start gap-2 rounded-lg border px-3 py-3 text-xs leading-5", ok ? "border-ok/30 bg-ok/5" : "border-bad/30 bg-bad/5")}>
      {ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ok" aria-hidden /> : <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0 text-bad" aria-hidden />}
      <div><div className={cn("font-medium", ok ? "text-ok-ink" : "text-bad-ink")}>{title}</div><div className="mt-0.5 text-ink">{text}</div></div>
    </div>
  );
}

function messageOf(error: unknown) {
  if (error instanceof ApiError || error instanceof Error) return error.message;
  return String(error);
}

function connectionMessage(message: string, provider: Provider, baseUrl: string) {
  if (/401|unauthorized|authentication|invalid.*key/i.test(message)) return "API Key 无效或已失效，请重新填写。";
  if (/402|balance|quota|insufficient/i.test(message)) return "账户余额或调用额度不足，请在服务商控制台检查。";
  if (/429|rate.?limit/i.test(message)) return "请求过于频繁，服务商正在限流，请稍后重试。";
  if (/10061|connection refused|actively refused|无法连接|timed?\s*out|超时/i.test(message)) {
    return provider === "proxy" ? `localhost 网关没有响应（${baseUrl}）。请确认服务已启动，并允许当前部署访问。` : `模型服务没有响应（${baseUrl}）。请检查网络与服务地址。`;
  }
  if (/404|not found/i.test(message)) return `服务地址不正确（${baseUrl}）。请填写根地址，不要附加具体接口路径。`;
  return message;
}
