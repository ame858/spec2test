import { expect, test, type Page } from "@playwright/test";

/**
 * 跑一条 dry-run 用例并等到终态。
 * 干净检出（CI 没有 data/）时后端没有任何历史运行，数据页就是空态，
 * 「查看证据」「用例明细」这些入口都不存在——需要用例自己造一条。
 */
async function runDryCase(page: Page, caseId = "6.7.1.3") {
  const jobId = await page.evaluate(async (cid) => {
    const r = await fetch("/api/run", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ case: cid, dry_run: true, instruction: "" }),
    });
    return (await r.json()).job_id as string;
  }, caseId);
  expect(jobId).toBeTruthy();
  await page.waitForFunction(
    async (id) => {
      const r = await fetch(`/api/job/${id}`);
      const j = await r.json();
      return j.state === "done" || j.state === "failed";
    },
    jobId,
    { timeout: 60000 }
  );
  return jobId;
}

/**
 * 等到「本任务已写入运行历史」且「该用例最新一条记录是终态」。
 * 数据页按用例最新状态统计完成数，同一用例还有任务在跑时整页停在空态，
 * 因此不能只用固定等待或只看任务自身状态。
 */
async function waitRunSettled(page: Page, jobId: string, caseId = "6.7.1.3") {
  await expect
    .poll(
      async () => {
        const r = await page.request.get("/api/runs?limit=50");
        if (!r.ok()) return `http_${r.status()}`;
        const runs = (await r.json()) as { job_id?: string; case?: string; state?: string }[];
        if (!Array.isArray(runs)) return "not_array";
        if (!runs.some((x) => x.job_id === jobId)) return "missing";
        const newest = runs.find((x) => x.case === caseId);
        return newest && ["running", "queued"].includes(newest.state ?? "") ? "pending" : "ready";
      },
      { timeout: 40000, message: "任务应进入运行历史，且该用例无进行中的任务" }
    )
    .toBe("ready");
}

const RESPONSIVE_VIEWPORTS = [
  { width: 360, height: 640 },
  { width: 390, height: 844 },
  { width: 640, height: 720 },
  { width: 768, height: 1024 },
  { width: 1024, height: 768 },
  { width: 1280, height: 720 },
  { width: 1440, height: 900 },
] as const;

test("工作台渲染浮动控件、对话与输入框", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator('[data-testid="copilot-chat-textarea"]:visible')).toBeVisible();
  await expect(page.locator("p:visible", { hasText: "内容由 AI 生成" })).toBeVisible();
  await expect(page.getByRole("button", { name: "展开侧栏" })).toBeVisible();
  await expect(page.getByRole("link", { name: "数据与评测" })).toBeVisible();
  await expect(page.getByTestId("home-brand").getByText("VeriSpec", { exact: true })).toBeVisible();
  await expect(page.locator("header")).toHaveCount(0); // 上边栏已移除
});

test("发送按钮始终可见并按输入状态启用", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  await page.goto("/");
  const input = page.getByTestId("copilot-chat-textarea");
  const send = page.getByTestId("chat-send-button");
  await expect(input).toBeVisible();
  await expect(send).toBeVisible();
  await expect(send).toBeDisabled();
  await expect(send).toHaveCSS("opacity", "1");
  await input.fill(`验证用例 6.7.1.3 ${"长文本".repeat(80)}`);
  await expect(send).toBeVisible();
  await expect(send).toBeEnabled();
  await expect(page.getByTestId("chat-send-icon")).toBeVisible();
  const activeColors = await send.evaluate((button) => {
    const buttonStyle = getComputedStyle(button);
    const icon = button.querySelector("svg");
    return {
      background: buttonStyle.backgroundColor,
      icon: icon ? getComputedStyle(icon).color : "missing",
    };
  });
  expect(activeColors.background).not.toBe("rgba(0, 0, 0, 0)");
  expect(activeColors.icon).not.toBe("missing");
  expect(activeColors.icon).not.toBe(activeColors.background);
  const [composerBox, sendBox] = await Promise.all([
    input.locator("xpath=..").boundingBox(),
    send.boundingBox(),
  ]);
  expect(composerBox).not.toBeNull();
  expect(sendBox).not.toBeNull();
  expect(sendBox!.x + sendBox!.width).toBeLessThanOrEqual(composerBox!.x + composerBox!.width + 1);
  expect(sendBox!.width).toBeGreaterThanOrEqual(36);
  await input.fill("");
  await expect(send).toBeVisible();
  await expect(send).toBeDisabled();
});

test("短用户消息保持横排且不撑宽页面", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const input = page.getByTestId("copilot-chat-textarea");
  await expect(input).toBeEnabled();
  await page.route("**/api/copilotkit", (route) => route.abort());
  await input.fill("你好");
  await page.getByRole("button", { name: "发送" }).click();

  const row = page.getByTestId("copilot-user-message").filter({ hasText: "你好" }).last();
  await expect(row).toBeVisible();
  const bubble = row.locator(':scope > [class~="cpk:prose"]');
  const box = await bubble.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.width).toBeGreaterThan(box!.height);
  expect(await bubble.evaluate((element) => getComputedStyle(element).wordBreak)).toBe("normal");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});

test("五个视图路由可达", async ({ page }) => {
  const routes: [string, string][] = [
    ["/data", "数据与评测"],
    ["/eval", "数据与评测"],
    ["/about", "保证边界本身也是产物"],
  ];
  for (const [path, text] of routes) {
    const res = await page.goto(path);
    expect(res?.status()).toBe(200);
    await expect(page.locator("body")).toContainText(text);
  }

  const res = await page.goto("/case/6.7.1.3");
  expect(res?.status()).toBe(200);
  await expect(page.getByText(/正在读取用例/)).toHaveCount(0);
  await expect(page.locator("body")).toContainText("6.7.1.3");
});

test("输入框快捷工具优先提供用户任务", async ({ page }) => {
  await page.goto("/");
  const input = page.getByTestId("copilot-chat-textarea");
  await input.fill("用例 6.7.1.3");
  await page.getByRole("button", { name: "快捷工具" }).click();
  await expect(page.getByRole("button", { name: "运行验证" })).toBeVisible();
  await expect(page.getByRole("button", { name: "查看证据" })).toBeVisible();
  await expect(page.getByRole("button", { name: "诊断失败" })).toBeVisible();
  await expect(page.getByRole("button", { name: "导出结果" })).toBeVisible();
  await page.getByRole("button", { name: "运行验证" }).click();
  await expect(input).toHaveValue(/用例 6\.7\.1\.3/);
  await expect(input).toHaveValue(/最终判定、L1\/L3 结果和违规原因/);
  await expect(page.getByRole("dialog", { name: "快捷工具" })).toHaveCount(0);
});

test("高级运行设置保留原有参数能力", async ({ page }) => {
  await page.goto("/");
  await page.locator('[data-testid="copilot-chat-textarea"]').waitFor();
  await page.getByRole("button", { name: "快捷工具" }).click();
  await page.getByRole("button", { name: "高级运行设置" }).click();
  await expect(page.getByText("生成范围")).toBeVisible();
  await expect(page.getByRole("button", { name: "可选工具", exact: true }).last()).toBeVisible();
  await page.getByRole("button", { name: "只生成步骤" }).click();
  await expect(page.getByRole("button", { name: "移除 只生成步骤" })).toBeVisible();
  await page.getByRole("button", { name: "移除 只生成步骤" }).click();
  await expect(page.getByRole("button", { name: "移除 只生成步骤" })).toHaveCount(0);

  await expect(page.getByText("编排方式")).toBeVisible();
  await page.getByRole("button", { name: "模型自选（工具编排）" }).click();
  await expect(page.getByRole("button", { name: /移除 模型自选/ })).toBeVisible();
  await page.getByRole("button", { name: /移除 模型自选/ }).click();
  await expect(page.getByRole("button", { name: /移除 模型自选/ })).toHaveCount(0);
});

test("技能与可选工具使用单面板配置", async ({ page }) => {
  await page.goto("/");
  await page.locator('[data-testid="copilot-chat-textarea"]').waitFor();
  await page.getByRole("button", { name: "快捷工具" }).click();
  await page.getByRole("button", { name: "高级运行设置" }).click();

  await page.getByRole("button", { name: "技能", exact: true }).click();
  await page.getByRole("button", { name: "sib19-required-fields" }).click();
  await expect(page.getByRole("button", { name: "移除 技能 sib19-required-fields" })).toBeVisible();

  await page.getByRole("button", { name: "返回" }).click();
  await page.getByRole("button", { name: "可选工具", exact: true }).last().click();
  await page.getByRole("button", { name: "全部关闭" }).click();
  await expect(page.getByRole("button", { name: "可选工具" }).first()).toContainText("0/4");
  await page.getByRole("button", { name: "全部启用" }).click();
  await expect(page.getByRole("button", { name: "可选工具" }).first()).toContainText("4/4");
  await page.getByRole("button", { name: "恢复自动配置" }).click();
  await expect(page.getByRole("button", { name: "可选工具" }).first()).toContainText("自动");
  await page.getByRole("button", { name: "关闭", exact: true }).click();
});

test("运行设置面板只产生一条纵向滚动轨", async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 720 });
  await page.goto("/");
  await page.getByRole("button", { name: "快捷工具" }).click();
  await page.getByRole("button", { name: "高级运行设置" }).click();
  const scrollableCount = await page.getByRole("dialog").evaluate((dialog) =>
    [dialog, ...Array.from(dialog.querySelectorAll("*"))].filter((node) => {
      const element = node as HTMLElement;
      const overflow = getComputedStyle(element).overflowY;
      return (overflow === "auto" || overflow === "scroll") && element.scrollHeight > element.clientHeight + 1;
    }).length
  );
  expect(scrollableCount).toBeLessThanOrEqual(1);
});

test("统一对话入口会同时加载两域工具用例清单", async ({ page }) => {
  const requestedDomains: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname === "/api/cases") requestedDomains.push(url.searchParams.get("domain") || "");
  });
  await page.goto("/");
  await expect.poll(() => requestedDomains.includes("ml")).toBe(true);
  await expect.poll(() => requestedDomains.includes("rrc")).toBe(true);
  await expect(page.getByRole("button", { name: "RRC 域" })).toHaveCount(0);
});

test("工具面板实时缩放不越界且保持选择", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto("/");
  const toolButton = page.getByRole("button", { name: "可选工具" }).first();
  await toolButton.click();
  await page.getByRole("button", { name: "证据读取" }).click();
  await expect(toolButton).toContainText("3/4");

  for (const size of [{ width: 390, height: 844 }, { width: 1280, height: 720 }]) {
    await page.setViewportSize(size);
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    const box = await dialog.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.x).toBeGreaterThanOrEqual(0);
    expect(box!.y).toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width).toBeLessThanOrEqual(size.width + 1);
    expect(box!.y + box!.height).toBeLessThanOrEqual(size.height + 1);
    await expect(toolButton).toContainText("3/4");
  }
});

test("高级工具单项覆盖并在会话切换与刷新时恢复自动", async ({ page }) => {
  await page.goto("/");
  const toolButton = page.getByRole("button", { name: "可选工具" }).first();
  await toolButton.click();
  await page.getByRole("button", { name: "高级工具" }).click();
  const useSkill = page.getByRole("button", { name: /读取技能说明/ });
  await expect(useSkill).toHaveAttribute("aria-pressed", "true");
  await useSkill.click();
  await expect(useSkill).toHaveAttribute("aria-pressed", "false");
  await expect(toolButton).toContainText("3/4");

  await page.getByRole("button", { name: "关闭", exact: true }).click();
  await page.getByRole("link", { name: "数据与评测" }).click();
  await page.getByRole("link", { name: "对话" }).click();
  await expect(toolButton).toContainText("3/4");

  await page.evaluate(() => window.dispatchEvent(new CustomEvent("s2t-load-conv", { detail: "another" })));
  await expect(toolButton).toContainText("自动");

  await toolButton.click();
  await page.getByRole("button", { name: "全部关闭" }).click();
  await expect(toolButton).toContainText("0/4");
  await page.reload();
  await expect(page.getByRole("button", { name: "可选工具" }).first()).toContainText("自动");
});

test("证据加载卡有进度条与计时", async ({ page }) => {
  await page.goto("/dev/cards");
  const card = page.getByTestId("loading");
  await expect(card).toBeVisible();
  await expect(card.getByText(/已等待 0s/)).toBeVisible();
  await expect(card.locator(".progress-indeterminate")).toBeVisible();
  await expect(card.getByText("已等待 1s")).toBeVisible({ timeout: 4000 });
});

test("用例面板以右侧浮窗打开并按 Esc 关闭", async ({ page }) => {
  test.setTimeout(60000);
  await page.goto("/");
  const jobId = await runDryCase(page);
  await waitRunSettled(page, jobId);
  await page.evaluate(() => sessionStorage.removeItem("verispec-jobs-v1"));
  await page.goto("/data");
  await page.getByRole("button", { name: "查看证据" }).first().click();

  const dialog = page.getByRole("dialog", { name: /用例面板/ });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText("用例面板")).toBeVisible();
  await expect(page).toHaveURL(/\/data$/);          // 不跳页面

  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0, { timeout: 3000 });
});

test("运行轨迹默认收起，点击展开", async ({ page }) => {
  await page.goto("/dev/cards");
  const d = page.getByTestId("disclosure");
  await expect(d.getByText(/步骤一/)).toHaveCount(0);
  await d.getByRole("button", { name: /运行轨迹/ }).click();
  await expect(d.getByText(/步骤一/)).toBeVisible();
});

test("侧栏默认收起并可展开、折叠", async ({ page }) => {
  await page.goto("/");
  await page.locator('[data-testid="copilot-chat-textarea"]:visible').waitFor();
  const aside = page.locator('aside[aria-label="对话"]');

  await expect.poll(async () => (await aside.boundingBox())?.width ?? -1).toBeLessThan(5);
  await page.getByRole("button", { name: "展开侧栏" }).click();
  await expect.poll(async () => (await aside.boundingBox())?.width ?? 0).toBeGreaterThan(200);
  await page.getByRole("button", { name: "收起侧栏" }).click();
  await expect.poll(async () => (await aside.boundingBox())?.width ?? -1).toBeLessThan(5);
});

test("数据页标题不被域切换与导航遮挡", async ({ page }) => {
  await page.goto("/data");
  const title = page.getByRole("heading", { name: "数据与评测" });
  const domain = page.getByRole("group", { name: "切换测试域" });
  await expect(title).toBeVisible();
  await expect(domain).toBeVisible();
  const [a, b] = await Promise.all([title.boundingBox(), domain.boundingBox()]);
  expect(a && b && (a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y)).toBeTruthy();
});

test("切换到 localhost 网关时自动选择可用模型别名", async ({ page }) => {
  await page.goto("/api");
  await page.getByRole("button", { name: /localhost 网关/ }).click();
  await expect(page.getByLabel("模型")).toHaveValue("Codex-opus-4-8[1M]");
});

test("OpenAI 兼容入口提供标准预设并说明兼容范围", async ({ page }) => {
  await page.goto("/api");
  await page.getByRole("button", { name: /OpenAI 兼容/ }).click();
  await expect(page.getByLabel("模型")).toHaveValue("gpt-4.1-mini");
  await expect(page.getByLabel("Base URL")).toHaveValue("https://api.openai.com/v1");
  await expect(page.getByText(/DeepSeek、硅基流动、vLLM/)).toBeVisible();
});

test("六阶段证据以时间轴和表格呈现", async ({ page }) => {
  await page.goto("/dev/cards");
  const card = page.getByTestId("result-reject");
  await expect(card.locator("table")).toBeVisible();
  await expect(card.getByText("generate", { exact: true })).toBeVisible();
  await expect(card.getByText("阶段")).toBeVisible();
});

test("旧 hash 链接重定向到新路由", async ({ page }) => {
  await page.goto("/#/case?case=6.7.1.3");
  await expect(page).toHaveURL(/\/case\/6\.7\.1\.3/);
});

test("对话里跑过的任务会进入数据页", async ({ page }) => {
  test.setTimeout(60000);
  await page.goto("/");
  const jobId = await runDryCase(page);

  // 任务的 state 先落地，运行历史是随后 append 的：直接跳到数据页会和写盘赛跑。
  await waitRunSettled(page, jobId);

  // LabView 的判定先看 sessionStorage 里的任务缓存，再看后端持久化记录；
  // 这里清掉缓存，验证的是「任务确实进了后端运行历史并反映到数据页」。
  await page.evaluate(() => sessionStorage.removeItem("verispec-jobs-v1"));
  await page.goto("/data");
  // 判定看「用例明细」里这一行，而不是「最近运行」——后者只渲染最新 6 条，
  // 并行跑用例时会被别的任务占满，和本用例是否入库无关。
  const rowText = async () =>
    (await page
      .getByRole("row")
      .filter({ hasText: "6.7.1.3" })
      .first()
      .innerText({ timeout: 2000 })
      .catch(() => "")) || "";
  await expect
    .poll(rowText, { timeout: 20000, message: "用例明细应显示 6.7.1.3 的判定" })
    .toMatch(/通过|已拒收|弃权|失败|failed|done/);
});
test("跨进程 POST 不被 Origin 拦截", async ({ page }) => {
  await page.goto("/");
  const status = await page.evaluate(async () => {
    const r = await fetch("/api/run", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ case: "evil", dry_run: true }),
    });
    return r.status;
  });
  expect(status).toBe(400);
});

test("全局运行状态跨路由保持且不压缩页面", async ({ page }) => {
  await page.addInitScript(() => {
    sessionStorage.setItem(
      "verispec-jobs-v1",
      JSON.stringify({
        latestId: "e2e-job",
        jobs: [["e2e-job", { id: "e2e-job", case: "6.7.1.3", state: "running", log: [{ t: 0, msg: "验证中" }] }]],
      })
    );
  });
  await page.goto("/");
  const dock = page.getByLabel("全局运行状态");
  await expect(dock).toContainText("6.7.1.3");
  await page.goto("/data");
  await expect(page.getByLabel("全局运行状态")).toContainText("验证中");
  await expect(page.getByRole("heading", { name: "数据与评测" })).toBeVisible();
});

for (const viewport of RESPONSIVE_VIEWPORTS) {
  test(`响应式矩阵 ${viewport.width}×${viewport.height} 无页面级横向溢出`, async ({ page }) => {
    test.setTimeout(60000);
    await page.setViewportSize(viewport);
    for (const route of ["/", "/data", "/eval", "/api", "/about", "/case/6.7.1.3"]) {
      await page.goto(route);
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(viewport.width);
    }

    await page.goto("/");
    const input = page.getByTestId("copilot-chat-textarea");
    const nav = page.getByRole("navigation", { name: "主导航" });
    await expect(input).toBeVisible();
    await expect(nav).toBeVisible();
    const [inputBox, navBox] = await Promise.all([input.boundingBox(), nav.boundingBox()]);
    expect(inputBox && navBox && (
      inputBox.x + inputBox.width <= navBox.x ||
      navBox.x + navBox.width <= inputBox.x ||
      inputBox.y + inputBox.height <= navBox.y ||
      navBox.y + navBox.height <= inputBox.y
    )).toBeTruthy();
  });
}
