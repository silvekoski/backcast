import { InfoCircle } from "@untitledui/icons";
import { ExtLink, Facts, Section } from "@/components/app/bits";
import { PageHeader } from "@/components/ui/page-header";
import { copyBlocks, linkLines } from "@/deck/copy";
import { dataOr, useData } from "@/lib/data";
import { date, human, num } from "@/lib/format";

const DATASET: Record<string, string> = {
  notices: "Dataset notices",
  tenders: "Tenders in the dataset",
  countries: "Countries",
  ted_api_notices: "TED API notices",
  buyers: "Buyers",
  procedures: "Procedures",
  signals: "Signals",
  signal_sources: "Signal sources",
  installed_base: "Installed base records",
  chains: "Tender chains",
  predictions: "Predictions (all playbooks, all dates)",
};

const PITCH = "We did not find one signal. We built a machine that finds and proves signals.";

const STEPS: [string, string][] = [
  ["Connectors", "Read public sources: grants, papers, building permits, council minutes, contract end dates and the tender dataset."],
  ["Tender detective", "Starts from a real past tender and searches backward for the public signals that came before it."],
  ["Playbook factory", "Turns these chains into explicit rules in YAML. Each rule names its trigger, its link to a buyer and its time window."],
  ["Backtest", "Runs every rule on past data as of each week and checks it against tenders that it did not see. Only rules that pass the gate go live."],
  ["Signal desk", "Runs the live rules on new data, matches each prediction to a supplier product line and fills a weekly inbox of at most 20 cards."],
];

export function About() {
  const meta = dataOr(useData("meta.json"), null);
  // The deck copy lists every submission link (demo, video, slides, repo, report, MCP guide). meta.json has only demo and repo.
  const fromCopy = linkLines(copyBlocks("deck").links ?? "");
  const links = fromCopy.length ? fromCopy : Object.entries(meta?.links ?? {});
  const dataset = Object.entries(meta?.dataset ?? {});
  return (
    <>
      <PageHeader icon={<InfoCircle />} title="About Backcast" />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-2">
          <section className="glow bg-card rounded-2xl border p-6">
            <p className="font-rounded text-2xl leading-snug font-medium">{meta?.pitch ?? PITCH}</p>
          </section>
          <Section title="What Backcast is">
            <p className="text-sm">
              Backcast sees a public purchase before the tender is published. It adds a step before Collect, Match and Qualify: <em>Anticipate</em>. It is a back-office review tool for
              the Viran team, not a client dashboard.
            </p>
            <ol className="m-0 flex list-decimal flex-col gap-2 pl-5 text-sm">
              {STEPS.map(([k, v]) => (
                <li key={k}>
                  <span className="font-medium">{k}.</span> {v}
                </li>
              ))}
            </ol>
          </Section>
          <Section title="Rules for the data">
            <ul className="m-0 flex list-disc flex-col gap-1 pl-5 text-sm">
              <li>Every signal has a fetched URL, a public date and an exact quote in the source language, with an English translation.</li>
              <li>Every flagged tender traces back to a playbook or a baseline rule, the rule text and its source documents.</li>
              <li>Generated data carries a Synthetic label wherever it shows.</li>
              <li>Contacts show in the demo only. The app sends nothing and has no export of contact lists.</li>
              <li>No information requests to public bodies and no logins to procurement portals.</li>
            </ul>
          </Section>
        </div>
        <div className="flex min-w-0 flex-col gap-6">
          <Section title="Links">
            {links.length ? (
              <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
                {links.map(([k, url]) => (
                  <li key={k}>
                    <ExtLink href={url}>{human(k)}</ExtLink>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground text-sm">No links in the export.</p>
            )}
          </Section>
          {(dataset.length > 0 || meta) && (
            <Section title="Data">
              <Facts
                items={[
                  ...(meta ? ([["Version", meta.version], ["Exported", date(meta.generated_at)]] as [string, string][]) : []),
                  ...dataset.map(([k, v]): [string, string] => [DATASET[k] ?? human(k), typeof v === "number" ? num(v) : String(v)]),
                ]}
              />
            </Section>
          )}
          <Section title="Credits">
            <ul className="m-0 flex list-disc flex-col gap-1 pl-5 text-sm">
              <li>Built for PromptHack 05, Viran challenge "Win before the tender drops".</li>
              <li>Tender data: the PromptHack 05 dataset on Hugging Face and the TED API of the EU Publications Office.</li>
              <li>Design system: ui-starter-kit (MIT), on React, Tailwind CSS and Radix.</li>
              <li>Fonts: Inter, Fredoka, JetBrains Mono and Newsreader (SIL Open Font License).</li>
              <li>Icons: Untitled UI icons (MIT). 3D: three.js (MIT).</li>
            </ul>
          </Section>
        </div>
      </div>
    </>
  );
}
