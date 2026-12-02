"use client";

import { Binary, FileCode2, Sparkles } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";

const STARTERS = [
  {
    label: "编译 SIB19 用例",
    description: "TS 38.523-1 §6.7 · NR NTN 空闲态",
    prompt: "编译 TS 38.523-1 §6.7 NR NTN SIB19 一致性用例并执行 R1–R5 校验",
    Icon: Sparkles,
  },
  {
    label: "R4 UPER 试编码",
    description: "ASN.1 二进制 · 十六进制回读校验",
    prompt: "对当前 IR 执行 ASN.1 UPER 二进制试编码并输出十六进制校验结果",
    Icon: Binary,
  },
  {
    label: "导出 TTCN-3",
    description: "testcase 与 template 骨架",
    prompt: "将通过校验的 IR 编译导出为 TTCN-3 testcase 与 template 骨架",
    Icon: FileCode2,
  },
];

/**
 * 空会话 Hero：Google Material 3 / Gemini 式空态。
 * 状态胶囊 + 渐变品牌字 + 大留白 + 三枚可点击的快捷编译卡。
 */
export function GoogleHero({ onPick }: { onPick: (prompt: string) => void }) {
  return (
    <section className="home-hero pointer-events-none absolute inset-0 z-[5] min-w-0 overflow-hidden bg-canvas">
      <div className="mx-auto flex h-full w-full max-w-[52rem] flex-col items-center px-5 pb-10 pt-12 text-center sm:px-8 sm:pt-14">
        <div
          data-testid="home-brand"
          className="pointer-events-auto inline-flex items-center gap-2 rounded-full bg-elevated py-1.5 pl-1.5 pr-3.5 shadow-[0_1px_2px_rgb(0_0_0/0.04)] ring-1 ring-black/[0.03]"
        >
          <BrandMark className="h-6 w-6 rounded-full" />
          <span className="text-[13px] font-medium leading-none text-ink">VeriSpec</span>
          <span className="h-1 w-1 rounded-full bg-ok" aria-hidden />
          <span className="hidden text-[11px] leading-none text-muted sm:inline">3GPP 自证式测试意图编译器</span>
        </div>

        <h1 className="mt-8 sm:mt-10">
          <span className="block bg-gradient-to-r from-[#0b57d0] via-[#4285f4] to-[#00897b] bg-clip-text text-[40px] font-medium leading-[1.05] tracking-[-0.03em] text-transparent sm:text-[56px]">
            VeriSpec
          </span>
          <span className="mt-2 block text-[20px] font-normal tracking-[-0.01em] text-muted sm:mt-3 sm:text-[26px]">
            今天想编译哪条 3GPP 协议规范？
          </span>
        </h1>

        {/* 给悬浮输入栏留出的呼吸区（输入栏由 CopilotKit 绝对定位） */}
        <div className="home-input-space w-full" aria-hidden />

        <div className="home-examples pointer-events-auto grid w-full grid-cols-1 gap-2 sm:grid-cols-3 sm:gap-3">
          {STARTERS.map(({ label, description, prompt, Icon }) => (
            <button
              key={label}
              type="button"
              onClick={() => onPick(prompt)}
              className="group flex min-w-0 flex-col items-start gap-1.5 rounded-3xl bg-elevated p-3 text-left shadow-[0_1px_2px_rgb(0_0_0/0.04)] ring-1 ring-black/[0.03] transition-[background-color,box-shadow] hover:bg-[#fcfdff] hover:shadow-[0_2px_8px_rgb(0_0_0/0.06)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40 sm:gap-2 sm:p-4"
            >
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-surface text-accent-ink sm:h-8 sm:w-8">
                <Icon className="h-3.5 w-3.5 sm:h-4 sm:w-4" aria-hidden />
              </span>
              <span className="text-[12px] font-medium leading-snug text-ink sm:text-sm">{label}</span>
              <span className="text-[11px] leading-relaxed text-muted">{description}</span>
            </button>
          ))}
        </div>

        <div className="home-meta mt-auto grid w-full grid-cols-3 gap-3 pt-6 text-[10px] text-muted sm:gap-6 sm:text-[11px]">
          {[
            ["EDITION", "Rel-19 · v19.6.0"],
            ["SCOPE", "TS 38.523-1 + TS 28.105"],
            ["VERDICT", "R1 · R2 · R3"],
          ].map(([key, value]) => (
            <div key={key} className="min-w-0">
              <div className="tracking-[0.08em]">{key}</div>
              <div className="mt-1 truncate text-[11px] text-ink sm:text-xs">{value}</div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
