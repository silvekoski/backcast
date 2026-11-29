import type { ReactNode } from "react";
import Markdown from "react-markdown";
import { asset, cn } from "@/lib";

export const W = 1920;
export const H = 1080;

/** The kit body wash, scaled up for a 1920x1080 slide. */
export const WASH =
  "radial-gradient(1100px 520px at 22% -220px, color-mix(in oklch, var(--primary) 12%, transparent), transparent 70%) no-repeat, radial-gradient(1000px 480px at 80% -220px, color-mix(in oklch, #8b6cf6 9%, transparent), transparent 70%) no-repeat, var(--background)";

/** One 1920x1080 slide in the kit style: Fredoka title, wash on top, logo and page number at the foot. */
export function Slide({ n, total, title, children, className }: { n: number; total: number; title?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section
      data-slide={n}
      aria-label={`Slide ${n} of ${total}`}
      className="text-foreground relative flex flex-col overflow-hidden [overflow-wrap:normal]"
      style={{ width: W, height: H, background: WASH }}
    >
      <div className={cn("flex min-h-0 flex-1 flex-col px-[120px] pt-[88px] pb-[120px]", className)}>
        {title && <h2 className="font-rounded mb-[48px] text-[72px] leading-[1.05] font-medium tracking-[-0.02em] text-balance">{title}</h2>}
        <div className="flex min-h-0 flex-1 flex-col">{children}</div>
      </div>
      <footer className="text-muted-foreground absolute right-[120px] bottom-[48px] left-[120px] flex items-center justify-between text-[20px]">
        <img src={asset("backcast.svg")} alt="Backcast" className="h-[26px] w-auto" />
        <span className="font-mono tabular-nums">
          {n} / {total}
        </span>
      </footer>
    </section>
  );
}

/** Markdown copy at slide size. Emphasis uses Newsreader italic as in the kit. */
export function Md({ children, className }: { children: string; className?: string }) {
  return (
    <div
      className={cn(
        "flex flex-col gap-[0.6em] text-pretty [&_code]:font-mono [&_code]:text-[0.85em] [&_em]:text-[1.1em] [&_li]:ml-[1.1em] [&_strong]:font-semibold [&_ul]:list-disc",
        className,
      )}
    >
      <Markdown>{children}</Markdown>
    </div>
  );
}

/** A big number in JetBrains Mono with a short label under it (moodboard ref 13). */
export function Big({ value, label, accent, className }: { value: string; label: ReactNode; accent?: boolean; className?: string }) {
  return (
    <div className={cn("bg-card glow-soft flex flex-col gap-2 rounded-[24px] border p-[32px]", accent && "glow", className)}>
      <div className={cn("font-mono text-[64px] leading-none font-semibold tracking-[-0.02em] tabular-nums", accent && "text-primary")}>{value}</div>
      <div className="text-muted-foreground text-[24px] leading-snug text-balance">{label}</div>
    </div>
  );
}

/** A small caption in Newsreader italic (moodboard ref 08). */
export function Caption({ children, className }: { children: ReactNode; className?: string }) {
  return <p className={cn("text-muted-foreground font-serif text-[24px] text-pretty italic", className)}>{children}</p>;
}
