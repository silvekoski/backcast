# Video script (draft)

First draft of ws10 part 2, before the plain-English pass. The final text is in `video-script.deft.md` and `video/beats.json`.

s01: Viran's challenge brief gives two numbers. From a call for tenders to the contract start, the median time is 77 days. And 1 in 4 EU contracts gets a single bid.
s02: The buyer writes the specification months before that, often with the first supplier who talks to them. When the tender is public, the race is often over.
s03: Viran collects, matches and qualifies tenders. Backcast adds one step before them: anticipate. It finds the purchase before the tender exists.
s04: We did not find one signal. We built a machine that finds and proves signals.
s05: Backcast runs from one command line, and every step leaves a trace.
s06: The tender detective starts from a real tender: 16 biosafety cabinets for Noodi, a new research building in Tampere. It searches back in time and finds a public signal 742 days earlier.
s07: The playbook factory turns such chains into rules, and it proposes new angles of its own. A dry run shows the cost before any model call.
s08: The backtest tests each rule on six months of tenders it never saw. Of 26 playbooks, 5 passed the gate and went live.
s09: Here is the dated proof. Tampere University announced the building on May seventh, twenty twenty-four. The biosafety cabinet tender came on May nineteenth, twenty twenty-six.
s10: The time slider replays each public signal on its real date, with its link and the exact quote.
s11: Each rule is a playbook that a person can read. This one came from the machine itself.
s12: When papers show three or more instruments of one class at a buyer, seven years old or more, expect a replacement tender in 180 to 720 days.
s13: On the test period, the live playbooks scored 55 hits on 42 tenders, at 66 percent precision, with a median lead time of 471 days.
s14: Prior information notices give a median of 152 days. The contract clock gives 166.
s15: The funnel shows each step and its cost. All model calls cost $4.58, about 4 cents for each hit.
s16: A new building is a strong signal, because every new room needs new equipment.
s17: Backcast reads the public floor plan and builds a 3D model. Each room gets the items that similar rooms needed in past tenders.
s18: Click a room to see its evidence: the tender, the date and the quote from the source.
s19: Or walk through the building, and see which rooms still wait for their equipment.
s20: For a supplier, the signal desk makes a short weekly list: at most 20 signals, each matched to a real product line.
s21: The brief tells the sales team who to contact, what the buyer paid before, what is installed, and what to say.
s22: Viran's own Claude can run all of this, because Backcast is also an M-C-P server.
s23: Claude lists the playbooks, explains a signal with its sources, and runs a playbook. Every tool call is on screen.
s24: Five live playbooks. 55 hits. A median lead time of 471 days.
s25: We did not find one signal. We built a machine that finds and proves signals.
s26: Backcast. The demo, the code and the backtest report are open on GitHub.
