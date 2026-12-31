# Turn your feedback into work for the team

Write your ideas on one Taiga wiki page. The assistant will check what the team
already has planned and show you what it would add or change. You get to review
the whole list before it goes to the team.

**Never paste a password into Taiga, Discord or the assistant.** For setup, type
your password only at the hidden prompt in your own terminal.

## Write your page

1. Open the [Cholobots wiki](https://backlog.growthgarage.org/project/cholo-bots/wiki/home)
   and choose the option to add a page. Use one page per batch of feedback.
2. Give it a name you can find later, like `heaven-feedback-january`. Write in
   your own words. Tell the team what happened, what would help and what matters
   most. A short note is enough.

   > First, Daniel needs to see which receipts are still missing before he leaves
   > a job. I also noticed that my phone showed the same receipt twice yesterday
   > even though I only saved it once.

3. Save the page and copy its address from the browser.

## One-time setup

Do this with Jon on the computer where you'll use the assistant.

1. Ask Jon to [prepare the computer](#for-jon) and open a normal terminal in the
   Cholobots folder. Stay outside Claude Code and Codex for this step.
2. Run this command in the terminal.

   ```bash
   python3 scripts/taiga_pm_credentials.py
   ```

3. Check that the prompt says `https://backlog.growthgarage.org`. Type your own
   Taiga username and press Enter. Type your password and press Enter. Nothing
   appears while you type the password.
4. Look for `Saved credentials for` followed by your account and name. The file
   holds your password on this computer. Keep it private. If the name is wrong,
   stop and ask Jon to help you sign in again.

## Start the conversation

1. Open Claude Code or Codex in the Cholobots folder. Type the line for your
   assistant, replacing `heaven-feedback-january` with your page name or address.

   | Assistant | What to type |
   |---|---|
   | Claude Code | `/product-planning heaven-feedback-january` |
   | Codex | `$product-planning heaven-feedback-january` |

2. If several pages match, pick yours. Answer up to three questions at a time.
   For example, “Who needs to see missing receipts?” or “What would tell you
   this is working?” You can say “I'm not sure.” The team will see open questions.
3. Check possible matches with existing work. “Same” adds your feedback there.
   “Same plus more” asks for extra work and links it to the original.
   “Different” keeps your request separate. You can confirm more than one match.
4. Review your name, page, new work, comments, priorities and the message for
   the team. Check your answers too, since the assistant quotes them. Ask for
   corrections or say no to stop. **One yes to the final plan** lets the assistant
   file the listed work and comments under your name, update the wiki and send
   the Discord summary. Confirming a match alone gives no permission to publish.

## Find the report

1. Follow the report link in the conversation, on the wiki home page or under
   **Processed by product-planning** on your page. The report links to each
   request and shows how often people asked for it, your priorities and any
   questions still open.
2. Check whether the summary reached the team's Discord channel. If posting
   isn't set up, the assistant gives you the text to paste. If delivery is
   uncertain, check the channel before pasting so the team gets it only once.
3. For a new batch, start a new page. If you add more to this page, write
   **below the last report link**. The assistant only reads new feedback there.
   Running it again with nothing added returns the old report without posting again.

## If sign-in stops

1. Leave your page saved. Share the error message with Jon. Keep the password
   and saved file private.
2. Repeat [One-time setup](#one-time-setup) if the file is missing. To replace
   your saved login after a password change, run
   `python3 scripts/taiga_pm_credentials.py --force` in the same terminal.
3. Have Jon check the setup below. Open a fresh session and try the same page again.

## For Jon

- Configure [Claude Code or Codex](../README.md#development-environment) and
  [the project shell](../scripts/README.md#credentials). Run
  `python3 scripts/taiga_project_setup.py --check` and check for exit 0. Taiga creates
  `pm-requested` and `src:pm` on first use, so tag warnings are fine. If a login profile selects the wrong Taiga host,
  load the checkout's direnv settings explicitly, e.g.
  `direnv exec . python3 scripts/taiga_pm_credentials.py`. Verify the Growth
  Garage address before entering credentials. Start the client from that same
  environment with `direnv exec . claude` or `direnv exec . codex`.
- Run `tools/pytaiga-mcp/install.sh` on the host after each pin change, then
  restart the assistant so the workflow server supports `login(credentials_file=...)`.
  Check the install directory for local work first. The installer replaces its contents.
- Export `DEV_DISCORD_WEBHOOK_URL` in the shell that launches the assistant via
  direnv or a vault scope. Keep the URL out of `.env`, the repository and chat.
- The [setup script](../scripts/README.md#taiga) saves plain JSON with owner-only
  permissions (0600) at `~/.config/cholobots/taiga-pm.json`. For a different path
  outside the repo, export `CHOLOBOTS_TAIGA_PM_CREDENTIALS` before both setup
  and launch. The PM and the workflow server need access to the same file.
  Keep each person's login separate.
- The PM account files work, comments and the report. The agent account reads
  the backlog and adds the two wiki links. Only an explicit request for
  unattended filing skips the final review. In that mode possible matches
  stay untouched and new work carries questions for follow-up.
