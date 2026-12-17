# ScholarLens local analysis workflow

**Figure caption.** (1) The interface sends a question, a parent study ID and selected row indices. (2) The harness validates the selection, profiles the data and retrieves candidate techniques. The Planner can seek clarification or justify a design for a query or reuse. (3) For a query, the Analyst declares inputs and operators. The harness executes them and records provenance. Reuse preserves verified rows and can derive a hierarchy from computed groups. The Visualization role writes JavaScript against the design contract. (4) Static checks and browser tests precede review. Failures can trigger up to two repairs within the run budget. (5) The user can inspect a saved study, compare versions and select marks for the next question. Replaying a saved linked query retests its code without a model call.

[SVG](scholarlens-option-a.svg) · [Vector PDF](scholarlens-option-a.pdf) · [300 dpi PNG](scholarlens-option-a.png) · [Offline HTML](scholarlens-option-a.html)

## Reading the figure

The highlighted third dot represents the zero-based row `annual[2]` in the rehearsal. The dots illustrate row identity only. `mark` binds a glyph to its table and index. `pick` returns one or more indices. For a follow-up query, selected records become a temporary table such as `picked_annual`. A stored parent ID identifies the version in which the indices are valid.

Dark rounded boxes are the four model roles. Outlined rectangles denote deterministic operations and folded corners identify data. Dashed paths are conditional. A failed preflight can return feedback to the generator before the Reviewer runs. A reuse request cannot silently change the SQL. The harness checks cancellation and budget limits at execution boundaries. Failed runs do not become successful history entries.

## Implementation references

| Stage | Implementation |
| --- | --- |
| Ask and select | [Workspace](../../src/main.tsx), [iframe bridge](../../src/Figure.tsx), [row validation](../../engine/data.py) |
| Understand | [DataProfiler](../../engine/vis/profile.py), [retrieval](../../engine/vis/retrieval.py), [Planner](../../engine/agents.py) |
| Compute and compose | [SQL](../../engine/data.py), [operator registry](../../engine/compute/), [visualization intermediate representation (VisIR)](../../engine/vis/ir.py) |
| Test and revise | [AST policy](../../scripts/js-policy.mjs), [preflight](../../scripts/preflight.mjs), [measurements](../../engine/verify/metrics/), [Reviewer and repair loop](../../engine/agents.py) |
| Inspect and follow up | [Version storage and replay](../../engine/server.py), [selection and export](../../engine/frame.py), [comparison](../../src/Review.tsx) |

## Reproduction

Use the project's active virtual environment, installed npm lockfile and local Chrome. Run `python -m pip install --only-binary=:all: -r requirements-figure.txt` to enable the two optional font tools. The application and its existing studies can run without them. Use `npm run test:figure` to write a proof under `.local/figure-qa` and `npm run figure` to regenerate the four visual files here. The editable [source](../../scripts/architecture.py) uses the project's locked Source Sans 3 Latin font and creates three renamed static instances under the [SIL Open Font License](../third-party.md). The [exporter](../../scripts/print.mjs) renders offline. The PDF is 7 by 4⅓ inches. The legacy [diagram](../architecture.svg) and [PDF](../architecture.pdf) remain available separately.
