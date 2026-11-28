import type { ReactNode } from "react";
import { asset, cn } from "@/lib";

/** `image`: a file in /public/empty, e.g. "queue" -> empty/queue.png (decorative). */
export function EmptyState({ title, children, className, image }: { title: string; children?: ReactNode; className?: string; image?: string }) {
  return (
    <div className={cn("text-muted-foreground flex flex-col items-center gap-2 rounded-2xl border border-dashed px-4 py-10 text-center", className)}>
      {image && <img src={asset(`empty/${image}.png`)} alt="" aria-hidden width={256} height={256} draggable={false} className="mb-1 size-28 select-none" />}
      <p className="text-foreground font-medium">{title}</p>
      {children && <div className="text-sm">{children}</div>}
    </div>
  );
}
