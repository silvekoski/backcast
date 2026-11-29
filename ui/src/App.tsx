import { Menu01 } from "@untitledui/icons";
import { useEffect, useState, type ReactNode } from "react";
import { PageIcon } from "@/components/ui/page-icon";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { Link, useRoute } from "@/lib/router";
import { asset, cn } from "@/lib";
import { About } from "@/pages/About";
import { Backtest } from "@/pages/Backtest";
import { Buildings } from "@/pages/Buildings";
import { Cases } from "@/pages/Cases";
import { Cover } from "@/pages/Cover";
import { Deck } from "@/pages/Deck";
import { Funnel } from "@/pages/Funnel";
import { PlaybookDetail } from "@/pages/PlaybookDetail";
import { Playbooks } from "@/pages/Playbooks";
import { SignalDetail } from "@/pages/SignalDetail";
import { Signals } from "@/pages/Signals";

const NAV = [
  { to: "/cases", label: "Cases" },
  { to: "/signals", label: "Signals" },
  { to: "/playbooks", label: "Playbooks" },
  { to: "/backtest", label: "Backtest" },
  { to: "/funnel", label: "Funnel and cost" },
  { to: "/buildings", label: "Buildings" },
  { to: "/about", label: "About" },
];

function page(seg: string[]): ReactNode {
  const [a, b] = seg;
  const id = b ? decodeURIComponent(b) : undefined;
  switch (a) {
    case "cases":
      return <Cases id={id} />;
    case "signals":
      return id ? <SignalDetail id={id} /> : <Signals />;
    case "playbooks":
      return id ? <PlaybookDetail id={id} /> : <Playbooks />;
    case "backtest":
      return <Backtest />;
    case "funnel":
      return <Funnel />;
    case "buildings":
      return <Buildings id={id} />;
    case "about":
      return <About />;
    default:
      return (
        <>
          <PageHeader title="Page not found" />
          <EmptyState image="not-found" title="This page does not exist">
            <Link to="/cases" className="text-primary hover:underline">
              Open the cases
            </Link>
          </EmptyState>
        </>
      );
  }
}

export function App() {
  const path = useRoute();
  const seg = path.split("?")[0]!.split("/").filter(Boolean);
  useEffect(() => { window.scrollTo(0, 0); }, [path]);
  // Under 1024 px the links do not fit in one row: a menu button opens them.
  const [menu, setMenu] = useState(false);
  useEffect(() => setMenu(false), [path]);

  // Hidden presentation routes render without the app shell.
  if (seg[0] === "deck") return <Deck />;
  if (seg[0] === "cover") return <Cover />;

  const links = NAV.map((n) => {
    const active = `/${seg[0] ?? ""}` === n.to;
    return (
      <Link
        key={n.to}
        to={n.to}
        aria-current={active ? "page" : undefined}
        className={cn(
          "text-muted-foreground hover:bg-muted hover:text-foreground flex h-9 shrink-0 items-center max-lg:h-11 pointer-coarse:h-11 gap-1.5 rounded-lg px-2.5 text-sm font-medium transition-colors",
          active && "bg-muted text-foreground",
        )}
      >
        <PageIcon to={n.to} className="size-5" />
        {n.label}
      </Link>
    );
  });

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="bg-background/80 sticky top-0 z-40 border-b backdrop-blur">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-6 px-6">
          <Link to="/cases" aria-label="Backcast home" className="flex h-11 shrink-0 items-center">
            <img src={asset("backcast.svg")} alt="Backcast" className="h-5 w-auto" />
          </Link>
          <nav aria-label="Main" className="hidden min-w-0 items-center gap-1 overflow-x-auto lg:flex">
            {links}
          </nav>
          <button
            className="text-foreground hover:bg-muted ml-auto flex h-11 cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 text-sm font-medium lg:hidden"
            onClick={() => setMenu((m) => !m)}
            aria-expanded={menu}
            aria-controls="main-menu"
          >
            <Menu01 className="size-5" /> {NAV.find((n) => `/${seg[0] ?? ""}` === n.to)?.label ?? "Menu"}
          </button>
        </div>
        {menu && (
          <nav id="main-menu" aria-label="Main" className="mx-auto grid max-w-7xl gap-1 border-t px-4 py-2 lg:hidden">
            {links}
          </nav>
        )}
      </header>
      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-6 px-6 py-6">{page(seg)}</main>
      <footer className="text-muted-foreground mx-auto w-full max-w-7xl px-6 py-6 text-xs">
        Backcast. Public signals before public tenders. A back-office review tool. Nothing is sent from this app.
      </footer>
    </div>
  );
}
