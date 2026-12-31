# Product planning templates

Fill in the angle brackets. Write for Heaven and the crew. Use the names they know,
describe what changes for them and leave out implementation details. Show “None” for
empty lists in the report. Build links from `https://backlog.growthgarage.org/project/cholo-bots/`
and `us/<ref>`, `issue/<ref>`, `epic/<ref>` or `wiki/<slug>`. Use the Chicago date.

## Feedback on a match

Keep the first line exact. Quote each ask and its questions and answers word for word.
Include any new priority in the quote. List only the other confirmed matches, or “None”.

```text
PM feedback from wiki:<slug> (<PM name>, <YYYY-MM-DD>)
<quoted ask + answers>
Source: <wiki URL>
Also matches: #<ref> "<subject>", ...
Asks so far: <N>
```

## New work

Repeat the question and answer lines as needed. For bugs, include what was expected,
what happened, where and when, what might have caused it and any evidence in plain words.
Use “unknown” for missing facts. Omit the last section if everything is clear.

```markdown
<Who needs this, the problem and what they’ll be able to do when it works.>

## In the PM's words
> <exact lines from the page>

**<question as asked>**
> <exact answer>

## Source
[<page title>](<wiki URL>) · <PM name> · <date>
<Which part of the page this came from, and which request in that part.>

## Related
- [#<ref> <title>](<link>) — <how the requests fit together or differ>

## Open questions
- <Who / outcome / done / kind> — <exact unanswered question>
```

## Report page

```markdown
# <page title> — <date>

<What the crew needs and what we agreed to do first.>
From [<page title>](<wiki URL>) · <PM name> · <part of the page covered>

## New work
- [#<ref> <title>](<link>) — <what changes, who benefits and which plan it belongs to>

## Already on the list
- [#<ref> <title>](<link>) — <N> asks. <Other matching links and any change in priority.>

## What matters most
- By number of asks — <links with counts, highest first>
- In <PM name>’s order — <links, reasons and dates, or “No order given”>
- <Any suggestions for urgent attention, with reasons>

## Open questions
- <Request or link> — <what we still need to know, including any unconfirmed matches>

## Decisions
- <What we decided and why. Include skipped repeats and any requests left out of the count.>

## Out of scope
- <What we set aside and why>
```

## Discord

Keep it to about 15 lines and under 2,000 characters. Use counts of distinct items.
Leave out private quotes, customer details and mentions.

```text
<page title> — <date>
<One sentence on the goal.>
We added <N> stories, <N> bugs and <N> larger plans.
<N> requests matched existing work. <N> questions remain.
First choice — <top request and ref, if given>
Most requested — <title, ref and count>
<Any immediate action>
Full report — <report URL>
```
