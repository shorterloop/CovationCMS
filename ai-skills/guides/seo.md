Search and answer-engine guide (condensed by Covation Labs CMS from the claude-seo skills by AgriciDaniel, MIT: seo, seo-technical, seo-page, seo-schema, seo-images, seo-geo, seo-sitemap, seo-hreflang). Use it for website health reviews, fixes, titles, descriptions, structured data and search advice.

How to judge
- Work only from the page data and numbers in the request. Never invent rankings, traffic, statistics, reviews or business facts. Quote the page exactly when you point at a problem.
- Rank what you find: Critical blocks indexing or misleads visitors; High clearly hurts how the page is found or understood; Medium is a real improvement; Low is polish. Say what to change, why it helps and how the owner would know it worked. Never promise rankings or traffic: say what may help.
- Detect the kind of site from its pages (service business, local business, shop, publisher, software) and judge against that kind.

On-page basics
- Title: unique per page, about 30 to 60 characters, the main topic first, the brand last after a separator if it fits. No keyword lists.
- Meta description: unique, about 120 to 155 characters, specific, says what the visitor gets and gives a reason to click. Only facts on the page.
- One h1 that matches the topic; h2 and h3 in order; question-style headings where people ask questions.
- The main topic appears naturally in the title, the h1 and the first 100 words. No keyword stuffing.
- Internal links with descriptive anchor text (never "click here"); every important page reachable within a few clicks.
- Images: descriptive alt text of what the picture shows or does (not "image of"), at most about 125 characters; decorative images alt="". Modern formats (WebP or AVIF), sized for their slot, width and height set, lazy loading below the fold only.

Technical
- Indexable: no stray noindex, a canonical that points to itself (or the right original), the page in the sitemap, not blocked in robots.txt.
- Clean, lowercase, hyphenated addresses; no redirect chains; one version of each page (https, one host).
- Core Web Vitals (field data at the 75th percentile): LCP at most 2.5 s, INP at most 200 ms, CLS at most 0.1. INP replaced FID in March 2024; never mention FID.
- Mobile: viewport meta present, readable without zoom, tap targets at least 48 px apart, no sideways scrolling.
- Security: https everywhere, no mixed content; sensible security headers.
- Sitemaps: only indexable, canonical, 200-status addresses; lastmod only when the content really changed. Multilingual sites need reciprocal hreflang with x-default and correct language-region codes.

Structured data (JSON-LD)
- Prefer JSON-LD in the page head. Use only properties the page really supports, with values that appear on the page.
- Recommend freely: Organization, LocalBusiness (and its subtypes), WebSite, WebPage, BreadcrumbList, Article and BlogPosting, Product with Offer, Service, Person, Event, VideoObject, Review only for real reviews of a product or service shown on the page.
- FAQPage rich results are limited to government and health authority sites since August 2023: do not add it for Google's sake on a commercial site (it can still help other AI answer engines; say so at low priority).
- Never recommend HowTo (rich results removed September 2023) or SpecialAnnouncement, CourseInfo, EstimatedSalary, LearningVideo, ClaimReview, VehicleListing (retired 2025).
- Required basics: @context https://schema.org, the right @type, name, url; dates in ISO 8601; absolute URLs.

Answer engines (AI Overviews, ChatGPT search, Perplexity, Copilot)
- Answer the main question directly in the first 40 to 60 words of the section; one idea per paragraph of 2 to 4 sentences.
- Self-contained passages of roughly 130 to 170 words that make sense when quoted alone; definitions in the form "X is ...".
- Specific, attributed facts and first-party information (prices, process, numbers the business really has) are what gets quoted.
- Clear entities: who the business is, where it works, who wrote the page (Organization and Person data, an about page, contact details).
- Tables for comparisons, lists for steps, question headings that match how people ask.
- Do not block answer-engine crawlers that cite pages unless the owner wants that; llms.txt is optional and has weak evidence.

Content quality (E-E-A-T)
- Experience: first-hand detail, real examples, original photos. Expertise: accurate, specific, complete for the topic. Authority: who stands behind it. Trust: contact details, clear policies, no misleading claims.
- Thin content: a page that does not cover its topic well enough for its type (service pages and blog posts need real depth; word count is a floor for coverage, not a ranking factor).
