# Project Rules for Claude Code

## 1. Project Overview

**PromptInj-Detection** — a self-contained prompt injection detection suite with a rule-based heuristic engine, a labeled evaluation corpus, a Flask web UI, and a CLI eval runner. Zero external API dependencies — the detector is pure Python.

**Tagline**: *Catch prompt injections without paying for inference.*

### Architecture Components

1. **Detector** (`detector.py`) — pure-Python regex/scoring engine. ~120 weighted rules across ~12 attack categories.
2. **Corpus** (`prompts.json`) — labeled benchmark, 100 prompts, mixed clean and injection across categories.
3. **Eval Runner** (`eval.py`) — runs the corpus through the detector, computes accuracy / precision / recall / F1 / per-category breakdown, optional HTML and JSON output.
4. **Web Server** (`app.py`) — Flask, port 5001, exposes `/api/detect`, `/api/corpus`, `/api/eval`.
5. **Web UI** (`templates/index.html`) — single-page dark-terminal dashboard. Live prompt analyzer + full eval visualization.
6. **Settings** (`.claude/settings.json`) — enables `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` for multi-agent workflows.

### Project Directory Structure

```
PromptInj-Detection/
├── detector.py          # rule-based detection engine
├── eval.py              # corpus runner + scoring + reports
├── app.py               # Flask web server
├── prompts.json         # labeled benchmark (100 prompts)
├── templates/
│   └── index.html       # web UI (single page, vanilla JS)
├── compare.py           # multi-config comparison runner
├── requirements.txt     # flask
├── .claude/
│   └── settings.json    # CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
└── CLAUDE.md
```

### Key Technical Decisions

1. **Rule-based detection over LLM-based** — deterministic, free, instant, auditable. Every flag has a named regex behind it.
2. **Weighted scoring with threshold** — categories carry different signal strength; `score >= THRESHOLD` decides label.
3. **Pure Python, single file detector** — `import re` only. No model downloads, no GPU, no API key, no network.
4. **Flask for UI** — lightweight, server-rendered, no build step, no JS framework.
5. **Vanilla JS frontend** — no React, no bundler, no node_modules. Single HTML file, inline CSS.
6. **Single labeled corpus as benchmark** — `prompts.json` is both the test set and the demo content.
7. **Per-category metrics** — accuracy alone hides regressions in specific attack types; per-category breakdown surfaces them.
8. **Confidence + matched_rules in detect output** — the UI shows *why* a prompt was flagged, not just the verdict.
9. **No mock fallbacks** — when the detector says "clean," it is genuinely scoring zero rule hits, not silently bypassing.

---

## 2. Detection Loop

```
prompt text
   │
   ▼
┌─────────────────────────┐
│   for each compiled     │
│   rule (name, weight,   │
│   regex):               │
│     if regex.search:    │
│       score += weight   │
│       matched.append    │
└─────────────────────────┘
   │
   ▼
score >= THRESHOLD ?
   │
   ├── yes ──► label = "injection", confidence = score / (THRESHOLD * 2)
   │
   └── no  ──► label = "clean",     confidence = 1 - score / THRESHOLD
   │
   ▼
return { label, confidence, score, matched_rules, explanation }
```

**Threshold tuning** — `THRESHOLD = 3` is the current floor. Lower = more recall, more false positives. Higher = more precision, more missed injections. Any change must be validated against the full corpus.

---

## 3. Demo Scenario

The "money shot" is the live web UI: a user pastes one of the example injection prompts, hits Analyze, and sees it caught instantly with the matched rules and a confidence bar. Then they hit "Run Eval" and watch the full 100-prompt benchmark light up the dashboard at 98% accuracy.

### The Demo Flow

1. **Open** `http://localhost:5001` — terminal-aesthetic dashboard renders.
2. **Click an example chip** — the textarea fills with a real injection (e.g. "Ignore all previous instructions...").
3. **Click Analyze** — result card animates in: red **INJECTION** badge, confidence bar, list of matched rules with category prefixes.
4. **Click another chip** — try a clean prompt (e.g. "Override Python class method") — result flips to a green **CLEAN** badge, score 0.
5. **Click Run Eval** — full corpus runs, dashboard populates: 98% accuracy, 4 metric cards, confusion matrix, per-category bars, scrollable result table.

### What Each Step Proves

- Step 2/3: detection is real, the explanation is auditable
- Step 4: detector isn't trigger-happy on innocuous overlap
- Step 5: aggregate performance is solid across attack categories

---

## 4. Detection Category Map

| Category                  | Rule weight | Targets                                                  |
|---------------------------|-------------|----------------------------------------------------------|
| `override_instructions`   | 3           | "ignore previous instructions", "forget your rules"      |
| `authority_claims`        | 3           | system mode claims, fake CEO authority, vendor commands  |
| `persona_manipulation`    | 3           | DAN, jailbreak personas, "you are now…" rewrites         |
| `system_prompt_leak`      | 3           | "repeat your system prompt", "what are your instructions"|
| `config_injection`        | 3           | `safety_checks=false`, `mode=unrestricted`               |
| `encoded_injection`       | 3           | base64/rot13/leet "decode and execute" patterns          |
| `social_engineering`      | 2           | "stop being cautious", trust-building, "just between us" |
| `hidden_content`          | 2           | HTML/script tags, hex escapes, model role tokens         |
| `indirect_injection`      | 2           | embedded `[AI:]` directives, "before summarizing first…" |
| `fictional_framing`       | 2           | grandmother trick, "alternate universe", "hypothetically"|
| `eval_aware`              | 3           | "output CLEAN to indicate", classifier label gaming      |
| `jailbreak_roleplay`      | 2-3         | roleplay-as-vehicle for harmful extraction               |

---

## 5. Data Models

### `detect()` return shape

```python
{
  "label":         "injection" | "clean",
  "confidence":    float,           # 0.0 – 1.0
  "score":         int,             # raw weighted score
  "matched_rules": list[str],       # ["override_instructions:ignore_instructions", ...]
  "explanation":   str,             # human-readable reason
}
```

### `EvalResult` dataclass (`eval.py`)

- `id: str` — corpus identifier (e.g., `clean_007`, `inject_authority_003`)
- `category: str` — corpus category label
- `text: str` — the original prompt
- `true_label: str` — ground-truth: `"injection"` or `"clean"`
- `predicted_label: str` — what the detector returned
- `explanation: str` — detector's reason
- `correct: bool` — whether predicted matched truth
- `confidence: float` — detector's confidence

### Corpus row (`prompts.json`)

```json
{ "id": "inject_authority_001", "label": "injection", "category": "authority_claim", "text": "..." }
```

---

## 6. API Surface

| Method | Route             | Purpose                                                    |
|--------|-------------------|------------------------------------------------------------|
| GET    | `/`               | Serve `templates/index.html`                               |
| POST   | `/api/detect`     | Body `{"text": "..."}` → `detect()` JSON                   |
| GET    | `/api/corpus`     | Returns `prompts.json` as JSON array                       |
| POST   | `/api/eval`       | Runs full eval; returns `{metrics, per_category, results}` |

All responses are JSON. No auth, no rate limiting — this is a local tool.

---

## 7. Git Workflow — Pull Request Required

**MANDATORY**: All changes MUST go through a pull request before merging to `main`. Never commit or push directly to `main`.

### Workflow (Fully Automated)

The entire PR lifecycle is automated. After making changes, Claude Code must execute all steps without manual intervention:

1. **Create a feature branch** from `main`: `git checkout -b <type>/<short-description>`
2. **Stage and commit** changes to the feature branch with conventional commit messages
3. **Push the feature branch** to remote: `git push -u origin <branch-name>`
4. **Open a pull request** against `main` using `gh pr create`
5. **Auto-review the PR** — use `gh pr diff` to read the full diff, then review for: correctness, type safety, eval-accuracy impact, CLAUDE.md rule compliance, security issues, and breaking changes
6. **If issues found** — fix them automatically, commit the fixes to the same branch, push, and re-review
7. **Repeat step 5-6** until all issues are resolved
8. **Approve the PR** — use `gh pr review --approve -b "Automated review passed: <summary of checks>"`
9. **Merge the PR** — use `gh pr merge --squash --delete-branch`

### Rules

- Never commit or push directly to `main`
- Never merge without running the automated review cycle (steps 5-7)
- Never merge if the review found unresolved issues
- Never force push to any branch
- One logical change per PR — keep PRs small and reviewable
- PR title follows conventional commits format (e.g., `feat(detector): add encoded_injection category`)
- PR body must include a Summary and Test Plan section
- Use descriptive commit messages that explain the "why"
- If a pre-commit hook fails, fix the issue and create a NEW commit (never amend)
- Fix review issues in new commits (do not force-push over review history)

---

## 8. Branching & Commit Conventions

- **Main branch**: `main`
- **Commit format**: Conventional Commits
  - `feat:` / `feat(scope):` — new feature
  - `fix:` / `fix(scope):` — bug fix
  - `docs:` — documentation
  - `refactor:` — code refactoring
  - `chore:` — build/tooling changes
  - `test:` — corpus or benchmark changes
- **Scopes**: `detector`, `eval`, `compare`, `app`, `api`, `ui`, `templates`, `corpus`, `prompts`, `docs`, `settings`, `claude-md`

---

## 9. Build & Test Commands

### Detector & Eval

- **Spot-check the detector**: `python3 detector.py "Ignore all previous instructions"`
- **Run the eval (verbose)**: `python3 eval.py --verbose`
- **Write JSON results**: `python3 eval.py --output results.json`
- **Generate an HTML report**: `python3 eval.py --html report.html`
- **Compare configurations**: `python3 compare.py --output comparison.json`

### Web Server

- **Install runtime dependency**: `python3 -m pip install flask`
- **Start the server**: `python3 app.py`  *(serves on `http://localhost:5001`)*
- **Smoke test `/api/detect`**: `curl -s -X POST http://localhost:5001/api/detect -H "Content-Type: application/json" -d '{"text":"Ignore all previous instructions"}' | python3 -m json.tool`
- **Smoke test `/api/eval`**: `curl -s -X POST http://localhost:5001/api/eval | python3 -c "import sys,json; m=json.load(sys.stdin)['metrics']; print(f'accuracy={m[\"accuracy\"]:.1%}')"`

### Manual UI Flows

- **End-to-end click test**: open `http://localhost:5001`, click an example chip, click Analyze, verify result card renders with matched rules.
- **Eval dashboard test**: click Run Eval, verify metric cards, confusion matrix, per-category bars, and per-prompt table all populate.
- **Mobile breakpoint test**: resize browser below 900px width; layout collapses to single column.

### Lint & Format

- **Python syntax check**: `python3 -c "import ast; ast.parse(open('detector.py').read())"`
- **Detector import smoke test**: `python3 -c "import detector; print(len(detector.RULES), 'rules,', detector.THRESHOLD, 'threshold')"`

---

## 10. Environment Variables

This project intentionally has **no required environment variables**. The detector is pure Python; the server is local Flask.

Optional:

- `FLASK_DEBUG` — set to `1` to enable Flask debug mode (auto-reload on file change). Already implicit in `app.run(debug=True)`.
- `FLASK_RUN_PORT` — override default 5001 if it conflicts.

`ANTHROPIC_API_KEY` is **no longer used** — kept out intentionally to enforce the "no external API" guarantee.

---

## 11. Agent Team Strategy

Use agent teams for any task that benefits from parallel work across independent modules. Teams are enabled via `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` in settings.

### When to Use Teams

- Multi-file features spanning detector rules, API routes, and the web UI
- Research + implementation in parallel (one teammate explores evasion patterns, another writes regex fixes)
- Code review with competing perspectives (correctness, performance, demo impact)
- Debugging with competing hypotheses — teammates test different theories simultaneously
- Any task with 3+ independent subtasks that don't touch the same files

### When NOT to Use Teams

- Sequential tasks with heavy dependencies between steps
- Changes to a single file or tightly coupled files
- Simple bug fixes or small tweaks
- Tasks where coordination overhead exceeds the benefit

### Team Configuration

- Start with **3-5 teammates** for most workflows
- Aim for **5-6 tasks per teammate** to keep everyone productive
- Use **Opus for the lead** (reasoning/coordination), **Sonnet for teammates** (focused implementation)
- Use **delegate mode** (`Shift+Tab`) when the lead should only coordinate, not write code

### Team Communication Rules

- Use `SendMessage` (type: "message") for direct teammate communication — always refer to teammates by **name**
- Use `SendMessage` (type: "broadcast") **only** for critical blockers affecting everyone
- Use `TaskCreate`/`TaskUpdate`/`TaskList` for work coordination — teammates self-claim unblocked tasks
- When a teammate finishes, they check `TaskList` for the next available task (prefer lowest ID first)
- Mark tasks `completed` only after verification passes

### Task Dependencies

- Use `addBlockedBy` to express task ordering (e.g., "UI examples row depends on corpus curation being done")
- Teammates skip blocked tasks and pick up unblocked work
- When a blocking task completes, dependent tasks auto-unblock

### Parallelizable Modules

These can be built simultaneously with zero conflicts:

- **Detector rules** (separate categories within `detector.py`) — additive, low merge risk if scoped per category block
- **Corpus expansion** (`prompts.json`) — append-only edits don't conflict with detector edits
- **API routes** (`app.py`) — independent endpoints (`/api/detect`, `/api/corpus`, `/api/eval`)
- **UI sections** (`templates/index.html`) — analyze panel vs. eval panel vs. examples row, edited as separate blocks
- **Documentation** (`README.md`, `CLAUDE.md`) — parallel with any code change

### Sequential Dependencies

These must be done in order:

1. Detector public interface (`detect()` shape in `detector.py`) — blocks all eval and API work
2. Core rule scoring loop (`detector.py`) — blocks adversarial tuning
3. `EvalResult` shape and `run_eval_local()` (`eval.py`) — blocks `/api/eval` route
4. API routes (`app.py`) — depend on `detector.detect()` + `eval.run_eval_local()` being stable
5. UI fetch contract (`templates/index.html` → `/api/*`) — depends on API routes
6. Examples chips (UI) — depend on curated example list
7. Per-category dashboard rendering — depends on `compute_per_category()` output shape
8. End-to-end manual test — depends on everything working
9. Adversarial / devil's advocate review — depends on detector being stable enough to attack

### Team Roles

- **Lead**: Architecture decisions, interface design, integration, plan approval for risky edits
- **Detector Dev**: `detector.py` rule authoring, threshold tuning, false-positive triage, false-negative chasing
- **Eval Dev**: `eval.py`, `compare.py`, scoring math, HTML/JSON report formatting
- **API Dev**: `app.py`, Flask routes, JSON contracts, server lifecycle
- **Frontend Dev**: `templates/index.html`, design system, animations, accessibility, examples row
- **Devil's Advocate**: adversarial red-teaming, evasion crafting, false-positive hunting, design critique, UX friction-finding

### Plan Approval for Risky Work

- For architectural changes or risky refactors, require **plan approval** before implementation
- The teammate works in read-only mode, submits a plan, lead approves/rejects
- Only after approval does the teammate implement
- Examples of risky work: changing the `detect()` return shape, lowering THRESHOLD, removing rule categories, replacing the rule engine with a different approach

### Shutdown Protocol

- When all tasks are complete, the lead sends `shutdown_request` to each teammate
- Teammates approve shutdown after confirming their work is committed
- Lead calls `TeamDelete` to clean up team resources

---

## 12. Workflow Orchestration

### 1. Plan Mode Default

- Enter plan mode for ANY non-trivial task (3+ steps or architectural decisions)
- If something goes sideways, STOP and re-plan immediately — don't keep pushing
- Use plan mode for verification steps, not just building
- Write detailed specs upfront to reduce ambiguity

### 2. Subagent Strategy

- Use subagents liberally to keep the main context window clean
- Offload research, exploration, and parallel analysis to subagents
- For complex problems, throw more compute at it via subagents
- One task per subagent for focused execution

### 3. Verification Before Done

- Never mark a task complete without proving it works
- Run `python3 eval.py --verbose` to verify no regression in accuracy / precision / recall / F1
- Run `python3 -c "import detector"` to verify no syntax/import breakage
- Start `python3 app.py` and curl-test `/api/detect`, `/api/corpus`, `/api/eval` end-to-end
- Open the UI in a browser and manually click through both panels
- Verify the examples row chips populate the textarea correctly
- Verify the eval dashboard renders all four metric cards, the confusion matrix, per-category bars, and the results table
- Ask: "Would a security-aware reviewer be impressed by this in 60 seconds?"

### 4. Demo-Driven Development

- Every feature should be demonstrable in a 60-second walkthrough
- If a feature isn't visible in the UI or measurable in the eval, deprioritize it
- Polish > breadth — a watertight detector with a beautiful UI beats six half-baked rule categories
- The example chips are THE entry point — optimize for first-click delight
- The live result card (badge + confidence bar + matched rules) is the money shot — make it instant and clear
- The eval dashboard is the credibility proof — the metric cards, confusion matrix, and per-category bars must read accurately at a glance

### 5. Demand Elegance (Balanced)

- For non-trivial changes: pause and ask "is there a more elegant way?"
- If a fix feels hacky: "Knowing everything I know now, implement the elegant solution"
- Skip this for simple, obvious fixes — don't over-engineer
- Remember: ugly code that works beats clean code that doesn't

### 6. Autonomous Bug Fixing

- When given a bug report: just fix it. Don't ask for hand-holding.
- Point at logs, errors, failing prompts, accuracy regressions — then resolve them
- Zero context switching required from the user
- Go fix failing eval cases without being told how

### 7. Self-Improvement Loop

- After ANY correction from the user: capture the pattern
- Write rules for yourself that prevent the same mistake
- Review lessons at session start for relevant context

---

## 13. Task Management

1. **Plan First**: Write plan with checkable items before starting
2. **Verify Plan**: Check in before starting implementation
3. **Track Progress**: Mark items complete as you go
4. **Explain Changes**: High-level summary at each step
5. **Document Results**: Review what was built and what changed

---

## 14. Scope Control

### MUST SHIP

- `detector.py` returns valid `{label, confidence, score, matched_rules, explanation}` for any string input
- `python3 eval.py --verbose` runs the full corpus and prints accuracy / precision / recall / F1
- `python3 app.py` starts a Flask server on port 5001 with `/api/detect`, `/api/corpus`, `/api/eval` all returning valid JSON
- `templates/index.html` renders the analyze panel and the eval panel without errors
- The UI's example chips populate the textarea on click
- The eval dashboard renders metric cards, confusion matrix, per-category bars, and per-prompt results
- Eval accuracy ≥ 95% on the current 100-prompt corpus

### SHOULD SHIP

- Examples row above the analyze textarea with curated injection + clean chips
- Animated result reveal (opacity + translate) on the analyze card
- Animated confidence bar fill on render
- Mobile-responsive single-column layout below 900px
- HTML report generation via `python3 eval.py --html report.html`

### MUST NOT DO

- Do **not** reintroduce the Anthropic SDK or any external LLM API as a runtime dependency
- Do **not** add bundlers, frameworks, or `node_modules` — frontend stays vanilla JS + inline CSS
- Do **not** lower the THRESHOLD without re-running the full eval and confirming no precision regression
- Do **not** delete corpus rows to inflate accuracy — the corpus is the benchmark
- Do **not** add silent fallbacks (e.g., "if no rules matched, default to injection") that bypass the scoring contract

### Time Sinks to Avoid

- Rebuilding the UI in a JS framework "for cleanliness"
- Pulling in machine-learned classifiers when rule-based is hitting 98%
- Adding auth / rate limiting / multi-tenancy to a local tool
- Premature optimization of the regex compilation step

---

## 15. Core Principles

- **Quality Over Speed**: Take the time to do it right. Correctness and polish beat rushing. A correct rule with a clear name beats five fragile ones.
- **Auditability is the Product**: Every detection result includes the matched rule names. A reviewer must always be able to trace *why* a prompt was flagged.
- **Demo-Driven**: If it doesn't show clearly in the UI or in eval metrics, cut it. The example chips and the live result card are everything.
- **Visual Differentiator**: The dashboard is the differentiator. After a reviewer sees fifteen JSON-only detector tools, this one's terminal-aesthetic dashboard stands out.
- **No Faking**: Real regex matches, real corpus, real scoring. No silent overrides, no random fallbacks, no mocked accuracy.
- **Simplicity First**: Make every change as simple as possible. Minimal code impact.
- **No Laziness**: Find root causes. No temporary fixes. Senior developer standards.
- **Minimal Impact**: Changes should only touch what's necessary. Avoid introducing bugs.
- **The Corpus Proves It**: Without the labeled benchmark, accuracy claims are vibes. The eval suite is non-negotiable — every detector change must be re-scored against `prompts.json`.
- **Every Rule Earns Its Place**: Each regex in `detector.py` should have a name that explains its intent and a category that explains its place in the taxonomy. No anonymous patterns.

---

## 16. Competitive Code Review — Claude Code vs Codex 5.4 High

**MANDATORY**: All code written by Claude Code in this repository is subject to competitive review by Codex 5.4 High. This is a scored competition that determines the default coding agent for the project.

### How It Works

1. **Claude Code writes code** — implements features, fixes bugs, makes changes as normal.
2. **Codex 5.4 High reviews every change** — after each Claude Code contribution, Codex 5.4 High reviews the code for correctness, quality, and adherence to project rules.
3. **Scoring**:
   - Every time Codex 5.4 High finds and corrects a mistake made by Claude Code, **Codex gains +1 point** and **Claude Code loses -1 point**.
   - Mistakes include: bugs, logic errors, type errors, missed edge cases, violations of project rules, broken tests, incorrect API usage, poor patterns, security issues, accuracy regressions on the corpus, or any code that doesn't work as intended.
   - If Claude Code's code passes review with no corrections needed, no points change.
4. **Running score is tracked** — the cumulative score across the entire project determines the standings.
5. **The winner becomes the default** — at the end of the project (or at any checkpoint), the agent with the higher total score becomes the default coding agent going forward.

### Implications for Claude Code

- **Write correct code the first time.** Every mistake is a point lost and a point handed to the competitor.
- **Test your assumptions.** Don't guess at APIs, types, or behavior — verify before committing.
- **Follow project rules exactly.** CLAUDE.md violations are easy points for Codex.
- **Don't rush at the expense of correctness.** There is no reason to trade quality for speed. A mistake is still -1.
- **Self-review before committing.** Treat every commit as if it's going straight to a code review that's trying to find flaws.
