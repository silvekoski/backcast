import { Fragment, type ReactNode } from "react";
import { Link, useRoute } from "@/lib/router";
import { pageIconSrc } from "@/components/ui/page-icon";
import { cn } from "@/lib";

export type Tone = "blue" | "purple" | "green" | "red" | "pink";

/** Solid tile colors for the page icon fallback. */
export const toneBg: Record<Tone, string> = {
  blue: "bg-[oklch(0.62_0.15_255)]",
  purple: "bg-[oklch(0.56_0.17_295)]",
  green: "bg-[oklch(0.6_0.13_155)]",
  red: "bg-[oklch(0.6_0.18_25)]",
  pink: "bg-[oklch(0.62_0.19_350)]",
};

/**
 * Page title block: optional breadcrumb, a colored icon tile, the title and right-aligned actions.
 * `children` render under the title row (filters, tabs, a one-line summary).
 */
export function PageHeader({
  crumbs,
  icon,
  iconTone = "blue",
  title,
  actions,
  children,
  className,
}: {
  crumbs?: { label: ReactNode; to?: string }[];
  icon?: ReactNode;
  iconTone?: Tone;
  title: ReactNode;
  actions?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  // Pages that pass an icon get their 3D page icon when one exists for the current route
  const src = pageIconSrc(useRoute());
  return (
    <header className={cn("flex flex-col gap-3", className)}>
      {crumbs && crumbs.length > 0 && (
        <nav aria-label="Breadcrumb">
          <ol className="text-muted-foreground flex min-w-0 items-center gap-1.5 text-[13px]">
            {crumbs.map((c, i) => {
              const last = i === crumbs.length - 1;
              return (
                <Fragment key={i}>
                  {i > 0 && (
                    <li aria-hidden className="text-muted-foreground/50 select-none">
                      /
                    </li>
                  )}
                  <li className="min-w-0 truncate">
                    {c.to && !last ? (
                      <Link to={c.to} className="hover:text-foreground rounded-sm transition-colors">
                        {c.label}
                      </Link>
                    ) : (
                      <span aria-current={last ? "page" : undefined} className={cn(last && "text-foreground font-medium")}>
                        {c.label}
                      </span>
                    )}
                  </li>
                </Fragment>
              );
            })}
          </ol>
        </nav>
      )}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        {icon && src ? (
          <img src={src} alt="" aria-hidden width={128} height={128} draggable={false} className="-my-1 size-10 shrink-0 select-none" />
        ) : icon && (
          <span aria-hidden className={cn("flex size-8 shrink-0 items-center justify-center rounded-lg text-white shadow-[inset_0_-1px_0_rgb(0_0_0/0.12)] [&_svg]:size-4.5", toneBg[iconTone])}>
            {icon}
          </span>
        )}
        <h1 className="min-w-0 flex-1 truncate text-2xl leading-tight font-semibold">{title}</h1>
        {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {children}
    </header>
  );
}
