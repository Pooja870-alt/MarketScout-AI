# MarketScout AI

An autonomous, domain-agnostic idea research and competitive intelligence agent built in Python.

> **Demonstration Phase Notice:** Phase 1 operates 100% locally and offline using heuristic reasoning and a labeled mock dataset (`data/mock_landscape.json`). It never calls external APIs, LLMs, or web scrapers, and all mock findings carry explicit `is_mock=True` provenance.

## Architecture Overview
- `src/marketscout/models/` — Pydantic contracts (`InterpretedIdea`, `ResearchPlan`, `EvidenceItem`, `CompetitorProfile`, `AgentState`, `FinalAnalysis`, `ResearchReport`)
- `src/marketscout/agent/` — Swappable protocols, `HeuristicIdeaInterpreter`, `RuleBasedResearchPlanner`, `ScoringToolSelector`, `RuleBasedCoverageEvaluator`, and `AutonomousResearchAgent`
- `src/marketscout/tools/` — `ResearchTool` base class, `ToolRegistry`, `MockResearchProvider`, and 7 modular research tools
- `src/marketscout/analysis/` — `CompetitiveAnalyzer` and `OpportunityRiskAnalyzer` (separating `OBSERVED_EVIDENCE`, `INFERENCE`, and `ASSUMPTION`)
- `src/marketscout/reporting/` — Adaptive `ReportGenerator` with mandatory mock-data disclaimer
- `src/marketscout/persistence/` — `SQLiteRepository` for saving and reloading research runs
- `src/marketscout/ui/app.py` — Dark-mode Streamlit workspace

## Quick Start

Run tests:
```bash
python -m unittest discover -s tests -v
```

Run via CLI:
```bash
python src/marketscout/cli.py "An offline solar-powered soil sensor kit for rural smallholder farmers"
```

Launch the dark-mode Streamlit UI:
```bash
streamlit run src/marketscout/ui/app.py
```
