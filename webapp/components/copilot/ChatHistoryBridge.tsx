"use client";

import { useAgent, useAgentContext } from "@copilotkit/react-core/v2";
import { useCallback, useEffect, useRef } from "react";
import { api } from "@/lib/api";
import { currentConversationId, setCurrentConversationId } from "@/lib/conversation";

function assistantInstructions() {
  return `你是 VeriSpec 的测试意图编译器助手。统一处理工具清单中的 TS 38.523-1 RRC 与 TS 28.105 ML 用例，由系统根据用例号或场景自动选择域，不要要求用户先选域。
用户给出用例号或可对应的场景时调用 run_case，不确定才追问。两域完整用例清单是唯一事实源。工具返回 unknown_case 时，只能展示 supported 和 suggestion，并让用户确认；返回 ambiguous_case 时展示 candidates 并让用户选择；不得声称可以登记、开放或动态新增范围外用例。m1.1 按常见笔误理解为 ml.1。所有数字和判定只能来自工具结果；abstained 是弃权、reject 是拒收、failed 是失败，均不得改写成通过。范围外请求明确说明覆盖边界，不编造用例、字段、步骤或根因。用户要分析或图表时调用 analyze_case；六阶段证据调用 get_case_evidence。遇到 R1/R2/R3 或字段取舍时先调用 list_skills / use_skill。运行参数由输入框菜单和审批卡决定。使用书面中文，结论在前；问题定位最多三条且只引用工具证据。证据不足时写“现有证据无法判断根因”，并给出最多两条可验证的下一步。`;
}

function toAgentMessages(convId: string, messages: { role: string; content: string }[]) {
  return messages.map((m, i) => ({
    id: `${convId}-${i}`,
    role: (m.role === "user" ? "user" : "assistant") as "user" | "assistant",
    content: m.content,
  }));
}

/** 把选中的会话 / 用例历史载入聊天；新对话时清空线程。 */
export function ChatHistoryBridge() {
  useAgentContext({
    description: "VeriSpec 助手必须遵守的系统边界与回答规则",
    value: assistantInstructions(),
  });
  const { agent, isReady } = useAgent();
  const agentRef = useRef(agent);
  const saved = useRef("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    agentRef.current = agent;
  }, [agent]);

  // 回答停止变化后，用完整内容替换后端写入的一句话摘要；切换会话后不再丢失长分析
  const persist = useCallback(() => {
    const cid = currentConversationId();
    if (!cid) return;
    const last = [...agentRef.current.messages]
      .reverse()
      .find((m) => m.role === "assistant" && typeof m.content === "string" && m.content.trim());
    if (!last || typeof last.content !== "string" || !last.content.trim()) return;
    const content = last.content;
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      const key = `${cid}:${content}`;
      if (saved.current === key) return;
      saved.current = key;
      void api.updateLastAssistant(cid, content).catch(() => {});
    }, 1500);
  }, []);

  useEffect(() => {
    if (!isReady) return;
    const sub = agent.subscribe({ onMessagesChanged: persist });
    return () => sub.unsubscribe();
  }, [agent, isReady, persist]);

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    []
  );

  useEffect(() => {
    let alive = true;

    const loadConv = async (id: string) => {
      try {
        const detail = await api.conversation(id);
        if (!alive) return;
        setCurrentConversationId(id);
        agentRef.current.setMessages(toAgentMessages(id, detail.messages));
      } catch {
        /* 会话不存在时保持当前对话 */
      }
    };

    const onLoadConv = (e: Event) => {
      const id = (e as CustomEvent<string>).detail;
      if (id) loadConv(id);
    };

    const onNewConv = () => {
      agentRef.current.setMessages([]);
    };

    const current = currentConversationId();
    if (current && agentRef.current.messages.length === 0) loadConv(current);

    window.addEventListener("s2t-load-conv", onLoadConv);
    window.addEventListener("s2t-new-conv", onNewConv);
    return () => {
      alive = false;
      window.removeEventListener("s2t-load-conv", onLoadConv);
      window.removeEventListener("s2t-new-conv", onNewConv);
    };
  }, []);

  return null;
}
