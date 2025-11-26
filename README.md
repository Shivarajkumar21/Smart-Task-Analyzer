# Smart Task Analyzer

Smart Task Analyzer is a mini-application built for the **Singularium Software Development Intern** assignment. It ingests a list of tasks, scores them by multiple factors (urgency, importance, effort, dependency impact), and surfaces the top work items alongside plain-English explanations. The solution includes a Django REST backend, vanilla HTML/CSS/JS frontend, and unit tests dedicated to the scoring engine. [[Assignment Brief](file://Singularium_Internship_Assignment_2025.pdf)]

---

## 1. Setup Instructions

### Prerequisites
- Python 3.11 (or ≥ 3.8)
- Node is *not* required (frontend is plain HTML/JS)

### Installation
```bash
git clone <your-fork-url> smart-task-analyzer
cd smart-task-analyzer
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Visit `http://127.0.0.1:8000/` to open the dashboard. The frontend ships a sample dataset button to play with immediately. Unit tests can be executed via `python manage.py test`.

---

## 2. Algorithm Explanation (≈ 360 words)

The scoring engine treats prioritization as a weighted blend of four signals: **urgency**, **importance**, **effort**, and **dependency impact**. Each incoming payload is first normalized into a `TaskData` dataclass, validated for unique IDs, and checked for consistent dependencies. A depth-first search detects circular references so that the analyzer never perpetuates impossible execution orders—a hard failure is returned if a loop (e.g., `A -> B -> A`) appears.

**Urgency** measures time-to-deadline in days relative to “today” (timezone aware). Planned tasks decay gradually: items due within two days notch ~1.0, those beyond 30 days drop to ~0.35, and overdue items receive an urgency boost above 1.0 (capped at 1.5) so regressions bubble up.

To respect real-world calendars, weekend deadlines are rolled to the next weekday and urgency calculations operate on business days. A task due on Saturday while today is Friday, for example, is treated as due Monday so teams aren’t penalized for non-working time.

**Importance** is user-supplied on a 1–10 scale and normalized to `[0, 1]`. Because it directly encodes stakeholder impact, most strategies weight it highly.

**Effort** rewards quick wins. Task hours are normalized across the batch (task-hours / max-hours), inverted (`1 - normalized`) and rounded. The more lightweight a task is compared to its peers, the higher its effort component.

**Dependencies** evaluate how many other tasks a given task unblocks. A reverse adjacency map counts direct and transitive dependents. The value is normalized within the batch so the most blocking task receives full weight, while isolated tasks receive zero. Tasks that unblock the most work see their scores amplified, satisfying the “tasks that block others should rank higher” requirement.

Each strategy (smart balance, fastest wins, high impact, deadline driven) defines default weights for the four signals. Optional `preferences` let users tweak weights further; after overriding, weights are normalized to sum to 1.0, preventing accidental skew.

For every task, the engine multiplies each normalized signal by its weight, sums the components, rescales to a 0–100 score, and records a short explanation string combining due-date wording, effort summary, dependency impact, and the strategy used. The result list is sorted descending, persisted with an `analysis_id`, and exposed to both endpoints (`analyze` and `suggest`). Because the algorithm operates on normalized vectors per request, it gracefully handles varying input sizes while remaining deterministic and explainable.

---

## 3. API Overview

| Endpoint | Method | Description |
| --- | --- | --- |
| `/api/persisted-tasks/` | GET/POST | Manage the SQLite-backed task backlog. |
| `/api/persisted-tasks/<id>/` | PATCH/DELETE | Update or remove an individual persisted task. |
| `/api/tasks/analyze/` | POST | Accepts `{strategy, preferences?, tasks:[...]}` and returns the sorted list with scores + explanations. |
| `/api/tasks/suggest/` | GET | Returns the top three tasks from the latest (or `analysis_id`-filtered) run. |
| `/api/tasks/feedback/` | POST | Stores “helpful / not helpful” votes for a task and adapts scoring weights. |

Both endpoints return JSON and surface validation errors (missing IDs, invalid dependencies, empty payloads). Suggestions also support filtering by strategy to compare outcomes.

---

## 4. Frontend Walkthrough

- **Persistent backlog manager**: add tasks via form, bulk-paste JSON, or load curated samples. Every task is written to SQLite immediately so refreshes or new browser sessions keep the backlog intact. Bulk operations and a “Delete All” action simplify resets.
- **Strategy toggle**: dropdown for “Smart Balance”, “Fastest Wins”, “High Impact”, and “Deadline Driven” that maps 1‑to‑1 with backend strategies.
- **Analyze tasks**: sends payload to `/api/tasks/analyze/`, stores `analysis_id`, and renders result cards with color-coded chips (High/Medium/Quick win) plus explanations.
- **Top 3 suggestions**: fetches `/api/tasks/suggest/` for the latest snapshot and reuses the same renderer.
- **Dependency graph view**: visualizes the current backlog as cards that show upstream/downstream relationships while automatically flagging cycles in red.
- **Eisenhower matrix**: a responsive 2×2 grid (Urgent vs Important) that bins tasks into Do/Schedule/Delegate/Defer quadrants.
- **Learning actions**: every recommendation card now shows signal contributions and “Helpful/Not helpful” buttons that feed the adaptive weighting system.
- **Executive insights bar**: hero statistics (total tasks, urgent/overdue count, average importance, quick wins) recalculate whenever the backlog changes, presenting a dashboard-ready overview.
- **UX affordances**: responsive grid layout, richer empty states, analysis metadata (“Last run” timestamp), loading/status messaging, and refined professional styling inspired by design systems.

---

## 5. Design Decisions

1. **Dataclass scoring core**: Encapsulating task data in `TaskData` makes the scoring service agnostic to Django, improving testability and clarity.
2. **Persisted analysis snapshots**: Storing results in `TaskRecord` (with UUID `analysis_id`) allows the suggest endpoint to serve historical runs and future extensions (e.g., learning feedback).
3. **Strategy profiles + overrides**: Four defaults cover the brief’s scenarios. User-supplied `preferences` enable experimentation without changing code, striking a balance between guidance and flexibility.
4. **Plain frontend stack**: Requirements emphasized algorithm/critical thinking over frontend frameworks, so vanilla JS kept the solution lightweight yet fully functional.
5. **Human-readable explanations**: Each result surfaces reasoning in English (“Due in 2 days”, “Blocks 40% of workflow”), helping stakeholders trust the score.

---

## 6. Time Breakdown

| Work Item | Duration |
| --- | --- |
| Requirement reading & planning | 35 min |
| Backend scaffolding (Django + DRF) | 30 min |
| Scoring algorithm design & implementation | 70 min |
| API endpoints & persistence | 35 min |
| Frontend UI + interactions | 60 min |
| Testing & polishing (unit tests, UX tweaks) | 25 min |

Total ≈ **4 hours 15 minutes**.

---

## 7. Bonus Challenges

- ✓ **Dependency graph visualization** with automatic cycle detection in the UI.
- ✓ **Date intelligence**: urgency logic rolls weekend deadlines to the next business day and counts only weekdays.
- ✓ **Eisenhower matrix**: 2D Urgent vs Important grid with quadrant colors and responsive layout.
- ✓ **Learning system**: thumbs-up/down feedback tunes the scoring weights in real time and persists via the new `UserPreference` table.
- ✓ **Unit tests for scoring & learning**: `tests/test_scoring.py` now covers algorithm heuristics plus preference adjustment behaviour.

---

## 8. Future Improvements

1. **Configurable calendars**: integrate business calendars to discount weekends/holidays in urgency calculations.
2. **Visual polish**: animate the dependency graph/matrix axes and surface tooltips for signal pills.
3. **Preference presets per persona**: saved weighting profiles for “Engineering Lead”, “Product Manager”, etc.
4. **Feedback analytics**: dashboard that summarizes helpful/unhelpful rates and inferred user priorities.
5. **API authentication & persistence**: add auth + multi-user preference scopes if required.

---

## 9. Testing

Run `python manage.py test` to execute the scoring suite (`PriorityScoringTests`). Each test isolates a core requirement:
- Overdue tasks outrank future tasks under `smart_balance`.
- `fastest_wins` prefers lower effort when other signals tie.
- Circular dependency detection prevents invalid graphs.
- Adaptive weighting responds to “helpful / not helpful” feedback.

These tests act as guardrails while iterating on scoring heuristics.

---

## 10. Repository Hygiene

- Dependencies captured in `requirements.txt`.
- `.venv/` excluded from version control; rely on virtual environments per contributor.
- Meaningful commits recommended (e.g., `feat: add scoring service`, `feat: build frontend dashboard`, `test: cover dependency cycles`).

Happy prioritizing! 🎯

