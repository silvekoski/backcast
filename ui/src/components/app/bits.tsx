import type { ComponentProps, ReactNode } from "react";
import { LinkExternal01 } from "@untitledui/icons";
import { Badge } from "@/components/ui/badge";
import { Card, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Spinner } from "@/components/ui/spinner";
import type { DataState } from "@/lib/data";
import { isSynthetic } from "@/lib/data";
import { cn } from "@/lib";

/** Renders children with the data, or the loading, missing or error state. */
export function Loaded<T>({ state, children }: { state: DataState<T>; children: (data: T) => ReactNode }) {
  if (state.status === "loading")
    return (
      <div className="flex justify-center py-16">
        <Spinner />
      </div>
    );
  if (state.status === "missing")
    return (
      <EmptyState image="not-found" title="No data yet">
        The file <code className="font-mono">{state.file}</code> is not there. Run <code className="font-mono">backcast export ui</code> to write it.
      </EmptyState>
    );
  if (state.status === "error")
    return (
      <EmptyState image="not-found" title="The data did not load">
        <code className="font-mono">{state.file}</code>: {state.message}
      </EmptyState>
    );
  return <>{children(state.data)}</>;
}

export function SyntheticBadge({ item }: { item: unknown }) {
  return isSynthetic(item) ? (
    <Badge tone="demo" title="Generated data, not from a fetched source">
      Synthetic
    </Badge>
  ) : null;
}

const safe = (url: string | null | undefined) => (url && /^https?:\/\//i.test(url) ? url : null);

/** External link. Only http and https URLs become links. */
export function ExtLink({ href, children, className }: { href: string | null | undefined; children?: ReactNode; className?: string }) {
  const url = safe(href);
  if (!url) return <span className={cn("text-muted-foreground", className)}>{children ?? href ?? "No link"}</span>;
  return (
    <a href={url} target="_blank" rel="noreferrer" className={cn("text-primary inline-flex items-center gap-1 hover:underline [&_svg]:size-3.5 [&_svg]:shrink-0", className)}>
      <span className={cn("min-w-0", children == null && "break-all")}>{children ?? new URL(url).hostname}</span>
      <LinkExternal01 aria-hidden />
    </a>
  );
}

export function Section({ title, actions, children, className }: { title: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <Card className={cn("flex min-w-0 flex-col gap-3", className)}>
      <div className="flex items-center justify-between gap-2">
        <CardTitle>{title}</CardTitle>
        {actions}
      </div>
      {children}
    </Card>
  );
}

/** Label and value pairs. */
export function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[minmax(7rem,auto)_1fr] gap-x-4 gap-y-1.5 text-sm">
      {items.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-muted-foreground">{k}</dt>
          <dd className="min-w-0">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Quote({ text, lang, en }: { text: string; lang?: string; en?: string }) {
  const same = !en || en.trim() === text.trim();
  return (
    <div className="flex flex-col gap-1.5">
      <blockquote lang={lang} className="border-primary/40 border-l-2 pl-3 text-sm">
        {text}
      </blockquote>
      {!same && (
        <p className="text-muted-foreground pl-3.5 text-sm">
          <span className="font-medium">English: </span>
          {en}
        </p>
      )}
    </div>
  );
}

export function Table({ className, ...props }: ComponentProps<"table">) {
  return (
    <div className="-mx-1 overflow-x-auto">
      <table className={cn("w-full border-collapse text-sm [&_td]:px-2 [&_td]:py-1.5 [&_th]:px-2 [&_th]:py-1.5 [&_th]:text-left [&_th]:font-medium [&_th]:text-muted-foreground [&_th]:text-xs [&_th]:whitespace-nowrap [&_td]:[overflow-wrap:normal] [&_tbody_tr]:border-t [&_.n]:text-right [&_.n]:tabular-nums", className)} {...props} />
    </div>
  );
}

export function Empty({ children, image = "queue", title }: { children?: ReactNode; image?: string; title: string }) {
  return (
    <EmptyState image={image} title={title}>
      {children}
    </EmptyState>
  );
}
