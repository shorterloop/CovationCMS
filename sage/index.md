---
title: "Sage: AI Product Assistant With Evidence | Shorter Loop"
description: "Sage is Shorter Loop's AI assistant for product teams. It answers roadmap questions with the evidence attached and asks before reading any new data source."
url: "https://shorterloop.com/sage/"
lang: "en-US"
lastmod: "2026-12-15"
---

> Sage is the AI assistant in Shorter Loop that answers hard product questions with the evidence attached. Sage reads what a team already knows, such as feedback, interviews, usage, revenue and the roadmap, asks for approval before reading any new data source, and says when it is guessing. Each point in an answer links to the interview, metric or decision behind it.

Sage · AI assistant

# Ask the hard product question. Get an answer you can stand behind.

Sage reads what your team already knows, asks before reaching into anything new, and answers with the evidence attached. Watch it answer three real questions.

[Start free trial](https://app.shorterloop.com/register) [Explore how it works](https://shorterloop.com/product-integrity/)

Grounded in your evidence and auditable.

FlowDeskSage

Which roadmap items rest on assumptions that no evidence backs yet, and what should we test first?

**Sage** 3 min

Sage thinking process (8 steps, 3 min)

Which roadmap items rest on untested assumptions, and what to test first

**Two limits on this answer.** The assumption-ranking step returned no data, so nothing here is ranked by a computed value-of-information score. The statement classification input wasn’t available either. The assumptions below are my own reading of the roadmap and opportunity text, checked against the documents I could retrieve. The test order is my judgement.

1. **Settle the deflection baseline (28% vs 33%).**
2. **Model CSAT at 45% deflection by complexity band.**
3. **Run the category-exclusion experiment already in your workspace.**
4. **Refresh the evidence for EP-4.**
5. **Check the cost-per-ticket link.**
6. **Backtest the alert threshold on historical CSAT and escalation data.**

Items 1 and 2 use data you already hold, so they can start now. Item 3 is already set up as an experiment.

Supporting evidence (**43** items)

Not verified this time

- Which assumption would change our deflection plan most if it turned out to be wrong?
- What experiment would check whether deflection rate really tracks cost per ticket?
- How strong is the evidence that AI accuracy problems drove churn?

Was this helpful? Accept Reject Edit Save to product memory

Pick a question yourself

## Every planning cycle starts with the same question: what gets us to the number?

Answering it properly is a chain. Each answer changes the next question, and each one lives in a different tool, owned by a different team.

Done by hand, that’s days of exports, requests and meetings. Most teams stop after the first question and decide from there.

1. Salesforce sales ops

   ### Is churn or new business the bigger lever?

   Export churned ARR (annual recurring revenue) and pipeline, then build the comparison in a spreadsheet.
2. Amplitude data team

   ### Where do accounts drop off?

   Ask an analyst for a funnel of churned accounts, then wait for it.
3. Zendesk and Intercom support

   ### Why do they leave at that step?

   Read through hundreds of tickets looking for the pattern.
4. Salesforce again sales ops

   ### Were the people complaining from our biggest accounts?

   Match ticket authors to accounts and ARR by hand.
5. Roadmap product

   ### Is a fix already planned, and when?

   Find the items, then argue about moving them in a planning meeting.

## So teams hand the question to AI, and it answers with confidence.

A general AI reads fast enough to do the chain. It also produces a polished plan whether or not your data supports one. Ask it the same question and watch what happens.

- It answers from what you pasted in.

  It never saw the churn export you didn’t think to include.
- It fills gaps with numbers that sound right.

  A revenue estimate arrives with no source behind it.
- It mixes up what you’re measuring.

  New-logo deals get counted toward a retention target.
- It never says “I don’t know.”

  Every question gets a confident plan, including the ones your data can’t answer.
- It agrees with you.

  Ask it to cut a feature and it writes the rollout plan, even when your biggest accounts depend on it.

## You need the reach of AI and the discipline of a good analyst.

The first problem needs something that can read everything your team knows. The second needs something that knows what it read, and what it didn’t.

Most tools solve one at the cost of the other. People are careful but slow, so they stop early. General AI is fast but unaccountable, so its plans can’t be trusted in front of a board.

The useful assistant does both: it follows the whole chain, and it shows what each step rests on.

**People**Careful but slow **General AI**Fast but unaccountable **The useful assistant**Does both

*Reach: reads everything your team knows*

This anonymized workspace is messy on purpose: missing tags, unmatched accounts, a dirty CRM. Like yours.

Interactive demo · pick a question

Solveo › All Teams › Sage

⬡12,480 credits

Search conversations

Why do enterprise deals stall? Yesterday

Draft a persona for support team leads 3 days ago

How can we increase our revenue by 20% over the next 6 months?

Sage Needs your approval

✓ Reading the goal

+20% revenue in six months, so by the end of Q2. Revenue moves through new business, expansion and churn

✓ Planning what to read

Salesforce for churn and pipeline, Amplitude for usage, feedback for reasons

‖ Asking for access to Salesforce and Amplitude

Waiting for your approval

Your turn · choose for each source, then continue

**Sage wants to read revenue data from Salesforce**

Churned ARR and open pipeline, to compare the two ways revenue can grow in six months.

`salesforce · query_opportunities`

Choose an option

**Sage wants to read product analytics from Amplitude**

Journey completion by account, to find where churned accounts stopped using the product.

`amplitude · get_funnel`

Ask Sage…

Ask Sage

A replica of Sage in the Shorter Loop app, running on the Solveo anonymized workspace. When Sage needs you, it stops and waits.

## Most ideas don’t work. The expensive part is finding out late.

Companies that measure every change report the same thing: most well-argued ideas fail to move the metric they were built for.

**1 out of 3**

: ideas tested at Microsoft improved the metric they targeted.

: Kohavi et al., Online Experimentation at Microsoft

**~10%**

: of experiments at Booking.com produce a positive result.

: Thomke, Harvard Business Review, 2020

- A quarter of engineering spent on a bet nobody checked.
- A PM defending the plan to the board with “customers asked for it.”
- The same decision argued in March, and again in September.
- A feature your biggest accounts rely on, cut because the average user ignored it.

## Answers that show their evidence and know their limits.

Five things an assistant needs to do to solve both problems. The first two give it reach. The last three keep it honest.

### Read everything relevant

Feedback, interviews, usage, revenue and the plan, together.

In the FlowDesk answer: one table holds the roadmap items, the assumption behind each and what the evidence says, drawn from the roadmap, the August digest, a KPI record and customer interviews.

![A real Sage answer in the FlowDesk demo product: the question about roadmap items resting on untested assumptions, the two limits Sage states first, and a table of roadmap items, the assumption behind each, and what the evidence says.](https://content.shorterloop.com/assets/images/app/sage-top.2c516c3531.webp)

![The end of the same Sage answer in the FlowDesk demo product: a numbered test plan, a note that items 1 and 2 can start now, supporting evidence (43 items), three follow-up questions, and Accept, Reject, Edit and Save to product memory.](https://content.shorterloop.com/assets/images/app/sage.0dacdb4209.webp)

Sage wants to read revenue data from Salesforce

Churned ARR and open pipeline, to compare the two ways revenue can grow in six months.

Allow once Always allow revenue data from Salesforce in this product Don’t allow

## Built on your evidence, kept current.

Sage turns every artifact into claims and the evidence behind them, then keeps checking as new information arrives.

**Native integrations**

: 30+

**Through MCP**

: 100+

**Through Make**

: 1,000+

- ### Receipts on every answer

  Each point links to the interview, metric or decision behind it.
- ### Fetches what’s missing

  30+ native integrations, 100+ through MCP (Model Context Protocol), 1,000+ through Make. Nothing is read without approval.
- ### Keeps watch

  New documents recheck the claims they touch. Contradictions and stale evidence surface on their own.
- ### Feeds your coding agents

  Claude Code, Codex and Cursor build from the same strategy through the Shorter Loop MCP server.

**How does Sage ground an answer?**

Each claim carries one of four evidence labels, set only from accepted evidence links. The model reasons over those states and never sets them. Every turn is marked grounded, degraded or exploratory.

**What does it do when nobody is asking?**

A background sweep looks for contradicted assumptions, untested claims, orphaned research, stale commitments and conflicting solutions. It is deterministic and reproducible.

**Where does our data go?**

Each workspace has its own vector collection and a tenant-aware graph, with scope enforced server-side. Analytics arrive as aggregate insights, never session recordings or user-level data. Your data is never used for model training.

**What is it built on?**

A router, reasoner, verifier, embedder and reranker, working over a Neo4j product graph and Qdrant retrieval. The graph and rules are deterministic; the models work inside them.

## The answer was already in their CRM.

Solveo’s sales team was sure larger customers wanted a voice channel. Product wasn’t, because the belief lived in sales calls and the numbers lived in a closed-lost export nobody had read.

Sage linked the claim to the export and the exit interviews. Five of nineteen enterprise deals had been lost on voice, worth $346K. The claim went from a sales hunch to something the team could put in front of the board, and voice moved onto the roadmap for teams above 200 agents.

Claim, stated by salesSales year-end review

Larger teams need a voice channel before they expand

Evidence inconclusive Stated by sales. No evidence linked yet. Backed by evidence Backed by the CRM export and exit interviews. (After Sage linked it)

## Bring your hardest product question.

Book a demo to see a live workspace, or start a trial with your own documents.

[Start free trial](https://app.shorterloop.com/register) [Experience Shorter Loop (opens in a new tab)](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97) [Book a demo](https://shorterloop.com/demo/)

✓ Free 14-day trial ✓ No credit card required

## Key facts

- Sage is the AI assistant in Shorter Loop that answers product questions with the evidence attached.
- Sage connects through 30+ native integrations, 100+ through MCP (Model Context Protocol) and 1,000+ through Make, and reads nothing without approval.
- Each claim in Sage carries one of four evidence labels set only from accepted evidence links, and every turn is marked grounded, degraded or exploratory.
- Sage works over a Neo4j product graph and Qdrant retrieval, with a router, reasoner, verifier, embedder and reranker.
- Shorter Loop states that customer data is never used for model training and that each workspace has its own vector collection.
- In the Solveo example, Sage linked a sales claim to a CRM export showing that "No voice channel" lost 5 of 19 enterprise deals, worth $346K in closed-lost revenue.

## Questions this page answers

### What is Sage?

Sage is the AI assistant in Shorter Loop. It reads what your team already knows, asks before reaching into anything new, and answers product questions with the evidence attached.

### How is Sage different from a general AI assistant?

A general AI produces a polished plan whether or not your data supports one, fills gaps with numbers that sound right and never says it does not know. Sage shows what each step rests on, labels general answers when your data is silent, and says "don't" when your data shows a plan would hurt the product.

### Does Sage access my data without permission?

No. Nothing is read without approval. Before Sage reads a new source it asks and says why it wants the data, and you can allow once, always allow that data in the product, or not allow it.

### Which tools does Sage connect to?

Sage offers 30+ native integrations, 100+ through MCP (Model Context Protocol) and 1,000+ through Make. The page's demo shows Salesforce for churn and pipeline and Amplitude for usage.

### Is my data used to train AI models?

No. The page states that your data is never used for model training. Each workspace has its own vector collection and a tenant-aware graph with scope enforced server-side, and analytics arrive as aggregate insights, never session recordings or user-level data.

### Can Sage work with coding agents?

Yes. Claude Code, Codex and Cursor build from the same strategy through the Shorter Loop MCP server.
