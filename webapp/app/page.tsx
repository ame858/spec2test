"use client";

import { CopilotChat, CopilotChatInput as DefaultCopilotChatInput } from "@copilotkit/react-core/v2";
import { PanelLeft, SquarePen } from "lucide-react";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { ConversationList } from "@/components/copilot/ConversationList";
import { PROMPT_FILL_EVENT, USER_SUBMIT_EVENT, VeriSpecChatInput } from "@/components/copilot/ChatInput";
import { EditableTitle } from "@/components/copilot/EditableTitle";
import { currentConversationId, ensureConversation, newConversation } from "@/lib/conversation";
import { api } from "@/lib/api";

const SIDEBAR_KEY = "verispec-sidebar";

const DISPLAY = '"Archivo Variable", system-ui, sans-serif';
const MONO = '"JetBrains Mono", ui-monospace, monospace';

function EmptyHero() {
  const examples = [
    ["RRC 条款", "6.7.1.3 生成测试步骤"],
    ["ML 用例", "运行 ml.1 并显示六阶段证据"],
    ["场景识别", "分析卫星小区被禁止时应验证什么"],
  ];

  const fillPrompt = (value: string) => {
    window.dispatchEvent(new CustomEvent(PROMPT_FILL_EVENT, { detail: value }));
  };

  return (
    <div
      className="home-hero pointer-events-none absolute inset-0 z-[5] min-w-0 overflow-hidden bg-canvas px-5 pb-20 pt-20 sm:px-10 sm:pb-8 sm:pt-7"
      style={{ fontFamily: DISPLAY }}
    >
      <div className="mx-auto flex h-full w-full max-w-[68rem] flex-col">
        <div data-testid="home-brand" className="flex items-center border-b border-ink pb-3 sm:pr-56">
          <BrandMark className="h-8 w-8" priority />
          <div className="ml-2.5">
            <div className="text-sm font-semibold leading-none tracking-[-0.01em]">VeriSpec</div>
            <div className="mt-1 text-[9px] tracking-[0.12em] text-muted" style={{ fontFamily: MONO }}>
              CLAUSE-TO-EVIDENCE COMPILER
            </div>
          </div>
          <span className="ml-auto hidden text-[10px] tracking-[0.08em] text-muted sm:block" style={{ fontFamily: MONO }}>
            EVIDENCE-GRADE OUTPUT · LIVE
          </span>
        </div>

        <div className="home-hero-copy mt-7 sm:mt-9">
          <div className="flex items-center gap-2 text-[10px] text-muted" style={{ fontFamily: MONO }}>
            <span className="inline-flex h-1.5 w-1.5 rounded-full bg-ok" />
            RRC + ML · AUTO ROUTING READY
          </div>
          <div className="home-hero-title mt-2 whitespace-nowrap text-[48px] font-semibold leading-[0.92] tracking-[-0.055em] sm:text-[88px] lg:text-[96px]">
            SPEC → INTENT
          </div>
          <div className="mt-3 max-w-[40rem] text-[19px] font-medium leading-[1.25] tracking-[-0.02em] sm:text-[24px]">
            输入条款或场景，得到带判定依据的测试意图
          </div>
        </div>

        <div className="home-input-space mt-6 h-[180px] w-full max-w-[46rem]" aria-hidden />

        <div className="home-examples pointer-events-auto mt-3 hidden max-w-[46rem] grid-cols-3 border-y border-line sm:grid">
          {examples.map(([label, prompt], index) => (
            <button
              key={label}
              type="button"
              onClick={() => fillPrompt(prompt)}
              className={`group px-3 py-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/40 ${index > 0 ? "border-l border-line" : ""}`}
            >
              <span className="block text-[10px] text-muted" style={{ fontFamily: MONO }}>{label}</span>
              <span className="mt-1 block truncate text-xs text-ink transition-colors group-hover:text-accent-ink">{prompt}</span>
            </button>
          ))}
        </div>

        <div className="home-meta mt-auto grid grid-cols-3 gap-3 border-t border-line pt-3 text-[10px] sm:gap-6 sm:pt-4 sm:text-xs" style={{ fontFamily: MONO }}>
          {[
            ["EDITION", "Rel-19 · v19.6.0"],
            ["SCOPE", "TS 38.523-1 + TS 28.105"],
            ["VERDICT", "R1 · R2 · R3"],
          ].map(([k, v]) => (
            <div key={k}>
              <div className="text-muted">{k}</div>
              <div className="mt-1 text-xs text-ink sm:text-sm">{v}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function Page() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarHydrated, setSidebarHydrated] = useState(false);
  const [title, setTitle] = useState("");
  const [hasMessages, setHasMessages] = useState(false);
  const [convLoaded, setConvLoaded] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);

  useEffect(() => {
    try {
      setSidebarOpen(localStorage.getItem(SIDEBAR_KEY) === "1");
    } catch {
      /* 隐私模式下保持默认关闭 */
    }
    setSidebarHydrated(true);
  }, []);

  useEffect(() => {
    if (!sidebarHydrated) return;
    try {
      localStorage.setItem(SIDEBAR_KEY, sidebarOpen ? "1" : "0");
    } catch {
      /* 忽略写入失败 */
    }
  }, [sidebarOpen, sidebarHydrated]);

  useEffect(() => {
    const raw = window.location.hash.replace(/^#\/?/, "");
    const [path, query] = raw.split("?");
    if (!path) return;
    if (path === "case") {
      const id = new URLSearchParams(query || "").get("case");
      if (id) window.location.replace(`/case/${encodeURIComponent(id)}`);
      return;
    }
    if (["data", "eval", "api", "about", "chat"].includes(path)) {
      window.location.replace(path === "chat" ? `/${query ? "?" + query : ""}` : `/${path}`);
    }
  }, []);

  useEffect(() => {
    ensureConversation()
      .then((id) => {
        setConversationId(id);
        window.dispatchEvent(new Event("s2t-conv-changed"));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    let alive = true;
    const load = async (id: string | null) => {
      setConversationId(id);
      if (!id) {
        if (alive) {
          setTitle("");
          setHasMessages(false);
          setConvLoaded(true);
        }
        return;
      }
      try {
        const detail = await api.conversation(id);
        if (alive) {
          setTitle(detail.title || "");
          setHasMessages((detail.messages || []).length > 0);
          setConvLoaded(true);
        }
      } catch {
        if (alive) {
          setHasMessages(false);
          setConvLoaded(true);
        }
      }
    };
    load(currentConversationId());
    const onChanged = () => load(currentConversationId());
    const onLoad = (e: Event) => {
      const id = (e as CustomEvent<string>).detail;
      setConvLoaded(false);
      load(id || currentConversationId());
    };
    const onNew = () => {
      setConversationId(currentConversationId());
      setTitle("");
      setHasMessages(false);
      setConvLoaded(true);
    };
    window.addEventListener("s2t-conv-changed", onChanged);
    window.addEventListener("s2t-load-conv", onLoad);
    window.addEventListener("s2t-new-conv", onNew);
    return () => {
      alive = false;
      window.removeEventListener("s2t-conv-changed", onChanged);
      window.removeEventListener("s2t-load-conv", onLoad);
      window.removeEventListener("s2t-new-conv", onNew);
    };
  }, []);

  useEffect(() => {
    const persistUserMessage = async (event: Event) => {
      const content = (event as CustomEvent<string>).detail?.trim();
      if (!content) return;
      setHasMessages(true);
      const cid = await ensureConversation();
      try {
        await api.appendMessage(cid, "user", content);
        window.dispatchEvent(new Event("s2t-conv-changed"));
      } catch {
        /* 写入失败不阻塞发送 */
      }
    };
    window.addEventListener(USER_SUBMIT_EVENT, persistUserMessage);
    return () => window.removeEventListener(USER_SUBMIT_EVENT, persistUserMessage);
  }, []);

  const newChat = async () => {
    const id = await newConversation();
    setConversationId(id);
    window.dispatchEvent(new Event("s2t-new-conv"));
    window.dispatchEvent(new Event("s2t-conv-changed"));
  };

  const saveTitle = async (next: string) => {
    const id = currentConversationId();
    if (!id) return;
    try {
      await api.renameConversation(id, next);
      setTitle(next);
      window.dispatchEvent(new Event("s2t-conv-changed"));
    } catch {
      /* 保存失败保持原标题 */
    }
  };

  return (
    <div className="relative flex h-full min-h-0">
      {sidebarOpen && (
        <button
          type="button"
          aria-label="关闭侧栏"
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-20 bg-ink/15 backdrop-blur-[1px] lg:hidden"
        />
      )}
      <aside
        aria-label="对话"
        aria-hidden={!sidebarOpen}
        className={`fixed inset-y-0 left-0 z-30 w-[280px] shrink-0 overflow-hidden border-r border-line/70 bg-canvas shadow-xl transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] lg:static lg:z-auto lg:shadow-none lg:transition-[width] ${
          sidebarOpen
            ? "translate-x-0 lg:w-[260px]"
            : "-translate-x-full lg:w-0 lg:translate-x-0 lg:border-r-0"
        }`}
      >
        <div className="h-full w-[280px] lg:w-[260px]">
          <ConversationList onCollapse={() => setSidebarOpen(false)} />
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <div className="relative min-h-0 flex-1">
          <div className="global-floating pointer-events-none absolute inset-x-3 top-3 z-[60] flex items-center gap-2">
            <div className="pointer-events-auto flex items-center gap-0.5 rounded-full border border-line/80 bg-canvas/85 p-1 shadow-[0_1px_2px_rgb(0_0_0/0.04)] backdrop-blur">
              {!sidebarOpen && (
                <button
                  type="button"
                  aria-label="展开侧栏"
                  aria-expanded={false}
                  onClick={() => setSidebarOpen(true)}
                  className="flex h-8 w-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
                >
                  <PanelLeft className="h-4 w-4" />
                </button>
              )}
              <button
                type="button"
                aria-label="新建对话"
                onClick={() => void newChat()}
                className="flex h-8 w-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
              >
                <SquarePen className="h-4 w-4" />
              </button>
            </div>
            {hasMessages && (
              <div className="pointer-events-auto flex h-10 max-w-[42vw] items-center rounded-full border border-line/80 bg-canvas/85 px-1 shadow-[0_1px_2px_rgb(0_0_0/0.04)] backdrop-blur sm:max-w-none">
                <EditableTitle title={title} onSave={saveTitle} />
              </div>
            )}
          </div>

          {convLoaded && !hasMessages && <EmptyHero />}
          <div className={`chat-sparse h-full ${convLoaded && !hasMessages ? "hero-mode" : ""}`}>
            <CopilotChat
              className="h-full"
              threadId={conversationId ?? undefined}
              welcomeScreen={false}
              labels={{
                chatInputPlaceholder: "输入 RRC / ML 用例号，或直接描述测试场景…",
              }}
              input={VeriSpecChatInput as typeof DefaultCopilotChatInput}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
