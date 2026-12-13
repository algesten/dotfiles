---
name: gh-todo
description: Triage unfinished GitHub inbox threads for repositories owned by the signed-in user, grouped by project. Use for one-at-a-time maintainer triage in ordinary chat, including project-fit recommendations, CI triage, and approved public or private PR review.
---

# gh-todo

For a list request, return the grouped inbox. Invoking `$gh-todo` by itself starts interactive triage in ordinary chat. Keep one current thread and work through the queue with the maintainer. The maintainer’s standing instruction for interactive triage is to inspect each non-draft PR for malicious changes and, when that revision is safe to run, automatically approve pending GitHub Actions runs or start the repository’s CI for it, including fork PRs, before presenting it. A bare `$gh-todo` invocation selects this workflow. Seek additional CI consent only if the execution environment explicitly requires it. The maintainer makes the disposition, review-mode, and merge decisions.

## Function order

Apply the maintainer’s **depth-first order of first mention** whenever judging or modifying code. Start with the entry point. Place the first helper it mentions next, then that helper’s first-mentioned helpers recursively, before continuing with the entry point’s next helper. Visit a shared or recursive function once, at first mention. Place added functions among existing functions by the same rule. For example, if `run` mentions `parse` then `save`, and `parse` mentions `tokenize`, the definition order is `run`, `parse`, `tokenize`, `save`.

## Long if conditions

When an `if` condition would wrap across several lines, extract meaningful local `let` bindings immediately before the branch so the `if` reads on one line. Name each binding for the decision or fact it expresses. Preserve evaluation order and short-circuit behavior when an operand has side effects or depends on a preceding guard.

## Avoid nesting and reindentation

Handle exceptional or inapplicable cases with an early return so the main path stays at its existing indentation. In Rust, use `let ... else` when a failed pattern should leave the current path. Keep the entire `let PATTERN = value else {` header on one line. When the right-hand expression would wrap, evaluate it in a local `let` binding immediately before the guard and match on that binding. When a new conditional only applies to part of a function, extract a focused helper if that keeps the surrounding code flat. Preserve the original control flow, including any work that must still run after the conditional. Prefer a small guard or helper over wrapping and reindenting an existing block.

Pass these coding conventions to investigators, reviewers, implementers, and merge workers. Check affected code during review and editing and verify it before merge. During pre-adoption triage, retain style findings for the review cycle.

## Build the queue

Use authenticated `gh`. Resolve the owner with `gh api user --jq .login`. Fetch every page with:

```sh
gh api --paginate 'notifications?all=true&is_done=false&per_page=100'
```

Filter by exact repository owner login, group by full repository name alphabetically, and process one repository completely before the next. Within each repository, interleave issues and PRs by creation time, oldest first (use the subject’s createdAt, with ascending number to break ties). Include read and unread alike. Keep thread IDs and subject URLs so distinct PRs with identical titles stay distinct. Use the subject type and current issue/PR state to choose the next action. Surface other thread types briefly for disposition.

For interactive triage, use the initial snapshot as the queue unless the user requests ongoing monitoring. Track the current item, decisions, remaining items, and any investigation started for the next item so each reply continues where the previous turn left off. After the maintainer replies, refresh only the facts needed for the decision and the next presentation. Finish with dispositions and any deferred work.

### Stacked pull requests

Resolve stacks from GitHub base and head repository/ref metadata. If a PR's base repository and branch match another open PR's head repository and branch, the latter is its parent. Follow the chain to the bottom, including parents outside the notification snapshot. For example, [str0m #1198](https://github.com/algesten/str0m/pull/1198) targets `main` from `stack/bwe-twcc`. #1199 targets `stack/bwe-twcc` from `stack/bwe-probe`, and #1200 targets `stack/bwe-probe`. Work the chain in that order.

Process each stack bottom-up, overriding creation order where needed. A child becomes eligible for triage, adoption, and merge once its parent has merged and its base and diff have been verified. A skipped parent or a delegated merge still in progress leaves the child deferred. Continue with unrelated eligible items while waiting. Bring a missing open parent into triage when needed and only mark Done if it has a notification thread.

Before handing off a parent merge, record its head and each direct child's base and head. After a squash merge, verify that the child targets the intended destination and its diff contains only its own changes. GitHub may retarget the base when the parent branch is deleted, while the child's commit history can still contain the parent commits. Use the recorded pre-merge boundary to transplant only the child's commits onto the updated base when needed. Preserve the existing PR, confirm its current head before updating it, and respect branch write access. If the boundary, destination, or permission is unclear, hold that child and surface the specific blocker.

## Triage and advance

Check draft status before opening Firefox. Open a GitHub page only when the issue or PR is current and ready to present for a maintainer decision. Immediately before presenting it, run `open -a firefox "$url"` once using the canonical web URL from `gh` (the subject’s `html_url` in REST). Reuse that page for follow-up questions. Skip Firefox for drafts, automatically skipped items, list requests, and background preparation.

During triage, check draft status before checkout, PR review, or CI. Use the current PR’s `isDraft` field. For issues, use an explicit draft designation such as a project draft item, a draft label, or the author marking the issue itself as a draft. An issue proposing support for a draft specification can still be ready for triage.

Before summarizing or recommending a PR, successfully retrieve and read its discussion. With `gh api --paginate`, fetch all pages of `repos/OWNER/REPO/issues/NUMBER/comments` (conversation), `repos/OWNER/REPO/pulls/NUMBER/reviews` (review bodies), and `repos/OWNER/REPO/pulls/NUMBER/comments` (inline comments and replies). Check each command’s exit status and inspect its results, retaining authors, text and links. After an interruption, error, or truncated result, retry the incomplete source separately, preserving the fields and pagination. A metadata-only retry leaves the discussion check pending. If retrieval remains blocked, report the missing source and hold the brief and recommendation until it can be read.

Identify comments by the signed-in GitHub user across all three sources. When the maintainer participated, summarize their involvement in at most one short, unlinked sentence immediately after the change summary. Address them directly and select the point most relevant to the decision. Keep individual comments, quotations, and comment links in the internal evidence report. Use their position when recommending a disposition, distinguishing support for a direction from approval to merge. Omit the sentence when there are no matching comments. For draft PRs, count it within the three-sentence summary.

Before the first presentation of an open PR, check whether the signed-in maintainer can push commits to its existing head branch. Resolve the actual head repository and ref. Check direct push access and applicable branch restrictions. For a fork, also check the PR’s maintainer-edit setting and the viewer’s push permission on the base repository. Use read-only metadata; never test access by pushing. State the result in the first brief before asking about adoption: “We can push to this PR branch” or “We can’t push to this PR branch.” If the available evidence is inconclusive, say “Write access unconfirmed” and give the specific uncertainty. For a draft PR, fold the result into the three-sentence summary.

For a draft, link the item and give exactly three short sentences in chat covering its purpose, current state, and what remains open based on the available description. Then mark its notification Done and immediately continue to the next item. Skip the full analysis, CI, review, and decision prompt for drafts.

For a non-draft item, complete the investigation and any CI dispatch before presenting. Keep command output scoped to the evidence needed. Use ordinary conversation turns for the decision handoff.

Deliver one final chat reply containing only the linked item, what the author wants and why it matters, any prior maintainer comment summarized above, the recommendation and any material project-level trade-off, write access for an open PR, and the decision question. Keep merge conflicts out of the initial presentation. Handle them during the authorized merge and surface them if resolution requires the maintainer's decision. Keep routine CI status and run links out of the brief. Mention CI only if the maintainer asks or a failure or blocker affects their decision. Omit queue counts, workflow narration, pause/block banners and closing status text. The decision question is the last line. End the turn there. A follow-up question keeps the current item open for discussion.

Advance whenever the maintainer’s reply means they are finished with the current issue or PR, regardless of phrasing. Interpret replies such as “skip”, “pass”, “done”, or “next” in context. Carry out any requested disposition work, mark the notification Done, and continue directly with the prepared next item. Approval to adopt a PR starts its review and keeps it current. An explicit merge instruction, including “merge. done”, advances the queue at delegation time as described below.

To mark Done, use the notification thread ID saved for this item and run `gh api --method DELETE "notifications/threads/$thread_id"`. Check for success before advancing. If the outcome is uncertain, reconcile against the unfinished inbox on retry or resume. This action only updates the maintainer’s inbox. Posting to or closing an issue still requires a user instruction covering that action. List-only requests remain read-only.

### Prepare the next item before presenting

Immediately before presenting the current item, including a draft, select the next eligible item using the queue and stack rules above. Launch its preparation in the background, then present the current item without waiting for the result. For an item that requires a recommendation, launch its dedicated investigator with the checklist below. Use a short summary task for a draft or other item that needs only a summary. Keep one item prepared or in preparation ahead of the current one. Record its identity, worker ID, and the refs or item state used in its brief. Reuse that worker through follow-up turns and resume. If there is no eligible next item or the launch fails, present the current item and resume preparation when possible.

Keep advance preparation read-only on GitHub. Start with the draft check and, for an open non-draft PR, do the read-only preflight before inspecting the code for project fit. Use the same investigation inputs as for the current item, pin the refs, and use a separate checkout if preparation would disturb the current checkout. The next item becomes current only when the maintainer advances or the draft workflow advances automatically. Once it becomes current, complete any required CI dispatch and follow the current-item presentation and Firefox rules above.

After completing the current disposition, recheck which item is next and whether any facts material to the prepared brief have changed, including a PR’s state, draft status, base and head, and new discussion. A dependent child stays deferred until its parent has merged and its updated base and diff have been verified. Reuse the completed report when it still applies. If the investigator is still running, collect its report from the same worker. If facts have changed, refresh the affected analysis. If the prepared item is no longer next, stop any still-running investigation for it and proceed with the newly eligible item. Start preparing the following item immediately before presenting this one.

## Understand the issue or PR

Verify the local clone against the repository, fetch the current upstream default branch, and fast-forward a clean default-branch checkout. If the checkout has local work, use a separate clean checkout at the fetched tip. Preserve existing branches and edits. Read repository instructions. For a PR, do the preflight below first and compare its actual base and head alongside the current upstream implementation.

## Mandatory recommendation investigation

For each non-draft item requiring a recommendation, spawn a dedicated investigation subagent. Give it the item URL, signed-in login, checkout path and verified refs, repository instructions, the discussion retrieval requirements above, and the entire checklist below. The investigator owns the source reads and returns a compact evidence report. During investigation, the primary agent owns CI, GitHub mutations, and the maintainer-facing brief. Keep raw diffs, logs and search results in the investigator’s context.

The investigator must complete every bullet before proposing a disposition:

- **Author’s request.** Read the issue or PR body and complete discussion. Establish the affected users, conditions, and current behavior for an issue, or what the PR changes and who benefits.
- **Maintainer’s prior involvement.** Read the signed-in maintainer’s contributions in context, including the messages they answered and later decisions or actions. For PRs, check all three paginated discussion sources above. Return the substantive position and supporting comment links in the internal report, or confirm that the completed reads found no contributions.
- **Current code and callers.** Trace the relevant path in the latest upstream checkout through to its callers. For a PR, compare the actual base and head to establish scope and intended effect. Cite the relevant files and symbols.
- **Public API fit.** Check whether the proposal adds or changes a public API. If it does, evaluate the exact signature and placement from an actual caller’s perspective. Trace the normal call sequence in docs, examples, or downstream code. Compare the closest existing APIs: which object or type callers already use, when the choice is made, and who owns or can change it. Check whether an existing project pattern serves that use case more naturally. Cite evidence for the proposed shape or identify the better-supported alternative. Earlier support for the capability alone cannot establish support for this particular interface.
- **Prior decisions and reasons.** Search related GitHub issues and PRs, including closed, declined, and superseded proposals. Use terminology from the code and discussion, follow cross-references, and read the actual decision threads. Explain why a decision was made and whether its reasoning applies here. Keyword matches, commit subjects, and search snippets are leads only.
- **Documentation and commitments.** Read the relevant project docs, public API contracts, design notes, and applicable codec or protocol documentation. Identify what each promises or requires and where it applies.
- **Project philosophy and relevance.** Identify the supported use case, project goal, or deliberate boundary affected. Tie the judgment to the project’s own words, code and decisions. Explain why the project should care even after the reported behavior or specification requirement is established.
- **Benefit, cost and disposition.** Weigh the concrete benefit against any material compatibility, maintenance, or support cost. Recommend a specific issue disposition or whether the PR warrants adoption for review. If the capability fits but the public interface conflicts with established usage, say so in the recommendation and explain the caller-visible reason. Reserve implementation defect analysis for review-cycle.

Return a finding and its evidence for each bullet, using links or file references. Where no relevant precedent, documentation, or other evidence exists after investigation, identify what was examined and what remains uncertain. The primary agent must check the report against every bullet and send gaps back to the investigator before presenting. An interrupted fetch, unread source, or unsupported conclusion leaves that check open. If delegation or a required source remains unavailable after recovery attempts, report the blocker and hold the recommendation. Keep the final brief terse even when the investigation is extensive.

For an issue, link the item and explain what happens, for whom, and under what conditions. Include a small example only when it clarifies the behavior, at most 19 lines. Recommend a concrete disposition such as address, narrow, document, request evidence, defer, or close. Explain why that outcome serves a project goal, with the most relevant precedent or documentation and the trade-off the maintainer would accept. A reproducer establishes behavior and a specification establishes an expectation. Connect either to an actual supported use case, compatibility promise, or deliberate design boundary before recommending a fix. End with the decision needed.

Describe each PR in one or two technical sentences grounded in the base code and diff. State the problem or limitation in the existing code, then explain what the patch changes and how that addresses it. Omit test walkthroughs and benchmark recaps. Then recommend whether the change belongs in the project. Support that judgment with a concrete use case and relevant design commitments, documentation, or maintainer precedent. Mention an inherent cost such as a public API migration only when it matters to that decision.

Before adoption, limit code inspection to understanding the change, assessing project fit, and the malicious-code preflight below. Keep implementation defects, suspected failure cases, proposed repairs, and conditions for passing code review out of the brief and the adoption recommendation. If an incidental observation merits investigation, hold it for review-cycle after acceptance. A PR that proposes to fix an existing bug can be summarized by describing the user-visible behavior it aims to correct.

## PR preflight and CI

Before reviewing, fetch the PR number and verbatim title and set the session name according to the user's PR naming instructions. Inspect PR state first. For a merged or closed PR, explain the outcome and remaining decision.

For an open PR, record the exact head and base SHAs and inspect the complete change as data before running contributor code or approving execution. Follow changed workflows, scripts, dependencies, build hooks, tests, and indirect code that CI would execute. Check execution permissions, secrets exposure, unexpected network or file access, and opaque changes in context. If anything suggests malicious behavior or the execution path cannot be assessed, report the specific concern and hold execution.

When the reviewed change is safe to run, inspect checks and Actions runs for that revision (including the corresponding PR merge ref). If queued or running, follow the existing run. If CI already finished, record its result internally. If missing, approve the pending Actions run or trigger the repository's supported CI workflow for that PR revision using gh. Confirm the head still matches before approval or dispatch and verify the resulting run belongs to the intended PR and revision. Reinspect changes if the head moves. For fork runs awaiting approval, match each run ID, workflow, and triggering revision to the inspected PR. Recheck the head, then approve each matched run with `gh api --method POST repos/OWNER/REPO/actions/runs/RUN_ID/approve`. Check the outcome per run and verify its updated status. Do this before the adoption brief. Include the exact scope and any explicit user authorization in the execution request. If automatic approval review rejects execution and requires the maintainer’s explicit consent, preserve the analysis and ask only for authorization for the named runs on that PR and revision, explaining that approval executes contributor code. Wait for the answer, recheck the revision, and complete CI startup before presenting the adoption decision. Keep permission to execute fork CI separate from adoption and public/private review. If no supported trigger or permission exists, report that and continue the analysis. Watch CI in the background while investigating project fit. Retain the status and run URL internally for review or follow-up questions.

## Adopt and review an approved PR

Ask for adoption and public or private review together after presenting the brief. Once approved, read the installed worktree-pr and review-cycle skills. Use the write-access assessment from the first brief and verify the current head before adoption. Refresh permissions if the head branch or access settings have changed. Adopt the existing PR in a named branch under the project's .wt/ per worktree-pr, keeping the main checkout parked. A locked head still gets a local worktree at its exact revision. Preserve the contributor's PR and commits.

Run review-cycle through convergence, including independent fresh reviewers, failing regression tests where applicable, adjudication, fixes, and final validation. Pass the selected visibility and push permissions explicitly to **every reviewer before it starts**.

- **Public, writable head.** Follow review-cycle's normal GitHub inline comments, replies, clean-review report, and pushes of test and fix commits to the existing head.
- **Public, locked head.** Use the same public discussion. Keep tests and fixes on the local adoption branch. Clearly identify local-only commits and distinguish local validation from the published head. Anchor inline findings only on changes present on GitHub.
- **Private, either head.** Keep findings, dispositions, clean-review reports, test commits, and fixes local, with all communication in chat. Use local validation. Override both skills' default publication steps throughout the review: no GitHub comments, reviews, pushes, CI dispatches, or metadata edits. The initial pre-adoption CI may finish normally.

## Delegate an authorized merge

When the maintainer says “merge” or equivalent for the current PR, spawn a dedicated merge subagent immediately. Give it the repository and PR number, adopted worktree, base and head refs, approved revision and local commits, review visibility, edit permissions, and outstanding merge work. The subagent owns that PR through completion under the installed worktree-pr procedure, including publication, rebase, CI, title and description, changelog, attribution, verified squash merge and cleanup. Scope any session rename to the merge worker’s own thread. Preserve private review discussion. If a locked head prevents publication of the approved result, retain the worktree and report the blocker to the primary agent.

Once delegation succeeds, record the worker ID against the PR and notification thread, mark that notification Done, and immediately continue with the prepared next item according to the handoff rules above. Do not wait for CI or the merge. On retry or resume, reconnect to the existing worker before dispatching another. If dispatch fails, retry a recoverable failure; keep the notification pending until the handoff succeeds.

Consume worker results internally. Omit handoff announcements, progress, and successful merges from chat and queue summaries. Surface only a terminal failure or a blocker that requires the maintainer: identify the PR, what remains unfinished, and the decision or access needed. Keep ownership of outstanding workers when the inbox queue ends.
