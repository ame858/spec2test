import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { followJob } from "../followJob";
import { resetJobs } from "../jobStore";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  resetJobs();
});

describe("followJob", () => {
  it("轮询到终态后返回实时快照", async () => {
    vi.spyOn(api, "job").mockResolvedValue({ state: "done", log: [] });
    const r = await followJob("j1", "6.7.1.3", new AbortController().signal);
    expect(r.sseOk).toBe(true);
    expect(r.stoppedAtApproval).toBe(false);
    expect(r.job.state).toBe("done");
  });

  it("已中止的信号不再建连接", async () => {
    const ac = new AbortController();
    ac.abort();
    const r = await followJob("j1", "6.7.1.3", ac.signal);
    expect(r.sseOk).toBe(false);
  });

  it("stopAtApproval 在 awaiting_approval 处提前返回", async () => {
    vi.spyOn(api, "job").mockResolvedValue({
      state: "awaiting_approval",
      log: [],
      approval: { status: "pending" },
    });
    const r = await followJob("j1", "6.7.1.3", new AbortController().signal, true);
    expect(r.sseOk).toBe(true);
    expect(r.stoppedAtApproval).toBe(true);
    expect(r.job.state).toBe("awaiting_approval");
  });
});
