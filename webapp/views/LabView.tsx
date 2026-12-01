"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, BarChart3, Clock3, PieChart, Play, ShieldAlert } from "lucide-react";
import { api, type CaseItem, type RunRec, type Violation } from "@/lib/api";
import { currentConversationId } from "@/lib/conversation";
import { subscribeDomain } from "@/lib/domain";
import { startRun, waitTerminal } from "@/lib/followJob";
import { getJobByCase, subscribeJobs } from "@/lib/jobStore";
import { openCasePanel } from "@/lib/panel";
import { Button, Chip } from "../ui";

type Detail = {
  L1?: number;
  L3?: number | null;
  violations?: Violation[];
  violationCount?: number;
  verdict?: string;
};

type Verdict = { state: string | null; verdict: string | null; detail: Detail; jobId?: string };
type Row = CaseItem & Verdict;

const VERDICT_LABEL: Record<string, string> = {
  pass: "通过",
  reject: "已拒收",
  abstained: "弃权",
  canceled: "已取消",
  incomplete: "产物不完整",
};

const VERDICT_COLOR: Record<string, string> = {
  pass: "rgb(var(--ok))",
  reject: "rgb(var(--bad))",
  abstained: "rgb(var(--muted))",
  unknown: "rgb(var(--line))",
};

function violationCount(detail: Detail) {
  return detail.violationCount ?? detail.violations?.length ?? 0;
}

function average(values: (number | null | undefined)[]) {
  const usable = values.filter((value): value is number => typeof value === "number" && !Number.isNaN(value));
  return usable.length ? usable.reduce((sum, value) => sum + value, 0) / usable.length : null;
}

export function LabView() {
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [runs, setRuns] = useState<RunRec[]>([]);
  const [, setTick] = useState(0);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
  const [running, setRunning] = useState<{ done: number; total: number; current?: string } | null>(null);
  const [dry, setDry] = useState(true);

  const loadRuns = useCallback(() => {
    api.runs(50).then((items) => {
      setRuns(items);
      setUpdatedAt(new Date());
    }).catch(() => {});
  }, []);

  useEffect(() => {
    const loadCases = () => api.cases().then(setCases).catch(() => setCases([]));
    void loadCases();
    const unsubscribeDomain = subscribeDomain(() => {
      void loadCases();
      loadRuns();
    });
    loadRuns();
    let timer: ReturnType<typeof setTimeout> | null = null;
    const unsubscribeJobs = subscribeJobs(() => {
      setTick((value) => value + 1);
      setUpdatedAt(new Date());
      if (timer) clearTimeout(timer);
      timer = setTimeout(loadRuns, 800);
    });
    return () => {
      if (timer) clearTimeout(timer);
      unsubscribeJobs();
      unsubscribeDomain();
    };
  }, [loadRuns]);

  const rows = useMemo<Row[]>(() => {
    const latestByCase: Record<string, RunRec> = {};
    for (const run of runs) if (run.case && !latestByCase[run.case]) latestByCase[run.case] = run;

    const verdictOf = (caseId: string): Verdict => {
      const job = getJobByCase(caseId);
      if (job) {
        const detail = (job.result?.detail ?? {}) as Detail;
        return {
          state: job.state,
          verdict: job.verdict ?? detail.verdict ?? null,
          detail,
          jobId: job.id,
        };
      }
      const run = latestByCase[caseId];
      if (!run) return { state: null, verdict: null, detail: {} };
      return {
        state: run.state,
        verdict: run.verdict ?? null,
        jobId: run.job_id,
        detail: {
          L1: run.L1 ?? undefined,
          L3: run.L3 ?? undefined,
          violationCount: run.violations ?? undefined,
        },
      };
    };

    return cases.map((item) => ({ ...item, ...verdictOf(item.case) }));
  }, [cases, runs]);

  const completed = rows.filter((row) => row.state === "done" || row.state === "failed");
  const counts = useMemo(() => {
    const value = { pass: 0, reject: 0, abstained: 0, unknown: 0 };
    for (const row of completed) {
      if (row.verdict === "pass") value.pass++;
      else if (row.verdict === "reject" || row.verdict === "incomplete") value.reject++;
      else if (row.verdict === "abstained") value.abstained++;
      else value.unknown++;
    }
    return value;
  }, [completed]);

  const metrics = useMemo(() => {
    const avgL1 = average(completed.map((row) => row.detail.L1));
    const avgL3 = average(completed.map((row) => row.detail.L3));
    const violations = completed.reduce((sum, row) => sum + violationCount(row.detail), 0);
    const passRate = completed.length ? counts.pass / completed.length : null;
    return { avgL1, avgL3, violations, passRate };
  }, [completed, counts.pass]);

  const ruleCounts = useMemo(() => {
    const value: Record<string, number> = { R1: 0, R2: 0, R3: 0, R4: 0, R5: 0, R6: 0 };
    for (const row of rows) {
      for (const violation of row.detail.violations ?? []) {
        if (violation.rule in value) value[violation.rule]++;
      }
    }
    return value;
  }, [rows]);

  const runAll = async () => {
    if (running) return;
    const list = cases.length ? cases : await api.cases();
    setRunning({ done: 0, total: list.length });
    for (const item of list) {
      setRunning((state) => state && { ...state, current: item.case });
      try {
        const jobId = await startRun(item.case, false, currentConversationId() ?? undefined, dry);
        await waitTerminal(jobId, item.case, new AbortController().signal);
      } catch {
        /* 单例失败不阻断批量评测 */
      }
      setRunning((state) => state && { ...state, done: state.done + 1, current: undefined });
    }
    setRunning(null);
    loadRuns();
  };

  return (
    <div className="h-full min-w-0 overflow-y-auto scroll-thin">
      <div className="mx-auto min-w-0 max-w-[1180px] px-4 pb-16 pt-20 sm:px-8 sm:pt-7">
        <header className="flex flex-col items-stretch gap-4 border-b border-ink pb-6 sm:flex-row sm:flex-wrap sm:items-end">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 text-xs text-muted">
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-ok opacity-50" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-ok" />
              </span>
              实时同步 · {updatedAt
                ? updatedAt.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" })
                : "正在连接"}
            </div>
            <h1 className="mt-2 text-2xl font-semibold tracking-[-0.025em] text-ink">数据与评测</h1>
            <p className="mt-2 max-w-[62ch] text-sm leading-6 text-muted">
              任务结果进入工作台后，判定分布、字段覆盖与规则违规会随运行进度更新。
            </p>
          </div>
          <div className="flex w-full flex-wrap items-center justify-between gap-3 sm:w-auto sm:justify-start">
            <label className="inline-flex items-center gap-2 text-xs text-muted">
              <input type="checkbox" checked={dry} onChange={(event) => setDry(event.target.checked)} className="accent-[rgb(var(--accent-solid))]" />
              快速模式（不调用模型）
            </label>
            <Button variant="primary" onClick={() => void runAll()} disabled={Boolean(running)}>
              <Play className="h-4 w-4" aria-hidden />
              {running ? `运行中 ${running.done}/${running.total}` : "一键测试全部用例"}
            </Button>
          </div>
        </header>

        {running && (
          <section className="mt-5 border-l-2 border-accent bg-accent/5 px-4 py-3 text-sm">
            <div className="flex items-center justify-between gap-3">
              <span>正在运行用例 <b className="font-mono">{running.current ?? "准备中"}</b></span>
              <span className="num text-xs text-muted">{running.done}/{running.total}</span>
            </div>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-line">
              <div className="h-full bg-accent-solid transition-[width]" style={{ width: `${Math.round((running.done / Math.max(1, running.total)) * 100)}%` }} />
            </div>
          </section>
        )}

        <section className="mt-7 grid border-y border-line sm:grid-cols-2 lg:grid-cols-4">
          <Metric label="已完成" value={`${completed.length} / ${rows.length || 0}`} note="当前域用例" />
          <Metric label="通过率" value={metrics.passRate == null ? "—" : `${Math.round(metrics.passRate * 100)}%`} note={`${counts.pass} 个范围内通过`} />
          <Metric label="平均字段覆盖" value={metrics.avgL3 == null ? "—" : metrics.avgL3.toFixed(2)} note={`L1 ${metrics.avgL1 == null ? "—" : metrics.avgL1.toFixed(2)}`} />
          <Metric label="规则违规" value={String(metrics.violations)} note="当前结果累计" last />
        </section>

        {completed.length === 0 && !running ? (
          <section className="mt-8 rounded-xl border border-dashed border-line px-6 py-16 text-center">
            <BarChart3 className="mx-auto h-7 w-7 text-muted" aria-hidden />
            <h2 className="mt-4 text-base font-semibold text-ink">等待第一组评测结果</h2>
            <p className="mx-auto mt-2 max-w-[48ch] text-sm leading-6 text-muted">
              点击“一键测试全部用例”，图表会在每个用例完成后实时更新；也可以先在对话中运行一个用例。
            </p>
          </section>
        ) : (
          <>
            <section className="mt-7 grid gap-4 lg:grid-cols-[0.72fr_1.28fr]">
              <ChartPanel icon={<PieChart className="h-4 w-4" />} title="判定分布" note={`基于 ${completed.length} 个已完成用例`}>
                <VerdictDonut counts={counts} />
              </ChartPanel>
              <ChartPanel icon={<BarChart3 className="h-4 w-4" />} title="逐用例字段覆盖" note="L1 结构合法率 / L3 关键字段召回">
                <CoverageBars rows={rows.filter((row) => row.state === "done")} />
              </ChartPanel>
            </section>

            <section className="mt-4 grid gap-4 lg:grid-cols-[1.1fr_0.9fr]">
              <ChartPanel icon={<ShieldAlert className="h-4 w-4" />} title="R1–R6 违规分布" note="点击用例可查看具体字段路径">
                <RuleBars counts={ruleCounts} />
              </ChartPanel>
              <ChartPanel icon={<Activity className="h-4 w-4" />} title="最近运行" note="后端持久化记录">
                <RecentRuns runs={runs.slice(0, 6)} />
              </ChartPanel>
            </section>

            <section className="mt-7 overflow-hidden rounded-xl border border-line">
              <div className="flex items-center justify-between border-b border-line px-4 py-3">
                <div><h2 className="text-sm font-semibold text-ink">用例明细</h2><p className="mt-0.5 text-xs text-muted">选择一行查看判定证据与字段拆解</p></div>
                <Chip tone="ok">实时数据</Chip>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-sm">
                  <thead><tr className="border-b border-line text-left text-xs text-muted">
                    <th className="px-4 py-2.5 font-medium">用例</th><th className="px-3 py-2.5 font-medium">标题</th><th className="px-3 py-2.5 font-medium">判定</th><th className="px-3 py-2.5 text-right font-medium">L1</th><th className="px-3 py-2.5 text-right font-medium">L3</th><th className="px-3 py-2.5 text-right font-medium">违规</th><th className="px-4 py-2.5" />
                  </tr></thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={row.case} className="border-b border-line/60 last:border-b-0 hover:bg-surface/70">
                        <td className="px-4 py-3 font-mono text-xs text-ink">{row.case}</td>
                        <td className="max-w-[330px] truncate px-3 py-3 text-muted" title={row.title}>{row.title}</td>
                        <td className="px-3 py-3"><VerdictChip row={row} /></td>
                        <td className="num px-3 py-3 text-right">{row.detail.L1 ?? "—"}</td>
                        <td className="num px-3 py-3 text-right">{row.detail.L3 ?? "—"}</td>
                        <td className="num px-3 py-3 text-right">{violationCount(row.detail)}</td>
                        <td className="px-4 py-3 text-right"><button type="button" onClick={() => openCasePanel(row.case)} className="text-xs text-accent-ink hover:underline">查看证据</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}

function Metric({ label, value, note, last = false }: { label: string; value: string; note: string; last?: boolean }) {
  return <div className={`px-1 py-5 sm:px-5 ${last ? "" : "lg:border-r lg:border-line"}`}><div className="text-xs text-muted">{label}</div><div className="num mt-1 text-2xl font-semibold tracking-tight text-ink">{value}</div><div className="mt-1 text-xs text-muted">{note}</div></div>;
}

function ChartPanel({ icon, title, note, children }: { icon: React.ReactNode; title: string; note: string; children: React.ReactNode }) {
  return <section className="rounded-xl border border-line bg-canvas p-5"><div className="flex items-start gap-2"><span className="mt-0.5 text-accent-ink">{icon}</span><div><h2 className="text-sm font-semibold text-ink">{title}</h2><p className="mt-0.5 text-xs text-muted">{note}</p></div></div><div className="mt-5">{children}</div></section>;
}

function VerdictDonut({ counts }: { counts: { pass: number; reject: number; abstained: number; unknown: number } }) {
  const entries = (["pass", "reject", "abstained", "unknown"] as const).map((key) => ({ key, value: counts[key], label: key === "pass" ? "通过" : key === "reject" ? "已拒收" : key === "abstained" ? "弃权" : "未判定" }));
  const total = entries.reduce((sum, item) => sum + item.value, 0);
  let offset = 0;
  return <div className="flex flex-col items-center justify-center gap-5 min-[420px]:flex-row min-[420px]:gap-7"><div className="relative h-32 w-32 shrink-0 sm:h-36 sm:w-36"><svg viewBox="0 0 120 120" className="h-full w-full -rotate-90" role="img" aria-label={`通过 ${counts.pass}，拒收 ${counts.reject}，弃权 ${counts.abstained}，未判定 ${counts.unknown}`}><circle cx="60" cy="60" r="46" fill="none" stroke="rgb(var(--line))" strokeWidth="14" />{entries.map((item) => { const length = total ? (item.value / total) * 289.03 : 0; const current = offset; offset += length; return <circle key={item.key} cx="60" cy="60" r="46" fill="none" stroke={VERDICT_COLOR[item.key]} strokeWidth="14" strokeDasharray={`${length} ${289.03 - length}`} strokeDashoffset={-current} />; })}</svg><div className="absolute inset-0 flex flex-col items-center justify-center"><span className="num text-2xl font-semibold">{total}</span><span className="text-[11px] text-muted">已完成</span></div></div><ul className="space-y-2 text-xs">{entries.map((item) => <li key={item.key} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: VERDICT_COLOR[item.key] }} /><span className="w-12 text-muted">{item.label}</span><b className="num font-medium text-ink">{item.value}</b></li>)}</ul></div>;
}

function CoverageBars({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p className="py-8 text-center text-xs text-muted">等待字段级结果</p>;
  return <div className="scroll-thin max-h-56 space-y-3 overflow-y-auto pr-1">{rows.map((row) => <button key={row.case} type="button" onClick={() => openCasePanel(row.case)} className="grid w-full grid-cols-[5.2rem_1fr_2.5rem] items-center gap-2 text-left text-xs"><span className="font-mono text-ink">{row.case}</span><span className="space-y-1"><span className="block h-2 overflow-hidden rounded-full bg-line"><span className="block h-full bg-ok" style={{ width: `${Math.round((Number(row.detail.L1 ?? 0) || 0) * 100)}%` }} /></span><span className="block h-2 overflow-hidden rounded-full bg-line"><span className="block h-full bg-accent-solid" style={{ width: `${Math.round((Number(row.detail.L3 ?? 0) || 0) * 100)}%` }} /></span></span><span className="num text-right text-muted">{row.detail.L3 ?? "—"}</span></button>)}</div>;
}

function RuleBars({ counts }: { counts: Record<string, number> }) {
  const names: Record<string, string> = { R1: "消息存在", R2: "字段合法", R3: "目的覆盖", R4: "取值行为", R5: "字段层级", R6: "顺序依赖" };
  const max = Math.max(1, ...Object.values(counts));
  return <div className="grid gap-x-6 gap-y-3 sm:grid-cols-2">{Object.entries(names).map(([rule, name]) => <div key={rule}><div className="flex justify-between text-xs"><span><b className="text-ink">{rule}</b><span className="ml-1 text-muted">{name}</span></span><span className="num text-ink">{counts[rule] ?? 0}</span></div><div className="mt-1.5 h-2 overflow-hidden rounded-full bg-surface"><div className="h-full rounded-full bg-bad transition-[width]" style={{ width: `${((counts[rule] ?? 0) / max) * 100}%` }} /></div></div>)}</div>;
}

function RecentRuns({ runs }: { runs: RunRec[] }) {
  if (!runs.length) return <p className="py-8 text-center text-xs text-muted">暂无运行记录</p>;
  return <ul className="divide-y divide-line">{runs.map((run) => <li key={run.job_id} className="flex items-center gap-3 py-2.5 text-xs"><span className={`h-2 w-2 rounded-full ${run.state === "done" ? "bg-ok" : run.state === "failed" ? "bg-bad" : "bg-accent-solid"}`} /><span className="w-20 font-mono text-ink">{run.case}</span><span className="min-w-0 flex-1 truncate text-muted">{VERDICT_LABEL[run.verdict ?? ""] ?? run.state}</span><span className="inline-flex items-center gap-1 text-muted"><Clock3 className="h-3 w-3" />{run.seconds != null ? `${Number(run.seconds).toFixed(1)}s` : "—"}</span></li>)}</ul>;
}

function VerdictChip({ row }: { row: Row }) {
  if (!row.verdict) return <span className="text-xs text-muted">{row.state ?? "未运行"}</span>;
  const tone = row.verdict === "pass" ? "ok" : row.verdict === "reject" || row.verdict === "incomplete" ? "bad" : "muted";
  return <Chip tone={tone}>{VERDICT_LABEL[row.verdict] ?? row.verdict}</Chip>;
}
