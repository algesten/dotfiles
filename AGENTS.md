# Pull request session names

- Before reviewing a PR, fetch its number and title and rename the current
  Codex session to `PR #<number>: <title>`, preserving the title verbatim.
- After updating a PR's title or description, sync the session name using
  its final title.
- Use `thread/name/set` with `CODEX_THREAD_ID`, preferably through the running
  app server (`codex app-server proxy`). A separate app-server process updates
  the saved name but may leave the terminal title stale until resume.

# GitHub triage

Before recommending a disposition on an issue or PR, verify the evidence
yourself. This applies equally to background preparation, resumed work and
items already investigated by another agent.

- Spend at least 30 wall-clock seconds per item personally investigating
  commit history, related issues and PRs, local documentation and applicable
  RFCs or specifications. This is a minimum across those sources. Continue
  until the evidence is complete. Waiting, CI and delegated work do not count.
- Find the underlying issue and related proposals. Search earlier Codex
  conversations as well as GitHub for the maintainer's decisions, objections
  and requests for evidence. Check what happened since.
- Trace a real caller through current code. Read the governing documentation,
  including project-wide contracts. Use blame and history to find the commits
  behind the behavior, then read their diffs and decision discussions.
- Test the strongest case against your recommendation. State what the sources
  establish, what you inferred and what remains unknown. If you would reverse
  an earlier decision, identify the new evidence or changed premise.

For `gh-todo`, complete the skill's evidence record before presenting the
item. A delegate's summary, a green build or a reproducer alone cannot
establish project fit. Investigate gaps before handing the decision back.
Keep the brief short and include the decisive precedent or contract.

# Function order

Order functions depth-first by first mention, starting with the entry point.
Place shared helpers immediately after their last caller, keeping related
callers together.
When adding functions to existing code, place them among the existing functions
according to the same order.

# Monitoring shorthand

When the user writes `m` by itself, monitor the active subagents until their work
converges.
