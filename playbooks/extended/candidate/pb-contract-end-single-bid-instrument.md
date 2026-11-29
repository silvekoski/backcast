**Watches:** Contract-end signals for awards that had a single bid and whose title names an instrument or medical device.

**Why it predicts a tender:** A contract with one bidder points to a locked-in buyer. When it ends, the buyer must re-tender or replace the item. The window counts back from the end date.

**Fix over pb-k11-contract-end:** That playbook covers every contract and had precision 0.14 and a 43-day lead. This one keeps only instrument and device titles with a single bid. It aims at a longer lead.

**Example chains:** no example chain yet.

**Failure modes:** The buyer extends the contract or buys through a framework. Service contracts that mention an instrument. Contract end dates that are only an estimate.

**Does not work:** Buyers with no history of tenders in the same CPV area.
