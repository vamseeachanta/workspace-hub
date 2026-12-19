# workspace-hub documentation

This folder holds the standards, plans, reports and runbooks of workspace-hub, the control repository of the engineering repo ecosystem. Start with the table below; every folder under `docs/` is listed after it. The repository overview is in the [top-level README](../README.md).

## Start here

| Need | Document |
| --- | --- |
| Which repository and path an issue belongs to | [Routing index](ROUTING_INDEX.md) |
| What each repository is for | [Repository mission portfolio](REPO_MISSION_PORTFOLIO.md) |
| Where each kind of data lives | [Data residence policy](DATA_RESIDENCE_POLICY.md), [data placement](standards/DATA_PLACEMENT.md) |
| How plans are written | [Plans guide](plans/README.md) |
| Which tests a PR runs | [Hub test families](ci/hub-test-families.md) |
| How to reach a Linux machine | [Remote Linux access](ops/remote-linux-access.md) |
| Engineering analysis criteria and dataset routing | [Engineering analysis routing](standards/engineering-analysis-routing.html) |
| Document intelligence: registries and reading order | [Intelligence landing page](document-intelligence/README.md) |
| Engineering knowledge pages | [LLM wikis](../knowledge/wikis/) |
| Every folder in the repository | [Repository structure](STRUCTURE.md), rendered from [structure.yaml](structure.yaml) |
| Other indexes | [Repository overview](WORKSPACE_HUB_REPOSITORY_OVERVIEW.md), [capabilities summary](WORKSPACE_HUB_CAPABILITIES_SUMMARY.md), [business brain](BUSINESS_BRAIN.md), [skills index](SKILLS_INDEX.md) |

## Standards

| Standard | Covers |
| --- | --- |
| [AI review routing policy](standards/AI_REVIEW_ROUTING_POLICY.md) | Which provider reviews what |
| [Control-plane contract](standards/CONTROL_PLANE_CONTRACT.md) | Entry points and provider adapters |
| [Coordinator protocol](standards/COORDINATOR_PROTOCOL.md) | How one coordinator runs an objective |
| [Tier-1 indexing and code placement](standards/TIER1_INDEXING_AND_CODE_PLACEMENT_CONTRACT.md) | Routing surfaces, code placement and freshness |
| [Tier-1 indexing checklist](standards/TIER1_INDEXING_CHECKLIST.md) | Status of each tier-1 repository |
| [Golden provenance](standards/golden-provenance.md) | Comparator class for committed golden directories |
| [Final report verification](standards/FINAL_REPORT_VERIFICATION.md) | Checks before a report is issued |
| [Algorithm run dataset contract](architecture/algorithm-run-dataset-contract.yaml) | Run-ledger invariants and records |
| [Algorithm run dataset decision manual](governance/2026-07-10-algorithm-run-dataset-decision-manual.html) | Architecture, reporting and promotion rules for the run ledger |

## Folders

| Folder | Contents |
| --- | --- |
| [agents/](agents/) | Audit and routing instructions for hub agents |
| [ai/](ai/) | Evaluation of behavioral parity between AI providers |
| [architecture/](architecture/) | Architecture decisions, data contracts and interface maps |
| [assessments/](assessments/) | System assessments, model selection findings and implementation summaries |
| [assets/](assets/) | Shared stylesheet for published documentation |
| [audits/](audits/) | Dated audits of engineering wiki coverage and resource registries |
| [business/](business/) | Strategy for gathering market intelligence from job listings |
| [ci/](ci/) | Reference for test families, reusable workflows and CI baselines |
| [content-pipeline/](content-pipeline/) | Content calendar and pipeline operating guidance |
| [dashboards/](dashboards/) | Summaries of test health, error triage and document freshness |
| [data/](data/) | Readiness assessment of the CAD catalog |
| [deckhand/](deckhand/) | Relocation notice for the retired project documentation |
| [design/](design/) | Design and state schema for processing email as a work queue |
| [document-intelligence/](document-intelligence/) | Registries, priorities and instructions for converting source documents |
| [domains/](domains/) | Default source directory for standards documents processed by the ingestion tool |
| [ecosystem/](ecosystem/) | Cross-repository navigation and platform-specific integration notes |
| [email/](email/) | Mail workflow, state labels and filter installation procedures |
| [enforcement/](enforcement/) | Definitions and known defects of repository enforcement checks |
| [engineering/](engineering/) | Operator guidance for engineering software, review packs and result precision, with the [OpenFOAM v2312 baseline workflow](engineering/portability/openfoam-v2312-baseline-workflow.md) |
| [examples/](examples/) | Example records and explanations for published specification formats |
| [field-development/](field-development/) | Investigations and resource inventories supporting offshore field development |
| [governance/](governance/) | Designs and decisions governing data routing, objectives and engineering workflows |
| [gtm/](gtm/) | Capability statements, conversion workflows and market development material |
| [guides/](guides/) | Operator guides for workspace setup, security and automation |
| [handoffs/](handoffs/) | Dated transfers of work between engineering and agent sessions |
| [incidents/](incidents/) | Incident record of a stash cleanup operation |
| [integrations/](integrations/) | Evaluations of external document conversion and section analysis libraries |
| [knowledge-maps/](knowledge-maps/) | One-page maps of machines, repositories, seats, skills and file structure |
| [lessons/](lessons/) | Lessons retained from technical analyses and retired projects |
| [maps/](maps/) | Operator map for the wave and line dynamics analysis tools |
| [marketing/](marketing/) | Guidance for API documentation banners |
| [methodology/](methodology/) | Descriptions of cross-review, compliance reporting and knowledge publication methods |
| [modules/](modules/) | Documentation grouped by technical module |
| [monitoring/](monitoring/) | Audit of clock domains used in monitoring |
| [notes/](notes/) | Research notes on opportunities for agent-assisted media workflows |
| [operations/](operations/) | Procedures for queue cleanup, alerts, model checks and other operations |
| [ops/](ops/) | Infrastructure operating notes for machine baselines, compute access and scheduling |
| [orchestrator-consistency/](orchestrator-consistency/) | Weekly agent consistency matrices and guidance on recording drift |
| [plans/](plans/) | Issue plans, designs and implementation proposals |
| [projects/](projects/) | Project-specific documentation organized by project |
| [quality/](quality/) | Reference for test-health telemetry |
| [readiness/](readiness/) | Isolation requirements for the equality collector |
| [registry/](registry/) | Workflow manifest, schema, examples and readiness guidance |
| [reports/](reports/) | Dated engineering, session and compliance reports |
| [research/](research/) | Evaluations of solver tools, report practices and integration candidates |
| [resources/](resources/) | Reference lists for CAD, fluid dynamics, data science and marine engineering |
| [review/](review/) | Guidance for transporting plan reviews and replaying Python runs |
| [reviews/](reviews/) | Findings and records from policy and implementation reviews |
| [roadmaps/](roadmaps/) | Sequences of planned work for engineering capabilities and skills |
| [runbooks/](runbooks/) | Step-by-step procedures for dispatch, evidence collection and fleet operations |
| [security/](security/) | Security guidance, incident verification and input validation practices |
| [session-exits/](session-exits/) | Exit records from completed or paused work sessions |
| [session-handoffs/](session-handoffs/) | Continuation records with issue status and remaining actions |
| [sessions/](sessions/) | Dated working records and accompanying media from operator sessions |
| [setup/](setup/) | Instructions for machine setup, registry updates and provider authentication |
| [solver/](solver/) | Operating and qualification guidance for solver execution |
| [standards/](standards/) | Shared requirements and contracts for repository and engineering workflows |
| [strategy/](strategy/) | Engagement plans, technical proposals and market development strategy |
| [superpowers/](superpowers/) | Plans and specifications from the development workflow |
| [sync-reports/](sync-reports/) | Digest reports produced by repository synchronization jobs |
| [templates/](templates/) | Reusable documentation and pytest configuration instructions |
| [testing/](testing/) | Test collection, fixture, interface parity and installation verification guidance |
| [utilities/](utilities/) | Operating guide for phone media utilities |
| [vision/](vision/) | Workspace vision and its supporting documentation |
| [workstations/](workstations/) | Guidance on workstation equivalence and repository checkout profiles |

<!-- tier1-routing-block: begin; see docs/plans/2026-04-22-issue-2464 -->
### Tier-1 Routing

- [Tier-1 Routing Index](ROUTING_INDEX.md) (`docs/ROUTING_INDEX.md`) is the curated issue-type -> repo -> path map for workspace-hub, digitalmodel, assetutilities, and aceengineer-website.
- [Intelligence accessibility registry](../data/document-index/intelligence-accessibility-registry.yaml) records major intelligence surfaces and machine-reachability metadata.
- [Tier-1 indexing scorecard](reports/2026-04-22-tier-1-indexing-scorecard.md) is local attestation for the current cleanup wave, not canonical routing authority.
- [Data intelligence map](document-intelligence/data-intelligence-map.md) remains the broader document-intelligence reading map.
- `docs/CONTENT_INDEX.md` is raw inventory only, not a curated routing surface.
<!-- tier1-routing-block: end -->

## Adding a document

- Put it in the folder that matches its kind. Add a row to the folder table above when you create a new folder; `tests/docs/test_docs_index_links.py` fails if a folder is missing or a link is broken.
- Name standards in `UPPER_SNAKE_CASE.md` and other documents in `kebab-case.md`. Date-stamp plans, reports and handoffs (`YYYY-MM-DD-topic.md`).
