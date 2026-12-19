# External MCP servers for engineering agents

> **Date checked:** 19 Dec 2026. **Scope:** free, existing MCP servers that add capability to the
> agents working in `digitalmodel`, `worldenergydata`, `llm-wiki` and `aceengineer-website`.
> **Config:** [`config/mcp/recommended.mcp.json`](../../config/mcp/recommended.mcp.json) (remote
> servers only, no secrets). **Test:** `tests/config/test_recommended_mcp_config.py`.
> **Related:** first-party servers live in `config/agents/mcp-servers.yaml`; the older trust
> catalog with the install checklist is `config/ai-tools/mcp-servers.yaml`.

**Answer.** Twelve servers are recommended now, ranked below. Two are remote services (Context7 and
GitHub read-only). The other ten are local stdio servers with no licence fee that an owner installs
on a workstation. Three findings change current practice:

1. **The Open-Meteo free API is for non-commercial use only.** Every Open-Meteo MCP server calls
   that API, so client work needs a paid Open-Meteo plan. ERA5 history is in the Professional tier
   only. NOAA (via the `oceanmodeling` servers) and Copernicus (ERA5, CMEMS) carry no such
   restriction and are recommended instead.
2. **The Semantic Scholar server pinned in `.mcp.json` should be retired.** It has no licence file
   and has been dormant since June 2025. Its launch command, as configured, does not start the
   server (see [Current configuration](#current-configuration-the-semantic-scholar-pin)). OpenAlex
   and Crossref replace it under clearer terms.
3. **No MCP server exists for BSEE, BOEM, Sodir, OPEC or IEA data, for GEBCO bathymetry, for
   panel-mesh generation (GDF), or for any standards body (DNV, API, ISO, ASTM).** Those gaps are
   the firm's to fill. The firm's own server is already the only BSEE MCP server found.

## How the facts were checked

- Each fact was read from the project's own source:
  - the repository README, LICENSE and source, through an anonymous shallow clone;
  - the PyPI or npm registry record, for version, date and licence;
  - the [official MCP registry](https://registry.modelcontextprotocol.io/v0/servers?search=weather);
  - the vendor's documentation.
- No server was installed or run. Tool behaviour comes from the README and the source.
- The research sandbox blocked several hosts: open-meteo.com, context7.com, mcp.deepwiki.com,
  semanticscholar.org, allenai.org, wolfram.com, openalex.org, crossref.org, eia.gov,
  fred.stlouisfed.org, blender.org and onshape.com. Facts from those sites came from search
  results quoting the official page. Each one is marked **(search)**.
- Anything not established is marked **unverified**.
- *Stale* means no release in the 12 months before 19 Dec 2026.

## Adopt now (ranked)

| # | Server | What it adds | Maintainer | Licence | Cost and free tier | Auth | Latest release | Transport |
|---|---|---|---|---|---|---|---|---|
| 1 | **Context7** (`context7`) | Current, version-specific docs for numpy, scipy, pandas, Next.js and Vercel. Fewer invented APIs in all four repos. | Upstash (vendor) | MIT (client only; backend closed) | Free: 1,000 calls per month plus 20 per day after that, then HTTP 429. Pro is $10 per seat per month. | Free API key | 4.9.15, 18 Dec 2026 | Remote: `https://mcp.context7.com/mcp` |
| 2 | **ww3-mcp** (oceanmodeling) | NDBC historical buoy records (`data/historical/stdmet`), GFS-Wave point forecasts, forecast-versus-buoy bias, RMSE and MAE. Hs series for `weather_window`. | Community, one author (PyPI e-mail @noaa.gov; **not stated to be an official NOAA product**) | MIT | Free; NOAA data, no commercial restriction | None | 0.1.3, 16 Nov 2026 | Local stdio: `uvx ww3-mcp` |
| 3 | **erddap-mcp** (oceanmodeling) | Gridded and tabular ocean data from any ERDDAP server (NCEI, IOOS, CoastWatch): currents, SST, wave model output | Same as #2 | MIT | Free | None | 0.1.3, 16 Nov 2026 | Local stdio: `uvx erddap-mcp` |
| 4 | **copernicus-mcp** (CliDyn) | **Global** hindcast: ERA5 wind and waves (CDS) and CMEMS wave and physics reanalysis, saved as NetCDF or GRIB. Site criteria outside US waters. | Community, one author; **not official Copernicus** | BSD-3-Clause | Server free. CDS (ERA5) licence allows commercial use. CMEMS is free for commercial use with an attribution notice; its service commitments run to 30 Jun 2028, and the terms will be updated. | Free CMEMS account and free CDS token | 0.7.2, 4 Nov 2026 | Local stdio: `copernicus-mcp serve` |
| 5 | **openalex-mcp-server** (cyanheads) | 270M+ works and their citation graph. Traces the papers behind a DNV-RP or API RP formula. Replaces Semantic Scholar. | Community (Casey Hand) | Apache-2.0 | Free key required since 13 Feb 2026. With a key, $1 per day of free budget **(search)**. | Free OpenAlex key | 0.11.6, 16 Dec 2026 | Local stdio (npx) |
| 6 | **crossref-mcp-server** (cyanheads) | DOI-exact metadata. BibTeX, RIS or CSL for report reference lists. A paper's reference list. | Community (Casey Hand) | Apache-2.0 | Free. Polite pool: 10 req/s for single DOIs, 3 req/s for queries **(search)**. | None; set a role `mailto` | 0.6.0, 6 Dec 2026 | Local stdio (npx) |
| 7 | **eia-energy-mcp-server** (cyanheads) | All 14 EIA v2 categories, including STEO, SEDS and the Monthly Energy Review. An independent cross-check of the `worldenergydata` EIA ingest. No official EIA server exists. | Community (Casey Hand) | Apache-2.0 | Free. EIA guidance: under about 9,000 requests per hour and 5 per second **(search)**. | Free EIA key | 0.6.0, 15 Nov 2026 | Local stdio (npx) |
| 8 | **markitdown-mcp** (Microsoft) | One tool: PDF (text layer only), DOCX, PPTX, XLSX and HTML to Markdown, processed locally. Most useful to the Codex and Gemini lanes, which lack the document skills. | Microsoft (vendor) | MIT | Free | None | 0.0.1a9 (alpha), 3 Dec 2026 | Local stdio, in Docker with one mounted folder |
| 9 | **excel-mcp-server** (haris-musa) | Reads and writes `.xlsx` without Excel: formulas (built-in engine), charts, pivots, Goal Seek. Calculation-sheet deliverables. | Community, very active | MIT | Free | None | 2.5.5, 18 Dec 2026 (includes security fix GHSA-24cc-g67m-mhv7) | Local stdio: `uvx excel-mcp-server stdio` |
| 10 | **Playwright MCP** (Microsoft) | Drives a real browser over the accessibility tree. Checks `aceengineer-website` pages, forms and the `/mcp` page after a change. | Microsoft (vendor) | Apache-2.0 | Free | None | 0.0.88, 17 Dec 2026 | Local stdio: `npx @playwright/mcp --isolated --headless` |
| 11 | **build123d-mcp** | Headless parametric B-rep CAD with no desktop application: mudmat, suction pile, PLET and clump-weight solids. Mass properties, STEP and STL export. Same on Linux and Windows. | Community, one author | Apache-2.0 | Free | None | 0.3.92, 11 Dec 2026 | Local stdio: `uv tool run build123d-mcp` |
| 12 | **GitHub MCP, read-only with lockdown** (`github-readonly`) | Structured issue, PR, Actions and code-scanning reads for agents without the `gh` CLI. Optional where `gh` is already available. | GitHub (vendor) | MIT | Free | Fine-grained read-only token | v2.4.1, 17 Dec 2026 | Remote: `https://api.githubcopilot.com/mcp/readonly` with `X-MCP-Lockdown: true` |

**Main risk and control for each server:**

| # | Server | Main risk | Control |
|---|---|---|---|
| 1 | Context7 | Query text goes to Upstash. Its privacy page says queries are "stored anonymously" for benchmarking. Library content is community-contributed. A prompt-injection flaw through library "custom rules" was fixed on 23 Feb 2026 **(search)**. | Never put code or client names in a query. Treat returned text as data. Commercial terms are **unverified**, so the owner reads them before the key is issued. |
| 2–3 | ww3-mcp, erddap-mcp | Site coordinates go to NOAA and ERDDAP hosts. `erddap_*` accepts any `server_url`, so it fetches any URL it is given. Version 0.1.x with one maintainer. | Pin exact versions. Send coordinates only; a coordinate carries no client identifier, a client site name does. |
| 4 | copernicus-mcp | Writes large files to a local cache. Credentials sit in files in the home folder. Bounding boxes go to Copernicus. | Run on a data workstation. Store output under `${ACE_DATA_ROOT}`. Add the Copernicus attribution notice to reports. |
| 5–7 | OpenAlex, Crossref, EIA | Abstracts and series metadata can carry injected text. The author's **hosted** endpoints (`*.caseyjhand.com`) would send query text to a private individual's server. | Run locally only. Never use the hosted endpoints for client work. Pin versions; the 0.x releases change quickly. |
| 8 | markitdown-mcp | Its README says it reads **any file the user can read** and fetches any URL. No authentication. Document text can carry prompt injection. | Run in Docker with one read-only mounted folder. |
| 9 | excel-mcp-server | Write access to files. | Start it with `--allow-dir` set to the job folder, or `--read-only`. Macros never run. |
| 10 | Playwright MCP | Its README says it is "not a security boundary". The default profile persists cookies between sessions. | Always `--isolated`. Never `--extension`, which attaches to a logged-in browser. |
| 11 | build123d-mcp | Runs model-written Python through `exec()` behind an import allowlist and a 30 s timeout. Its own `security.md` lists known sandbox escapes. | Run on a workstation with no client data mounted, or in a container. |
| 12 | GitHub MCP | Invariant Labs (May 2025, **search**) showed a public issue steering an agent into copying private-repo data into a public PR. Lockdown mode is "best-effort… **not** an authorization boundary" (README). | Read-only endpoint plus a read-only token. Never enable write tools in a session that reads public issues. |

**Why this order.**
- Ranks 1–4 serve the work that bills: library correctness in every repository, and metocean data for installation and mooring analysis.
- Ranks 5–7 make reports and data defensible: citations and an independent source for energy figures.
- Ranks 8–11 widen what the agents can produce: documents, spreadsheets, website checks and geometry.
- Rank 12 is last because `gh` already does most of its work.

## Other candidates (adopt later or on a condition)

| Server | Maintainer, licence, latest | Condition for adoption |
|---|---|---|
| **Microsoft Learn MCP** (`microsoft-learn`) | Microsoft; MIT code, CC BY 4.0 docs; repo active 17 Dec 2026; remote `https://learn.microsoft.com/api/mcp`, free, no key | Free first-party docs for PowerShell, Task Scheduler and Windows hosts (the solver-dispatch fleet). It is in the config because it costs nothing and needs no secret; enable it when Windows-fleet work needs it. |
| **cmer81/open-meteo-mcp** | Community; MIT; 2.5.8, 6 Dec 2026; stdio | Only with a paid Open-Meteo plan (Standard about $29/month; Professional about $99/month for ERA5 history, per Open-Meteo's own post **(search)**). The server has no option for the commercial API key, so a fork or a proxy is also needed. |
| **coops-mcp** (oceanmodeling) or **noaa-marine-mcp-server** (cyanheads) | MIT, 0.1.1 (4 Sep 2026); Apache-2.0, 0.7.3 (11 Dec 2026) | US tidal currents, water levels and datums, when a job is in US waters. |
| **Mapbox MCP** | Mapbox (vendor); MIT; 0.20.0, 14 Dec 2026; stdio, or hosted `https://mcp.mapbox.com/mcp` with a token | Site and route maps plus offline Turf geometry (distances, buffers for exclusion zones). Static images: 50,000 per month free. Remove `report_tool`, which can write to Mapbox. |
| **Esri MCP for ArcGIS Location Services** | Esri (vendor); proprietary; GA in Nov 2026 **(search)** | The only server found with bathymetry (TopoBathy elevation). Metered billing; free quota **unverified**. |
| **gdal-mcp** | Community; MIT; 1.1.3 on PyPI | Query a local GEBCO or survey grid. Set `GDAL_MCP_WORKSPACES`; without it every path is open. |
| **mcp-server-motherduck** (local DuckDB) | MotherDuck (vendor); MIT; 1.1.1, 11 Nov 2026 | SQL over `worldenergydata` Parquet and CSV. Its README says read-only mode still allows filesystem access; lock it down with `--init-sql`. |
| **docling-mcp** | Docling project (LF AI & Data); MIT; 3.5.1, 23 Nov 2026 | Scanned and table-heavy PDFs. **Its default conversion mode is `remote`, which sends documents to a Docling Serve URL**, so install `[local]` and set `CONVERSION_MODE=local`. CPU cost: 32 s for 6 pages in the hub's own benchmark. |
| **FreeCAD Robust MCP** (spkane) | Community; Apache-2.0; 0.8.1, 17 Dec 2026 | When FreeCAD itself is needed. Loopback only, a pairing credential, and arbitrary Python off by default. Its port 9876 clashes with Blender MCP. |
| **openfoam-mcp** (0xFFD) | Community; MIT; v0.2.0 tag, commit 13 Dec 2026; not on PyPI | Hull-resistance CFD lane: mesh checks, run control and log parsing (residuals, continuity). Its own SECURITY.md says it is "not a sandbox", so use the container backend and `--no-scripts`. |
| **ParaView MCP** (failed33) | Community; MIT; 0.2.6, 13 Dec 2026 | Report figures from OpenFOAM and VTK results. Its main tool runs Python inside ParaView. |
| **sympy-mcp** | Community; Apache-2.0; tag 0.1.1, commit 5 Oct 2026; not on PyPI | Symbolic checks of a rearranged code formula. Its README says `parse_expr` uses `eval`. Run only in Docker with no network, with the image pinned by digest. |
| **jupyter-mcp-server** (Datalayer) | Datalayer Inc; BSD-3-Clause; 2.2.7, 16 Dec 2026 | When a notebook workflow needs it. It runs arbitrary kernel code. Bind to localhost, with a token, in a container. |
| **DeepWiki** | Cognition (vendor); hosted `https://mcp.deepwiki.com/mcp` **(search)** | Free questions over public repositories. Adopt once its endpoint, no-auth status and data terms are read first-hand (host blocked here). |
| **Chrome DevTools MCP** | Google; BSD-3-Clause; 1.17.0, 17 Dec 2026 | Website performance work. Usage statistics are on by default; run with `--no-usage-statistics --no-performance-crux --isolated`. |
| **Fetch** (reference) | MCP steering group; MIT; 2026.12.18 | Only for an agent lane with no built-in fetch. Refuses private and metadata IPs by default; keep that. |
| **Data Commons** (Google) | Hosted `https://api.datacommons.org/mcp`; free key | Harmonised World Bank and Eurostat statistics. Each source dataset keeps its own licence; check it per use. |
| **worldbank-mcp-server** (cyanheads) | Apache-2.0; 0.6.3, 27 Nov 2026 | Country context for field development. Data is CC BY 4.0 **(search)**. |
| **FRED** (official connector or AGPL community server) | St. Louis Fed; community AGPL-3.0, 1.2.0 | FRED terms say non-commercial, educational and personal use **(search)**. Needs an owner legal check first. |
| **IMF** (cyanheads) | Apache-2.0; 0.6.2 | IMF terms may require permission for commercial reuse **(search)**. Needs a check first. |
| **zotero-mcp** | Community; MIT server, AGPL plugin; 0.18.0 | Only if the firm keeps a Zotero library. Local mode and read-only; no cloud embeddings. |
| **arxiv-mcp-server** (blazickjp) | Community; Apache-2.0; 0.8.2, 8 Oct 2026 | arXiv covers little offshore work. Its citation tool calls Semantic Scholar. |
| **Wolfram MCP** | Wolfram (vendor); remote `https://agenttools.wolfram.com/mcp` | Only with an existing commercial Wolfram licence. Free-tier limits **unverified**. |
| **Blender Lab MCP** (official) | Blender project; GPL-3.0 **(search)** | Rendered report figures, once its page is read first-hand (host blocked here). |
| **neka-nat freecad-mcp**, **CadQuery MCP** | MIT (0.1.34, 14 Dec 2026); Apache-2.0 (PyPI 0.1.0 lags the repo) | Fallbacks to #11 and FreeCAD Robust. FreeCAD FEM via neka-nat in `--restricted` mode. |
| **mcp-units** (quantumleeps, Pint-based) | Community; MIT; v0.1.0, not on PyPI | Dimensional checks. A Pint tool inside the firm's own server is the better route. |

## Rejected

| Server | Reason |
|---|---|
| FujishigeTemma `semantic-scholar-mcp` (the current pin) | No licence file, so no rights are granted. Dormant (last code commit 16 Jun 2025). The configured launch omits the `serve` subcommand. Semantic Scholar's commercial-use terms are unclear **(search)**. |
| Ai2 Asta MCP (official Semantic Scholar corpus) | Licence limits use to academic and non-commercial research **(search)**. |
| paper-search-mcp | The model can set `use_scihub=true`, a copyright exposure; it also scrapes Google Scholar against Google's terms. |
| MCP for Blender (ahujasid) | Telemetry on by default, terms that allow AI training on opted-in content, third-party asset and AI-generation downloads, and `execute_blender_code`. |
| qgis_mcp | No licence; stale (Sep 2025); `execute_code` runs arbitrary PyQGIS. |
| Autodesk Fusion MCP | The free Fusion tier is non-commercial; paid otherwise; no Linux build. |
| Onshape MCP (official and community) | Free plan is public and non-commercial; client geometry would sit in a third-party cloud. |
| Stormglass wrappers; registry gateways (pipeworx, a2awire and similar) | Unknown operators placed between the agent and the data, holding the API key and the coordinates. |
| `ndbc-buoy-mcp` (mrfentmen) | Source repository not readable, so it cannot be reviewed. |
| cyanheads **hosted** endpoints (`*.caseyjhand.com`) for client work | Query text goes to one individual's server. The same packages run locally (ranks 5–7). |
| GSA-TTS and zen-tradings EIA servers | No licence file. |
| Archived reference servers: GitHub, Puppeteer, Google Maps, SQLite, Brave | Archived and deprecated on npm ("no security guarantees"). |
| Reference Git and Filesystem servers | Duplicate the agents' native tools. Both had path-escape CVEs in 2025 **(search)**. |
| Reference Memory, Sequential Thinking, Time, Everything | Add nothing to the current agents; the hub has its own memory and wiki. |
| GitMCP, AWS Knowledge, Hugging Face | Overlap Context7, or do not fit the stack. |
| pydantic `mcp-run-python` | Its README announces retirement and describes unsafe behaviour. |
| negokaz Excel, ChengJiale150 Jupyter, LLNL paraview_mcp | Stale, or depend on a deprecated mechanism. |
| Office-Word-MCP-Server, mcp-pandoc | Office-Word is close to stale. mcp-pandoc lets the model run arbitrary filter scripts. The pandoc CLI and the docx skill cover both. |
| blwfish freecad-mcp, OpenSCAD MCP v2, sellisd `mcp-units` | One-person project with a daily call-home; mesh-only 3D-printing focus; cooking units only. |
| Google Maps Grounding Lite | Experimental and onshore-only (places, routes). |

## Controls that apply to every server

1. **Tool output is data, never instructions.** Any server that returns fetched text can carry prompt
   injection. This covers abstracts, READMEs, issues, documents and web pages.
2. **Read-only by default.** Write tools (GitHub, Excel, Zotero, Mapbox feedback) stay off unless a
   job needs them, and never run in a session that also reads public content.
3. **Pin versions.** Most of these servers are 0.x with one maintainer. Install a pinned version and record it in
   `config/ai-tools/mcp-servers.yaml`, following that file's trust checklist.
4. **No client identifiers to third parties.** A bare coordinate sent to NOAA identifies no client;
   a client name, project ID or code snippet must not be sent to Context7 or a hosted endpoint. See
   `.claude/rules/report-audience-and-surface.md`.
5. **Code-executing servers run contained.** This covers build123d, FreeCAD, ParaView, sympy,
   Jupyter and OpenFOAM: a container or a workstation with no client data mounted.
6. **The official registry is for discovery, not trust.** Its own policy says to "assume
   minimal-to-no moderation". Lookalike entries sit next to real ones. Take the vendor namespace
   (`io.github.upstash/context7`, `io.github.microsoft/playwright-mcp`) and confirm it on the
   project page.
7. **Licence obligations.** GPL and AGPL servers (Blender add-ons, ucon-tools, the FRED community
   server) carry no obligation when used internally and unmodified. Their code must not be built into the firm's public
   MCP server.

## Owner steps

Installing local servers and adding connectors are owner-only actions. Nothing in this PR changes
`.mcp.json` or any live client registration.

1. **Remote servers (the config file).** Read the Context7 terms. Create a free Context7 key and a
   fine-grained, read-only GitHub token (Metadata, Contents, Issues and Pull requests: read). Set
   `CONTEXT7_API_KEY` and `GITHUB_MCP_READONLY_PAT` in the shell environment of each workstation,
   never in a file in the repository. Then copy the wanted entries from
   `config/mcp/recommended.mcp.json` into `.mcp.json` or the user config. Confirm with
   `claude mcp list` and `/mcp` that the headers were substituted; behaviour with an unset variable
   differs between Claude Code versions.
2. **Free accounts and keys.** Create a Copernicus Marine account (`copernicusmarine login`), a CDS
   personal access token, an OpenAlex key and an EIA key. Choose a role address for the Crossref
   `mailto`.
3. **Local servers, pinned** (Claude Code project scope; Codex and Gemini use `codex mcp add` and
   `gemini mcp add`). Check each command against the project README at install time. Export the
   keys (`OPENALEX_API_KEY`, `CROSSREF_MAILTO`, `EIA_API_KEY`) in the shell first and do not pass
   them with `-e`: that option takes `KEY=value` pairs, and `claude mcp add` has been reported to
   write expanded values into `.mcp.json` (Claude Code issue 18692). The servers are expected to
   read the keys from the environment they inherit; confirm with `/mcp` after adding them.
   - `claude mcp add -s project ww3 -- uvx ww3-mcp==0.1.3`
   - `claude mcp add -s project erddap -- uvx erddap-mcp==0.1.3`
   - `pip install "copernicus-mcp[cmems,cds]==0.7.2"`, then `claude mcp add -s project copernicus -- copernicus-mcp serve`
   - `claude mcp add -s project openalex -- npx -y @cyanheads/openalex-mcp-server@0.11.6`
   - `claude mcp add -s project crossref -- npx -y @cyanheads/crossref-mcp-server@0.6.0`
   - `claude mcp add -s project eia -- npx -y @cyanheads/eia-energy-mcp-server@0.6.0`
   - MarkItDown in Docker with one read-only mounted folder (`markitdown-mcp==0.0.1a9`)
   - `claude mcp add -s project excel -- uvx excel-mcp-server==2.5.5 stdio` with `--allow-dir` set to the job folder
   - `claude mcp add -s project playwright -- npx @playwright/mcp@0.0.88 --isolated --headless`
   - `build123d-mcp==0.3.92` on a workstation without client data, or in a container
4. **Retire the Semantic Scholar pin.** Remove `semantic-scholar-mcp` from `.mcp.json` and mark it
   `removed` in `config/ai-tools/mcp-servers.yaml`. This is a change to live configuration, so it is
   left to the owner.
5. **Cloud sessions.** The network policy of a cloud environment must allow the endpoints the
   servers call. This research session could not reach open-meteo.com, context7.com or
   mcp.deepwiki.com.
6. **Connectors and paid data** (Microsoft 365, Google Workspace, FRED, Open-Meteo paid, Esri,
   Wolfram) are owner decisions. Put them on a decision board if they are wanted
   (`.claude/rules/human-decision-boards.md`).

## The firm's own MCP server: what to call or mirror

`https://www.aceengineer.com/api/mcp` serves 14 read-only calculators. Per its README, it makes **no
outbound calls**, and its BSEE tool reads a bundled snapshot whose sha256 is checked on load.
`weather_window` takes up to 300 points of `hs_series_m` at a constant `time_step_hours` from 0.5 h
to 24 h. `scatter_workability` takes an Hs–Tp occurrence table.

**Recommendation: mirror data into the server as checked snapshots, and let the agent chain live
servers on the client side. Do not make the public server a live proxy.** A live proxy would break the
no-outbound-call property. It would share one Vercel IP's upstream rate limits across all users.
It would send users' coordinates to third parties under the firm's name. It would also make results
depend on someone else's uptime.

| Tool on the firm's server | External source | Pattern | Notes |
|---|---|---|---|
| `weather_window` | **ww3-mcp** `ww3_get_buoy_history` (NDBC stdmet) or **copernicus-mcp** (ERA5 waves) | **Chain on the client side now.** The agent pulls a series, resamples it to a constant step and passes at most 300 points. | No server change. Document the chain on `content/mcp/index.html` and in a skill. |
| `weather_window`, `scatter_workability` | NDBC historical stdmet (US government data) | **Mirror.** Bundle annual Hs series and Hs–Tp scatter tables for a set of Gulf of Mexico buoys, with a sha256 manifest, as the BSEE snapshot does. New read-only tool, e.g. `ndbc_hs_series`. | NDBC data is US-government work and can be redistributed. Same build-time pattern as `bsee_annual_production`. |
| `scatter_workability` | ERA5 or CMEMS wave hindcast | **Mirror, after a terms check.** Pre-computed scatter tables for named public sites, carrying the required attribution. | The CDS and CMEMS licences allow commercial use with attribution. Confirm the redistribution wording before publishing. |
| `bsee_production_lookup` | none: no other BSEE, BOEM or Sodir MCP server exists | **Extend.** Wells, platforms and pipelines from the `worldenergydata` snapshots. | The firm's server is already the only BSEE MCP server found. |
| new energy context tool | EIA (via the `worldenergydata` ingest) | **Mirror.** A bundled STEO or production snapshot with a recorded retrieval date. | EIA data is government data; the public-domain statement is **unverified**. |
| new `water_depth` tool | GEBCO grid | **Mirror.** A coarse, bundled grid subset for public lookups. | No bathymetry MCP server exists. GEBCO licence terms for redistribution are **unverified**. |
| citations in tool results | Crossref and OpenAlex | **Resolve at build time.** Store the DOI in the tool's golden fixtures; do not call these services at request time. | Keeps results reproducible under the parity suite. |
| — | Open-Meteo | **Neither call nor mirror** on the free tier. | Non-commercial terms; a public commercial site would need a paid plan. |

## Current configuration: the Semantic Scholar pin

`.mcp.json` runs
`uvx --from git+https://github.com/FujishigeTemma/semantic-scholar-mcp@95d41cf… semantic-scholar-mcp`
with no further argument. The server failed to connect in a session on 19 Dec 2026
(`CONNECTION_CLOSED`).

**What the source shows.** At the pinned commit, the console script `semantic-scholar-mcp` calls
`main()`, which runs a `click.group`. The server only starts under the `serve` subcommand, which the
configured launch never passes. Under the stdio transport, `serve` also prints banner lines with
`click.echo` before the protocol starts. On stdio, standard output is the protocol channel.

**What is not established.** The failure was not reproduced by running the server. Reading the
source shows a group invoked without a subcommand. A group invoked that way exits without starting
a server, which is consistent with the observed closed connection, but the run itself was not
observed.

**Name clash.** The PyPI name `semantic-scholar-mcp` belongs to a different project. Dropping the
`--from` URL would install that project. This is a further reason to retire the pin rather than
repair it.

## Sources

Each row above was taken from the project's own README, LICENSE, source or registry record.
The registry records are on PyPI (`pypi.org/pypi/<package>/json`) and npm
(`registry.npmjs.org/<package>`). Vendor and terms pages read through search results:

- Open-Meteo: [terms](https://open-meteo.com/en/terms), [pricing](https://open-meteo.com/en/pricing), [commercial subscriptions](https://openmeteo.substack.com/p/api-subscriptions-for-commercial)
- Copernicus Marine: [service commitments and licence](https://marine.copernicus.eu/user-corner/service-commitments-and-licence)
- Mapbox: [pricing](https://www.mapbox.com/pricing/)
- Esri: [ArcGIS Location Services MCP pricing](https://developers.arcgis.com/ai/mcp-arcgis-location-services/pricing/)
- GitHub MCP: [README](https://github.com/github/github-mcp-server), [remote server guide](https://github.com/github/github-mcp-server/blob/main/docs/remote-server.md)
- Invariant Labs: [GitHub MCP toxic agent flow](https://invariantlabs.ai/blog/mcp-github-vulnerability)
- Context7: [repository](https://github.com/upstash/context7) (`docs/plans-pricing.mdx`, `docs/security/`)
- Microsoft Learn MCP: [repository](https://github.com/MicrosoftDocs/mcp)
- Reference servers: [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers)
- Official registry: [repository](https://github.com/modelcontextprotocol/registry) (moderation policy)
- EIA: [open data FAQ](https://www.eia.gov/opendata/faqs.php)
- FRED: [API terms of use](https://fred.stlouisfed.org/docs/api/terms_of_use.html)
- IMF: [copyright and terms](https://www.imf.org/en/about/copyright-and-terms)
- World Bank: [dataset terms](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets)
- `oceanmodeling/ocean-mcp`, `CliDyn/copernicus-mcp`, `cyanheads/*-mcp-server`, `microsoft/markitdown`, `haris-musa/excel-mcp-server`, `microsoft/playwright-mcp`, `pzfreo/build123d-mcp`: the repository README, LICENSE and source, plus the PyPI or npm record.
