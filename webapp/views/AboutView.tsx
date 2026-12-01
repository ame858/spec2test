"use client";

import { useRouter } from "next/navigation";
import { ArrowRight, Braces, CheckCircle2, ShieldCheck, Target, TriangleAlert } from "lucide-react";
import { ArchitectureDiagram } from "@/components/ArchitectureDiagram";
import { openCasePanel } from "@/lib/panel";
import { Button, Card, CardBody, Chip } from "../ui";

const RULES = [
  ["R1", "消息存在", "消息名必须能在符号表中解析"],
  ["R2", "字段合法", "IE 必须属于当前消息及正确嵌套路径"],
  ["R3", "目的覆盖", "每条测试目的至少被一个步骤引用"],
  ["R4", "取值与行为", "枚举取值必须与测试结论一致"],
  ["R5", "字段层级", "字段必须位于规范允许的父消息路径"],
  ["R6", "顺序与依赖", "消息顺序和前置依赖必须同时满足"],
] as const;

const EVIDENCE = [
  ["31 / 31", "受控缺陷检出", "R1–R3"],
  ["0 / 8", "官方答案误报", "gold IR"],
  ["20 / 20", "语义缺陷检出", "R4–R6 开发集 + 独立集"],
  ["0 / 9", "语义控制误报", "三类规则控制样本"],
] as const;

const REVIEW_ROUTE = [
  ["01", "先看正常结果", "6.7.1.3"],
  ["02", "再看字段级拒收", "6.7.1.10"],
  ["03", "最后看证据不足", "6.7.1.4"],
] as const;

function SectionTitle({ kicker, children }: { kicker: string; children: React.ReactNode }) {
  return (
    <div className="max-w-[46rem]">
      <p className="text-xs font-medium text-accent-ink">{kicker}</p>
      <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-ink sm:text-3xl">{children}</h2>
    </div>
  );
}

export function AboutView() {
  const router = useRouter();

  return (
    <div className="h-full min-w-0 overflow-y-auto scroll-thin">
      <div className="mx-auto min-w-0 max-w-[1060px] px-4 pb-16 pt-20 sm:px-8 sm:pt-8">
        <section className="border-b border-ink pb-10">
          <div className="flex flex-wrap items-center gap-2">
            <Chip tone="accent">VeriSpec</Chip>
            <span className="text-xs text-muted">3GPP 测试意图验证工作台</span>
          </div>
          <h1 className="mt-6 max-w-[16ch] text-4xl font-semibold leading-[1.06] tracking-[-0.04em] text-ink sm:text-6xl">
            把规范条款编译成可以拒绝错误的测试意图
          </h1>
          <p className="mt-5 max-w-[66ch] text-base leading-7 text-muted">
            模型负责提出步骤与字段，确定性校验器负责判定；每个结论都保留规则、路径与反例，
            证据不足时明确弃权。目标不是让答案更像规范，而是让错误无法悄悄通过。
          </p>
          <div className="mt-7 flex flex-wrap gap-2">
            <Button variant="primary" onClick={() => router.push("/")}>
              运行一个用例 <ArrowRight className="h-4 w-4" />
            </Button>
            <Button onClick={() => router.push("/data")}>查看数据与评测</Button>
          </div>
        </section>

        <section className="grid border-b border-line sm:grid-cols-2 lg:grid-cols-4">
          {EVIDENCE.map(([value, label, note]) => (
            <div key={label} className="border-b border-line px-1 py-6 sm:px-5 lg:border-b-0 lg:border-r lg:last:border-r-0">
              <div className="font-mono text-2xl font-semibold tracking-tight text-ink">{value}</div>
              <div className="mt-1 text-sm font-medium text-ink">{label}</div>
              <div className="mt-1 text-xs text-muted">{note}</div>
            </div>
          ))}
        </section>

        <section className="mt-12 grid gap-8 lg:grid-cols-[0.82fr_1.18fr] lg:items-start">
          <div>
            <SectionTitle kicker="从自然语言到可核验证据">不是问答层，而是编译链</SectionTitle>
            <p className="mt-5 text-sm leading-7 text-muted">
              规范切片先被解析为结构化中间表示，再进入生成、校验和评分。输入与官方答案物理隔离；
              校验阶段不调用模型，因此换模型不会改变“通过”的定义。
            </p>
            <div className="mt-6 space-y-4 border-l border-line pl-5 text-sm leading-6">
              <div>
                <div className="font-medium text-ink">生成可替换</div>
                <p className="text-muted">固定管线与模型自由编排共用同一套工具。</p>
              </div>
              <div>
                <div className="font-medium text-ink">判定不可协商</div>
                <p className="text-muted">规则读取 IR 与符号表，不接受模型自评。</p>
              </div>
              <div>
                <div className="font-medium text-ink">失败可以复核</div>
                <p className="text-muted">拒收结果保留字段路径、冲突原因和阶段轨迹。</p>
              </div>
            </div>
          </div>
          <Card>
            <CardBody className="px-3 py-4 sm:px-5">
              <ArchitectureDiagram />
            </CardBody>
          </Card>
        </section>

        <section className="mt-14">
          <SectionTitle kicker="不是普通 RAG 的三个原因">保证边界本身也是产物</SectionTitle>
          <div className="mt-7 grid gap-px overflow-hidden border border-line bg-line md:grid-cols-3">
            {[
              [Braces, "先编译，再生成", "产物是步骤、消息、IE 与引用关系组成的 IR，不是一段无法检查的回答。"],
              [ShieldCheck, "模型不能自证", "通过、拒收和证据不足只由规则给出；模型只负责生成与定向修复。"],
              [Target, "逐例而非平均", "小样本不包装成漂亮均值；每个用例公开分母、反例与未覆盖维度。"],
            ].map(([Icon, title, body]) => {
              const Mark = Icon as typeof Braces;
              return (
                <article key={String(title)} className="bg-canvas p-6">
                  <Mark className="h-5 w-5 text-accent" aria-hidden />
                  <h3 className="mt-5 text-base font-semibold text-ink">{String(title)}</h3>
                  <p className="mt-2 text-sm leading-6 text-muted">{String(body)}</p>
                </article>
              );
            })}
          </div>
        </section>

        <section className="mt-14">
          <SectionTitle kicker="六类确定性约束">从名称合法扩展到语义一致</SectionTitle>
          <div className="mt-7 divide-y divide-line border-y border-line">
            {RULES.map(([id, name, detail]) => (
              <div key={id} className="grid gap-2 py-4 sm:grid-cols-[4rem_9rem_1fr] sm:items-baseline">
                <span className="font-mono text-sm font-semibold text-accent-ink">{id}</span>
                <span className="text-sm font-medium text-ink">{name}</span>
                <span className="text-sm text-muted">{detail}</span>
              </div>
            ))}
          </div>
          <p className="mt-4 max-w-[72ch] text-xs leading-5 text-muted">
            R4–R6 使用开发集与独立样本集分别评测；证据不足单列，不计作通过，也不计作误报。
          </p>
        </section>

        <section className="mt-14 grid gap-8 lg:grid-cols-[1fr_0.8fr]">
          <div>
            <SectionTitle kicker="适用范围">现在能证明什么，也说明不能证明什么</SectionTitle>
            <div className="mt-6 grid gap-4 sm:grid-cols-2">
              <div className="border-t-2 border-ok pt-4">
                <div className="flex items-center gap-2 text-sm font-medium text-ink">
                  <CheckCircle2 className="h-4 w-4 text-ok" /> 已验证
                </div>
                <p className="mt-2 text-sm leading-6 text-muted">
                  TS 38.523-1 §6.7 的 8 个 NTN 用例、R1–R6 规则切片，以及一个 ML 域再验证样例。
                </p>
              </div>
              <div className="border-t-2 border-warn pt-4">
                <div className="flex items-center gap-2 text-sm font-medium text-ink">
                  <TriangleAlert className="h-4 w-4 text-warn" /> 未外推
                </div>
                <p className="mt-2 text-sm leading-6 text-muted">
                  不宣称覆盖完整 5G/6G、完整 ASN.1 或商业工具链；真实第三方盲审仍需外部人员执行。
                </p>
              </div>
            </div>
          </div>

          <Card>
            <CardBody className="p-5">
              <div className="text-sm font-semibold text-ink">三步评审路线</div>
              <div className="mt-4 divide-y divide-line">
                {REVIEW_ROUTE.map(([n, label, caseId]) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => openCasePanel(caseId)}
                    className="group flex w-full items-center gap-3 py-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
                  >
                    <span className="font-mono text-xs text-muted">{n}</span>
                    <span className="flex-1 text-sm text-ink">{label}</span>
                    <span className="font-mono text-xs text-muted">{caseId}</span>
                    <ArrowRight className="h-3.5 w-3.5 text-muted transition-transform group-hover:translate-x-0.5" />
                  </button>
                ))}
              </div>
              <Button className="mt-5 w-full" onClick={() => router.push("/api")}>
                检查模型连接
              </Button>
            </CardBody>
          </Card>
        </section>
      </div>
    </div>
  );
}
