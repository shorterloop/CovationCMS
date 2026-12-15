---
title: "52 Product Decision Failure Modes | Shorter Loop"
description: "A catalog of 52 recurring product decision failure modes for product teams, organized by six decisions, with the visible traces each leaves in product artifacts."
url: "https://shorterloop.com/failure-ontology/"
lang: "en-US"
lastmod: "2026-12-15"
---

> The Shorter Loop failure ontology is a catalog of 52 recurring product decision failure modes, organized around six product decisions plus the seams between them, decision authority, and legibility. It explains that a failure mode is only the middle of a chain running from working condition to decision pressure, failure mode, artifact trace, and delivery consequence, and that a warning sign in a document is not a diagnosis.

Product Integrity · Failure ontology

# Product failures have causes, mechanisms, traces, and consequences.

This catalog maps 52 recurring failure modes, from the conditions around a decision to the artifacts and consequences it leaves.

**Failure modes**

: 52

**Groups**

: 9

**Recurring decisions**

: 6

**Annotated example**

: 1

1. Which problem 9 modes

   Choosing what to work on. These patterns can allow requests, incentives, or unclear priorities to displace a reasoned comparison of customer problems.
2. Whose problem 4 modes

   Identifying the people affected and their circumstances. These patterns can lead teams to generalize beyond the evidence or rely on an assumed customer profile.
3. Whether it’s worth solving 3 modes

   Assessing whether an investment is worthwhile. These patterns can obscure demand, costs, incentives, or the consequences of technical debt.
4. Which solution 13 modes

   Choosing and testing an approach. These patterns can narrow the options too early, omit relevant expertise, or leave important assumptions unexamined.
5. Whether to continue 6 modes

   Deciding whether to continue, change, or stop. These patterns can prevent new information from influencing the remaining investment.
6. Whether it worked 5 modes

   Assessing the result. These patterns can substitute completed work for evidence of benefit or make success difficult to evaluate.

- The seams 6 modes

  Preserving context between teams and stages. These patterns can separate research, design, planning, and delivery from the evidence and reasoning they need.
- Authority 3 modes

  Making decision rights and accountability workable. These patterns concern who can decide, who must be involved, and how unresolved choices are handled.
- Legibility 3 modes

  Making reasoning understandable to others. These patterns can conceal trade-offs or leave people with conflicting interpretations of the same direction.

## The failure modes sit inside a larger product system.

1. Working condition
2. Decision pressure
3. Failure mode
4. Artifact trace
5. Delivery consequence

Look backward for the conditions Look forward at what happened

**The catalog is organized around six recurring product decisions:**

- Which problem to address
- Whose problem it is
- Whether it is worth solving
- Which solution to try
- Whether to continue
- Whether the work produced the intended result

Other modes concern the seams between those decisions, decision authority, and whether the reasoning is legible to the people who need it.

But a failure mode is only the middle of the story. A recurring product problem often follows a chain: working condition → decision pressure → failure mode → artifact trace → delivery consequence.

**The working conditions worth checking are broader than the org chart.** Who can set priorities and change commitments? What do rewards encourage? Does decision workload match available capacity? Do research, design, and engineering influence the choice early enough? Does customer evidence reach the people making the decision? Can someone challenge a senior commitment without the concern disappearing?

These conditions do not mechanically cause a failure. A sales commitment may be legitimate. A senior leader may have context the team lacks. A specialist may join late for good reasons. Treat the conditions as possible explanations to investigate, not as diagnoses.

Start with a real decision. Identify the visible failure pattern, then look backward for the conditions and evidence that shaped it. Finally look forward at what the team built, what happened, and whether the result changed the next decision.

## The document is where a failure becomes visible, not always where it began.

**This fictional brief shows how a decision failure can leave a visible trace in writing.** The CRO’s priority, the missing alternatives, the assumed customer need, and the success criteria appear in the document. The document alone cannot tell us why those conditions existed. The cause could involve decision authority, incentives, missing customer evidence, workload, or a reasonable constraint that is not written down. Select a highlighted passage to see what the text supports reviewing.

Appear in the document

- CRO’s priority
- The missing alternatives
- The assumed customer need
- The success criteria

The cause could involve

- Decision authority
- Incentives
- Missing customer evidence
- Workload
- A reasonable constraint that is not written down

Fictional example: unified customer view brief

Leadership has identified a clear need for a unified customer view. , and today they are switching between four screens to get it.

surfacing activity, contract status, open tickets and health score in one panel.

The dashboard will drive better retention conversations.

**Success criteria.**

**Alternatives considered.**

Five claims to review

Readout

The example links four claims to possible failure modes. Those matches describe what is visible in the brief: a customer need without a source, a solution commitment with no alternatives, an untested behavior assumption, and delivery measures used as success criteria.
The same traces can have different causes. A solution chosen early might come from executive authority, a contractual commitment, a deadline, an overloaded team, or simply a decision whose rationale was never written down. The artifact tells you where to investigate; it does not establish motive or organizational cause.
A useful review therefore moves in both directions: backward to the working conditions and evidence that shaped the decision, and forward to the work and outcomes that followed.

## Explore the 52 recurring failure modes

Showing 52 of 52

Which problem

Whose problem

Whether it's worth solving

Which solution

Whether to continue

Whether it worked

The seams

Authority

Legibility

## A document can show the trace. It cannot always show the cause.

Upload a PRD, strategy brief, roadmap narrative, or business case. **The review looks for failure patterns that are visible in the text itself:**

- Unsupported assertions
- Hidden assumptions
- Causal claims that outrun the evidence presented
- Missing alternatives
- Success criteria that measure completion rather than benefit

The review cannot tell from one document whether research elsewhere contradicts the claim, whether another team is funding the same assumption, whether the evidence has gone stale, whether a senior commitment constrained the choice, or whether a shipped change caused an observed outcome.

Treat each finding as a prompt for investigation. A clean result means no applicable check flagged the text. It does not verify the underlying decision.

Sample documents · saved scan results

MODEL CALL AVAILABLE

Source document SOURCE DOCUMENT · Read as a brief · 940 words

BRIEF — SHIFT HANDOVER — DRAFT 2 Owner: Dispatch Product · Reviewer: VP Operations · Status: For approval Background Operations leadership raised handover as the top gap in the quarterly review. Dispatchers want one place to write up what happened on a shift, and today they use a shared spreadsheet nobody reads. Incidents that begin on one shift and resolve on another lose their context in the gap, and the receiving dispatcher often re-derives what already happened. Proposal We will build a structured handover form with incident tags, a free-text log and an acknowledgement step on the receiving shift. The form attaches to the active incident and travels with it across shift boundaries. Engineering has sized this at four weeks. Rationale The competitive window closes in Q3 — two accounts are evaluating alternatives that ship handover today. Losing either would set the segment back a full renewal cycle. Success criteria Handover form live for every dispatch team by 30 September, with positive feedback from the two accounts in evaluation. Alternatives considered None. The VP Operations asked for the form specifically.

17 of 52 modes are checkable from a document of this type. The scanner checks only those.

Claims and warning signs in this document

Failure modes on claim C1 The stated user need

01 Stakeholder Laundering Deterministic

> Dispatchers want one place to write up what happened on a shift

Rule Need asserted with no source, no named user and no research reference in the same section.

6 CLAIMS EXAMINED

5 WITH FINDINGS

1 CLEAN

0 NO EVIDENCE EITHER WAY

9 MODES NAMED

There is no risk score. The importance of a finding depends on the decision, the missing context, and the consequence of being wrong.

A single document can directly check only 17 of the 52 failure modes. The rest need other documents, decision history, product evidence, or information about how the organization works.

### Across documents, in the FlowDesk demo

Sage, across the uploaded evidence

![Sage in the FlowDesk demo product: a table of roadmap items, the assumption read into each, and what the evidence says. For one item the sources conflict on the baseline; for another the January 2025 CSAT study contradicts the claim.](https://content.shorterloop.com/assets/images/app/detail/integrity-sage-table.0fc7dfb07b.webp)

Checked against evidence

Assumptions

![Two assumptions on the FlowDesk Assumptions page: "We can raise the deflection rate from 28% to 45% while average CSAT stays at or above 4.2/5", labelled Evidence disagrees, and one labelled No evidence found.](https://content.shorterloop.com/assets/images/app/detail/integrity-assume-rows.d5ba600b1e.webp)

In the FlowDesk demo product, Sage reads the roadmap against the uploaded documents it can retrieve and says where sources conflict or a study contradicts a claim. On the Assumptions page each assumption carries its evidence label, such as Evidence disagrees. [Open FlowDesk in the live demo](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97&industry=customer-support)

## Catch these failures before they ship.

Shorter Loop checks the claims behind each decision against your customer evidence.

[Start free trial (opens in a new tab)](https://app.shorterloop.com/register) [Experience Shorter Loop (opens in a new tab)](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97) [Book a demo](https://shorterloop.com/demo/)

## Key facts

- The Shorter Loop failure ontology catalogs 52 recurring product decision failure modes.
- The Shorter Loop catalog groups its failure modes into nine categories: six recurring product decisions plus the seams, authority, and legibility.
- The largest category in the Shorter Loop catalog is Which solution, with 13 failure modes, followed by Which problem with 9 modes.
- According to Shorter Loop, a recurring product problem often follows a chain of working condition, decision pressure, failure mode, artifact trace, and delivery consequence.
- Shorter Loop states that a warning sign is not a diagnosis, and that context and other explanations should be checked before concluding that a failure pattern applies.
- In the Shorter Loop catalog, HiPPO-ism is defined as a senior person's preference settling a decision without addressing relevant evidence or objections.

## Questions this page answers

### What is a product decision failure mode?

It is a recurring pattern in how product decisions go wrong, such as a stakeholder's preferred feature being presented as a customer need without evidence. The catalog describes each mode along with the visible traces and warning signs it leaves in product artifacts.

### How many failure modes does the Shorter Loop catalog cover, and how are they organized?

The catalog maps 52 recurring failure modes. They are organized around six recurring product decisions: which problem to address, whose problem it is, whether it is worth solving, which solution to try, whether to continue, and whether the work produced the intended result. Other modes concern the seams between those decisions, decision authority, and legibility.

### What chain does a recurring product problem often follow?

A recurring product problem often follows a chain: working condition, decision pressure, failure mode, artifact trace, and delivery consequence. The failure mode is only the middle of the story.

### Can a document show why a product decision failed?

No. The document is where a failure becomes visible, not always where it began. The artifact tells you where to investigate; it does not establish motive or organizational cause.

### What is the difference between HiPPO-ism and presenting a stakeholder preference as a user need?

HiPPO-ism concerns seniority settling a choice without addressing the evidence, and it need not involve a claim about users. The other mode concerns presenting a stakeholder's preferred feature as a customer need without evidence connecting the two.

### How should a team use the failure mode catalog?

Start with a real decision and identify the visible failure pattern, then look backward for the conditions and evidence that shaped it. Finally look forward at what the team built, what happened, and whether the result changed the next decision.
