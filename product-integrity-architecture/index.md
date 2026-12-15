---
title: "Product Integrity System Architecture | Shorter Loop"
description: "See how Shorter Loop extracts claims from product team documents, links each to its source and labels it with one of four evidence statuses."
url: "https://shorterloop.com/product-integrity-architecture/"
lang: "en-US"
lastmod: "2026-12-15"
---

> Shorter Loop's Product Integrity architecture reads what a product team writes, both imported documents and artifacts created while working, and extracts the claims inside them. Each claim is connected into a graph, kept linked to its source, checked against existing work and labeled Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found. The status changes when the evidence changes.

Product Integrity · Architecture

# Every claim your team makes, and what stands behind it.

You were probably sent here to check whether this is real. Here is the mechanism, in order, with an example and its limits.

1. What gets read
2. One paragraph, step by step
3. The four statuses
4. Its limits

[Start free trial (opens in a new tab)](https://app.shorterloop.com/register) [Experience Shorter Loop](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97&industry=customer-support)

![Evidence data in the FlowDesk demo product: uploaded documents such as the PRD, persona doc, OKR doc and CSAT research, each with its processing status.](https://content.shorterloop.com/assets/images/app/evidence-data.c86949765a.webp)

![Close-up of one document Sage did not read: the sales deck summary is marked Not Read, and a note says Sage has not read this document yet because it could not tell what kind of document it is.](https://content.shorterloop.com/assets/images/app/detail/hubs-reading.5b92344e67.webp)

*Each document shows whether Sage read it. This one it could not, and it says so.*

## What gets read.

- A snapshot of what was true when someone wrote it.

  ### What you bring in

  Strategy decks, research notes, call transcripts, tickets, survey exports, anything your team already wrote somewhere else.

  ![Documents brought into the FlowDesk demo product: Markdown files such as the PRD, persona doc, OKR doc, CSAT research and product strategy, each uploaded as a file.](https://content.shorterloop.com/assets/images/app/detail/hubs-files.21a147b04e.webp)
- Live, and checked as it is written.

  ### What your team writes here

  Opportunities, objectives, solutions, experiments, personas, pain points, ideas, roadmap items: the artifacts produced while doing the work.

  ![Opportunities the FlowDesk team wrote in the demo product, OPP-1 to OPP-5.](https://content.shorterloop.com/assets/images/app/detail/hubs-opps.23f07c856e.webp)

## One paragraph, four claims.

One paragraph from tern-user-experience-research-june-2026.pdf, through the four steps. Pick a step.

### We read what your team writes

**A claim is any statement asserted as true about a customer, a market, a behaviour, or a result.** Both sources feed the same pipeline, so a claim made in an imported research note and a claim made in an opportunity written this morning are treated the same way.

tern-user-experience-research-june-2026.pdf

> “Enterprise buyers churn because onboarding takes too long. Shortening setup to under a day will cut first-year churn by roughly a third, and it’s the single biggest lever we have this year.”

1. Enterprise buyers churn at a higher rate tern-user-experience-research-june-2026.pdf One piece of evidence supports it Backed by evidence
2. Onboarding length is the cause tern-user-experience-research-june-2026.pdf Nothing linked behind it No evidence found
3. Setup can be reduced to under a day tern-user-experience-research-june-2026.pdf Nothing linked behind it No evidence found
4. Doing so cuts first-year churn by a third tern-user-experience-research-june-2026.pdf Nothing linked behind it No evidence found

**The paragraph reads as one confident argument.** Three of its four claims have nothing linked behind them. The one piece of evidence in the building supports only the part everyone already agreed on: that enterprise accounts churn faster.

This runs while you work. The opportunity a PM drafts this morning enters the graph the moment it’s saved, and comes back rated against the failure taxonomy before anyone has built anything on top of it.

## Four evidence statuses, and what each one requires.

Evidence disagrees

The store holds linked evidence that runs against it.

Evidence inconclusive

Evidence was found, but not enough to decide either way.

No evidence found

Checked, and the store came back empty. Nothing turned up.

Backed by evidence

The store holds linked evidence that supports it, and nothing that runs against it. Direct, current, and it survives the contradictions in your own data.

Status is a property of the evidence rather than of the person who said it. A claim made by the CEO and a claim made by an intern with the same support behind them carry the same weight.

![The Assumptions page in the FlowDesk demo product: Sage’s suggested assumptions, the counts of what to test first, and the table of assumptions with their evidence labels.](https://content.shorterloop.com/assets/images/app/assumptions.407ecf601e.webp)

![Close-up of the assumptions table: one assumption where the evidence disagrees and two where no evidence was found, each marked required.](https://content.shorterloop.com/assets/images/app/detail/hubs-labels.0944b4e9ef.webp)

*The same labels on FlowDesk’s assumptions, in the demo product.*

## The tools your team already uses.

**A product’s evidence lives across roughly fifteen systems: the CRM, the support desk, the analytics tool, the research repository, the ticket tracker, the places customers actually talk.** An integrity system that can’t reach them is checking a snapshot that went stale the day it was taken.

**Connectors cover the common ones.** Beyond that there is a REST API, webhooks, and an integration layer you can extend yourself. We will never pre-build every connector anyone needs, so we leave the door open rather than pretend the list is complete.

- REST API
- Webhooks
- An integration layer you extend

[See what connects](https://shorterloop.com/capabilities/integrations/)

![The integrations page in the FlowDesk demo product: categories of apps on the left, and the apps available to connect, such as Aha!, airfocus, Amplitude and Asana.](https://content.shorterloop.com/assets/images/app/integrations.8bbd70c25d.webp)

![Close-up of the integrations page: tabs for Apps, MCP, API keys and Webhooks; 103 apps, 37 available to connect, in categories such as issue trackers and delivery, PM platform import, docs and knowledge, OKR and strategy, and support and feedback.](https://content.shorterloop.com/assets/images/app/detail/hubs-integrations.e33ac9aa21.webp)

## What this doesn’t do.

- ### It doesn’t decide for you.

  The graph shows what your evidence supports. Choosing what to build against that is still your job.
- ### It can’t manufacture evidence you never gathered.

  An artifact full of assumptions comes back rated as an artifact full of assumptions.
- ### Sage says "I don’t know."

  Where the graph holds nothing relevant, you get a refusal and the empty node that caused it.

![Sage’s answer in the FlowDesk demo product to: which roadmap items rest on assumptions that no evidence backs yet, and what should we test first? It begins: Two limits on this answer. The assumption-ranking step returned no data, so nothing here is ranked by a computed value-of-information score.](https://content.shorterloop.com/assets/images/app/detail/hubs-limits.36639c66d8.webp)

*Sage in the FlowDesk demo product, asked which roadmap items rest on assumptions no evidence backs yet. Its answer opens with what it could not do. [Read the whole answer in the demo](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97&industry=customer-support)*

## The short version to forward.

Two paragraphs, for whoever sent you here.

Shorter Loop, in short

Shorter Loop reads what a product team writes (both the documents they bring in and the artifacts they create while working) and extracts the claims inside them. Each claim stays attached to its source as it moves into roadmap items and decisions, and carries one of four labels (Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found), derived from accepted evidence links in the underlying graph.

The practical effect: you can ask why any roadmap item exists and get the evidence rather than a name, and you can see which parts of a plan rest on things nobody has checked.

## See what stands behind your next decision.

Bring the evidence you already have. Sage shows what it supports, what it contradicts and what it never covered.

[Start free trial (opens in a new tab)](https://app.shorterloop.com/register) [Experience Shorter Loop (opens in a new tab)](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97) [Book a demo](https://shorterloop.com/demo/)

## Key facts

- Shorter Loop labels each claim with one of four evidence statuses: Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found.
- In Shorter Loop, a claim is any statement asserted as true about a customer, a market, a behaviour, or a result.
- Each claim in Shorter Loop keeps a link to its source: the artifact, the section, the date and the person.
- In Shorter Loop's example paragraph of four claims, three have nothing linked behind them and one is backed by a single piece of evidence.
- Shorter Loop offers connectors for common tools, plus a REST API, webhooks and an integration layer that teams can extend themselves.
- Where the Shorter Loop graph holds nothing relevant, Sage gives a refusal and shows the empty node that caused it.

## Questions this page answers

### What does Shorter Loop read to find claims?

Shorter Loop reads what a team brings in, such as strategy decks, research notes, call transcripts, tickets and survey exports, and what the team writes in the product, such as opportunities, objectives, solutions, experiments, personas, pain points, ideas and roadmap items. Both sources feed the same pipeline and are treated the same way.

### What is a claim in Shorter Loop?

A claim is any statement asserted as true about a customer, a market, a behaviour, or a result. Each claim keeps a link to where it came from: the artifact, the section, the date and the person.

### What are the four evidence statuses?

Each claim is labeled Backed by evidence, Evidence disagrees, Evidence inconclusive or No evidence found. The status is derived from what the graph actually holds, so it changes when the evidence changes.

### Does the status depend on who made the claim?

No. Status is a property of the evidence rather than of the person who said it, so a claim made by the CEO and a claim made by an intern with the same support behind them carry the same weight.

### How does Shorter Loop connect to the tools a team already uses?

Connectors cover the common systems. Beyond that there is a REST API, webhooks and an integration layer teams can extend themselves.

### What does Shorter Loop not do?

It does not decide what to build, and it cannot manufacture evidence a team never gathered. Where the graph holds nothing relevant, Sage says "I don't know" and shows the empty node that caused the refusal.
