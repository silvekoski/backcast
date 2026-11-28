# README introduction (draft)

Place: README.md, after the ASCII logo, the SVG logo, the tagline and the video and demo links (spec 15.6, item 6). Five sentences.

Deft: paste only the text under "Text".

## Text

Backcast sees what public buyers will buy before the tender is published. It starts from real tenders and searches back in time for the signals before them: grants, papers, building approvals, minutes and contract end dates. A playbook factory turns these chains into readable rules and keeps only the rules that beat the official early notices on {{n_tenders}} past tenders. The signal desk runs the live rules on new data and gives each supplier at most {{desk_weekly_cap}} signals a week, each with a quoted source. Viran's own Claude can run all of it through the Backcast MCP server.

## Placeholders

| Placeholder | Form | Source |
|---|---|---|
| `{{n_tenders}}` | integer | `docs/BACKTEST.md` |
| `{{desk_weekly_cap}}` | "20" | `config.yaml`, signal desk weekly limit |

## Notes

- The tagline sits above this text in the README. Do not repeat it here.
- "Signal" means one thing in every text: a dated public event with a URL and a quote.
