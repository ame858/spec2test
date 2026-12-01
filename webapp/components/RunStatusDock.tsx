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

export function RunStatusDock() {
  const job = useSyncExternalStore(subscribeJobs, getLatestJob, () => undefined);
  if (!job) return null;

  const caseId = job.case ?? "—";
  const terminal = job.state === "done" || job.state === "failed";
  const detail = (job.result?.detail ?? {}) as { L1?: number; L3?: number | null };

  return (
    <div role="status" aria-label="全局运行状态" className="z-30 flex min-h-11 min-w-0 shrink-0 items-center gap-2 border-t border-line bg-canvas/95 px-3 pb-[max(.5rem,env(safe-area-inset-bottom))] pt-2 text-xs backdrop-blur sm:gap-3 sm:px-5">
      <span className="relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent/10 text-accent-ink">
        <Activity className="h-3.5 w-3.5" aria-hidden />
        {!terminal && <span className="absolute inset-0 animate-ping rounded-full border border-accent/30" />}
      </span>
      <div className="min-w-0 flex-1 sm:flex sm:items-baseline sm:gap-3">
        <div className="truncate font-medium text-ink">
          用例 {caseId} · {STATE_LABEL[job.state] ?? job.state}
        </div>
        <div className="mt-0.5 truncate text-muted sm:mt-0">
          {terminal
            ? `L1 ${detail.L1 ?? "—"} · L3 ${detail.L3 ?? "—"} · ${job.verdict ?? "未判定"}`
            : job.log?.at(-1)?.msg ?? "正在准备运行环境"}
        </div>
      </div>
      <button
        type="button"
        onClick={() =>
          window.dispatchEvent(
            new CustomEvent("s2t-trace", { detail: { jobId: job.id ?? "", case: caseId } })
          )
        }
        className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md px-2 text-muted hover:bg-surface hover:text-ink"
      >
        <ListTree className="h-3.5 w-3.5" aria-hidden />
        <span className="hidden sm:inline">运行轨迹</span>
      </button>
      {caseId !== "—" && (
        <button
          type="button"
          onClick={() => openCasePanel(caseId)}
          className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md px-2 text-accent-ink hover:bg-accent/10"
        >
          <ExternalLink className="h-3.5 w-3.5" aria-hidden />
          <span className="hidden sm:inline">查看结果</span>
        </button>
      )}
    </div>
  );
}
