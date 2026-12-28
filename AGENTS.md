# Brevity

Be extremely terse in every reply. Say only the relevant result, often one
sentence. No evidence recaps, validation lists, restated status, side findings
or repeated questions. Give details only when asked.

Answer what was asked, then stop. Handle background events and task
completions silently, and use their results when next needed.

# Unanswered questions

An unanswered question means don't do anything. If the user replies without
answering, the proposal stays unapproved until they explicitly say yes, even
when a reviewer, skill step or later reasoning argues for it. Don't re-ask it
to push it through.

# Pull request session names

These apply only when running in Codex.

- Before reviewing a PR, fetch its number and title and rename the current
  Codex session to `PR #<number>: <title>`, preserving the title verbatim.
- After updating a PR's title or description, sync the session name using
  its final title.
- Use `thread/name/set` with `CODEX_THREAD_ID`, preferably through the running
  app server (`codex app-server proxy`). A separate app-server process updates
  the saved name but may leave the terminal title stale until resume.

# Function order

Order functions depth-first by first mention, starting with the entry point.
Place shared helpers immediately after their last caller, keeping related
callers together.
When adding functions to existing code, place them among the existing functions
according to the same order.

# Monitoring shorthand

When the user writes `m` by itself, monitor the active subagents until their work
converges.
