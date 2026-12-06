"""Local mock data provider implementing ResearchProvider over mock_landscape.json."""

import json
from pathlib import Path
import re
from typing import Any

from marketscout.models import SourceProvenance

_CONCEPT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "farmer": ("farmers", "agriculture", "crop", "soil", "irrigation", "rural"),
    "farmers": ("farmer", "agriculture", "crop", "soil", "irrigation", "rural"),
    "agriculture": ("crop", "soil", "irrigation", "farm", "farmers"),
    "soil": ("agriculture", "moisture", "crop", "irrigation"),
    "medical": ("health", "healthcare", "clinic", "clinics", "diagnostic", "patient"),
    "health": ("healthcare", "medical", "clinic", "clinics", "triage"),
    "clinic": ("clinics", "healthcare", "medical", "rural", "diagnostic"),
    "education": ("literacy", "vocational", "youth", "learning", "tablet"),
    "student": ("youth", "literacy", "vocational", "learning"),
    "coding": ("code", "review", "software", "developer", "engineering"),
    "developer": ("code", "software", "engineering", "ci", "saas"),
    "software": ("saas", "code", "ci", "ai", "automation"),
    "bee": ("beehive", "beekeeper", "colony", "hive", "acoustic"),
    "beehive": ("beekeeper", "colony", "hive", "acoustic", "sensor"),
    "eco": ("packaging", "reusable", "biodegradable", "circular", "zero-waste"),
    "delivery": ("packaging", "logistics", "supply", "merchant"),
    "nonprofit": ("grant", "underserved", "community", "social", "subsidy"),
    "offline": ("rural", "sms", "local", "solar", "battery"),
}


class MockResearchProvider:
    """Queries the local demonstration JSON dataset with keyword & synonym scoring."""

    def __init__(self, dataset_path: str | Path = "data/mock_landscape.json") -> None:
        resolved = Path(dataset_path)
        if not resolved.is_absolute() and not resolved.exists():
            # Fallback relative to repository root when tests/scripts run from subdirectories.
            repo_root = Path(__file__).resolve().parents[3]
            candidate = repo_root / dataset_path
            if candidate.exists():
                resolved = candidate

        if not resolved.exists():
            raise FileNotFoundError(f"Mock research dataset not found at: {resolved}")

        with resolved.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)

        self._meta: dict[str, Any] = payload.get("_meta", {})
        self._entities: list[dict[str, Any]] = payload.get("entities", [])
        self._entity_index: dict[str, dict[str, Any]] = {
            item["id"]: item for item in self._entities if "id" in item
        }
        self._domain_notes: list[dict[str, Any]] = payload.get("domain_notes", [])

    @property
    def is_mock(self) -> bool:
        return True

    def build_provenance(self, source_id: str, source_label: str) -> SourceProvenance:
        """Construct an explicitly labeled demonstration-data provenance object."""
        return SourceProvenance(
            source_type="mock_dataset",
            source_id=source_id,
            source_label=source_label,
            is_mock=True,
            disclaimer=self._meta.get(
                "disclaimer",
                "Demonstration mock data - not real-world research.",
            ),
        )

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        return self._entity_index.get(entity_id)

    def search_entities(
        self,
        query: str,
        solution_types: list[str] | None = None,
        entity_ids: list[str] | None = None,
        limit: int = 4,
    ) -> list[dict[str, Any]]:
        """Rank mock entities by direct ID match or expanded token overlap."""
        if entity_ids:
            explicit = [
                self._entity_index[eid]
                for eid in entity_ids
                if eid in self._entity_index
                and (not solution_types or self._entity_index[eid].get("solution_type") in solution_types)
            ]
            if explicit:
                return explicit[:limit]

        query_tokens = self._expand_tokens(query)
        scored: list[tuple[float, dict[str, Any]]] = []

        for entity in self._entities:
            if solution_types and entity.get("solution_type") not in solution_types:
                continue

            score = self._score_entity(query_tokens, entity)
            # Universal status-quo alternatives still serve as weak fallback matches
            # when explicitly searching for alternatives on unconventional ideas.
            if score == 0.0 and entity.get("solution_type") == "alternative_solution":
                if "cross-domain" in entity.get("domains", []):
                    score = 0.25

            min_threshold = 0.25 if entity.get("solution_type") == "alternative_solution" else 1.5
            if score >= min_threshold:
                scored.append((score, entity))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    def search_domain_notes(
        self, query: str, dimension: str | None = None, limit: int = 3
    ) -> list[dict[str, Any]]:
        query_tokens = self._expand_tokens(query)
        scored: list[tuple[float, dict[str, Any]]] = []
        for note in self._domain_notes:
            if dimension and note.get("dimension") != dimension:
                continue
            note_tokens = set(note.get("keywords", []))
            overlap = len(query_tokens & note_tokens)
            if overlap > 0:
                scored.append((float(overlap), note))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        return set(re.findall(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*", text.lower()))

    def _expand_tokens(self, query: str) -> set[str]:
        base = self._tokenize(query)
        expanded = set(base)
        for token in base:
            expanded.update(_CONCEPT_SYNONYMS.get(token, ()))
        return expanded

    def _score_entity(self, query_tokens: set[str], entity: dict[str, Any]) -> float:
        keywords = set(w.lower() for w in entity.get("keywords", []))
        domains = set(w.lower() for d in entity.get("domains", []) for w in d.split())
        text_tokens = self._tokenize(
            f"{entity.get('name', '')} {entity.get('summary', '')} "
            f"{' '.join(entity.get('target_audience', []))} "
            f"{' '.join(entity.get('capabilities', []))}"
        )

        keyword_hits = len(query_tokens & keywords)
        domain_hits = len(query_tokens & domains)
        text_hits = len(query_tokens & text_tokens)

        return (keyword_hits * 2.5) + (domain_hits * 1.5) + (text_hits * 0.75)
