# Requirements

From the four conversations with the Viran team and the challenge slides (spec section 2). A row is met when a test or a video scene proves it.

| # | Requirement | Source | Status | Proof |
|---|---|---|---|---|
| R1 | Build a meta-agent that proposes new signals, then checks them against history. Viran called this its best case. | Conv. 02 | open | |
| R2 | Prove signals with a historical backtest: signal on date X, tender on date Y. Historical proof is better than live prediction. | Conv. 04 | open | |
| R3 | Reverse-engineer real tenders. The purchase process starts months or years before the tender. | Conv. 02 | open | |
| R4 | Target lead time is 12 months before publication. At 6 months it is already late. Earlier is better, even years. | Conv. 03 | open | |
| R5 | A missed big purchase is worse than a false alarm. But 10 false alarms per real hit make customers stop trusting the good signals. | Conv. 04 | open | |
| R6 | Send at most about 20 signals per supplier per week. | Conv. 04 | open | |
| R7 | Match each signal to the specific product the supplier sells, not only to the category. Viran builds supplier profiles from the website and the supplier's private documents. | Conv. 01, 04 | open | |
| R8 | The value and timing estimates do not need to be accurate. The output that matters is who to contact and the next step. | Conv. 04 | open | |
| R9 | Traceability means the system is understandable: playbooks that show how it searches, sorts and funnels. Nobody reads logs. | Conv. 04 | open | |
| R10 | Add determinism to a non-deterministic system. | Conv. 04 | open | |
| R11 | The golden nugget is a structured algorithm that Viran's own Claude can put into their backend and run. Viran connected MCP recently and builds Claude workflows for customers. | Conv. 01, 04 | open | |
| R12 | Viran burns a lot of tokens on customers, and some customers say they could build this themselves with Claude. Keep LLM cost low and visible. | Conv. 01 | open | |
| R13 | Obvious purchases are part of the solution. Many are missed because the data is so large. | Conv. 04 | open | |
| R14 | Signals must scale across clients. Today clients ask Viran for specific signals one by one. Viran does not build things for one client. | Conv. 02 | open | |
| R15 | Signals depend heavily on the field. Papers work for some fields and not for others. | Conv. 02 | open | |
| R16 | Global coverage is Viran's edge over its US competitor. Every playbook must work in all languages and countries. | Conv. 04 | open | |
| R17 | Show the customer the source of every fact: which document, from which source. | Conv. 01 | open | |
| R18 | Avoid overfitting. There is a lot of noise, and several hundred thousand tenders are published each year. | Conv. 02 | open | |
| R19 | Viran wants a back-office tool that publishes signals. Their team, or Claude, approves them before they reach the client dashboard. The data matters most. | Conv. 04 | open | |
| K1 | Council and board minutes record large purchase decisions. Competitors focus heavily on minutes, so minutes alone are not an edge. | Conv. 01 | open | |
| K2 | A contract termination recorded in the minutes is a top signal. The buyer must tender again. | Conv. 01 | open | |
| K3 | A construction project starts later tenders: furniture, devices, equipment, AV. A new university wing will tender what goes inside it. | Conv. 01, 02, 04 | open | |
| K4 | Before construction come zoning decisions and building permits. Both are public. | Conv. 01 | open | |
| K5 | Viran parses construction documents as text today. A vision model on the floor plans would be better. A floor plan of the room where a device will go is valuable. | Conv. 01 | open | |
| K6 | The department matters. A surgical robot for heart surgery is a different sale from one for brain surgery. | Conv. 01 | open | |
| K7 | A university buys equipment because it got money. Look for grants and research projects that started about one year before. | Conv. 02 | open | |
| K8 | A client watches research papers in its field as an early signal. A paper on a topic can mean the group will buy a device for the next study. | Conv. 01, 02 | open | |
| K9 | Research papers and grants work best for scientific instruments and for lab construction. | Conv. 04 | open | |
| K10 | Prior information notices, market consultations and planned procurement notices are the earliest official signals. | Conv. 04, slides | open | |
| K11 | Award notices give the contract end date. A recurring service that ends in six months will reopen. | Conv. 04 | open | |
| K12 | Cancelled or failed procedures are a simple signal. | Conv. 01 | open | |
| K13 | Public job postings are a signal. The hard part is linking a posting to a purchase. | Conv. 01 | open | |
| K14 | Broad regulation deadlines are too general. Only a rule that applies to a narrow product area can work. | Conv. 01 | open | |
| K15 | Do not send information requests to public bodies. Buyers dislike them, and Viran also sells to the public sector. | Conv. 01 | open | |
| K16 | Fleet standardization: a hospital with five X-ray machines buys five more of the same brand, so the incumbent has an advantage. | Conv. 02 | open | |
| K17 | The award usually goes to the cheapest bid. Suppliers lose because the specification was not written for their device, or because they ask too much money without knowing what competitors charge. | Conv. 02, 03 | open | |
| K18 | Medical devices and scientific instruments lose most when they see a tender only at publication, because the buyer writes the specification around one device. Fire trucks and construction machines are also heavily specified. Payroll services and consumables are not. | Conv. 03 | open | |
| K19 | New purchases and renewals are equally valuable to clients. | Conv. 03 | open | |
| K20 | Language is not a problem in the pipeline. It becomes a problem at the bid stage, and sometimes a local representative is needed. | Conv. 04 | open | |
| K21 | After a signal, the customer asks Viran who to contact, then opens pre-market dialogue and asks for quotes. | Conv. 04 | open | |
| K22 | Contact mapping is the bonus part and the easier part. | Conv. 04 | open | |
| K23 | Viran already has contract-end detection, EU grant scraping, an organization mapper of decision makers, supplier profiles, and a price recommendation from past awards. | Conv. 01, 03 | open | |
| K24 | Satellite images of construction sites are a possible creative source. | Conv. 01 | open | |
