import { AlertTriangle, Inbox01 } from "@untitledui/icons";
import { Empty, ExtLink, Facts, Loaded, Quote, Section, SyntheticBadge, Table } from "@/components/app/bits";
import { Badge } from "@/components/ui/badge";
import { PageHeader } from "@/components/ui/page-header";
import { dataOr, useData } from "@/lib/data";
import { clipped, date, daysBetween, eur, human, NA, noticeUrl, prose } from "@/lib/format";
import { Link } from "@/lib/router";
import type { Brief, ChainExport, PlaybookExport, SignalCard, SupplierProfile } from "@/types/backcast";
import { queueOf } from "./Signals";

// Desk rules with no playbook file (same names as RULE_NAMES in engine/backcast/mcp_server.py). They get no playbook link.
const RULE_NAMES: Record<string, string> = {
  B1_prior_info: "Baseline B1: prior information notice",
  B2_contract_end: "Baseline B2: contract end date",
  B2_cancellation: "Baseline B2: cancelled procedure",
  "roadmap-firi-2025": "FIRI roadmap 2025 to 2028: candidate forward rule",
};

export function SignalDetail({ id }: { id: string }) {
  const state = useData("cards.json");
  const playbooks = dataOr(useData("playbooks.json"), []);
  const chains = dataOr(useData("chains.json"), []);
  const suppliers = dataOr(useData("suppliers.json"), []);
  const card = state.status === "ready" ? state.data.find((c) => c.card_id === id) : undefined;
  if (card) return <Detail card={card} rank={queueOf(state.status === "ready" ? state.data : [], card.supplier_id, card.week).indexOf(card) + 1} playbooks={playbooks} chains={chains} suppliers={suppliers} />;
  return (
    <>
      <PageHeader icon={<Inbox01 />} title="Signal" crumbs={[{ label: "Signals", to: "/signals" }, { label: id }]} />
      <Loaded state={state}>{() => <Empty title="No card with this id" image="not-found" />}</Loaded>
    </>
  );
}

function Detail({ card, rank, playbooks, chains, suppliers }: { card: SignalCard; rank: number; playbooks: PlaybookExport[]; chains: ChainExport[]; suppliers: SupplierProfile[] }) {
  const signals = [...(card.signals ?? [])].sort((a, b) => a.public_date.localeCompare(b.public_date));
  const pb = playbooks.find((p) => p.playbook.id === card.playbook_id);
  // A card can share an accepted signal with a real chain. When that tender came after the last signal of the card, the timeline ends there.
  const ids = new Set(signals.map((s) => s.signal_id));
  const last = signals[signals.length - 1]?.public_date ?? "";
  const chain = chains.find((c) => c.chain.tender_published > last && c.links.some((l) => l.accepted && ids.has(l.signal_id)));
  const back = `/signals?supplier=${encodeURIComponent(card.supplier_id)}&week=${encodeURIComponent(card.week)}`;
  const supplier = suppliers.find((s) => s.supplier_id === card.supplier_id);
  const line = supplier?.product_lines.find((l) => l.line_id === card.product_line_id);

  return (
    <>
      <PageHeader icon={<Inbox01 />} title={card.title} crumbs={[{ label: "Signals", to: back }, { label: card.title }]}>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={card.status === "removed" ? "warn" : card.status === "sent" ? "good" : "neutral"}>{human(card.status)}</Badge>
          {rank > 0 && <Badge>Rank {rank}</Badge>}
          <Badge>Week {card.week}</Badge>
          {signals.some((s) => s.synthetic) && <SyntheticBadge item={{ synthetic: true }} />}
        </div>
      </PageHeader>
      {card.status === "removed" && card.removed_reason && (
        <p className="text-warn flex items-center gap-2 text-sm">
          <AlertTriangle className="size-4" /> Removed by the review pass: {prose(card.removed_reason)}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-2">
          <Section title="Chain" className="glow-soft">
            <p className="text-muted-foreground text-sm">From the first public signal to the tender. Each quote is in the source language, with an English translation.</p>
            {signals.length === 0 ? (
              <Empty title="This card has no signals" image="not-found" />
            ) : (
              <ol className="relative m-0 flex list-none flex-col gap-5 p-0 before:absolute before:top-2 before:bottom-2 before:left-[5px] before:w-px before:bg-border">
                {signals.map((s, i) => (
                  <li key={s.signal_id} className="relative pl-6">
                    <span aria-hidden className="absolute top-1.5 left-0 size-[11px] rounded-full border-2 border-white bg-[#8059e8] shadow" />
                    <div className="flex flex-col gap-1.5">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <time dateTime={s.public_date} className="font-mono font-medium">
                          {date(s.public_date)}
                        </time>
                        <Badge>{human(s.family)}</Badge>
                        <Badge>{human(s.kind)}</Badge>
                        {s.date_confidence !== "high" && <Badge tone="warn">Date confidence {s.date_confidence}</Badge>}
                        <SyntheticBadge item={s} />
                        {i > 0 && <span className="text-muted-foreground">+{daysBetween(signals[i - 1]!.public_date, s.public_date)} days</span>}
                      </div>
                      <p className="text-sm font-medium">{clipped(s.title)}</p>
                      <Quote text={s.quote} lang={s.language} en={s.quote_en} />
                      <div className="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                        <span>Source: {s.source}</span>
                        <span>Language: {s.language}</span>
                        {s.buyer_name && <span>Buyer: {s.buyer_name}</span>}
                        <ExtLink href={s.url} />
                      </div>
                    </div>
                  </li>
                ))}
                <li className="relative pl-6">
                  <span aria-hidden className="bg-primary absolute top-1.5 left-0 size-[11px] rounded-full border-2 border-white shadow" />
                  {chain ? (
                    <div className="flex flex-col gap-1">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <time className="font-mono font-medium">{date(chain.chain.tender_published)}</time>
                        <Badge tone="good">Tender published</Badge>
                        {signals[0] && <span className="text-muted-foreground">{daysBetween(signals[0].public_date, chain.chain.tender_published)} days after the first signal</span>}
                      </div>
                      <p className="text-sm font-medium">{clipped(chain.chain.tender_title)}</p>
                      <ExtLink href={noticeUrl(chain.chain.tender_ref)} className="font-mono text-xs">
                        Notice {chain.chain.tender_ref}
                      </ExtLink>
                    </div>
                  ) : (
                    <div className="flex flex-col gap-1">
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <span className="font-mono font-medium">
                          {date(card.window_start)} to {date(card.window_end)}
                        </span>
                        <Badge>Expected tender window</Badge>
                      </div>
                      <p className="text-sm font-medium">{card.expected_purchase}</p>
                    </div>
                  )}
                </li>
              </ol>
            )}
          </Section>

          {card.brief ? <BriefView brief={card.brief} /> : <Empty title="No brief for this card" image="answers" />}
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <Section title="Card">
            <Facts
              items={[
                ["Buyer", card.buyer_name ?? NA],
                ["Unit", card.org_unit ?? NA],
                ["Country", card.country ?? NA],
                ["Expected purchase", card.expected_purchase],
                ["Window", `${date(card.window_start)} to ${date(card.window_end)}`],
                ["Value tier", card.value_tier],
                ["Score", card.score.toFixed(3)],
                ["Supplier", supplier ? <span className="inline-flex flex-wrap items-center gap-1">{supplier.company} <SyntheticBadge item={supplier} /></span> : card.supplier_id],
                ["Product", line ? `${line.name} (${line.product_class})` : (card.product_line_id ?? NA)],
                ["Match score", card.product_match_score.toFixed(2)],
              ]}
            />
          </Section>
          <Section title="Playbook and rule">
            <div className="flex flex-col gap-2 text-sm">
              {pb ? (
                <Link to={`/playbooks/${encodeURIComponent(card.playbook_id)}`} className="text-primary font-medium hover:underline">
                  {pb.playbook.name}
                </Link>
              ) : (
                <span className="font-medium">{RULE_NAMES[card.playbook_id] ?? card.playbook_id}</span>
              )}
              <span className="text-muted-foreground font-mono text-xs">{card.playbook_id}</span>
              {pb && (
                <div className="flex flex-wrap gap-1">
                  <Badge tone={pb.playbook.status === "live" ? "good" : pb.playbook.status === "retired" ? "bad" : "neutral"}>{human(pb.playbook.status)}</Badge>
                  <Badge>{human(pb.playbook.origin)}</Badge>
                </div>
              )}
              <p className="text-muted-foreground text-xs font-medium">Rule that fired</p>
              <pre className="bg-muted overflow-x-auto rounded-lg p-2 font-mono text-xs whitespace-pre-wrap">{prose(card.rule_text)}</pre>
            </div>
          </Section>
          {chain && (
            <Section title="Matched chain">
              <Facts
                items={[
                  ["Tender", clipped(chain.chain.tender_title)],
                  ["Published", date(chain.chain.tender_published)],
                  ["Earliest lead in the chain", chain.chain.earliest_lead_days != null ? `${chain.chain.earliest_lead_days} days` : NA],
                ]}
              />
              {chain.chain.explanation && <p className="text-muted-foreground text-sm">{prose(chain.chain.explanation)}</p>}
            </Section>
          )}
        </div>
      </div>
    </>
  );
}

function List({ items, empty }: { items?: string[]; empty: string }) {
  if (!items?.length) return <p className="text-muted-foreground text-sm">{empty}</p>;
  return (
    <ul className="m-0 flex list-disc flex-col gap-1 pl-5 text-sm">
      {items.map((x, i) => (
        <li key={i}>{x}</li>
      ))}
    </ul>
  );
}

function BriefView({ brief }: { brief: Brief }) {
  const pi = brief.price_intel;
  return (
    <Section title="Brief">
      <div className="grid gap-6 md:grid-cols-2">
        <div className="flex flex-col gap-2 md:col-span-2">
          <h3 className="text-sm font-semibold">Contacts</h3>
          <p className="border-warn/50 text-warn rounded-lg border px-3 py-2 text-sm font-medium">Demo only. No export, nothing is sent.</p>
          {brief.contacts?.length ? (
            <Table>
              <thead>
                <tr>
                  <th>Role</th>
                  <th>Name</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {brief.contacts.map((c, i) => (
                  <tr key={i}>
                    <td>{c.role}</td>
                    <td>{c.name ?? NA}</td>
                    <td>
                      <ExtLink href={c.source_url}>{c.source_kind ? human(c.source_kind) : undefined}</ExtLink>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          ) : (
            <p className="text-muted-foreground text-sm">No contacts found in the sources.</p>
          )}
        </div>

        <div className="flex flex-col gap-2 md:col-span-2">
          <h3 className="text-sm font-semibold">Price intel</h3>
          <Facts
            items={[
              ["Incumbent", pi?.incumbent ?? NA],
              ["P25 / P50 / P75", `${eur(pi?.p25_eur)} / ${eur(pi?.p50_eur)} / ${eur(pi?.p75_eur)}`],
            ]}
          />
          {pi?.past_awards?.length ? (
            <Table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Buyer</th>
                  <th>Title</th>
                  <th>Company</th>
                  <th className="n">Value</th>
                  <th>Link</th>
                </tr>
              </thead>
              <tbody>
                {pi.past_awards.map((a, i) => (
                  <tr key={i}>
                    <td className="whitespace-nowrap">{date(a.date)}</td>
                    <td>{a.buyer}</td>
                    <td>{clipped(a.title)}</td>
                    <td>{a.company ?? NA}</td>
                    <td className="n whitespace-nowrap">{a.value_eur != null ? eur(a.value_eur) : a.value_tier}</td>
                    <td>
                      <ExtLink href={a.url}>Notice</ExtLink>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
          ) : (
            <p className="text-muted-foreground text-sm">No past awards found.</p>
          )}
          {pi?.note && <p className="text-muted-foreground text-xs">{pi.note}</p>}
        </div>

        <div className="flex flex-col gap-2 md:col-span-2">
          <h3 className="text-sm font-semibold">Installed base</h3>
          {brief.installed_base?.length ? (
            <Table>
              <thead>
                <tr>
                  <th>Organisation</th>
                  <th>Instrument</th>
                  <th>Brand and model</th>
                  <th className="n">Seen</th>
                  <th className="n">Fleet</th>
                  <th className="n">Replacement due</th>
                </tr>
              </thead>
              <tbody>
                {brief.installed_base.map((ib) => (
                  <tr key={ib.ib_id}>
                    <td>
                      {ib.org_name}
                      {ib.lab && <span className="text-muted-foreground"> · {ib.lab}</span>}
                    </td>
                    <td>{ib.instrument_class}</td>
                    <td>{[ib.brand, ib.model].filter(Boolean).join(" ") || NA}</td>
                    <td className="n whitespace-nowrap">
                      {ib.first_year === ib.last_year ? ib.first_year : `${ib.first_year} to ${ib.last_year}`}
                    </td>
                    <td className="n">
                      {ib.fleet_count ?? 1}
                      {ib.fleet_advantage && " (fleet advantage)"}
                    </td>
                    <td className="n">{ib.replacement_due_year ?? NA}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          ) : (
            <p className="text-muted-foreground text-sm">No installed base found.</p>
          )}
        </div>

        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold">Talking points</h3>
          <List items={brief.talking_points} empty="None." />
        </div>
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold">Spec gaps</h3>
          <List items={brief.spec_gaps} empty="None found." />
        </div>
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold">Questions</h3>
          <List items={brief.questions} empty="None." />
        </div>
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold">Bid notes</h3>
          {brief.bid_notes ? (
            <Facts
              items={[
                ["Language", brief.bid_notes.language],
                ["Portal", brief.bid_notes.portal],
                ["Local rep", brief.bid_notes.local_rep_note ?? NA],
              ]}
            />
          ) : (
            <p className="text-muted-foreground text-sm">None.</p>
          )}
        </div>
      </div>
    </Section>
  );
}
