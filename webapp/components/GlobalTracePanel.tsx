"use client";

import { useEffect, useState } from "react";
import { TracePanel } from "@/components/copilot/TracePanel";

type TraceTarget = { jobId: string; case: string };

export function GlobalTracePanel() {
  const [trace, setTrace] = useState<TraceTarget | null>(null);

  useEffect(() => {
    const onTrace = (event: Event) => {
      const detail = (event as CustomEvent<TraceTarget>).detail;
      if (detail?.jobId && detail?.case) setTrace(detail);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setTrace(null);
    };
    window.addEventListener("s2t-trace", onTrace);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("s2t-trace", onTrace);
      window.removeEventListener("keydown", onKey);
    };
  }, []);

  if (!trace) return null;
  return (
    <div className="fixed inset-0 z-50" role="presentation">
      <button
        type="button"
        aria-label="关闭运行轨迹"
        className="absolute inset-0 bg-ink/15 backdrop-blur-[1px]"
        onClick={() => setTrace(null)}
      />
      <div className="absolute inset-x-0 bottom-0 h-[min(78dvh,42rem)] min-w-0 rounded-t-2xl border-t border-line bg-surface shadow-2xl sm:inset-y-0 sm:left-auto sm:h-auto sm:w-[min(92vw,25rem)] sm:rounded-none sm:border-l sm:border-t-0">
        <TracePanel jobId={trace.jobId} caseId={trace.case} onClose={() => setTrace(null)} />
      </div>
    </div>
  );
}
