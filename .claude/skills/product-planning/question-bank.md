# Product planning questions

After searching the whole page, choose only the questions that matter across requests.
Use N/C/B/P/W/L/S as a menu. IDs such as N1 and B2 are for notes and Taiga descriptions.
**[key]** marks a useful starting point when the answer is missing.

## Rules

1. **Five clarifications total per page in either client.** Ask 0–3 first, then optionally up to three more within the five. No third round. Keep the count across pauses. Name the request numbers and ask shared questions once. Split independent questions even within one bank entry (B1 asks for actual and expected results). Each costs one, including skips.
2. **Prefer multiple choice.** Offer 2-4 likely answers plus "something else". Use the PM's own words and the crew's names (Heaven, Daniel, Jesse, Samuel), never field or table names.
3. **Never ask what the page already says.** Quote the line you read instead ("You wrote 'by spring'. What date did you have in mind?"), and only when you need to confirm it.
4. **No technical or design questions.** No databases, commands, prompts, message wording, cancel or timeout behaviour, or architecture. Command syntax, conversation transcripts and persona voice belong to `/design-story`. Tables, migrations and how it's built belong to `/analyze-story`. If the PM brings these up, record what they said and move on.
5. **Record answers word for word.** Put them under `## In the PM's words` in the Taiga description, with the question each one answers. A summary goes above them, never in their place.
6. **Minimum bar. Stop asking when an item has all four** — kind (feature, change, bug, priority, wish), who it's for, the outcome or problem, and what "done" looks like. Ask anything else only if the page raises it or getting it wrong would file the item in the wrong place.
7. **Keep reviews separate.** Match decisions (D) and final approval (L5) fall outside the limit. Questions about size (S) or any other missing facts belong in the two clarification rounds.
8. **Unattended, skipped, uncertain or deferred.** Show gaps by request number in L5 and the report. Skip the interview in unattended mode.
   - Follow SKILL.md’s approval and duplicate rules. File clear new work with what the page says.
   - Under `## Open questions`, list the questions that were not answered, word for word, each marked with the request number and missing detail (such as who / outcome / done / kind). Distinguish deferred questions from those asked.
   - Set new bugs to `Needs Info`. Keep new stories and epics at `New` and add a comment that @-mentions Heaven (`Heavan Handly`) with the list.
   - Require a specific decision for each match and explicit permission to combine requests. A blanket “yes” cannot settle matches.
   - Report all such items at the end of the run.

## N. New feature idea

- **N1 [key]** Who will use this most? (a) Heaven in the office (b) the crew in the field — Daniel, Jesse, Samuel (c) subcontractors (d) customers (e) someone else. Ask if the page describes something new without naming a person. Skip if a person is named.
- **N2 [key]** When this works, what will be different for you? Finish “I’ll know it’s done when …” Ask if the item states a wish ("a way to track X") but not an outcome. Skip if the page already describes a result someone could check.
- **N3** What do you do today instead? (a paper list, a text, a spreadsheet, memory, nothing) Ask if the item would replace a habit. Skip if the page describes the workaround.
- **N4** Why now? Did something happen recently that made you want this? Ask if there's no reason or trigger given. Skip if there's a date, an incident or a customer behind it.
- **N5** How often would someone use it? (several times a day / daily / weekly / a few times a year) Ask if frequency changes the priority, for example an occasional report vs a daily habit. Skip if the page says "every morning" or similar.
- **N6** Where should it live? (a) planning and time — Metichebot (b) leads and customers — Chismebot (c) inventory — Guardabot (d) job costs and receipts — Crudobot (e) subcontractor jobs — Obi Juan (f) marketplace and deliveries — Vueltabot (g) a phone dashboard page (h) not sure. Ask if two or more bots could own it. Skip if the page names a bot, or only one fits.
- **N7** What information does it use or keep track of? (customers, jobs, hours, receipts, materials, payments, photos, something else) Ask if the data isn't clear from the item. Skip if it's obvious ("log receipts").
- **N8** Can you give one real example from the last month when you needed this? Ask if the idea is abstract. Skip if the page includes an example.
- **N9** Is there anything it should NOT do, at least at first? Ask if the idea could keep growing ("track everything about a job"). Skip if it is already narrow.

## C. Change to something that works today

- **C1 [key]** Which part are you talking about? (name what you type, the bot, or the dashboard page, if you know it) Ask if the page says "the time thing" or "the receipts" and more than one feature matches. Skip if the agent can name exactly one existing feature with confidence.
- **C2 [key]** What does it do now, and what do you want it to do instead? Ask if the page gives only the wanted behaviour or only the complaint. Skip if both are given.
- **C3** Is the way it works now wrong, or does it work but get in the way? (a) it gives wrong results (go to B) (b) it's slow or takes too many steps (c) it's missing something (d) it's confusing. Ask if you can't tell whether this is a change or a bug. Skip if it's clearly a preference.
- **C4** Who is bothered by how it works now, and how often? Ask if the urgency isn't stated. Skip if the page names who and how often.
- **C5** Does anyone rely on the way it works now? Will changing it break their routine? Ask if the change removes or renames something people use every day. Skip if it only adds.
- **C6** Should it change for everyone, or only for some people or jobs? Ask if the item names one person's preference ("Daniel wants ..."). Skip if the page says everyone.

## B. Bug or complaint

- **B1 [key]** What happened, and what did you expect to happen? Ask if the page says only "X is broken" or "X doesn't work". Skip if both are described.
- **B2 [key]** How bad is it? (a) we're losing money, work or customer information (b) someone is stuck and can't finish a job (c) it's annoying, but there's a way around it (d) it looks wrong but doesn't get in the way. Provisional impact levels are (a) Critical, (b) Important, (c) Normal, (d) Minor. Ask if the impact isn't clear. Skip if the page says lost data, wrong money, or similar.
- **B3** When did it last happen, and who saw it? (an approximate day and time is enough) Ask if there's no date or person. Skip if both are given.
- **B4** Does it happen every time, sometimes, or did it happen once? Ask if the page doesn't say. Skip if it says "always" or "only once".
- **B5** What were you doing just before? (what you typed or tapped, which channel or page) Ask if you can't tell which feature or step failed. Skip if the page gives the steps or a screenshot.
- **B6** Do you have a screenshot, or the exact message the bot sent? Ask if the page mentions an error message without quoting it. Skip if one is attached or quoted.
- **B7** How are you getting around it for now? Ask if B2 is (b) or (c). Skip if the page describes the workaround, or there is none.

## P. Priority and order

- **P1 [key]** Of the items on this page, which one matters most this month? (list them as options) Ask if the page has several items and no order. Skip if the page ranks them or says "first, ...".
- **P2 [key]** Is there a date this needs to be ready for? (a) a job starting (b) a busy season (c) taxes, invoicing or closing out a job (d) a customer or partner meeting (e) no date. Ask if the page says "soon", "ASAP" or "before ...". Skip if there's a specific date.
- **P3** We’ve already planned [top 3 open epics or stories, in plain words]. Should this go before them, after them, or somewhere in between? Ask if the new item is marked urgent or important and the backlog already has high-priority work. Skip if it's clearly a "someday" item.
- **P4** If only part of it could be done soon, which part would you want first? Ask if the item is big (see S) or has a deadline. Skip if it's small.
- **P5** You said "[quoted priority statement]". Which items does that cover? Ask if the page has a priority statement on its own ("money stuff first") that isn't tied to any items. Skip if it clearly points to items.

## W. Vague or bundled wish

- **W1 [key]** I read this as [N] separate things — (1) ... (2) ... (3) .... Is that right, or are some of them really one thing? Ask if one paragraph or bullet holds several asks joined by "and", "also" or "plus". Skip if it's one ask.
- **W2 [key]** What's the problem behind this? What goes wrong today because it doesn't exist? Ask if the wish has no outcome ("make Chismebot smarter", "better dashboards"). Skip if the problem is stated.
- **W3** Which of these comes closest to what you mean? (offer 2-3 concrete readings) Ask if the wish could mean very different things. Skip if there's only one sensible reading.
- **W4** Should I save this as an idea to talk about later, rather than as planned work? Ask if after W2 and W3 there's still no "done". Skip if the minimum bar is already met.

## L. The whole page or plan

Ask each relevant L1–L4 at most once within the page limit. Give shared questions
priority when they affect several requests. Save L5 for the final plan review.

- **L1 [key]** Is there one main goal behind this page? (more leads, faster job closeout, less paperwork, getting paid faster, something else) Ask if the page has many items and no theme. Skip if the page has a heading or opening that states a goal.
- **L2** Does anyone else need to agree before we build these? (Jon, the crew, a partner, a customer) Ask if an item changes how the crew works, involves money or payments, or touches subcontractors or customers. Skip if the PM says they decide alone.
- **L3** Is there a time this month when changes would get in the way? (a big job, a move, a holiday) Ask if items change daily habits, such as time tracking or check-ins. Skip if there are none of those.
- **L4** Is anything on this page replacing something you asked for before? Ask if the agent found earlier wiki pages or stories on the same topic. Skip if it found none.
- **L5 [key]** Here’s the plan for your page, including what I’d file, what I’d change and what I’d leave open. May I go ahead with this whole plan? Show the full step 7 preview, including the exact comments, links, counts, tag additions, priority reasons and gaps by request. Wait for explicit approval before writing anything. Skip in unattended mode and put the plan in the report.

## D. Possible duplicates

Show one list after searching and clarifying the whole page. Use a row per
request/ref with plain title, status and reason, never a raw description.
Invite one reply covering as many rows as the PM wants. Leave omissions and
uncertain answers for later review. Include applicable choices below in that
same review. Ask for any additional facts only within rule 1.

- **D1 [key]** For each request/ref, choose Same (add feedback), Same plus more (add feedback and link a story for the extra work), Different (explain what sets the work apart) or Unsure.
- **D2** For finished work, show when it was finished and offer “it isn’t working” (bug) or “I want more” (extension). A bug report alone doesn’t confirm a duplicate.
- **D3** For overlapping requests, show both numbers and quotes. Offer Combine or Keep separate. Combine only on explicit agreement for that pair.
- **D4** For conflicting details, show both versions side by side. If choosing Same or Same plus more, select which version applies now. Leave that match unresolved without a clear choice.

## S. Size and kind (epic, story or bug)

Ask only when the agent's own read is uncertain. Otherwise state the decision in L5.

- **S1 [key]** Is this one thing someone could try out in a day ("I can now ..."), or several things that only together make the full idea? Ask if the item would touch more than one bot or page, or needs several steps that could each be useful alone. Skip if it's clearly one small change. One thing means a story. Several means an epic, with the parts the PM listed as its stories.
- **S2** Is something giving wrong results today (a bug), or is this something it never did (a new feature or change)? Ask if the page says "doesn't" or "can't" and you can't tell whether it's broken or just missing. Skip if the page says it used to work, or describes an error.
- **S3** If we split it, which piece would you want to use first? Ask if S1 says epic. Skip if the page already gives an order.
- **S4** Should this be added to an existing plan, [epic #N "subject"], or is it its own plan? Ask if an open epic covers the same area or outcome. Skip if no epic is close.
