import { describe, expect, it } from "vitest";
import {
  OPTIONAL_TOOL_IDS,
  TOOL_GROUPS,
  effectiveToolIds,
  enabledToolGroupCount,
  isToolEnabled,
  toggleToolGroup,
} from "../toolCatalog";

describe("可选工具目录", () => {
  it("把四个能力组唯一映射到六个工具", () => {
    expect(TOOL_GROUPS).toHaveLength(4);
    expect(OPTIONAL_TOOL_IDS).toEqual([
      "prepare_case",
      "list_candidates",
      "validate_intent",
      "list_skills",
      "use_skill",
      "export_intent",
    ]);
    expect(new Set(OPTIONAL_TOOL_IDS).size).toBe(6);
  });

  it("null 表示自动开放全部安全工具", () => {
    expect(effectiveToolIds(null)).toEqual(OPTIONAL_TOOL_IDS);
    expect(enabledToolGroupCount(null)).toBe(4);
    expect(isToolEnabled(null, "validate_intent")).toBe(true);
  });

  it("切换能力组会生成明确的工具数组", () => {
    const withoutEvidence = toggleToolGroup(null, "evidence");
    expect(withoutEvidence).not.toContain("prepare_case");
    expect(withoutEvidence).not.toContain("list_candidates");
    expect(enabledToolGroupCount(withoutEvidence)).toBe(3);
    expect(toggleToolGroup(withoutEvidence, "evidence")).toEqual(OPTIONAL_TOOL_IDS);
  });

  it("高级单项关闭会同步影响组计数与可用性", () => {
    const selection = OPTIONAL_TOOL_IDS.filter((id) => id !== "use_skill");
    expect(enabledToolGroupCount(selection)).toBe(3);
    expect(isToolEnabled(selection, "list_skills")).toBe(true);
    expect(isToolEnabled(selection, "use_skill")).toBe(false);
  });
});
