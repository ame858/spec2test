"use client";

import { ArrowUp, Square } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { cn } from "@/lib/cn";

/**
 * Google Material 3 / Gemini 风格输入栏外壳。
 * 56px 全圆角胶囊、纯白表面、无硬边框，仅靠柔和阴影浮起。
 */
export function ComposerShell({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex min-h-14 min-w-0 items-end gap-1 rounded-full bg-elevated px-2 py-2",
        "shadow-composer ring-1 ring-black/[0.04] transition-[box-shadow,background-color] duration-200",
        "focus-within:bg-elevated focus-within:shadow-composer-focus focus-within:ring-black/[0.06]",
        "sm:gap-1.5 sm:px-3",
        className
      )}
    >
      {children}
    </div>
  );
}

export const ComposerIconButton = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { active?: boolean }
>(function ComposerIconButton({ active, className, ...props }, ref) {
  return (
    <button
      ref={ref}
      type="button"
      className={cn(
        "flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-muted transition-colors",
        "hover:bg-surface-hover hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40",
        active && "bg-tonal text-accent-ink hover:bg-tonal hover:text-accent-ink",
        className
      )}
      {...props}
    />
  );
});

export function ComposerSendButton({
  disabled,
  running,
  title,
  onSend,
  onStop,
}: {
  disabled: boolean;
  running: boolean;
  title: string;
  onSend: () => void;
  onStop?: () => void;
}) {
  if (running) {
    return (
      <button
        type="button"
        aria-label="停止"
        onClick={() => onStop?.()}
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-surface-hover text-ink transition-colors hover:bg-line"
      >
        <Square className="h-3.5 w-3.5" />
      </button>
    );
  }

  return (
    <button
      type="button"
      aria-label="发送"
      data-testid="chat-send-button"
      title={title}
      disabled={disabled}
      onClick={onSend}
      className={cn(
        "flex h-9 w-9 shrink-0 items-center justify-center rounded-full transition-[background-color,color,transform] duration-150",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink/20 focus-visible:ring-offset-2",
        disabled
          ? "bg-[#dadce0] text-white"
          : "bg-[#1f1f1f] text-white hover:opacity-90 active:scale-95"
      )}
    >
      <ArrowUp data-testid="chat-send-icon" className="h-4 w-4 stroke-[2.25]" />
    </button>
  );
}
