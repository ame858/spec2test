"use client";

import { ArrowUp, Check, ChevronLeft, ChevronRight, CircleAlert, Download, Mic, Play, Plus, RotateCcw, Search, Settings2, Square, Wrench, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import { useAgent, type CopilotChatInputProps } from "@copilotkit/react-core/v2";
import { api, type SkillItem, type ToolItem } from "@/lib/api";
import { buildFollowUpSuggestions, type FollowUpSuggestion } from "@/lib/followupSuggestions";
import { subscribeDomain } from "@/lib/domain";
import {
  OPTIONAL_TOOL_IDS,
  TOOL_FALLBACK_META,
  TOOL_GROUPS,
  effectiveToolIds,
  enabledToolGroupCount,
  toggleToolGroup,
  type OptionalToolId,
  type ToolGroupId,
} from "@/lib/toolCatalog";
import {
  ENGINE_LABELS,
  MODE_LABELS,
  REPAIR_CHOICES,
  STRICTNESS_LABELS,
  resetRunOptions,
  setRunOptions,
  useRunOptions,
  type Engine,
  type RunMode,
  type Strictness,
} from "@/lib/runParams";

type Props = {
  inProgress: boolean;
  onSend: (text: string) => Promise<unknown>;
  onStop?: () => void;
  chatReady?: boolean;
  isVisible?: boolean;
  listenExternal?: boolean;
  menuPlacement?: "above" | "below";
  value?: string;
  onValueChange?: (value: string) => void;
  suggestions?: FollowUpSuggestion[];
  onSuggestionsDismiss?: () => void;
};

type MenuView = "main" | "settings" | "skills" | "tools" | "advanced";
type MenuLayout = {
  mobile: boolean;
  placement: "above" | "below";
  left: number;
  width: number;
  maxHeight: number;
  top?: number;
  bottom?: number;
};

export const USER_SUBMIT_EVENT = "s2t-user-submitted";
export const PROMPT_FILL_EVENT = "s2t-prompt-fill";

function Group({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="px-2 py-2">
      <h3 className="px-2 pb-1.5 text-[11px] font-medium text-muted">{title}</h3>
      <div className="space-y-0.5">{children}</div>
    </section>
  );
}

function Choice({ active, label, onClick }: { active?: boolean; label: string; onClick?: () => void }) {
  return (
    <button type="button" aria-pressed={active} onClick={onClick} className="flex min-h-9 w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40">
      <span className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${active ? "border-accent bg-accent text-white" : "border-line bg-canvas"}`}>
        {active ? <Check className="h-3 w-3" /> : null}
      </span>
      <span className="min-w-0 flex-1">{label}</span>
    </button>
  );
}

function NavRow({ title, description, meta, icon, onClick }: { title: string; description: string; meta: string; icon: React.ReactNode; onClick: () => void }) {
  return (
    <button type="button" aria-label={title} onClick={onClick} className="flex w-full items-center gap-3 border-t border-line/70 px-4 py-3 text-left transition hover:bg-accent/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/40">
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent-ink">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-xs font-medium text-ink">{title}</span>
        <span className="mt-0.5 block truncate text-[11px] text-muted">{description}</span>
      </span>
      <span className="shrink-0 text-[11px] text-muted">{meta}</span>
      <ChevronRight className="h-3.5 w-3.5 shrink-0 text-muted" />
    </button>
  );
}

function TaskRow({ title, description, icon, onClick }: { title: string; description: string; icon: React.ReactNode; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="group flex w-full items-center gap-3 border-t border-line/70 px-4 py-3.5 text-left transition hover:bg-accent/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/40">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-line bg-canvas text-accent-ink transition group-hover:border-accent/30 group-hover:bg-accent/10">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold text-ink">{title}</span>
        <span className="mt-0.5 block text-[11px] leading-4 text-muted">{description}</span>
      </span>
      <ChevronRight className="h-4 w-4 shrink-0 text-muted transition group-hover:translate-x-0.5 group-hover:text-accent-ink" />
    </button>
  );
}

function ToolGroups({ selection }: { selection: string[] | null }) {
  const selected = new Set(effectiveToolIds(selection));
  return (
    <div className="grid gap-2 p-3 sm:grid-cols-2">
      {TOOL_GROUPS.map((group) => {
        const count = group.toolIds.filter((toolId) => selected.has(toolId)).length;
        const enabled = count === group.toolIds.length;
        return (
          <button key={group.id} type="button" aria-pressed={enabled} onClick={() => setRunOptions({ mcpTools: toggleToolGroup(selection, group.id as ToolGroupId) })} className={`min-w-0 rounded-xl border p-3 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 ${enabled ? "border-accent/40 bg-accent/10" : "border-line bg-canvas hover:border-accent/30"}`}>
            <span className="flex items-start gap-2">
              <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md border ${enabled ? "border-accent bg-accent text-white" : "border-line text-muted"}`}>
                {enabled ? <Check className="h-3.5 w-3.5" /> : count ? <span className="h-1.5 w-1.5 rounded-full bg-accent" /> : null}
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center justify-between gap-2"><span className="text-xs font-semibold text-ink">{group.label}</span><span className="font-mono text-[10px] text-muted">{count}/{group.toolIds.length}</span></span>
                <span className="mt-1 block text-[11px] leading-4 text-muted">{group.description}</span>
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}

export function ChatInput({ inProgress, onSend, onStop, chatReady, menuPlacement = "above", value, onValueChange, suggestions = [], onSuggestionsDismiss }: Props) {
  const [localText, setLocalText] = useState("");
  const text = value ?? localText;
  const setText = useCallback((next: string | ((previous: string) => string)) => {
    const resolved = typeof next === "function" ? next(value ?? localText) : next;
    if (value === undefined) setLocalText(resolved);
    onValueChange?.(resolved);
  }, [localText, onValueChange, value]);
  const [open, setOpen] = useState(false);
  const [view, setView] = useState<MenuView>("main");
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [tools, setTools] = useState<ToolItem[]>([]);
  const [micOn, setMicOn] = useState(false);
  const [micSupported, setMicSupported] = useState(false);
  const [menuLayout, setMenuLayout] = useState<MenuLayout | null>(null);
  const recRef = useRef<{ stop: () => void } | null>(null);
  const opts = useRunOptions();
  const boxRef = useRef<HTMLDivElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  const selectedTools = useMemo(() => effectiveToolIds(opts.mcpTools), [opts.mcpTools]);
  const selectedSet = useMemo(() => new Set(selectedTools), [selectedTools]);
  const enabledGroups = enabledToolGroupCount(opts.mcpTools);
  const toolSummary = opts.mcpTools === null ? "工具 · 自动" : `工具 · ${enabledGroups}/${TOOL_GROUPS.length} 组`;
  const displayTools = useMemo(() => OPTIONAL_TOOL_IDS.map((name) => {
    const live = tools.find((tool) => tool.name === name);
    const fallback = TOOL_FALLBACK_META[name as OptionalToolId];
    return { name, label: live?.label ?? fallback.label, description: live?.description ?? fallback.description, category: live?.category ?? fallback.category };
  }), [tools]);

  useEffect(() => {
    const w = window as unknown as { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown };
    setMicSupported(Boolean(w.SpeechRecognition || w.webkitSpeechRecognition));
    return () => recRef.current?.stop();
  }, []);

  useEffect(() => {
    const fillPrompt = (event: Event) => {
      const next = (event as CustomEvent<string>).detail?.trim();
      if (!next || inProgress) return;
      onSuggestionsDismiss?.();
      setText(next);
      requestAnimationFrame(() => taRef.current?.focus());
    };
    window.addEventListener(PROMPT_FILL_EVENT, fillPrompt);
    return () => window.removeEventListener(PROMPT_FILL_EVENT, fillPrompt);
  }, [inProgress, onSuggestionsDismiss, setText]);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    Promise.allSettled([api.skills(), api.tools()]).then(([skillsResult, toolsResult]) => {
      if (!alive) return;
      if (skillsResult.status === "fulfilled") setSkills(skillsResult.value.skills ?? []);
      if (toolsResult.status === "fulfilled") setTools((toolsResult.value.tools ?? []).filter((tool) => !tool.model && !tool.eval_only));
    });
    return () => { alive = false; };
  }, [open]);

  useEffect(() => {
    const ta = taRef.current;
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = `${Math.min(160, ta.scrollHeight)}px`;
  }, [text]);

  const closeMenu = useCallback((restoreFocus = true) => {
    setOpen(false);
    setMenuLayout(null);
    if (restoreFocus) requestAnimationFrame(() => triggerRef.current?.focus());
  }, []);

  const updateMenuLayout = useCallback(() => {
    const rect = boxRef.current?.getBoundingClientRect();
    if (!rect) return;
    const viewport = window.visualViewport;
    const viewportHeight = viewport?.height ?? window.innerHeight;
    const viewportTop = viewport?.offsetTop ?? 0;
    const mobile = window.innerWidth < 640;
    if (mobile) {
      setMenuLayout({ mobile: true, placement: "above", left: 0, width: window.innerWidth, maxHeight: Math.floor(viewportHeight * 0.78) });
      return;
    }
    const width = Math.min(520, window.innerWidth - 24);
    const left = Math.min(Math.max(12, rect.left), window.innerWidth - width - 12);
    const above = rect.top - viewportTop - 12;
    const below = viewportTop + viewportHeight - rect.bottom - 12;
    const placement = menuPlacement === "below" && below >= 260 ? "below" : above >= 320 || above >= below ? "above" : "below";
    const maxHeight = Math.min(560, Math.max(220, placement === "above" ? above : below));
    setMenuLayout({ mobile: false, placement, left, width, maxHeight, ...(placement === "below" ? { top: Math.max(12, rect.bottom + 8) } : { bottom: Math.max(12, window.innerHeight - rect.top + 8) }) });
  }, [menuPlacement]);

  useEffect(() => {
    if (!open) return;
    updateMenuLayout();
    const observer = new ResizeObserver(updateMenuLayout);
    if (boxRef.current) observer.observe(boxRef.current);
    if (taRef.current) observer.observe(taRef.current);
    const viewport = window.visualViewport;
    window.addEventListener("resize", updateMenuLayout);
    window.addEventListener("scroll", updateMenuLayout, true);
    viewport?.addEventListener("resize", updateMenuLayout);
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!boxRef.current?.contains(target) && !menuRef.current?.contains(target)) closeMenu(false);
    };
    const onKeyDown = (event: KeyboardEvent) => { if (event.key === "Escape") closeMenu(); };
    document.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    requestAnimationFrame(() => menuRef.current?.querySelector<HTMLButtonElement>("button")?.focus());
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", updateMenuLayout);
      window.removeEventListener("scroll", updateMenuLayout, true);
      viewport?.removeEventListener("resize", updateMenuLayout);
      document.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [closeMenu, open, updateMenuLayout]);

  const send = async () => {
    const next = text.trim();
    if (!next || inProgress) return;
    onSuggestionsDismiss?.();
    setText("");
    await onSend(next);
  };

  const selectSuggestion = useCallback((suggestion: FollowUpSuggestion) => {
    onSuggestionsDismiss?.();
    setText(suggestion.prompt);
    requestAnimationFrame(() => taRef.current?.focus());
  }, [onSuggestionsDismiss, setText]);

  const toggleMic = () => {
    if (micOn) { recRef.current?.stop(); setMicOn(false); return; }
    const w = window as unknown as { SpeechRecognition?: new () => any; webkitSpeechRecognition?: new () => any };
    const SpeechRecognition = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRecognition) return;
    const rec = new SpeechRecognition();
    rec.lang = "zh-CN";
    rec.interimResults = false;
    rec.continuous = false;
    rec.onresult = (event: any) => {
      const said = Array.from(event.results as ArrayLike<any>).map((row: any) => row[0]?.transcript ?? "").join("");
      if (said) setText((previous) => previous ? `${previous} ${said}` : said);
    };
    rec.onend = () => setMicOn(false);
    rec.onerror = () => setMicOn(false);
    recRef.current = rec;
    rec.start();
    setMicOn(true);
  };

  const toggleSkill = (name: string) => setRunOptions({ skills: opts.skills.includes(name) ? opts.skills.filter((item) => item !== name) : [...opts.skills, name] });
  const toggleTool = (name: string) => setRunOptions({
    mcpTools: selectedSet.has(name)
      ? OPTIONAL_TOOL_IDS.filter((toolId) => toolId !== name && selectedSet.has(toolId))
      : OPTIONAL_TOOL_IDS.filter((toolId) => toolId === name || selectedSet.has(toolId)),
  });

  const fillTaskPrompt = useCallback((task: "run" | "evidence" | "diagnose" | "export") => {
    const subject = text.trim() || "用例 6.7.x（请替换为实际用例号或场景）";
    const prompts = {
      run: `验证以下用例或场景：${subject}\n返回最终判定、L1/L3 结果和违规原因。`,
      evidence: `读取以下用例或场景的规范证据：${subject}\n列出关联条款切片、六阶段证据和关键字段来源。`,
      diagnose: `诊断以下用例或场景：${subject}\n定位失败规则与字段路径，并给出可执行的修复建议。`,
      export: `基于以下用例或场景导出结果：${subject}\n生成结构化测试意图和便于评审的验证报告。`,
    };
    setText(prompts[task]);
    onSuggestionsDismiss?.();
    closeMenu(false);
    requestAnimationFrame(() => taRef.current?.focus());
  }, [closeMenu, onSuggestionsDismiss, setText, text]);

  const chips: { key: string; label: string; clear: () => void }[] = [];
  if (opts.engine !== "pipeline") chips.push({ key: "engine", label: ENGINE_LABELS[opts.engine], clear: () => setRunOptions({ engine: "pipeline" }) });
  if (opts.mode !== "full") chips.push({ key: "mode", label: MODE_LABELS[opts.mode], clear: () => setRunOptions({ mode: "full" }) });
  if (opts.repairs !== 1) chips.push({ key: "repairs", label: opts.repairs === 0 ? "不修复" : `修复 ${opts.repairs} 轮`, clear: () => setRunOptions({ repairs: 1 }) });
  if (opts.strictness !== "strict") chips.push({ key: "strictness", label: STRICTNESS_LABELS[opts.strictness], clear: () => setRunOptions({ strictness: "strict" }) });
  if (opts.messages.length) chips.push({ key: "messages", label: `消息 ${opts.messages.join(" / ")}`, clear: () => setRunOptions({ messages: [] }) });
  opts.skills.forEach((name) => chips.push({ key: `skill-${name}`, label: `技能 ${name}`, clear: () => setRunOptions({ skills: opts.skills.filter((item) => item !== name) }) }));

  const title = view === "main" ? "快捷工具" : view === "settings" ? "高级运行设置" : view === "skills" ? "技能" : view === "tools" ? "可选工具" : "高级工具";
  const menuStyle: CSSProperties | undefined = menuLayout && !menuLayout.mobile ? { left: menuLayout.left, width: menuLayout.width, maxHeight: menuLayout.maxHeight, top: menuLayout.top, bottom: menuLayout.bottom } : undefined;

  const menu = open && menuLayout ? createPortal(
    <>
      {menuLayout.mobile ? <button type="button" aria-label="关闭快捷工具" className="fixed inset-0 z-[79] bg-ink/20 backdrop-blur-[2px]" onClick={() => closeMenu()} /> : null}
      <div ref={menuRef} role="dialog" aria-modal={menuLayout.mobile ? "true" : undefined} aria-label={title} data-testid="run-options-menu" style={menuLayout.mobile ? { maxHeight: menuLayout.maxHeight } : menuStyle} className={`${menuLayout.mobile ? "fixed inset-x-0 bottom-0 z-[80] rounded-t-2xl" : "fixed z-[80] rounded-xl"} flex min-h-0 flex-col overflow-hidden border border-line bg-surface shadow-2xl`}>
        <header className="flex min-h-12 shrink-0 items-center gap-2 border-b border-line px-3">
          {view !== "main" ? <button type="button" aria-label="返回" onClick={() => setView(view === "advanced" ? "tools" : view === "skills" || view === "tools" ? "settings" : "main")} className="flex h-8 w-8 items-center justify-center rounded-full text-muted hover:bg-canvas hover:text-ink"><ChevronLeft className="h-4 w-4" /></button> : null}
          <div className="min-w-0 flex-1"><h2 className="truncate text-sm font-semibold text-ink">{title}</h2>{view === "tools" ? <p className="truncate text-[10px] text-muted">当前对话有效 · 新建或切换对话后恢复自动</p> : null}</div>
          {view === "settings" ? <button type="button" onClick={() => resetRunOptions()} className="inline-flex h-8 items-center gap-1.5 rounded-full px-2.5 text-[11px] text-muted hover:bg-canvas hover:text-ink"><RotateCcw className="h-3.5 w-3.5" />恢复默认</button> : null}
          <button type="button" aria-label="关闭" onClick={() => closeMenu()} className="flex h-8 w-8 items-center justify-center rounded-full text-muted hover:bg-canvas hover:text-ink"><X className="h-4 w-4" /></button>
        </header>
        <div data-testid="run-options-scroll" className="min-h-0 flex-1 overflow-y-auto overscroll-contain [scrollbar-gutter:stable]">
          {view === "main" ? (
            <>
              <div className="px-4 py-3"><p className="text-xs font-medium text-ink">你现在要完成什么？</p><p className="mt-1 text-[11px] leading-4 text-muted">会保留已输入内容并生成一条可继续编辑的指令。</p></div>
              <TaskRow title="运行验证" description="返回判定、L1/L3 结果与违规原因" icon={<Play className="h-4 w-4" />} onClick={() => fillTaskPrompt("run")} />
              <TaskRow title="查看证据" description="读取规范条款切片与六阶段证据" icon={<Search className="h-4 w-4" />} onClick={() => fillTaskPrompt("evidence")} />
              <TaskRow title="诊断失败" description="定位失败规则和字段路径，生成修复建议" icon={<CircleAlert className="h-4 w-4" />} onClick={() => fillTaskPrompt("diagnose")} />
              <TaskRow title="导出结果" description="整理结构化测试意图与验证报告" icon={<Download className="h-4 w-4" />} onClick={() => fillTaskPrompt("export")} />
              <NavRow title="高级运行设置" description="调整编排、生成范围、修复轮数与模型能力" meta="按需配置" icon={<Settings2 className="h-4 w-4" />} onClick={() => setView("settings")} />
            </>
          ) : null}
          {view === "settings" ? (
            <>
              <Group title="编排方式">{(Object.keys(ENGINE_LABELS) as Engine[]).map((engine) => <Choice key={engine} active={opts.engine === engine} label={ENGINE_LABELS[engine]} onClick={() => setRunOptions({ engine })} />)}</Group>
              {opts.engine === "pipeline" ? <div className="grid border-t border-line/70 sm:grid-cols-3">
                <Group title="生成范围">{(Object.keys(MODE_LABELS) as RunMode[]).map((mode) => <Choice key={mode} active={opts.mode === mode} label={MODE_LABELS[mode]} onClick={() => setRunOptions({ mode })} />)}</Group>
                <Group title="修复轮数">{REPAIR_CHOICES.map((repairs) => <Choice key={repairs} active={opts.repairs === repairs} label={repairs === 0 ? "不修复" : repairs === 1 ? "1 轮（默认）" : `最多 ${repairs} 轮`} onClick={() => setRunOptions({ repairs })} />)}</Group>
                <Group title="校验严格度">{(Object.keys(STRICTNESS_LABELS) as Strictness[]).map((strictness) => <Choice key={strictness} active={opts.strictness === strictness} label={STRICTNESS_LABELS[strictness]} onClick={() => setRunOptions({ strictness })} />)}</Group>
              </div> : null}
              <NavRow title="技能" description="选择需要随修复提示带入的领域说明" meta={opts.skills.length ? `已选 ${opts.skills.length}` : `${skills.length} 项`} icon={<Settings2 className="h-4 w-4" />} onClick={() => setView("skills")} />
              <NavRow title="可选工具" description="按任务能力控制模型可以调用的只读工具" meta={toolSummary.replace("工具 · ", "")} icon={<Wrench className="h-4 w-4" />} onClick={() => setView("tools")} />
            </>
          ) : null}
          {view === "skills" ? <Group title={skills.length ? `${skills.length} 项可用技能` : "正在读取技能库"}>{skills.map((skill) => <Choice key={skill.name} active={opts.skills.includes(skill.name)} label={skill.name} onClick={() => toggleSkill(skill.name)} />)}</Group> : null}
          {view === "tools" ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 px-4 pb-1 pt-4"><div className="max-w-[32rem]"><p className="text-xs font-medium text-ink">按任务选择能力</p><p className="mt-1 text-[11px] leading-4 text-muted">自动配置会开放全部安全只读工具；手动修改后，仅开放明确选中的工具。</p></div><span className={`rounded-full px-2 py-1 text-[10px] ${opts.mcpTools === null ? "bg-ok/10 text-ok-ink" : "bg-accent/10 text-accent-ink"}`}>{opts.mcpTools === null ? "自动配置" : "自定义"}</span></div>
              <ToolGroups selection={opts.mcpTools} />
              <div className="flex flex-wrap items-center gap-2 border-t border-line px-4 py-3">
                <button type="button" onClick={() => setRunOptions({ mcpTools: null })} className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-ink hover:border-accent/40">恢复自动配置</button>
                <button type="button" onClick={() => setRunOptions({ mcpTools: [...OPTIONAL_TOOL_IDS] })} className="rounded-lg px-3 py-2 text-xs text-muted hover:bg-canvas hover:text-ink">全部启用</button>
                <button type="button" onClick={() => setRunOptions({ mcpTools: [] })} className="rounded-lg px-3 py-2 text-xs text-muted hover:bg-canvas hover:text-ink">全部关闭</button>
                <button type="button" onClick={() => setView("advanced")} className="ml-auto inline-flex items-center gap-1 rounded-lg px-3 py-2 text-xs text-accent-ink hover:bg-accent/10">高级工具<ChevronRight className="h-3.5 w-3.5" /></button>
              </div>
            </>
          ) : null}
          {view === "advanced" ? (
            <div className="divide-y divide-line/70">
              <div className="flex flex-wrap gap-2 px-4 py-3"><button type="button" onClick={() => setRunOptions({ mcpTools: [...OPTIONAL_TOOL_IDS] })} className="rounded-lg border border-line bg-canvas px-3 py-1.5 text-[11px] text-ink">全部启用</button><button type="button" onClick={() => setRunOptions({ mcpTools: [] })} className="rounded-lg px-3 py-1.5 text-[11px] text-muted hover:bg-canvas">全部关闭</button><button type="button" onClick={() => setRunOptions({ mcpTools: null })} className="rounded-lg px-3 py-1.5 text-[11px] text-muted hover:bg-canvas">恢复自动配置</button></div>
              {displayTools.map((tool) => {
                const active = selectedSet.has(tool.name);
                return <button key={tool.name} type="button" aria-pressed={active} onClick={() => toggleTool(tool.name)} className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-canvas focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/40"><span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border ${active ? "border-accent bg-accent text-white" : "border-line bg-canvas"}`}>{active ? <Check className="h-3.5 w-3.5" /> : null}</span><span className="min-w-0 flex-1"><span className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5"><b className="text-xs font-semibold text-ink">{tool.label}</b><span className="rounded bg-line/60 px-1.5 py-0.5 text-[9px] text-muted">{tool.category}</span></span><span className="mt-1 block text-[11px] leading-4 text-muted">{tool.description}</span><code className="mt-1 block break-all text-[10px] text-accent-ink">{tool.name}</code></span><span className="shrink-0 text-[10px] text-muted">{active ? "已启用" : "已关闭"}</span></button>;
              })}
            </div>
          ) : null}
        </div>
      </div>
    </>, document.body
  ) : null;
  const sendDisabled = !text.trim() || chatReady === false;

  return (
    <div ref={boxRef} className="relative mx-auto min-w-0 w-full max-w-[46rem]">
      {menu}
      {suggestions.length && !text.trim() && !inProgress ? (
        <nav aria-label="建议的下一步" data-testid="followup-suggestions" className="followup-rail mb-2 flex min-w-0 items-center border-l-2 border-accent bg-canvas/95 py-1 pl-2 pr-1 shadow-[0_5px_18px_rgb(0_0_0/0.06)] backdrop-blur">
          <span className="shrink-0 px-1.5 text-[10px] font-medium text-muted">下一步</span>
          <div className="scroll-thin flex min-w-0 flex-1 items-center overflow-x-auto">
            {suggestions.map((suggestion) => (
              <button key={suggestion.label} type="button" onClick={() => selectSuggestion(suggestion)} className="shrink-0 whitespace-nowrap border-l border-line px-3 py-1.5 text-xs text-ink transition-colors hover:bg-accent/10 hover:text-accent-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/40">
                {suggestion.label}
              </button>
            ))}
          </div>
        </nav>
      ) : null}
      <div className="flex min-h-[112px] min-w-0 flex-col rounded-[16px] border border-line/80 bg-canvas px-3 pb-3 pt-4 shadow-[0_1px_2px_rgb(0_0_0/0.04),0_10px_28px_rgb(0_0_0/0.07)] transition-shadow duration-200 focus-within:border-line focus-within:shadow-[0_2px_6px_rgb(0_0_0/0.06),0_14px_36px_rgb(0_0_0/0.09)] sm:px-4">
        {chips.length ? <div className="mb-1.5 flex max-h-14 flex-wrap gap-1 overflow-y-auto scroll-thin">{chips.map((chip) => <span key={chip.key} className="inline-flex min-w-0 max-w-full items-center gap-1 rounded-full bg-accent/10 py-0.5 pl-2 pr-1 text-[11px] text-accent-ink"><span className="truncate">{chip.label}</span><button type="button" aria-label={`移除 ${chip.label}`} className="shrink-0 rounded-full p-0.5 hover:bg-accent/20" onClick={chip.clear}><X className="h-3 w-3" /></button></span>)}</div> : null}
        <textarea ref={taRef} rows={1} data-testid="copilot-chat-textarea" value={text} disabled={chatReady === false} placeholder="输入用例号（如 6.7.x），或描述一个场景…" onChange={(event) => setText(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(); } }} className="min-h-[56px] max-h-40 min-w-0 w-full flex-1 resize-none bg-transparent px-0 py-0 text-base leading-relaxed outline-none placeholder:text-muted disabled:opacity-60" />
        <div className="mt-2 grid min-w-0 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-1.5">
          <button ref={triggerRef} type="button" aria-label="快捷工具" aria-expanded={open} onClick={() => { if (open) closeMenu(); else { setView("main"); setOpen(true); } }} className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-muted transition ${open ? "border-accent/50 bg-accent/10 text-accent-ink" : "border-line hover:border-accent/40 hover:text-accent-ink"}`}><Plus className={`h-4 w-4 transition ${open ? "rotate-45" : ""}`} /></button>
          <button type="button" aria-label="可选工具" onClick={() => { setView("tools"); setOpen(true); }} className={`min-w-0 justify-self-start truncate rounded-full border px-2.5 py-1.5 text-[11px] ${opts.mcpTools === null ? "border-line text-muted hover:border-accent/40 hover:text-ink" : "border-accent/30 bg-accent/10 text-accent-ink"}`}>{toolSummary}</button>
          <div className="relative z-10 flex shrink-0 items-center gap-1">
            {micSupported ? <button type="button" aria-label={micOn ? "停止语音输入" : "语音输入"} aria-pressed={micOn} onClick={toggleMic} className={`flex h-8 w-8 items-center justify-center rounded-full ${micOn ? "bg-bad/10 text-bad" : "text-ink hover:bg-surface"}`}><Mic className="h-4 w-4" /></button> : null}
            {inProgress ? <button type="button" aria-label="停止" onClick={() => onStop?.()} className="flex h-9 w-9 items-center justify-center rounded-full bg-muted/20 text-ink hover:bg-muted/30"><Square className="h-3.5 w-3.5" /></button> : <button type="button" aria-label="发送" data-testid="chat-send-button" title={chatReady === false ? "正在连接 AI 服务" : text.trim() ? "发送" : "输入内容后发送"} disabled={sendDisabled} onClick={() => void send()} style={{ backgroundColor: sendDisabled ? "#f7f8fa" : "#4d6bfe", borderColor: sendDisabled ? "#d8dae2" : "#4d6bfe", color: sendDisabled ? "#262a33" : "#ffffff", boxShadow: sendDisabled ? "none" : "0 2px 8px rgb(77 107 254 / 0.24)" }} className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border transition-[background-color,border-color,color,box-shadow,transform] hover:-translate-y-px focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#4d6bfe]/40 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:hover:translate-y-0"><ArrowUp data-testid="chat-send-icon" className="h-4 w-4 stroke-[2.25]" /></button>}
          </div>
        </div>
      </div>
      <p className="mt-2 text-center text-[11px] leading-4 text-muted">内容由 AI 生成，请仔细甄别</p>
    </div>
  );
}

/** CopilotKit v2 输入适配器：只有 agent 真正 ready 后才会收到 onSubmitMessage。 */
export function VeriSpecChatInput({ isRunning = false, onSubmitMessage, onStop, value = "", onChange }: CopilotChatInputProps) {
  const { agent } = useAgent();
  const [suggestions, setSuggestions] = useState<FollowUpSuggestion[]>([]);
  const wasRunning = useRef(false);
  const agentRef = useRef(agent);
  const dismissSuggestions = useCallback(() => setSuggestions([]), []);

  useEffect(() => {
    agentRef.current = agent;
  }, [agent]);

  useEffect(() => {
    if (isRunning) {
      wasRunning.current = true;
      dismissSuggestions();
      return;
    }
    if (!wasRunning.current) return;
    wasRunning.current = false;
    const messages = agentRef.current.messages;
    const assistant = [...messages].reverse().find((message) => message.role === "assistant" && typeof message.content === "string" && message.content.trim());
    const user = [...messages].reverse().find((message) => message.role === "user" && typeof message.content === "string" && message.content.trim());
    setSuggestions(buildFollowUpSuggestions(
      typeof assistant?.content === "string" ? assistant.content : "",
      typeof user?.content === "string" ? user.content : ""
    ));
  }, [dismissSuggestions, isRunning]);

  useEffect(() => {
    const clear = () => dismissSuggestions();
    const unsubscribeDomain = subscribeDomain(clear);
    window.addEventListener("s2t-load-conv", clear);
    window.addEventListener("s2t-new-conv", clear);
    return () => {
      unsubscribeDomain();
      window.removeEventListener("s2t-load-conv", clear);
      window.removeEventListener("s2t-new-conv", clear);
    };
  }, [dismissSuggestions]);

  const handleChange = useCallback((next: string) => {
    if (next.trim()) dismissSuggestions();
    onChange?.(next);
  }, [dismissSuggestions, onChange]);

  return <ChatInput inProgress={isRunning} chatReady={Boolean(onSubmitMessage)} listenExternal={false} value={value} onValueChange={handleChange} suggestions={suggestions} onSuggestionsDismiss={dismissSuggestions} onStop={onStop} onSend={async (message) => { dismissSuggestions(); window.dispatchEvent(new CustomEvent(USER_SUBMIT_EVENT, { detail: message })); onSubmitMessage?.(message); }} />;
}
