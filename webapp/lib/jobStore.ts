import type { Job } from "./api";

type JobWithCase = Job & { case?: string };

const byId = new Map<string, JobWithCase>();
const byCase = new Map<string, JobWithCase>();
const listeners = new Set<() => void>();
let latestId: string | null = null;
let hydrated = false;
const STORAGE_KEY = "verispec-jobs-v1";

function hydrate() {
  if (hydrated || typeof window === "undefined") return;
  hydrated = true;
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const saved = JSON.parse(raw) as { latestId?: string | null; jobs?: [string, JobWithCase][] };
    for (const [id, job] of saved.jobs ?? []) {
      byId.set(id, job);
      if (job.case) byCase.set(job.case, job);
    }
    latestId = saved.latestId && byId.has(saved.latestId) ? saved.latestId : null;
  } catch {
    /* 损坏或禁用的 sessionStorage 不影响运行 */
  }
}

function persist() {
  if (typeof window === "undefined") return;
  try {
    const jobs = [...byId.entries()].slice(-20).map(([id, job]) => [
      id,
      { ...job, log: (job.log ?? []).slice(-50) },
    ] as [string, JobWithCase]);
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify({ latestId, jobs }));
  } catch {
    /* 存储空间不足时保持内存态 */
  }
}

export function setJob(jobId: string, job: JobWithCase) {
  hydrate();
  byId.set(jobId, job);
  if (job.case) byCase.set(job.case, job);
  latestId = jobId;
  persist();
  listeners.forEach((fn) => fn());
}

export function getJob(jobId: string) {
  hydrate();
  return byId.get(jobId);
}

export function getJobByCase(caseId: string) {
  hydrate();
  return byCase.get(caseId);
}

export function getLatestJob() {
  hydrate();
  return latestId ? byId.get(latestId) : undefined;
}

export function subscribeJobs(fn: () => void) {
  hydrate();
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function resetJobs() {
  byId.clear();
  byCase.clear();
  listeners.clear();
  latestId = null;
  hydrated = false;
  if (typeof window !== "undefined") window.sessionStorage.removeItem(STORAGE_KEY);
}
