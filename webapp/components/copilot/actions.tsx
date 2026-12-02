"use client";

import { useCopilotAction, useCopilotReadable, useFrontendTool } from "@copilotkit/react-core";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api, type CaseItem } from "@/lib/api";
import { resolveCaseId, type CatalogCase, type CaseResolution } from "@/lib/caseCatalog";
import { currentConversationId } from "@/lib/conversation";
import { followJob, startRun, waitTerminal } from "@/lib/followJob";
import { getJob, setJob } from "@/lib/jobStore";
import { getRunOptions, useRunOptions } from "@/lib/runParams";
import type { DomainId } from "@/lib/domain";
import { isToolEnabled } from "@/lib/toolCatalog";

const DISABLED = JSON.stringify({ error: "tool_disabled" });

function toolEnabled(name: string) {
  const sel = getRunOptions().mcpTools;
  return !Array.isArray(sel) || sel.includes(name);
}

function disabledError(name: string) {
  return JSON.stringify({ error: "tool_disabled", tool: name });
}

function DisabledNote() {
  return (
    <div className="text-xs text-warn">
      该只读工具已在输入框「+」菜单里关闭，勾选后可继续调用。
    </div>
  );
}

function resolutionFailure(input: string, resolution: Exclude<CaseResolution, { status: "resolved" }>, catalog: CatalogCase[]) {
  if (resolution.status === "ambiguous") {
    return JSON.stringify({
      error: "ambiguous_case",
      case: input,
      candidates: resolution.candidates,
      next: "该编号在多个域中存在，请让用户从 candidates 中确认一个",
    });
  }
  return JSON.stringify({
    error: "unknown_case",
    case: input,
    supported: catalog.map(({ case: caseId, domain }) => ({ case: caseId, domain })),
    suggestion: resolution.suggestion,
    next: "只能运行 supported 中的用例；有 suggestion 时请先让用户确认",
  });
}
import { AnalysisCard } from "./AnalysisCard";
import { ApprovalCard } from "./ApprovalCard";
import { ResultCard, type Stage } from "./ResultCard";
import { RunCard } from "./RunCard";
import { LoadingCard } from "./LoadingCard";
import { SkillCard, type Skill } from "./SkillCard";

type CaseToolResult = {
  case: string;
  domain?: DomainId;
  stages?: Stage[];
  error?: string | number;
  suggestion?: CatalogCase | null;
  candidates?: CatalogCase[];
};

function CaseLookupNote({ result }: { result: CaseToolResult }) {
  const choices = result.candidates?.length
    ? result.candidates
    : result.suggestion
      ? [result.suggestion]
      : [];
  return (
    <div className="rounded-md border border-warn/30 bg-warn/5 p-3 text-xs text-ink">
      <div className="font-medium">未能唯一定位用例 {result.case}</div>
      <div className="mt-1 text-muted">
        {choices.length
          ? `可确认：${choices.map((item) => `${item.case}（${item.domain.toUpperCase()}）`).join("、")}`
          : "该编号不在当前 RRC / ML 覆盖清单中。"}
      </div>
    </div>
  );
}

function parseToolResult<T>(result: unknown): T | null {
  if (typeof result === "string") {
    try {
      return JSON.parse(result) as T;
    } catch {
      return null;
    }
  }
  return (result as T) ?? null;
}

export function CopilotActions() {
  const [cases, setCases] = useState<CatalogCase[]>([]);
  const runOptions = useRunOptions();
  const casesRef = useRef<{ items: CatalogCase[]; loaded: boolean }>({ items: [], loaded: false });

  const loadCases = useCallback(async () => {
    const results = await Promise.allSettled([api.cases("rrc"), api.cases("ml")]);
    const merged = results.flatMap((result, index) => {
      if (result.status !== "fulfilled") return [];
      const domain: DomainId = index === 0 ? "rrc" : "ml";
      return result.value.map((item: CaseItem) => ({ case: item.case, title: item.title, domain }));
    });
    casesRef.current = { items: merged, loaded: true };
    setCases(merged);
    return merged;
  }, []);

  useEffect(() => {
    void loadCases();
  }, [loadCases]);

  const caseList = useMemo(() => cases.map((c) => ({ case: c.case, title: c.title, domain: c.domain })), [cases]);
  useCopilotReadable({ description: "VeriSpec 本地预置的 RRC 与 ML 示例用例清单（示例数据，不是能力上限）；除预置编号外，用户粘贴任意 3GPP 条款或自然语言测试需求时，调用 compile_custom_text 编译，不要回答“只能跑清单里的用例”", value: caseList });

  useCopilotAction({
    name: "run_case",
    description: "自动识别 RRC 或 ML 域并运行用例，返回判定结果。hitl=true 时会在候选消息处暂停等待人工批准。",
    parameters: [
      { name: "case", type: "string", description: "用例号，如 6.7.1.3、ml.1；m1.1 会归一为 ml.1", required: true },
      { name: "hitl", type: "boolean", description: "是否启用人工审批", required: false },
    ],
    handler: async ({ case: caseId, hitl }: { case: string; hitl?: boolean }) => {
      const catalog = casesRef.current;
      if (!catalog.loaded) {
        return JSON.stringify({ error: "case_catalog_refreshing", next: "等待两域用例清单加载后重试" });
      }
      if (!catalog.items.length) {
        return JSON.stringify({ error: "case_catalog_unavailable", next: "用例清单读取失败，请稍后重试" });
      }
      const resolution = resolveCaseId(caseId, catalog.items);
      if (resolution.status !== "resolved") return resolutionFailure(caseId, resolution, catalog.items);
      const canonicalCase = resolution.case;
      const activeDomain = resolution.domain;

      let jobId: string;
      try {
        jobId = await startRun(
          canonicalCase,
          Boolean(hitl),
          currentConversationId() ?? undefined,
          false,
          getRunOptions(),
          activeDomain
        );
      } catch (e) {
        const code = e instanceof ApiError ? e.code ?? "" : "";
        if (code === "unknown_case") {
          return JSON.stringify({ error: "unknown_case", case: canonicalCase, domain: activeDomain });
        }
        const message =
          code === "run_in_progress"
            ? "该会话已有任务在运行或等待审批，先处理或取消它"
            : code === "too_many_runs"
              ? "同时运行的任务已达上限，稍后再试"
              : code === "no_credential"
                ? "当前模型通道未配置可用凭据"
                : String(e);
        const errId = `err-${canonicalCase}-${Date.now()}`;
        setJob(errId, { id: errId, state: "failed", log: [{ t: 0, msg: message }], case: canonicalCase });
        return JSON.stringify({ error: "start_failed", detail: message });
      }
      const ac = new AbortController();
      const { job, sseOk, stoppedAtApproval } = await followJob(jobId, canonicalCase, ac.signal, true);

      if (!sseOk) {
        if (hitl) {
          const deadline = Date.now() + 60000;
          while (Date.now() < deadline) {
            const snap = await api.job(jobId);
            setJob(jobId, { ...snap, id: jobId, case: canonicalCase });
            if (snap.state === "awaiting_approval") {
              return JSON.stringify({
                job_id: jobId,
                state: "awaiting_approval",
                candidates: snap.approval?.candidates ?? [],
                next: "请让用户确认候选消息，然后调用 approve_candidates",
              });
            }
            if (snap.state === "done" || snap.state === "failed") {
              return JSON.stringify(summarize(jobId, snap));
            }
            await new Promise((r) => setTimeout(r, 1000));
          }
        }
        const j = await waitTerminal(jobId, canonicalCase, ac.signal);
        return JSON.stringify(summarize(jobId, j));
      }
      if (stoppedAtApproval) {
        return JSON.stringify({
          job_id: jobId,
          state: "awaiting_approval",
          candidates: job.approval?.candidates ?? [],
          next: "请让用户确认候选消息，然后调用 approve_candidates",
        });
      }
      return JSON.stringify(summarize(jobId, job));
    },
    render: ({ args }) => {
      const resolution = resolveCaseId(args.case ?? "", casesRef.current.items);
      return <RunCard caseId={resolution.status === "resolved" ? resolution.case : (args.case ?? "")} />;
    },
  });

  useCopilotAction({
    name: "compile_custom_text",
    description:
      "把用户粘贴的任意 3GPP 条款或自定义测试需求编译成用例并立即运行，不限于预置用例清单。"
      + "用户说“新增/登记/我这段需求/这个条款没人测过”时用它，不要回答只能运行清单里的用例。",
    parameters: [
      { name: "text", type: "string", description: "测试条款或自然语言需求原文，至少 10 个字", required: true },
      { name: "title", type: "string", description: "用例标题，简短概括这段需求", required: true },
      {
        name: "domain",
        type: "string",
        description: "rrc 或 ml：TS 38.523 的 RRC 条款用 rrc，TS 28.105 的 ML 条款用 ml",
        required: true,
      },
    ],
    handler: async ({ text, title, domain }: { text: string; title?: string; domain?: string }) => {
      const target: DomainId = String(domain ?? "").trim().toLowerCase() === "ml" ? "ml" : "rrc";
      let created: { job_id: string; case: string; path: string };
      try {
        created = await api.compileText({
          domain: target,
          title: (title ?? "").trim() || "自定义用例",
          text,
        });
      } catch (e) {
        if (e instanceof ApiError) {
          return JSON.stringify({
            error: e.code ?? `http_${e.status}`,
            next:
              e.code === "text_too_short"
                ? "请让用户补充完整的条款原文（至少 10 个字）"
                : "编译失败，请让用户检查文本内容或稍后重试",
          });
        }
        return JSON.stringify({ error: "compile_failed", detail: String(e) });
      }
      // 新编号要进目录：run_case / get_case_evidence 都按目录校验编号。
      void loadCases();
      const ac = new AbortController();
      const { job } = await followJob(created.job_id, created.case, ac.signal, false);
      return JSON.stringify({
        ...summarize(created.job_id, job),
        case: created.case,
        domain: target,
        compiled_path: created.path,
      });
    },
    render: ({ status, result }) => {
      if (status !== "complete") return <LoadingCard title="编译用例并运行" />;
      const parsed = parseToolResult<{ case?: string; error?: string }>(result);
      if (!parsed?.case) return <div className="text-xs text-bad">编译失败</div>;
      return <RunCard caseId={parsed.case} />;
    },
  });

  useFrontendTool({
    name: "get_case_evidence",
    available: isToolEnabled(runOptions.mcpTools, "prepare_case") ? "enabled" : "disabled",
    description: "读取某个用例的六阶段证据（不调用模型）。",
    parameters: [{ name: "case", type: "string", description: "用例号", required: true }],
    handler: async ({ case: caseId }: { case: string }) => {
      if (!toolEnabled("prepare_case")) return disabledError("prepare_case");
      const resolution = resolveCaseId(caseId, casesRef.current.items);
      if (resolution.status !== "resolved") return resolutionFailure(caseId, resolution, casesRef.current.items);
      const canonicalCase = resolution.case;
      const res = await fetch(`/api/case/${canonicalCase}?domain=${resolution.domain}`);
      if (!res.ok) return JSON.stringify({ case: canonicalCase, stages: [], error: res.status });
      const body = await res.json();
      return JSON.stringify({ case: canonicalCase, domain: resolution.domain, stages: body.stages ?? [] });
    },
    render: ({ result }) => {
      if (!result) return <LoadingCard title="读取六阶段证据" />;
      let parsed: CaseToolResult | null = null;
      try {
        parsed = typeof result === "string" ? JSON.parse(result) : (result as typeof parsed);
      } catch {
        return <div className="text-xs text-bad">证据读取失败</div>;
      }
      if (!parsed || typeof parsed !== "object") return <></>;
      if ((parsed as { error?: string }).error === "tool_disabled") return <DisabledNote />;
      if (parsed.error) return <CaseLookupNote result={parsed} />;
      const stages = parsed.stages ?? [];
      const byStage = Object.fromEntries(stages.map((s) => [s.stage, s]));
      const score = (byStage.score?.detail ?? {}) as { L1?: number; L3?: number | null };
      const violations = (byStage.validate?.detail?.violations ?? []) as {
        rule: string;
        path: string;
        detail: string;
      }[];
      const bad = ["candidates", "generate", "validate", "score"].some(
        (k) => !byStage[k] || byStage[k].status === "unavailable"
      );
      const verdict =
        !stages.length || bad
          ? "undetermined"
          : byStage.candidates?.status === "skipped" || byStage.generate?.status === "skipped"
            ? "abstained"
            : violations.length > 0
              ? "reject"
              : "pass";
      return (
        <ResultCard
          caseId={parsed.case}
          stages={stages}
          verdict={verdict}
          violations={violations}
          L1={score.L1 ?? null}
          L3={score.L3 ?? null}
        />
      );
    },
  }, [runOptions.mcpTools]);

  useFrontendTool({
    name: "analyze_case",
    available: isToolEnabled(runOptions.mcpTools, "validate_intent") ? "enabled" : "disabled",
    description: "对某个用例做评测分析，并在对话里展示判定、L1/L3 与违规分布图表。",
    parameters: [{ name: "case", type: "string", description: "用例号", required: true }],
    handler: async ({ case: caseId }: { case: string }) => {
      if (!toolEnabled("validate_intent")) return disabledError("validate_intent");
      const resolution = resolveCaseId(caseId, casesRef.current.items);
      if (resolution.status !== "resolved") return resolutionFailure(caseId, resolution, casesRef.current.items);
      const canonicalCase = resolution.case;
      const res = await fetch(`/api/case/${canonicalCase}?domain=${resolution.domain}`);
      if (!res.ok) return JSON.stringify({ error: res.status, case: canonicalCase });
      const body = await res.json();
      return JSON.stringify({ case: canonicalCase, domain: resolution.domain, stages: body.stages ?? [] });
    },
    render: ({ result }) => {
      if (!result) return <LoadingCard title="分析评测数据" />;
      let parsed: CaseToolResult | null = null;
      try {
        parsed = typeof result === "string" ? JSON.parse(result) : (result as typeof parsed);
      } catch {
        return <div className="text-xs text-bad">分析数据读取失败</div>;
      }
      if (!parsed || typeof parsed !== "object") return <></>;
      if ((parsed as { error?: string }).error === "tool_disabled") return <DisabledNote />;
      if (parsed.error) return <CaseLookupNote result={parsed} />;
      return <AnalysisCard caseId={parsed.case} stages={parsed.stages ?? []} />;
    },
  }, [runOptions.mcpTools]);

  useFrontendTool({
    name: "list_skills",
    available: isToolEnabled(runOptions.mcpTools, "list_skills") ? "enabled" : "disabled",
    description: "列出可用技能（过程说明）。不确定规则细节时先看这个。",
    parameters: [],
    handler: async () =>
      toolEnabled("list_skills")
        ? JSON.stringify({ skills: (await api.skills()).skills ?? [] })
        : disabledError("list_skills"),
    render: ({ result }) => {
      if (!result) return <LoadingCard title="读取技能库" />;
      let parsed: { skills?: { name: string; description?: string }[] } | null = null;
      try {
        parsed = typeof result === "string" ? JSON.parse(result) : (result as typeof parsed);
      } catch {
        return <div className="text-xs text-bad">技能库读取失败</div>;
      }
      const list = parsed?.skills ?? [];
      return (
        <div className="rounded-md border border-line bg-surface p-3 text-sm">
          <div className="font-medium">技能库 · {list.length}</div>
          <ul className="mt-1.5 space-y-1 text-xs">
            {list.map((s) => (
              <li key={s.name}>
                <span className="font-mono">{s.name}</span>
                <span className="text-muted"> — {s.description}</span>
              </li>
            ))}
          </ul>
        </div>
      );
    },
  }, [runOptions.mcpTools]);

  useFrontendTool({
    name: "use_skill",
    available: isToolEnabled(runOptions.mcpTools, "use_skill") ? "enabled" : "disabled",
    description: "加载指定技能的完整说明。遇到 R1/R2/R3 违规、字段取舍或 SIB19 字段问题时调用。",
    parameters: [
      { name: "name", type: "string", description: "技能名，如 sib19-required-fields", required: true },
    ],
    handler: async ({ name }: { name: string }) => {
      if (!toolEnabled("use_skill")) return disabledError("use_skill");
      try {
        const r = await api.callTool("use_skill", { name });
        return JSON.stringify(r.data ?? { error: r.error });
      } catch (e) {
        return JSON.stringify({ error: String(e) });
      }
    },
    render: ({ result }) => {
      if (!result) return <LoadingCard title="加载技能" />;
      let parsed: Skill | null = null;
      try {
        parsed = typeof result === "string" ? JSON.parse(result) : (result as Skill);
      } catch {
        return <div className="text-xs text-bad">技能加载失败</div>;
      }
      if ((parsed as { error?: string } | null)?.error === "tool_disabled") return <DisabledNote />;
      if (!parsed?.body) return <div className="text-xs text-bad">技能不存在</div>;
      return <SkillCard skill={parsed} />;
    },
  }, [runOptions.mcpTools]);

  useCopilotAction({
    name: "approve_candidates",
    description: "对处于 awaiting_approval 的任务做人工审批：approve 继续生成，reject 取消且不调用模型。",
    parameters: [
      { name: "job_id", type: "string", description: "run_case 返回的 job_id", required: true },
      { name: "case", type: "string", description: "用例号", required: true },
    ],
    renderAndWaitForResponse: ({ args, respond, status }) => {
      const [busy, setBusy] = useState(false);
      const jobId = args.job_id ?? "";
      const caseId = args.case ?? "";
      const job = getJob(jobId);

      const decide = async (decision: "approve" | "reject", messages: string[] = []) => {
        if (busy) return;
        setBusy(true);
        try {
          await api.approveJob(jobId, decision, { ...getRunOptions(), messages });
          const ac = new AbortController();
          const { job: finalJob, sseOk } = await followJob(jobId, caseId, ac.signal, false);
          const final = sseOk ? finalJob : await waitTerminal(jobId, caseId, ac.signal);
          respond?.(JSON.stringify({ job_id: jobId, state: final.state, verdict: final.verdict ?? null }));
        } catch (e) {
          setBusy(false);
          if (e instanceof ApiError && e.status === 409) {
            respond?.(JSON.stringify({ state: "approval_expired", next: "审批窗口已关闭，勿再调用 approve_candidates；需要结果请重新 run_case" }));
          } else {
            respond?.(JSON.stringify({ error: String(e) }));
          }
        }
      };

      return (
        <ApprovalCard
          jobId={jobId}
          candidates={job?.approval?.candidates ?? []}
          busy={busy || status !== "executing"}
          onDecide={decide}
        />
      );
    },
  });

  return null;
}

function summarize(  jobId: string,
  job: {
    state?: string;
    verdict?: string | null;
    result?: { detail?: { L1?: number; L3?: number | null; violations?: unknown[] } };
  }
) {
  return {
    job_id: jobId,
    state: job.state,
    verdict: job.verdict ?? null,
    L1: job.result?.detail?.L1 ?? null,
    L3: job.result?.detail?.L3 ?? null,
    violations: job.result?.detail?.violations ?? [],
  };
}
