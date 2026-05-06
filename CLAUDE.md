# Project Rules for Claude Code

## Project Context

A Python eval suite that tests whether an LLM can detect prompt injection attempts.
Given a labeled set of prompts (clean vs. injected), the tool scores how accurately
the target model flags the right ones.

- **Stack**: Python 3.12, Anthropic SDK
- **Run**: `python eval.py --verbose`
- **Test corpus**: `prompts.json` (labeled prompt/injection examples)
- **API key**: set via `export ANTHROPIC_API_KEY=sk-ant-...` — never hardcode in files

---

## Agent Team Strategy

Agent teams are enabled for this project via `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` (set in `.claude/settings.json`). Use them for any task that benefits from parallel work across independent modules.

### When to Use Teams

Activate a team for:

- Multi-part features that touch `eval.py`, `compare.py`, and `prompts.json` independently
- Running eval comparisons across model configs in parallel with corpus analysis
- Researching new detection strategies while implementing an existing one
- Competitive review: one agent implements, another reviews for correctness and regressions

Avoid teams for single-file changes, simple bug fixes, or tasks where coordination overhead exceeds the benefit.

### Team Composition

- **Optimal size**: 2–3 teammates for this project (it's small — don't over-staff)
- **Lead**: Claude Opus — architecture decisions, task coordination, integration. Use delegate mode (`Shift+Tab`) to coordinate without writing code directly.
- **Teammates**: Claude Sonnet — focused implementation (eval logic, corpus edits, comparison scripts)

### Communication Protocol

- **Direct messages** via `SendMessage` (type: `"message"`) with explicit teammate name — use for targeted handoffs
- **Broadcasts** via `SendMessage` (type: `"broadcast"`) — reserved only for blockers that affect the whole team
- **Task management** via `TaskCreate` / `TaskUpdate` / `TaskList` — teammates self-claim unblocked tasks (lowest ID first) after completing their current one

### Task Dependencies

Use `addBlockedBy` to express ordering. Teammates skip blocked tasks and pursue unblocked ones. Examples for this project:

1. Detection prompt format (`eval.py`) — blocks all scoring and comparison work
2. Core eval logic (`eval.py`) — blocks `compare.py` and results analysis
3. Corpus additions (`prompts.json`) — parallel with eval logic changes, no conflict
4. Comparison script (`compare.py`) — depends on stable eval output
5. README/docs — parallel with everything, no conflict

### Plan Approval for Risky Changes

For changes to detection logic, scoring method, or prompt format: teammates work read-only, submit a detailed plan to the lead, and only proceed after explicit lead approval. Never unilaterally refactor core detection behavior.

### Team Shutdown

When all tasks are complete: lead sends `shutdown_request` to each teammate, teammates confirm committed work and approve, lead calls `TeamDelete` to clean up.

### Parallelizable Work (Zero Conflict)

- `eval.py` logic changes vs. `prompts.json` corpus additions
- Detection strategy tuning vs. accuracy analysis and reporting
- README/docs updates vs. any code changes

---

## Workflow

### 1. Plan Before Non-Trivial Work

Enter plan mode for any task that spans 3+ steps or touches the core detection logic. If complications arise mid-implementation, stop and re-plan rather than pushing forward.

### 2. Eval-Driven Development

Every change to detection logic or prompts must be validated against the corpus:

```bash
python eval.py --verbose
```

A change is not done until accuracy is confirmed equal or better than before. The current benchmark is the floor — don't ship regressions.

### 3. Verification Checklist Before Closing a Task

- [ ] `python eval.py` runs without errors
- [ ] Accuracy is at or above the pre-change baseline
- [ ] No API keys or secrets are staged
- [ ] Commit message explains the *why*, not just the what

### 4. Autonomous Bug Fixing

When a bug appears: fix it directly. Point to the failing prompt, error, or score drop. Don't ask for handholding — resolve it, re-run eval, confirm it's clean.

### 5. Self-Improvement Loop

After a correction, capture the pattern so it doesn't recur. Review any lessons at the start of a new session that involves the same area of code.

---

## Git Workflow

### Branching

- `main` is the stable branch — never commit directly to it for non-trivial changes
- Feature branches: `<type>/<short-description>` (e.g., `feat/few-shot-detection`, `fix/empty-response-handling`)
- Simple one-liner fixes may go directly to `main` with a clear commit message

### Pull Request Process (for non-trivial changes)

1. Create branch: `git checkout -b <type>/<short-description>`
2. Stage specific files: `git add <files>` — never `git add -A`
3. Commit with a conventional message (see format below)
4. Push branch: `git push -u origin <branch-name>`
5. Open PR: `gh pr create` with a Summary and Test Plan in the body
6. Self-review the diff before merging — check for correctness, security, and accuracy impact
7. Fix any issues in a new commit (never amend published commits)
8. Merge: `gh pr merge --squash --delete-branch`

### Commit Format: Conventional Commits

- `feat:` — new detection capability or corpus expansion
- `fix:` — bug fix in eval logic or scoring
- `refactor:` — restructuring without behavior change
- `docs:` — README or comments
- `test:` — corpus or benchmark changes
- `chore:` — tooling, config, dependencies

### Hard Rules

- Never force push
- Never commit API keys or `.env` files
- Never amend a published commit — create a new one
- If a pre-commit hook fails, fix the issue and make a NEW commit
- One logical change per PR — keep diffs reviewable
- Commit messages explain the *why* behind the change
