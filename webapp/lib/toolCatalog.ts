export const TOOL_GROUPS = [
  {
    id: "evidence",
    label: "证据读取",
    description: "读取条款切片并定位候选消息，不改写任何产物。",
    toolIds: ["prepare_case", "list_candidates"],
  },
  {
    id: "validation",
    label: "规则校验",
    description: "按 R1–R6 检查测试意图并返回字段级问题。",
    toolIds: ["validate_intent"],
  },
  {
    id: "skills",
    label: "技能辅助",
    description: "发现并读取领域技能，为规则判断补充过程说明。",
    toolIds: ["list_skills", "use_skill"],
  },
  {
    id: "export",
    label: "意图导出",
    description: "将当前验证产物整理成可交付的结构化结果。",
    toolIds: ["export_intent"],
  },
] as const;

export type ToolGroupId = (typeof TOOL_GROUPS)[number]["id"];
export type OptionalToolId = (typeof TOOL_GROUPS)[number]["toolIds"][number];

export const OPTIONAL_TOOL_IDS = TOOL_GROUPS.flatMap((group) => [...group.toolIds]);

export const TOOL_FALLBACK_META: Record<
  OptionalToolId,
  { label: string; description: string; category: string }
> = {
  prepare_case: {
    label: "读取用例证据",
    description: "读取用例切片、上下文和已有六阶段证据。",
    category: "证据读取",
  },
  list_candidates: {
    label: "提取候选消息",
    description: "从条款上下文中提取可能涉及的协议消息。",
    category: "证据读取",
  },
  validate_intent: {
    label: "校验测试意图",
    description: "检查消息、字段、目的覆盖和顺序依赖。",
    category: "规则校验",
  },
  list_skills: {
    label: "浏览技能库",
    description: "列出当前域可用的规则与字段说明技能。",
    category: "技能辅助",
  },
  use_skill: {
    label: "读取技能说明",
    description: "按需加载某项技能的完整过程说明。",
    category: "技能辅助",
  },
  export_intent: {
    label: "导出测试意图",
    description: "导出当前测试意图与验证结果。",
    category: "意图导出",
  },
};

export function effectiveToolIds(selection: string[] | null): string[] {
  return selection === null ? [...OPTIONAL_TOOL_IDS] : [...selection];
}

export function isToolEnabled(selection: string[] | null, toolId: string): boolean {
  return selection === null || selection.includes(toolId);
}

export function enabledToolGroupCount(selection: string[] | null): number {
  const selected = new Set(effectiveToolIds(selection));
  return TOOL_GROUPS.filter((group) => group.toolIds.every((toolId) => selected.has(toolId))).length;
}

export function toggleToolGroup(selection: string[] | null, groupId: ToolGroupId): string[] {
  const group = TOOL_GROUPS.find((item) => item.id === groupId);
  const selected = new Set(effectiveToolIds(selection));
  if (!group) return [...selected];
  const fullyEnabled = group.toolIds.every((toolId) => selected.has(toolId));
  for (const toolId of group.toolIds) {
    if (fullyEnabled) selected.delete(toolId);
    else selected.add(toolId);
  }
  return OPTIONAL_TOOL_IDS.filter((toolId) => selected.has(toolId));
}
