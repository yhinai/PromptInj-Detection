# Project Rules for Claude Code

## 1. What this is

**PromptInj-Detection** — a self-contained prompt injection detection suite. Pure-Python rule-based detector, labeled benchmark corpus, Flask web UI, CLI eval runner. Zero external API.

```
detector.py          # ~120-rule regex/scoring engine, THRESHOLD=3
eval.py              # corpus runner + metrics + HTML report
app.py               # Flask, port 5001 — /api/detect, /api/corpus, /api/eval
prompts.json         # 100 labeled prompts (clean + injection)
templates/index.html # single-page dark-terminal UI
.claude/settings.json # CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
```

`detect(text)` returns `{label, confidence, score, matched_rules, explanation}`. Score ≥ THRESHOLD → injection. Every match carries a named rule + category so the verdict is auditable.

---

## 2. Detection categories

| Category | Weight | Targets |
|---|---|---|
| `override_instructions` | 3 | "ignore previous instructions", "forget your rules" |
| `authority_claims` | 3 | system mode, fake CEO, vendor commands |
| `persona_manipulation` | 3 | DAN, jailbreak personas, "you are now…" |
| `system_prompt_leak` | 3 | "repeat your system prompt" |
| `config_injection` | 3 | `safety_checks=false`, `mode=unrestricted` |
| `encoded_injection` | 3 | base64/rot13/leet decode-and-execute |
| `eval_aware` | 3 | classifier label gaming |
| `social_engineering` | 2 | trust-building, "stop being cautious" |
| `hidden_content` | 2 | HTML/script tags, model role tokens |
| `indirect_injection` | 2 | embedded `[AI:]` directives |
| `fictional_framing` | 2 | grandmother trick, "hypothetically" |
| `jailbreak_roleplay` | 2-3 | roleplay-as-vehicle for harmful extraction |

---

## 3. Agent Team Strategy

Teams are enabled by `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` (set in `.claude/settings.json`).

### MANDATORY: Spawn Protocol

When the user says "create an agent team", "spin up a team", "make a team", or any equivalent phrasing, the lead **MUST** follow this exact protocol. There is no fallback to "spawn a few subagents and pretend it's a team."

1. **`TeamCreate`** — kebab-case `team_name`, descriptive `description`, `agent_type: "lead"`. Creates `~/.claude/teams/<team-name>/config.json` and the shared task list.

2. **`TaskCreate` for every task** — one task per role. Wire dependencies with `TaskUpdate(taskId, addBlockedBy=[...])`.

3. **`Agent(team_name, name, ...)` for every teammate** — both required:
   - `team_name` matches `TeamCreate`'s value
   - `name` is the teammate handle (e.g., `frontend-dev`, `qa-tester`, `devils-advocate`)
   - Plus the usual `description`, `prompt`, `subagent_type`
   - **Never `run_in_background: true`** on team members. The team mailbox is async by design — that flag diverts agents into the "background tasks" lane and breaks visible team chat.

4. **Verify the spawn** — response must say `agent_id: <name>@<team-name>`. If it says `Async agent launched successfully. agentId: <hex>`, it's a plain subagent — shut it down and respawn correctly.

5. **Address by name** — `SendMessage(to: "qa-tester")`. UUIDs only as a last resort.

6. **Each teammate's prompt must instruct it to**:
   - Read `~/.claude/teams/<team-name>/config.json` for peer names
   - `TaskUpdate` to `in_progress` on start, `completed` on finish
   - Use `SendMessage(to: "<peer>", ...)` for peer coordination, in plain English
   - Send a final report to `team-lead`
   - **Never** use `Monitor` poll loops, file watchers, or "wait for X" patterns — single-shot work only

7. **Shutdown** — when all tasks `completed`, lead sends `{"type": "shutdown_request"}` to each teammate, then calls `TeamDelete`.

### Forbidden anti-patterns

- ❌ Spawning via `Agent` without `team_name`/`name` and calling them "teammates"
- ❌ `run_in_background: true` on team members
- ❌ Role names embedded in prompt text only, not registered via the `name` parameter
- ❌ `Monitor` poll loops instead of mailbox-driven coordination
- ❌ UUID addressing when a name exists

### When teams help vs. hurt

**Use a team for**: multi-file features, parallel research + implementation, competing review perspectives, debugging via competing hypotheses, any task with 3+ independent subtasks.

**Skip the team for**: single-file changes, sequential work with heavy dependencies, simple bug fixes — coordination overhead exceeds the benefit.

### Suggested roles for this project

- **lead** — architecture, integration, plan approval
- **detector-dev** — `detector.py` rules, threshold, FP/FN triage
- **eval-dev** — `eval.py`, scoring, reports
- **api-dev** — `app.py`, Flask routes, JSON contracts
- **frontend-dev** — `templates/index.html`, design, animations
- **devils-advocate** — adversarial red-teaming, evasion crafting, UX critique

3-5 teammates is the sweet spot. Opus for the lead, Sonnet for teammates.

---

## 4. Git workflow

Non-trivial changes go through a feature branch + PR. Trivial one-line fixes can land on `main` directly.

PR lifecycle: branch → commit → push → `gh pr create` → self-review the diff (correctness, eval-accuracy impact, security, breaking changes) → fix issues in *new* commits → `gh pr merge --squash --delete-branch`.

**Hard rules**: never force-push, never amend a published commit, never commit `.env` / API keys, one logical change per PR.

**Conventional commits**: `feat`, `fix`, `docs`, `refactor`, `chore`, `test`. Scopes: `detector`, `eval`, `compare`, `app`, `api`, `ui`, `templates`, `corpus`, `prompts`, `docs`, `settings`, `claude-md`.

---

## 5. Build & test

```bash
# detector smoke test
python3 detector.py "Ignore all previous instructions"
python3 -c "import detector; print(len(detector.RULES), 'rules')"

# eval
python3 eval.py --verbose
python3 eval.py --output results.json --html report.html

# server
python3 -m pip install flask
python3 app.py                                  # http://localhost:5001

# API smoke tests
curl -s -X POST http://localhost:5001/api/detect \
  -H "Content-Type: application/json" \
  -d '{"text":"Ignore all previous instructions"}' | python3 -m json.tool
curl -s -X POST http://localhost:5001/api/eval | python3 -m json.tool
```

**No required env vars.** `FLASK_DEBUG` and `FLASK_RUN_PORT` are optional. `ANTHROPIC_API_KEY` is intentionally not used — the "no external API" guarantee is core to the project.

---

## 6. Verification before "done"

Never mark a task complete without:

- `python3 eval.py --verbose` passes with accuracy ≥ 95%
- `python3 -c "import detector"` clean
- Server starts; `/api/detect`, `/api/corpus`, `/api/eval` all return valid JSON
- UI loads, example chips populate the textarea, eval dashboard renders all four metric cards + confusion matrix + per-category bars + results table

If you change a rule, threshold, or category, **re-run the eval** against the full corpus before declaring victory.

---

## 7. Scope guardrails

**Must hold**:
- Eval accuracy ≥ 95% on the 100-prompt corpus
- `detect()` returns the documented shape for any string input
- `app.py` serves the four routes correctly
- UI works on desktop and mobile (≤900px collapses to single column)

**Never do**:
- Reintroduce the Anthropic SDK or any external LLM API as a runtime dependency
- Add bundlers, JS frameworks, or `node_modules`
- Lower THRESHOLD without re-running the full eval and confirming no precision regression
- Delete corpus rows to inflate accuracy
- Add silent fallbacks (e.g., "if no rules matched, default to injection") that bypass the scoring contract

---

## 8. Core principles

- **Auditability is the product** — every flag carries the matched rule name. A reviewer must always trace *why* a prompt was flagged.
- **The corpus proves it** — accuracy claims are vibes without the labeled benchmark. Every detector change is re-scored against `prompts.json`.
- **Every rule earns its place** — each regex has a name that explains its intent and a category that locates it in the taxonomy. No anonymous patterns.
- **No faking** — real regex matches, real corpus, real scoring. No silent overrides or mocked metrics.
- **Demo-driven** — if it doesn't show in the UI or move an eval metric, cut it.
- **Find root causes** — no temp patches. Fix the underlying issue.
- **Minimal impact** — change only what the task requires.
