# Product

## Register

product

## Users

NGO volunteers at Blood Warriors who supervise automated donor coordination. They monitor a live board of active "Needs" (transfusion requirements), step in for the exception cases (ambiguous replies, triage), and approve outreach before it fires. They are not power users — they may be checking on a phone, mid-shift, and need the system to be scannable at a glance without training.

Secondary user: hackathon judges evaluating the prototype live. They need to watch the simulation run, see the cost ledger stay near zero, and understand the value proposition within 60 seconds.

## Product Purpose

Saarathi is the coordination cockpit for an autonomous blood donation pipeline. When a patient needs blood, the system finds a matched donor, asks the volunteer to approve one message, then runs the entire conversation (WhatsApp outreach, reply parsing, scheduling, blood-bank notification, confirmation, thank-you) without further human input. The cockpit gives the volunteer oversight and the ability to intervene at any point. The volunteer's job collapses from ~15 manual actions per transfusion to one approval tap.

## Brand Personality

Trusted, urgent, precise. This is air-traffic control for an NGO — the stakes are real, the tool must feel dependable, and every pixel earns its place. Not clinical or cold; mission-driven warmth underneath a no-nonsense operator surface.

## Anti-references

- Generic gray SaaS dashboards (Jira, Salesforce) — too cold, too dense, no sense of urgency
- Over-designed healthcare portals with heavy imagery and slow animations — wrong register, wrong pace
- Startup-demo dark mode dashboards with gradient text and glowing charts — performative, not trustworthy

## Design Principles

1. **Manage by exception** — the board should make it instantly clear what needs the volunteer's attention. Everything else fades to background.
2. **Trust through transparency** — cost, model confidence, and state are always visible. Nothing happens in a black box.
3. **Earned familiarity** — standard affordances (tabs, filters, buttons, badges) so the volunteer never has to figure out how to use the tool.
4. **Mission-forward density** — this is an ops tool. Pack information tightly, but never at the cost of scannability.
5. **Honesty by default** — simulated data is labelled. AI costs are shown. Model confidence is visible.

## Accessibility & Inclusion

WCAG AA. Urgency is always paired with text, never color alone (critical badge says "Critical", not just red). All actions are keyboard-reachable. Reduced motion respected.
