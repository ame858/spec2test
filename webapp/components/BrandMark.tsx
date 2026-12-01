import Image from "next/image";
import { cn } from "@/lib/cn";

export function BrandMark({ className, priority = false }: { className?: string; priority?: boolean }) {
  return (
    <span
      className={cn(
        "relative inline-flex shrink-0 overflow-hidden rounded-[0.35rem] bg-white",
        className
      )}
      aria-hidden
    >
      <Image
        src="/verispec-mark.png"
        alt=""
        fill
        priority={priority}
        sizes="48px"
        className="scale-[1.16] object-contain"
      />
    </span>
  );
}
