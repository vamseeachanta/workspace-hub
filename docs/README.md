# Workspace-Hub Documentation

Comprehensive documentation for the workspace-hub multi-repository management system.

## Overview

Workspace-hub is a centralized repository management system that helps development teams collaborate across 26+ independent Git repositories by providing unified automation, synchronization, and orchestration tools through a modular architecture.

**This documentation serves as the central reference for all repositories in the workspace.**

## Documentation Structure

Top-level entry points:

| Document | Use |
| --- | --- |
| [Routing index](ROUTING_INDEX.md) | Find the repository and path for an issue type |
| [Repository overview](WORKSPACE_HUB_REPOSITORY_OVERVIEW.md) | How the repositories relate |
| [Repository mission portfolio](REPO_MISSION_PORTFOLIO.md) | Mission and routing rules per repository |
| [Capabilities summary](WORKSPACE_HUB_CAPABILITIES_SUMMARY.md) | What the hub provides |
| [Business brain](BUSINESS_BRAIN.md) | Business context for agents |
| [Skills index](SKILLS_INDEX.md) | Available agent skills |
| [Data residence policy](DATA_RESIDENCE_POLICY.md) | Where each kind of data lives |
| [Repository structure](STRUCTURE.md) | Every folder in the repository, rendered from [structure.yaml](structure.yaml) |

Folders under `docs/`:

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
| [engineering/](engineering/) | Operator guidance for engineering software, review packs and result precision |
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

## Quick Links

### 🚨 AI Agents - Start Here (MANDATORY)

**All AI agents (Claude, OpenAI, Factory.ai) MUST read these first:**

1. 📋 [AI Agent Guidelines](modules/ai/AI_AGENT_GUIDELINES.md) - **HIGHEST PRIORITY**
2. 💡 [AI Usage Guidelines](modules/ai/AI_USAGE_GUIDELINES.md) - Effectiveness patterns
3. 🔧 [MCP Setup Guide](modules/ai/MCP_SETUP_GUIDE.md) - MCP server configuration

### Getting Started

- 🗺️ [Repository Overview](WORKSPACE_HUB_REPOSITORY_OVERVIEW.md) - **Repository relationships & navigation**
- 🚀 [Workspace Hub Capabilities](WORKSPACE_HUB_CAPABILITIES_SUMMARY.md)
- 📋 [Development Workflow](modules/workflow/DEVELOPMENT_WORKFLOW.md)
- 🤖 [Claude Interaction Guide](modules/ai/CLAUDE_INTERACTION_GUIDE.md)
- 🗓️ [Weekly Ecosystem Execution & Intelligence Review](modules/ai/WEEKLY_ECOSYSTEM_EXECUTION_AND_INTELLIGENCE_REVIEW.md)
- 📖 [Implementation Roadmap](modules/workflow/IMPLEMENTATION_ROADMAP.md)
- 🌊 [OpenFOAM v2312 Baseline Workflow](engineering/portability/openfoam-v2312-baseline-workflow.md)
- 🔐 [Remote Linux access](ops/remote-linux-access.md) - Canonical Tailscale transport, OpenSSH authentication, verification, and recovery runbook

### Standards & Compliance

- [Engineering analysis criteria and dataset routing](standards/engineering-analysis-routing.html) - canonical criteria references, observation records and representative program mappings

- [Algorithm Run Dataset Contract](architecture/algorithm-run-dataset-contract.yaml) - machine-readable public run-ledger invariants, ownership, records, and issue graph
- [Algorithm Run Dataset Decision Manual](governance/2026-07-10-algorithm-run-dataset-decision-manual.html) - human-readable architecture, reporting, and promotion rules
- [AI Review Routing Policy](standards/AI_REVIEW_ROUTING_POLICY.md) — provider roles, review defaults, Gemini trigger rules
- [Control-Plane Contract](standards/CONTROL_PLANE_CONTRACT.md) — canonical entry points and provider adapters
- [Tier-1 Indexing and Code-Placement Contract](standards/TIER1_INDEXING_AND_CODE_PLACEMENT_CONTRACT.md) — trusted routing surfaces, repo-vs-bulk-artifact-store placement, and freshness rules
- [Tier-1 Indexing Checklist](standards/TIER1_INDEXING_CHECKLIST.md) — per-repo status checklist for workspace-hub, digitalmodel, assetutilities, and aceengineer-website
- 📁 [File Organization Standards](modules/standards/FILE_ORGANIZATION_STANDARDS.md)
- 📝 [Logging Standards](modules/standards/LOGGING_STANDARDS.md)
- ✅ [Testing Framework Standards](modules/standards/TESTING_FRAMEWORK_STANDARDS.md)
- 📊 [HTML Reporting Standards](modules/standards/HTML_REPORTING_STANDARDS.md)
- 🔒 [Compliance Enforcement](modules/standards/COMPLIANCE_ENFORCEMENT.md)

### CLI & Tools

- 💻 [Workspace CLI](modules/cli/WORKSPACE_CLI.md)
- 📋 [CLI Menu Structure](modules/cli/CLI_MENU_STRUCTURE.md)
- 🔄 [Repository Sync](modules/cli/REPOSITORY_SYNC.md)
- 📦 [Script Organization](modules/cli/SCRIPT_ORGANIZATION.md)

## Knowledge & Intelligence Ecosystem

The workspace-hub contains a large-scale intelligence ecosystem spanning domain knowledge, document registries, and engineering documentation.

| Asset | Location | Scale |
|---|---|---|
| **Intelligence landing page** | [document-intelligence/](document-intelligence/README.md) | Architecture, inventories, maps |
| **LLM-Wikis** | [knowledge/wikis/](../knowledge/wikis/) | 19,300+ pages across 5 domains |
| **Document registries** | [data-intelligence-map](document-intelligence/data-intelligence-map.md) | 1M+ indexed documents, 639K summaries |
| **Design code registry** | [data/design-codes/code-registry.yaml](../data/design-codes/code-registry.yaml) | ~30 engineering codes |
| **Weekly intelligence review** | [WEEKLY_ECOSYSTEM_...](modules/ai/WEEKLY_ECOSYSTEM_EXECUTION_AND_INTELLIGENCE_REVIEW.md) | Operational health review |

<!-- tier1-routing-block: begin; see docs/plans/2026-04-22-issue-2464 -->
### Tier-1 Routing

- [Tier-1 Routing Index](ROUTING_INDEX.md) (`docs/ROUTING_INDEX.md`) is the curated issue-type -> repo -> path map for workspace-hub, digitalmodel, assetutilities, and aceengineer-website.
- [Intelligence accessibility registry](../data/document-index/intelligence-accessibility-registry.yaml) records major intelligence surfaces and machine-reachability metadata.
- [Tier-1 indexing scorecard](reports/2026-04-22-tier-1-indexing-scorecard.md) is local attestation for the current cleanup wave, not canonical routing authority.
- [Data intelligence map](document-intelligence/data-intelligence-map.md) remains the broader document-intelligence reading map.
- `docs/CONTENT_INDEX.md` is raw inventory only, not a curated routing surface.
<!-- tier1-routing-block: end -->

For architecture and reading order, start at the [intelligence landing page](document-intelligence/README.md).

## Core Modules

### 🧠 [AI-Native](modules/ai-native/)
AI-native repository infrastructure, structure standards, and AI optimization.
- [Structure Review](modules/ai-native/ai-native-structure-review.md)
- [Gold Standard Summary](modules/ai-native/digitalmodel-gold-standard-summary.md)

### 🤖 [Automation](modules/automation/)
AI agent orchestration, swarm coordination, and automation workflows.
- [AI Agent Orchestration](modules/automation/AI_AGENT_ORCHESTRATION.md) - 54+ specialized agents
- [Factory AI Integration](modules/automation/FACTORY_AI_GUIDE.md)
- [Agent Centralization](modules/automation/AGENT_CENTRALIZATION_COMPLETE.md)

### ✅ [Testing](modules/testing/)
Testing infrastructure, standards, and templates for quality assurance.
- [Baseline Testing Standards](modules/testing/baseline-testing-standards.md)
- [Test System Architecture](modules/testing/test-baseline-system-architecture.md)
- [Testing Templates](modules/testing/testing-templates/)

### 🔄 [CI/CD](modules/ci-cd/)
Continuous integration and deployment pipelines.
- [CI/CD Baseline Integration](modules/ci-cd/ci-cd-baseline-integration.md)
- [Workflow Patterns](modules/ci-cd/cicd-integration-workflows.md)

### 🐍 [Environment](modules/environment/)
Python environment management with UV package manager.
- [UV Modernization Plan](modules/environment/uv-modernization-plan.md)
- [UV Strategy](modules/environment/uv-modernization-strategy.md)
- [UV Templates](modules/environment/uv-templates/)

### 🏗️ [Architecture](modules/architecture/)
System architecture, design patterns, and infrastructure.
- [API Layer & Integrations](modules/architecture/api-layer-external-integrations.md)
- [Storage System](modules/architecture/baseline-storage-system.md)
- [Scalability Framework](modules/architecture/scalability-extensibility-framework.md)

### 📊 [Monitoring](modules/monitoring/)
Monitoring, metrics collection, and reporting systems.
- [Metrics Collection Framework](modules/monitoring/metrics-collection-framework.md)
- [Reporting & Notifications](modules/monitoring/reporting-notification-system.md)
- [Statistical Analysis](modules/monitoring/statistical-analysis-anomaly-detection.md)

### 📁 [Repository](modules/repository/)
Repository management, analysis, and self-improvement frameworks.
- [Repository Analysis Recommendations](modules/repository/REPOSITORY_ANALYSIS_RECOMMENDATIONS.md)
- [Repository Improvement Tracker](modules/repository/REPOSITORY_IMPROVEMENT_TRACKER.md)
- [Self-Improving Repositories Framework](modules/repository/SELF_IMPROVING_REPOSITORIES_FRAMEWORK.md)

### 🏷️ [Tiers](modules/tiers/)
Repository tier classification and assessment documentation.
- [Tier 2 Assessment Plan](modules/tiers/TIER2_ASSESSMENT_DEPLOYMENT_PLAN.md)
- [Tier 2 Repository Index](modules/tiers/TIER2_REPOSITORY_INDEX.md)
- [Tier 3 Minimal Assessment](modules/tiers/TIER_3_MINIMAL_ASSESSMENT.md)

### 🤖 AI Subdirectories
Additional AI-related documentation organized by topic:
- [Agent Patterns](modules/ai/agent-patterns/) - Agent organization and skill conversion guides
- [Skills](modules/ai/skills/) - Skill deployment, templates, and installation guides

### 📐 [Compound Engineering Methodology](methodology/)
Operational lessons from running production AI-augmented engineering workflows.

- [Compound Engineering](methodology/compound-engineering.md) — 5 operational lessons from production AI-augmented engineering
- [Enforcement Over Instruction](methodology/enforcement-over-instruction.md) — Why technical gates succeed where text-based rules fail
- [Multi-Agent Parity](methodology/multi-agent-parity.md) — How 4 AI agents share knowledge without redundant discovery
- [Orchestrator-Worker](methodology/orchestrator-worker.md) — Context isolation by separating planning from execution
- [Compliance Dashboard](methodology/compliance-dashboard.md) — Monitoring and enforcing AI agent workflow compliance
- [Cross-Review](methodology/cross-review.md) — Independent AI reviewers catching failures that self-review misses
- [Knowledge-to-Website Pipeline](methodology/knowledge-to-website-pipeline.md) — Converting repo knowledge into client-facing web content

## Key Features

### Multi-Repository Management
- **26+ repositories** managed with unified tooling
- **Independent workflows** maintained per repository
- **Centralized automation** with module-based architecture
- **Batch operations** for git, testing, and deployment

### AI Agent Orchestration
- **54+ specialized agents** for different tasks
- **SPARC methodology** (Specification, Pseudocode, Architecture, Refinement, Completion)
- **Swarm coordination** with hierarchical, mesh, and adaptive topologies
- **Multi-model support** (Claude, OpenAI GPT, Google Gemini)

### Development Workflow
- **user_prompt.md** → **YAML config** → **pseudocode** → **TDD** → **implementation**
- **Bash-based execution** for efficiency
- **Interactive engagement** with clarifying questions
- **Gate-pass reviews** at critical checkpoints

### Environment Management
- **UV package manager** for fast Python dependency resolution
- **Automated environment** setup across all repositories
- **Reproducible builds** with lock files

## Finding Documentation

### By Topic

| Topic | Location | Key Documents |
|-------|----------|---------------|
| AI Agents | [modules/ai/](modules/ai/) | AI_AGENT_GUIDELINES.md, AI_USAGE_GUIDELINES.md |
| Agent Patterns | [modules/ai/agent-patterns/](modules/ai/agent-patterns/) | AGENT_ORGANIZATION_GUIDE.md |
| Skills | [modules/ai/skills/](modules/ai/skills/) | SKILL_TEMPLATE_v2.md |
| Development Workflow | [modules/workflow/](modules/workflow/) | DEVELOPMENT_WORKFLOW.md |
| Standards | [modules/standards/](modules/standards/) | FILE_ORGANIZATION_STANDARDS.md |
| CLI Tools | [modules/cli/](modules/cli/) | WORKSPACE_CLI.md |
| Testing | [modules/testing/](modules/testing/) | baseline-testing-standards.md |
| CI/CD | [modules/ci-cd/](modules/ci-cd/) | cicd-integration-workflows.md |
| Monitoring | [modules/monitoring/](modules/monitoring/) | metrics-collection-framework.md |
| Repository | [modules/repository/](modules/repository/) | REPOSITORY_ANALYSIS_RECOMMENDATIONS.md |
| Tiers | [modules/tiers/](modules/tiers/) | TIER2_REPOSITORY_INDEX.md |

### By Task

| Task | Documentation |
|------|--------------|
| Configure AI agents | [modules/ai/AI_AGENT_GUIDELINES.md](modules/ai/AI_AGENT_GUIDELINES.md) |
| Setup development workflow | [modules/workflow/DEVELOPMENT_WORKFLOW.md](modules/workflow/DEVELOPMENT_WORKFLOW.md) |
| Configure CI/CD | [modules/ci-cd/ci-cd-baseline-integration.md](modules/ci-cd/ci-cd-baseline-integration.md) |
| Add testing | [modules/testing/testing-templates/](modules/testing/testing-templates/) |
| Install UV | [modules/environment/uv-modernization-plan.md](modules/environment/uv-modernization-plan.md) |
| Setup monitoring | [modules/monitoring/metrics-collection-framework.md](modules/monitoring/metrics-collection-framework.md) |
| Use workspace CLI | [modules/cli/WORKSPACE_CLI.md](modules/cli/WORKSPACE_CLI.md) |

## Contributing to Documentation

### Documentation Standards
- ✅ Use **organized subdirectories** under `modules/` (ai/, workflow/, standards/, cli/, testing/, etc.)
- ✅ Create **README.md** in each module directory
- ✅ Include **code examples** and **quick starts**
- ✅ Add **cross-references** to related documentation
- ✅ Update **this index** when adding a folder (`tests/docs/test_docs_index_links.py` checks links and folders)

### File Naming
- Use **UPPER_SNAKE_CASE** for standards/guidelines: `AI_AGENT_GUIDELINES.md`
- Use **kebab-case** for technical docs: `feature-name.md`
- Use **lowercase** for directories: `modules/ai-native/`

## Related Resources

### External Resources
- [Claude Flow Documentation](https://github.com/ruvnet/claude-flow)
- [UV Package Manager](https://github.com/astral-sh/uv)
- [Agent OS Framework](https://buildermethods.com/agent-os)

---

*Part of the workspace-hub documentation infrastructure*
