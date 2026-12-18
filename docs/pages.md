# Using the public file explorer

[File agents](https://xinnylll.github.io/ScholarLens/#live) has a private model service. Anyone can preview what fields would be shared, use **On device**, or interact with [three saved file analyses](file-agents.md). No code is needed for those activities.

[Open the file explorer](https://xinnylll.github.io/ScholarLens/#files) directly. The [main entry](https://xinnylll.github.io/ScholarLens/) opens a recorded multi-agent session. Choose **无 key 离线演示** or **Offline file demo** to start the independent rule-based analysis. The first file visit downloads about 14 MiB of program files. The page can start reading a table as soon as the engine is ready. No local setup, access code, API key or model credits are needed for this route.

1. Leave the question blank for automatic analysis, or enter a question with field names and a calculation. Choose a file or drop it onto the page. Choose a visible sheet or JSON array if asked. A CSV or TSV should have a header row. Save formula results in Excel before opening a workbook.
2. Read **Result**, **Why this figure?** and any notes. Check the calculation, types and missing values with **Edit analysis**. The browser uses deterministic field rules, keyword matches and compatible technique cards. It does not send questions to a model. Asking for a group by name does not automatically filter to that group.
3. Select a mark, a legend group or a region. Open **Inspect** to see the contributing source records. Click a numbered row to find its mark. Ask a follow-up with the selection active to analyze just those records. Clear the selection for the current scope.
4. Reopen earlier results with **History**. The short hash distinguishes files with the same name. **Export** can save a standalone interactive HTML or a JSON analysis record. Both may include sensitive values. Exported files remain on the device after the tab is closed.
5. Remove individual tables from **History**, use **Clear workspace**, or reload. Uploaded tables are not written into the GitHub repository, browser storage or the other ScholarLens services.

Switch to **Agent session** to inspect the recorded figures. Your file workspace remains in memory in this tab. The recording reads only public study assets. Returning to **分析文件** or **Explore a file** restores your file session. The recording opens in Chinese by default. Choose **English** for translated navigation and notes. The original figures remain in Chinese. Reload to clear it.

## A short review path

| Example | Try | Check |
|---|---|---|
| Palmer penguins, CSV | Click the sample, then ask `按 species 比较 body_mass_g 的中位数` | The initial paired measurement uses 342 of 344 rows. The second figure gives Gentoo a median of 5,000 g from 123 usable records. |
| Mauna Loa CO₂, XLSX | Choose **Annual means**, select a year and inspect it | The series covers 67 observations, from 315.98 ppm in 1959 to 427.35 ppm in 2025. |
| Zachary’s karate club, JSON | Select a node and inspect its incident records | The full undirected graph has 34 endpoints and 78 links. Louvain uses edge weights and seed 42. Betweenness uses unweighted paths through the entire graph. |

These examples use public inputs from [Palmer Station LTER](https://github.com/allisonhorst/palmerpenguins), [NOAA GML](https://github.com/datasets/co2-ppm) and [NetworkX](https://github.com/networkx/networkx/blob/networkx-3.5/networkx/generators/social.py). See [fixture provenance](../tests/fixtures/files/README.md) for the exact CSV sources. The small drawings depict those inputs. In **On device**, all three buttons open the actual files with the ordinary reader. The separate **Recorded runs** links open saved public examples. A new file question never uses those answers.

## Scope and limits

* CSV, TSV, Excel XLSX or XLS, and JSON record tables. The limits apply together. Up to 8 MiB per file, 50,000 data rows, 80 columns and 250,000 cells. Additional limits include a 32 MiB expanded workbook, 6 million text characters, 4,096 characters per cell and 48 visible tables. Memory pressure or parsing time can impose lower limits.
* Methods include counts, comparisons, series, numeric pairs, distributions, proportions with Wilson intervals, cross-tabulation and undirected network analysis. File networks support up to 300 endpoints and 1,400 distinct pairs. The article corpus and its larger WebGL experiments are separate.
* Up to eight tables and 32 revisions per table share a bounded in-memory store. A normal refusal leaves prior results available. A worker crash or a hard processing timeout discards the worker session. Export important results before loading demanding inputs.
* The public URL and program assets are accessible to anyone. The browser fetches assets from the Pages host, including a sample if selected. Page requests can be logged by the host. File bytes stay in the current tab. Questions in **On device** and private preview also stay in the tab. This is intended for use on a trusted device. A browser extension, a shared screen or an exported record can expose information.
* The separate protected review site retains its own address, sign-in, model service and usage limits. The optional file-agent workflow uses a different service. See [approved disclosures and limitations](file-agents.md) for its scope.

## Build and review

From the repository root use the locked Python and npm dependencies described in the [README](../README.md). Run `npm run build`, then `npm run pages:prepare` once to retrieve any missing approved bytes into the ignored cache. Use `npm run pages:build` thereafter. The normal Pages build is offline. `npm run pages:check` compares the output byte for byte in the release environment. Rebuilding with a different compiler, Python or compression library can change generated bytes. Inspect any difference before publishing.

The separate [runtime manifest](../pages/package.json) pins Pyodide. The [asset lock](../pages/lock.json) records its npm SHA-512 integrity, five PyPI wheel hashes and upstream license sources. The builder validates those inputs and opens archives as data. Only the Python file modules, approved pure-Python packages and validated card data enter the worker archive. The UI has its own TypeScript entry point. It reuses the local method panel and sandbox host. The application and style sheet have integrity attributes. The worker checks the archive digest before import. See [runtime notices](browser/NOTICE.txt), [UI notices](third-party.md) and [published asset hashes](browser/manifest.json).

The publishing source is the `/docs` directory on `codex/scholarlens-p0`, using [GitHub Pages branch publishing](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site). Treat the entire directory as public. Do not add personal inputs or credentials. The checked-in entry point uses project-relative URLs. No site token, Pages workflow or settings change to the original review service is required. To withdraw the new URL, unpublish this Pages site in repository settings.

Run `npm run test:pages` and `npm run test:agents` locally. After publication, `npm run test:pages:published` checks the deployed entry point against the build, exercises the same user interface with public or synthetic data, and audits downloaded values. The tests use Chrome. The deliberately damaged-archive simulation and the large limit test run on loopback only. See [evaluation](evaluation.md) for the test boundaries.
