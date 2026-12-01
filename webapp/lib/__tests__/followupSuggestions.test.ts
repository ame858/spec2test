import { describe, expect, it } from "vitest";
import { buildFollowUpSuggestions } from "../followupSuggestions";

describe("buildFollowUpSuggestions", () => {
  it("通过后提供证据、覆盖率与导出动作", () => {
    const items = buildFollowUpSuggestions("6.7.1.3 判定通过，L1=1.0");
    expect(items.map((item) => item.label)).toEqual(["查看证据链", "分析覆盖率", "导出报告"]);
    expect(items[0].prompt).toContain("6.7.1.3");
  });

  it("违规后优先定位与修复", () => {
    const items = buildFollowUpSuggestions("检测到 R2 违规，判定拒收", "验证 6.7.1.5");
    expect(items.map((item) => item.label)).toEqual(["定位违规", "给出修复", "重新验证"]);
    expect(items[1].prompt).toContain("6.7.1.5");
  });

  it("证据不足时引导补齐输入", () => {
    const items = buildFollowUpSuggestions("现有证据无法判断根因，结果为弃权");
    expect(items.map((item) => item.label)).toEqual(["补齐证据", "读取条款", "选择用例"]);
  });

  it("空回答不展示建议", () => {
    expect(buildFollowUpSuggestions("  ")).toEqual([]);
  });
});
