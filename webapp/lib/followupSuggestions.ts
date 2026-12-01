export type FollowUpSuggestion = {
  label: string;
  prompt: string;
};

const CASE_PATTERN = /\b(?:6\.7\.1\.(?:1|2|3|4|5|6|10|12)|ml\.\d+)\b/i;

function subjectFrom(assistant: string, user: string) {
  return assistant.match(CASE_PATTERN)?.[0] ?? user.match(CASE_PATTERN)?.[0] ?? "当前结果";
}

export function buildFollowUpSuggestions(assistant: string, user = ""): FollowUpSuggestion[] {
  const reply = assistant.trim();
  if (!reply) return [];
  const subject = subjectFrom(reply, user);

  if (/拒收|违规|验证失败|判定失败|reject|failed/i.test(reply)) {
    return [
      { label: "定位违规", prompt: `读取 ${subject} 的违规证据，按规则、字段路径和规范来源解释。` },
      { label: "给出修复", prompt: `为 ${subject} 的违规项生成最小修复建议，并说明修改影响。` },
      { label: "重新验证", prompt: `按建议修复后重新验证 ${subject}，对比修复前后的判定。` },
    ];
  }

  if (/弃权|证据不足|无法判断|未判定|abstain|undetermined/i.test(reply)) {
    return [
      { label: "补齐证据", prompt: `说明 ${subject} 为什么证据不足，并列出完成验证所需的最少输入。` },
      { label: "读取条款", prompt: `读取 ${subject} 的规范条款切片与六阶段证据。` },
      { label: "选择用例", prompt: "列出当前域支持的用例，并推荐与当前场景最接近的一项。" },
    ];
  }

  if (/通过|验证成功|判定为\s*pass|\bpass\b/i.test(reply)) {
    return [
      { label: "查看证据链", prompt: `显示 ${subject} 的六阶段证据，并标出每个判定对应的规范来源。` },
      { label: "分析覆盖率", prompt: `分析 ${subject} 的 L1、L3 覆盖率与尚未验证的边界。` },
      { label: "导出报告", prompt: `导出 ${subject} 的结构化测试意图与验证报告。` },
    ];
  }

  return [
    { label: "查看证据", prompt: `读取 ${subject} 的规范条款切片与六阶段证据。` },
    { label: "分析结果", prompt: `分析 ${subject} 的判定、覆盖率、违规和未验证边界。` },
    { label: "导出报告", prompt: `导出 ${subject} 的结构化测试意图与验证报告。` },
  ];
}
