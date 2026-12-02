"use client";

import { Activity, ExternalLink, ListTree } from "lucide-react";
import { useSyncExternalStore } from "react";
import { getLatestJob, subscribeJobs } from "@/lib/jobStore";
import { openCasePanel } from "@/lib/panel";

const STATE_LABEL: Record<string, string> = {
  queued: "排队中",
  running: "运行中",
  awaiting_approval: "等待确认",
  done: "已完成",
  failed: "运行失败",
};

/**
 * 全局运行状态：
 * - 运行中：右上角一枚极轻的悬浮胶囊，不再占据整条底栏；
 * - 终态：只保留屏幕阅读器可读的状态，把视觉留给消息内的结果卡。
 */
export function RunStatusDock() {
  const job = useSyncExternalStore(subscribeJobs, getLatestJob, () => undefined);
  if (!job) return null;

  const caseId = job.case ?? "—";
  const terminal = job.state === "done" || job.state === "failed";
  const detail = (job.result?.detail ?? {}) as { L1?: number; L3?: number | null };
  const summary = terminal
    ? `用例 ${caseId} · ${STATE_LABEL[job.state] ?? job.state} · L1 ${detail.L1 ?? "—"} · L3 ${detail.L3 ?? "—"} · ${job.verdict ?? "未判定"}`
    : `用例 ${caseId} · ${STATE_LABEL[job.state] ?? job.state}`;

  if (terminal) {
    return (
      <div role="status" aria-live="polite" aria-label="全局运行状态" className="sr-only">
        {summary}
      </div>
    );
  }

  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="全局运行状态"
      className="fixed right-3 top-[4.25rem] z-30 max-w-[min(22rem,calc(100vw-1.5rem))] items-center gap-2 rounded-full bg-elevated py-1.5 pl-2 pr-1.5 text-xs shadow-[0_2px_10px_rgb(0_0_0/0.08)] ring-1 ring-black/[0.04] max-lg:sr-only lg:right-4 lg:top-[3.75rem] lg:flex"
    >
      <span className="relative flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-tonal text-accent-ink">
        <Activity className="h-3 w-3" aria-hidden />
        <span className="absolute inset-0 animate-ping rounded-full border border-accent/30" />
      </span>
      <span className="min-w-0 flex-1 truncate text-ink">
        {summary}
        <span className="ml-1 hidden text-muted sm:inline">{job.log?.at(-1)?.msg ?? "正在准备运行环境"}</span>
      </span>
      <button
        type="button"
        aria-label="查看运行轨迹"
        title="查看运行轨迹"
        onClick={() =>
          window.dispatchEvent(
            new CustomEvent("s2t-trace", { detail: { jobId: job.id ?? "", case: caseId } })
          )
        }
        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface hover:text-ink"
      >
        <ListTree className="h-3.5 w-3.5" aria-hidden />
      </button>
      {caseId !== "—" && (
        <button
          type="button"
          aria-label="查看结果"
          title="查看结果"
          onClick={() => openCasePanel(caseId)}
          className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-accent-ink transition-colors hover:bg-accent/10"
        >
          <ExternalLink className="h-3.5 w-3.5" aria-hidden />
        </button>
      )}
    </div>
  );
}
