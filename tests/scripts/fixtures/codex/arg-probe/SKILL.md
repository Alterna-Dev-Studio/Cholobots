---
name: arg-probe
description: Fixture for checking how Codex passes skill arguments. Replies with the raw argument text and its shell-split tokens. Use only when asked to run arg-probe.
argument-hint: "<ref> [--flag] [--title \"quoted value\"]"
---

# arg-probe $ARGUMENTS

Codex does not substitute `$ARGUMENTS`: use the text after `$arg-probe` in the invoking message, verbatim.

Reply with exactly two lines and nothing else. Run no tools.

```
ARGUMENTS=<the raw text after the skill name, quotes kept>
TOKENS=<the shell-split tokens as a JSON array, quotes removed>
```
