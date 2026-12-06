"""Domain-agnostic heuristic idea interpreter (no fixed industry taxonomy)."""

import re

from marketscout.models import InterpretedIdea, ResearchDimension

_STOPWORDS = frozenset(
    {
        "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "where",
        "while", "with", "without", "for", "from", "into", "onto", "of", "on", "in",
        "at", "by", "to", "via", "using", "through", "about", "across", "around",
        "that", "this", "these", "those", "which", "who", "whom", "whose", "what",
        "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
        "do", "does", "did", "can", "could", "will", "would", "should", "may",
        "might", "must", "shall", "help", "helps", "helping", "make", "makes",
        "making", "build", "builds", "building", "create", "creates", "creating",
        "provide", "provides", "providing", "allow", "allows", "allowing",
        "enable", "enables", "enabling", "use", "uses", "used", "need", "needs",
        "want", "wants", "new", "novel", "better", "smart", "easy", "simple",
        "idea", "concept", "project", "solution", "system", "tool", "platform",
        "app", "application", "product", "service", "users", "user", "people",
        "customers", "customer", "their", "they", "them", "its", "it", "our", "we",
        "more", "less", "very", "also", "even", "such", "many", "most", "some",
        "any", "all", "each", "every", "other", "than", "based", "powered",
    }
)

_PROBLEM_MARKERS = (
    "problem", "struggle", "lack", "lacks", "difficult", "hard to", "pain",
    "challenge", "without", "expensive", "costly", "waste", "unable to",
    "slow", "error-prone", "gap", "issue", "prevent", "reduce", "eliminate",
    "solve", "address", "avoid", "overcome", "bottleneck", "shortage",
)

_HARDWARE_CUES = frozenset(
    {
        "hardware", "device", "sensor", "sensors", "wearable", "solar", "battery",
        "offline", "iot", "drone", "robot", "robotics", "kit", "gadget",
        "manufacturing", "packaging", "physical", "appliance", "diagnostic",
        "portable", "biodegradable", "material",
    }
)

_SOFTWARE_AI_CUES = frozenset(
    {
        "software", "app", "platform", "saas", "web", "mobile", "api", "dashboard",
        "automation", "automate", "ai", "ml", "machine", "learning", "llm",
        "algorithm", "agent", "analytics", "extension", "plugin", "workflow",
        "cloud", "assistant", "chatbot", "predict", "predictive", "detection",
    }
)

_SOCIAL_IMPACT_CUES = frozenset(
    {
        "nonprofit", "non-profit", "social", "impact", "community", "civic",
        "public", "charity", "volunteer", "donation", "grant", "underserved",
        "rural", "accessible", "accessibility", "literacy", "refugee",
        "sustainability", "climate", "recycle", "recycling", "low-income",
    }
)

_COMMERCIAL_CUES = frozenset(
    {
        "subscription", "pricing", "freemium", "b2b", "b2c", "marketplace",
        "monetize", "revenue", "enterprise", "smb", "merchant", "checkout",
        "rental", "lease", "commission", "fee", "affordable", "low-cost", "paid",
    }
)

_REGULATORY_TRUST_CUES = frozenset(
    {
        "health", "healthcare", "medical", "patient", "patients", "clinic",
        "clinical", "diagnosis", "therapy", "mental", "eldercare", "elderly",
        "child", "children", "student", "students", "school", "education",
        "finance", "financial", "banking", "credit", "insurance", "legal",
        "privacy", "security", "compliance", "safety", "food", "medicine",
        "telemedicine", "agriculture", "crop", "soil", "water",
    }
)

_SERVICE_LOGISTICS_CUES = frozenset(
    {
        "service", "consulting", "delivery", "logistics", "supply", "chain",
        "booking", "dispatch", "maintenance", "repair", "inspection", "training",
        "tutoring", "coaching", "matching", "network", "micro-logistics",
    }
)


class HeuristicIdeaInterpreter:
    """Extracts structured idea representations using domain-agnostic Python heuristics."""

    def interpret(self, raw_idea: str) -> InterpretedIdea:
        """Parse a natural-language idea into structured dimensions and uncertainties."""
        cleaned = " ".join(raw_idea.strip().split())
        if not cleaned:
            raise ValueError("Idea description cannot be empty.")

        tokens = self._tokenize(cleaned)
        token_set = set(tokens)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]

        summary = self._build_summary(cleaned, sentences)
        target_audience = self._extract_audience(cleaned)
        problem_statement = self._extract_problem(cleaned, sentences, tokens)
        proposed_solution = self._extract_solution(cleaned, sentences)
        capabilities = self._extract_capabilities(cleaned)
        potential_domains = self._extract_open_domains(cleaned, tokens, token_set)
        uncertainties = self._detect_uncertainties(
            cleaned, token_set, target_audience, capabilities
        )
        dimensions = self._build_research_dimensions(
            cleaned, token_set, target_audience, capabilities, potential_domains
        )

        return InterpretedIdea(
            raw_idea=raw_idea.strip(),
            summary=summary,
            problem_statement=problem_statement,
            proposed_solution=proposed_solution,
            target_audience=target_audience,
            capabilities=capabilities,
            potential_domains=potential_domains,
            research_dimensions=dimensions,
            uncertainties=uncertainties,
        )

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*", text.lower())

    @staticmethod
    def _build_summary(cleaned: str, sentences: list[str]) -> str:
        first = sentences[0] if sentences else cleaned
        if len(first) <= 180:
            return first
        return first[:177].rstrip() + "..."

    def _extract_audience(self, text: str) -> list[str]:
        patterns = (
            r"\b(?:for|helps?|helping|aimed at|targeting|built for|designed for|enabling|used by|connecting)\s+"
            r"([A-Za-z0-9][A-Za-z0-9\s,&/\-]{2,55}?)"
            r"(?=\s+(?:to|who|that|which|with|via|using|by|through|in|on|at|without|when|where)\b|[.,;!?]|$)"
        )
        audiences: list[str] = []
        for match in re.finditer(patterns, text, flags=re.IGNORECASE):
            candidate = " ".join(match.group(1).strip(" ,.-").split())
            lower_cand = candidate.lower()
            if not candidate or len(candidate) < 3:
                continue
            # Skip matches that look like pure technical objects rather than user groups
            if lower_cand in {"this", "that", "it", "them", "example"}:
                continue
            if candidate not in audiences:
                audiences.append(candidate)

        if not audiences:
            return ["Unspecified end users / stakeholders (needs investigation)"]
        return audiences[:4]

    def _extract_problem(
        self, cleaned: str, sentences: list[str], tokens: list[str]
    ) -> str:
        for sentence in sentences:
            low = sentence.lower()
            if any(marker in low for marker in _PROBLEM_MARKERS):
                return sentence

        # Look for "without X" or "instead of X" friction clauses
        without_match = re.search(
            r"\b(without\s+[^.,;!?]{4,70})", cleaned, flags=re.IGNORECASE
        )
        if without_match:
            return f"Operating {without_match.group(1).strip()} creates access or usability barriers."

        salient = [t for t in tokens if t not in _STOPWORDS][:5]
        topic = ", ".join(salient) if salient else "the target workflow"
        return f"Unmet workflow, access, or efficiency needs around {topic}."

    def _extract_solution(self, cleaned: str, sentences: list[str]) -> str:
        mechanism_match = re.search(
            r"\b((?:using|via|through|powered by|combining|leveraging)\s+[^.!?]{5,110})",
            cleaned,
            flags=re.IGNORECASE,
        )
        if mechanism_match:
            base = sentences[0] if sentences else cleaned
            if mechanism_match.group(1).lower() in base.lower():
                return base
            return f"{base} ({mechanism_match.group(1).strip()})"
        return sentences[0] if sentences else cleaned

    def _extract_capabilities(self, text: str) -> list[str]:
        capabilities: list[str] = []

        # 1. Gerund / action verb phrases ("automating X", "tracking Y", "predicting Z")
        action_pattern = (
            r"\b((?:automat|track|monitor|detect|predict|analyz|connect|match|"
            r"deliver|teach|generat|optimiz|schedul|diagnos|alert|translating|"
            r"translat|recommend|manag|measur|verif|streamlin)[a-z]*\s+"
            r"[a-zA-Z0-9\s\-]{2,40}?)"
            r"(?=\s+(?:for|to|with|via|using|through|and|or|in|on|without)\b|[.,;!?]|$)"
        )
        for match in re.finditer(action_pattern, text, flags=re.IGNORECASE):
            phrase = " ".join(match.group(1).strip(" ,.-").split())
            if phrase and phrase.lower() not in {c.lower() for c in capabilities}:
                capabilities.append(phrase)

        # 2. Compound feature/modality descriptors ("offline solar-powered ...", "peer-to-peer ...")
        modality_pattern = (
            r"\b((?:offline|solar-powered|low-cost|real-time|automated|ai-powered|"
            r"voice-based|mobile|portable|peer-to-peer|open-source|modular|biodegradable)"
            r"(?:\s+[a-zA-Z0-9\-]+){0,2})"
        )
        for match in re.finditer(modality_pattern, text, flags=re.IGNORECASE):
            phrase = " ".join(match.group(1).strip(" ,.-").split())
            if phrase and phrase.lower() not in {c.lower() for c in capabilities}:
                capabilities.append(phrase)

        # 3. Fallback: extract "to <verb> <object>" phrases
        if len(capabilities) < 2:
            infinitive_pattern = (
                r"\bto\s+([a-zA-Z]+\s+[a-zA-Z0-9\-]+(?:\s+[a-zA-Z0-9\-]+)?)"
                r"(?=\s+(?:for|with|via|using|in|on|without|and)\b|[.,;!?]|$)"
            )
            for match in re.finditer(infinitive_pattern, text, flags=re.IGNORECASE):
                phrase = " ".join(match.group(1).strip(" ,.-").split())
                if phrase and phrase.lower() not in {c.lower() for c in capabilities}:
                    capabilities.append(phrase)

        return capabilities[:6]

    def _extract_open_domains(
        self, text: str, tokens: list[str], token_set: set[str]
    ) -> list[str]:
        """Derive open-ended domain descriptors from idea terms + modality signals."""
        domains: list[str] = []

        # Modality/nature descriptors (not rigid vertical buckets)
        if token_set & _HARDWARE_CUES:
            domains.append("physical product / hardware")
        if token_set & _SOFTWARE_AI_CUES:
            domains.append("software / digital tooling")
        if token_set & _SERVICE_LOGISTICS_CUES:
            domains.append("service / operations")
        if token_set & _SOCIAL_IMPACT_CUES:
            domains.append("social impact / community access")

        # Open-vocabulary subject terms directly from the idea itself
        seen = set()
        subject_terms: list[str] = []
        for tok in tokens:
            if tok in _STOPWORDS or len(tok) < 4 or tok.isdigit():
                continue
            if tok not in seen:
                seen.add(tok)
                subject_terms.append(tok)

        for term in subject_terms[:6]:
            if term not in domains:
                domains.append(term)

        return domains[:8] if domains else ["interdisciplinary / emerging"]

    def _detect_uncertainties(
        self,
        text: str,
        token_set: set[str],
        audience: list[str],
        capabilities: list[str],
    ) -> list[str]:
        uncertainties: list[str] = []
        low = text.lower()

        if any("unspecified" in a.lower() for a in audience):
            uncertainties.append(
                "Primary target user segment and distinction between end user and payer."
            )

        has_commercial_cue = bool(token_set & _COMMERCIAL_CUES)
        has_social_cue = bool(token_set & _SOCIAL_IMPACT_CUES)
        if not has_commercial_cue and not has_social_cue:
            uncertainties.append(
                "Unclear monetization, pricing, or financial sustainability model."
            )
        elif has_social_cue and not has_commercial_cue:
            uncertainties.append(
                "Long-term funding mechanism (grants, institutional buyers, or earned revenue)."
            )

        if token_set & _HARDWARE_CUES:
            uncertainties.append(
                "Unit manufacturing cost, supply chain feasibility, and field maintenance."
            )

        if "offline" in low or "rural" in low or "low-income" in low:
            uncertainties.append(
                "Distribution, user onboarding, and reliability under low-infrastructure conditions."
            )

        if token_set & _REGULATORY_TRUST_CUES:
            uncertainties.append(
                "Regulatory requirements, accuracy/safety validation, and institutional trust barriers."
            )

        if token_set & {"ai", "ml", "predict", "predictive", "diagnosis", "agent", "automated"}:
            uncertainties.append(
                "Data quality, edge-case reliability, and human oversight requirements."
            )

        if not capabilities:
            uncertainties.append(
                "Core functional scope and concrete technical/operational mechanism."
            )

        uncertainties.append(
            "Switching friction against entrenched habits and manual workarounds."
        )
        return uncertainties

    def _build_research_dimensions(
        self,
        text: str,
        token_set: set[str],
        audience: list[str],
        capabilities: list[str],
        domains: list[str],
    ) -> list[ResearchDimension]:
        subject_hint = ", ".join(domains[:3])
        audience_hint = audience[0]
        dimensions: list[ResearchDimension] = [
            ResearchDimension(
                name="competitors",
                description=f"Direct and indirect offerings operating around {subject_hint}.",
                rationale="Establish baseline landscape and existing solutions.",
                key_questions=[
                    f"What existing products or organizations address similar needs for {audience_hint}?",
                    "How do existing offerings position themselves?",
                ],
            ),
            ResearchDimension(
                name="alternatives",
                description="Non-obvious substitutes, manual workflows, and adjacent workarounds.",
                rationale="Many new ideas compete against status-quo habits rather than direct startups.",
                key_questions=[
                    f"How does {audience_hint} currently cope without this solution?",
                    "What low-tech or adjacent alternatives exist?",
                ],
            ),
            ResearchDimension(
                name="audience_pain_points",
                description=f"Workflow friction, constraints, and adoption drivers for {audience_hint}.",
                rationale="Validate whether the inferred problem is severe enough to motivate change.",
                key_questions=[
                    f"What are the primary frustrations experienced by {audience_hint}?",
                    "What prevents adoption of current solutions?",
                ],
            ),
        ]

        if capabilities or (token_set & (_SOFTWARE_AI_CUES | _HARDWARE_CUES)):
            dimensions.append(
                ResearchDimension(
                    name="capabilities",
                    description="Feature parity, technical mechanisms, and functional differentiation.",
                    rationale="Compare proposed capabilities against existing offerings.",
                    key_questions=[
                        "Which capabilities are table-stakes vs. genuinely differentiating?",
                        "What technical or operational constraints affect delivery?",
                    ],
                )
            )

        if (token_set & _SOCIAL_IMPACT_CUES) and not (token_set & _COMMERCIAL_CUES):
            dimensions.append(
                ResearchDimension(
                    name="sustainability_funding",
                    description="Funding models, institutional sponsorship, and cost recovery.",
                    rationale="Social/public-good ideas depend on sustainable non-commercial or hybrid models.",
                    key_questions=[
                        "How do comparable initiatives fund ongoing operations?",
                        "Who pays versus who benefits?",
                    ],
                )
            )
        else:
            dimensions.append(
                ResearchDimension(
                    name="business_model_pricing",
                    description="Monetization structures, pricing tiers, and unit economics.",
                    rationale="Understand willingness to pay and prevailing economic models.",
                    key_questions=[
                        "How do comparable solutions price and package their offering?",
                        "Are upfront hardware/setup costs or recurring fees standard?",
                    ],
                )
            )

        if token_set & (_HARDWARE_CUES | _REGULATORY_TRUST_CUES | _SERVICE_LOGISTICS_CUES):
            dimensions.append(
                ResearchDimension(
                    name="risks_constraints",
                    description="Operational, regulatory, physical deployment, and trust limitations.",
                    rationale="Hardware, regulated, or field-deployed ideas face non-software failure modes.",
                    key_questions=[
                        "What regulatory, safety, or physical deployment barriers apply?",
                        "Where do existing solutions fail in practice?",
                    ],
                )
            )
        else:
            dimensions.append(
                ResearchDimension(
                    name="risks_constraints",
                    description="Adoption friction, competitive moats, and execution risks.",
                    rationale="Identify structural vulnerabilities early.",
                    key_questions=[
                        "What technical, trust, or distribution risks could stall adoption?",
                        "What weaknesses do current competitors exhibit?",
                    ],
                )
            )

        return dimensions
