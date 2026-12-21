# Discovery • The operations problem

M1   /   docs/discovery.md   /   Page 1 of 2

## Who needs what

Dellivery ships for 2,000 direct-to-consumer brands. About 18% of cash-on-delivery (COD) shipments fail on their first attempt. The transport management system (TMS) records a non-delivery report (NDR). A return to origin (RTO) costs the brand ₹150–₹200 in two-way freight.

|Item|Details|
|---|---|
|Customer|Fix a failed delivery in the language they use, or stop contact.|
|Fatima and the desk|See each conversation, understand the next action and take over without racing the bot.|
|Ritu, operations head|Measure timely outreach, delivered parcels and cost per rescue.|
|Karan and couriers|Receive one correct instruction per confirmed change. Duplicate bookings can penalise couriers.|
|Brand and finance|Reduce returns without making unauthorised promises.|

## Current process

Forty desk staff in Gurugram call customers from a spreadsheet. They reach about 35%, often after a courier has marked the parcel for return. A sent chat message and a successful phone conversation measure different things. Compare two-way contact on both channels.

## Pilot workflow

Poll for open NDRs, deduplicate by tenant and NDR ID, and start a private chat within 30 minutes of the failed attempt. Use the AWB (air waybill number) to look up the shipment. Ask for missing details, validate, read back and confirm. Commit the change, verify it and update the desk timeline.

## Scope boundary

Include a WhatsApp-style web chat, four language modes, a single reminder, address and landmark correction, delivery slots, prepaid conversion, confirmed refusal, opt-out and human takeover. The TMS sends payment links. Exclude payment collection, refund decisions, courier routing and unrestricted automated calls.

> Friday acceptance test. A desk operator can trace one failed attempt through to a verified TMS change, take control of a second chat and explain the reported rescue count.

<div style="break-before:page"></div>

# Discovery • Targets and risks

M1   /   docs/discovery.md   /   Page 2 of 2

## What success means after four weeks

|Pilot measure|Definition and target|
|---|---|
|Outreach|Aim for every eligible NDR within 30 minutes. Measure first outbound time minus attempted_at. Report suppressed records, missing times and backlog separately.|
|RTO rate|Client baseline 31%, target below 24%. Agree the original denominator with Ritu before comparing. Use a consistent mature shipment cohort.|
|Re-attempt success|Above 70% of completed re-attempts result in delivery. Show pending attempts separately.|
|Resolution time|Median under 2 hours. Proposed clock runs from failed attempt to verified business outcome. Show unresolved age alongside it.|
|Unit cost|Explain costs above ₹10 per rescue to finance. Report actual deliveries separately from recovery actions.|

## Decisions and risk controls

|Item|Details|
|---|---|
|Lost response|Karan confirms server deduplication. Persist one key before dispatch, reconcile uncertain results and route conflicts to the desk.|
|Bad address or date|Ask for missing fields, check serviceability and enforce India time, a three-day horizon and no Sundays.|
|Wrong refusal|A courier remark is evidence, not consent. Ask whether the order is recognised. Confirm an explicit return.|
|Excess contact|One reminder then handoff. STOP immediately suppresses outreach and triggers TMS opt-out.|
|Privacy and promises|Keep phone numbers and addresses out of third-party AI and logs. Prohibit discounts, refunds and free-delivery promises.|

## Questions to settle with operations

Confirm the RTO denominator, cutoff for same-day slots, reminder delay, identity scope across brands and escalation hours. Ask for final delivery events and real unit costs. Until confirmed, show assumptions on the dashboard and keep estimates separate.

Sources • Client brief, kickoff transcript and challenge statement. Targets are client goals, not measured results.