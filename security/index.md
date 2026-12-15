---
title: "Security and Data Protection at Shorter Loop"
description: "See the security controls Shorter Loop runs: EU data storage in Frankfurt, encryption, daily backups, SSO and two-factor, plus the gaps still open."
url: "https://shorterloop.com/security/"
lang: "en-US"
lastmod: "2026-12-15"
---

> Shorter Loop's security page lists the controls the company runs today, who else touches customer data and what is not yet in place. Customer application data is stored in Railway's Frankfurt region on every plan, encrypted at rest and backed up every 24 hours, and production access is restricted to the CTO. Shorter Loop is not currently SOC 2 certified; its SOC 2 Type I audit started in November 2026.

Trust & Security

# What we protect, how we protect it, and what we haven’t done yet.

You’re trusting us with your strategy, your customers' words and your numbers. Here are the controls we run, who else touches your data, and the gaps still open.

Last updated 8 December 2026 · next review when SOC 2 Type I completes

Where your data goes

Your team In the browser

TLS

Shorter Loop Railway · Frankfurt, DE EU

- Encrypted at rest
- Backed up every 24 hours
- One person has production access

One gateway we run

Anthropic US

OpenAI US

Not used to train models

Account email

ZeptoMail (Zoho) India

## Audits and hosting

1. Hosting

   ### Railway, Frankfurt

   Railway holds SOC 2 Type II. Shorter Loop is not currently SOC 2 certified.

   In place
2. SOC 2 Type I

   ### Audit started November 2026

   Expected in 8 to 12 weeks. Type II follows.

   In progress
3. ISO 27001

   ### Running alongside SOC 2

   Running alongside SOC 2. We will publish the target date when it is confirmed.

   In progress
4. Penetration test

   ### Third-party, gray-box

   Part of the audit work.

   Scheduled

Data Residency

## Where your data lives

Customer application data is stored in the EU on every plan. AI processing is disclosed separately below.

- ### Frankfurt, Germany

  Every plan

  Your data is stored in Railway’s Frankfurt region. EU data residency is included in the base price.
- ### Railway Inc. infrastructure

  SOC 2 Type II

  Railway runs the servers, databases and storage volumes. Their SOC 2 Type II report covers the infrastructure layer. It doesn’t cover our application, which is why we’re getting our own.
- ### Isolated region

  Enterprise add-on

  If you need your own isolated infrastructure or a different region, it’s available as an add-on because it costs us to run.

Access

## Who can see it

On our side, one person. On yours, whoever you decide.

- ### One person has production access

  In place

  Production access is currently restricted to our CTO. Other team members use non-production environments and support tooling that does not require production-data access.
- ### Every code change is reviewed

  In place

  No change reaches our QA or production branches without an approved review.
- ### Roles inside Shorter Loop

  Every plan

  Products are access boundaries. People see the products they’ve been given access to.

Account security

## How people sign in

Two-factor, passkeys and single sign-on, and a log of recent sign-ins. Each links to its help article.

### Signing in

- [Two-factor authentication A second step at sign-in, so a stolen password alone gets nobody in.](https://help.shorterloop.com/two-factor-authentication-in-shorter-loop-2514602m0)
- [Authenticator apps Codes from an app on your phone, new every 30 seconds.](https://help.shorterloop.com/set-up-an-authenticator-app-2514603m0)
- [Passkeys and security keys Sign in without typing a password or a code.](https://help.shorterloop.com/sign-in-with-a-passkey-2514607m0)
- [Recovery codes A way back in if you lose your phone, key or passkey device.](https://help.shorterloop.com/recovery-codes-2514605m0)

### For your company

- [Single sign-on with SAML Sign in with your work account through Okta, Microsoft Entra ID, OneLogin, Google Workspace or any SAML 2.0 provider. No Shorter Loop password; your IT team controls access.](https://help.shorterloop.com/single-sign-on-with-saml-2514738m0)
- [Two-factor for everyone Admins can make two-factor required across the company.](https://help.shorterloop.com/require-two-factor-authentication-for-your-company-2514617m0)
- [A check on new browsers Admins can ask for an email check when someone signs in from a new browser.](https://help.shorterloop.com/when-your-company-requires-two-factor-authentication-2514614m0)
- [Resetting a member’s two-factor Company owners, and our support team, can reset it for a member.](https://help.shorterloop.com/reset-a-members-two-factor-authentication-2514618m0)

### Keeping watch

- [Your sessions See where you’re signed in, under My profile.](https://help.shorterloop.com/your-sessions-2514611m0)
- [Your security log The last 90 days of sign-ins and security changes.](https://help.shorterloop.com/your-security-log-2514612m0)
- [Confirm it’s you Important changes ask you to prove it’s you first.](https://help.shorterloop.com/confirm-its-you-2514609m0)
- [Security emails Emails about your account’s security. They can’t be turned off.](https://help.shorterloop.com/security-emails-2514613m0)

Data Protection

## How it’s protected

The controls we run today.

- In place

  ### Encryption in transit and at rest

  Traffic to Shorter Loop uses TLS. Stored data is encrypted at rest.
- In place

  ### Daily backups

  Every database and storage volume is backed up every 24 hours.
- In place

  ### Vulnerability scanning

  We run automated vulnerability scans against the application ourselves. A third-party test is scheduled as part of the audit.
- In place

  ### Code and secret scanning

  GitHub code scanning and secret protection run on our repositories, so known vulnerable patterns and leaked credentials are caught before release.

AI data implications

## AI and your data

What Sage sends, where it goes, and what it can reach.

- ### Your data isn’t used to train models

  Policy

  Not ours, and not our AI provider’s.
- ### Your data does reach an AI provider

  Disclosed

  When Sage reads a document or answers a question, the relevant text is sent to the model provider for processing. Every call goes through one gateway we run, so we know exactly which services make calls and what they send.
- ### Sage only reads what you allow

  In place

  When you connect a tool over MCP (Model Context Protocol), you choose which of its functions Sage may call. Until you choose, the connection sits unused. Sage reads through these connections and never writes to your tools.

MCP server token

### Agents write, and see little

In place

Tokens for our MCP server are write-only by default. Read access is granted per token. No token can read your evidence or Sage’s reasoning, and agents can’t change anything a person created.

- Write On by default
- Read Granted per token
- Your evidence Never
- Sage’s reasoning Never
- Change what a person created Never

## Who else touches your data

The full list. It’s short on purpose.

| Entity | What they do for us | What they see | Location |
|---|---|---|---|
| Railway Inc. | Hosting, databases, storage | All customer data, encrypted | Frankfurt, DE |
| Anthropic | Runs the language models Sage uses | Text Sage sends for processing | US |
| OpenAI | Runs the language models Sage uses | Text Sage sends for processing | US |
| ZeptoMail (Zoho) | Sends notification and account email | Recipient address and message content | India |
| Google Workspace | Our own company email | Only what you email us | US |

## Your data stays yours

Take it out or have it deleted whenever you want.

- ### Export any time

  Every plan

  Everything you put in, and everything Shorter Loop produced from it, can be exported whenever you want.
- ### Deletion on request

  Every plan

  Ask and we delete your data, including backups once they expire.
- ### Data processing agreement

  Available

  We sign a DPA with any customer who asks, countersigned by our founder. We also answer reasonable procurement security questionnaires.

## What we don’t have yet

So you don’t have to find out in a procurement call.

- ### A SOC 2 or ISO 27001 report you can read

  Both audits are under way. Until they finish, we can walk you through the controls on this page and answer a security questionnaire.

  Expected Q1 2027
- ### A third-party penetration test

  Today we test ourselves. The external gray-box test is scheduled as part of the audit.

  With the audit
- ### A bug bounty program

  We don’t pay bounties. We do read every report sent to the address below and credit you if you’d like.

  Not planned yet
- ### 24/7 security operations

  We do not currently operate a 24/7 staffed security operations function.

  Not planned yet
- ### A trust center

  One place to request policies, audit reports and the pen-test summary.

  Planned

## Report a vulnerability

Or ask anything this page doesn’t answer.

Videos

## See the security settings

Shorter Loop Sign-in Security: Set Up 2FA, Passkeys & Sessions

2 videos

[All 86 videos](https://shorterloop.com/videos/)

In the help centre:

- [Security (help centre, opens in a new tab)](https://help.shorterloop.com/security-11428143f0)
- [Two-factor authentication (help centre, opens in a new tab)](https://help.shorterloop.com/two-factor-authentication-11428224f0)
- [SSO with SAML (help centre, opens in a new tab)](https://help.shorterloop.com/sso-saml-11428225f0)

## Questions about security or data?

Book a demo and we will walk your security team through it, or start a trial with your own data.

[Start free trial (opens in a new tab)](https://app.shorterloop.com/register) [Experience Shorter Loop (opens in a new tab)](https://app.shorterloop.com/?demo=sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97) [Book a demo](https://shorterloop.com/demo/)

## Key facts

- Shorter Loop stores customer application data in Railway's Frankfurt, Germany region on every plan, with EU data residency included in the base price.
- Shorter Loop is not currently SOC 2 certified; its SOC 2 Type I audit started in November 2026 and is expected in 8 to 12 weeks.
- Production access at Shorter Loop is currently restricted to the company's CTO.
- Shorter Loop backs up every database and storage volume every 24 hours and encrypts stored data at rest.
- Shorter Loop states that customer data is not used to train its own models or its AI provider's models.
- Shorter Loop keeps a security log covering the last 90 days of sign-ins and security changes.

## Questions this page answers

### Is Shorter Loop SOC 2 certified?

No. Shorter Loop is not currently SOC 2 certified. Its SOC 2 Type I audit started in November 2026 and is expected in 8 to 12 weeks, with Type II to follow. The hosting provider, Railway, holds SOC 2 Type II for the infrastructure layer.

### Where does Shorter Loop store customer data?

Customer application data is stored in the EU on every plan, in Railway's Frankfurt, Germany region. EU data residency is included in the base price, and an isolated or different region is available as an add-on. AI processing is disclosed separately.

### Does Shorter Loop use customer data to train AI models?

No. Shorter Loop says customer data is not used to train its own models or its AI provider's models. Relevant text is sent to the model provider for processing when Sage reads a document or answers a question, and every call goes through one gateway Shorter Loop runs.

### Who at Shorter Loop can access production data?

Production access is currently restricted to the CTO. Other team members use non-production environments and support tooling that does not require production-data access.

### Does Shorter Loop support single sign-on and two-factor authentication?

Yes. Shorter Loop supports SAML single sign-on through Okta, Microsoft Entra ID, OneLogin, Google Workspace or any SAML 2.0 provider, as well as two-factor authentication, authenticator apps, passkeys and security keys. Admins can make two-factor required across the company.

### How do I report a security vulnerability to Shorter Loop?

Send your report by email to security@shorterloop.com. Shorter Loop replies within two working days and asks for a chance to fix the issue before you publish. There is no paid bug bounty, but reporters can be credited.
