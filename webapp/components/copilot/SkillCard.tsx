"use client";

export type Skill = { name: string; description?: string; when?: string; body: string };

export function SkillCard({ skill }: { skill: Skill }) {
  return (
    <div className="rounded-2xl bg-elevated p-4 text-sm">
      <div className="flex items-center justify-between">
        <span className="font-medium">技能 · {skill.name}</span>
        <span className="text-[11px] text-muted">已加载</span>
      </div>
      {skill.description && <p className="mt-1 text-xs text-muted">{skill.description}</p>}
      <pre className="scroll-thin mt-2 max-h-72 overflow-auto whitespace-pre-wrap rounded-xl bg-canvas p-2.5 text-[11px] leading-relaxed">
        {skill.body}
      </pre>
    </div>
  );
}
