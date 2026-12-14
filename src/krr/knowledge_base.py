from typing import Dict, List, Set
import networkx as nx
from src.schemas import KnowledgeInference, RuleTraceItem


class HealthKnowledgeGraph:
    """Symbolic KRR layer using a NetworkX directed graph and forward-chaining rules."""

    def __init__(self) -> None:
        self.graph = nx.DiGraph()
        self._populate_who_knowledge()

    def _add_disease(
        self,
        disease: str,
        categories: List[str],
        symptoms: List[str],
        preventions: List[str],
        risk_groups: List[str],
    ) -> None:
        d_node = disease.lower()
        self.graph.add_node(d_node, entity_type="Disease", label=disease)

        for cat in categories:
            c_node = cat.lower()
            self.graph.add_node(c_node, entity_type="DiseaseCategory", label=cat)
            self.graph.add_edge(d_node, c_node, relation="belongs_to")

        for sym in symptoms:
            s_node = sym.lower()
            self.graph.add_node(s_node, entity_type="Symptom", label=sym)
            self.graph.add_edge(d_node, s_node, relation="has_symptom")

        for prev in preventions:
            p_node = prev.lower()
            self.graph.add_node(p_node, entity_type="PreventionMeasure", label=prev)
            self.graph.add_edge(d_node, p_node, relation="prevented_by")

        for grp in risk_groups:
            g_node = grp.lower()
            self.graph.add_node(g_node, entity_type="RiskGroup", label=grp)
            self.graph.add_edge(d_node, g_node, relation="high_risk")

    def _populate_who_knowledge(self) -> None:
        """Populate 12 WHO-grounded diseases with symptoms, categories, prevention, and risk groups."""
        diseases = [
            (
                "Dengue",
                ["vector-borne", "infectious", "viral"],
                ["fever", "high fever", "headache", "body aches", "muscle pain", "joint pain", "rash", "nausea", "pain behind eyes"],
                ["eliminate standing water", "use mosquito repellent", "use bed nets", "wear long-sleeved clothing", "community vector control"],
                ["children", "pregnant women", "people in tropical and subtropical areas"],
            ),
            (
                "Malaria",
                ["vector-borne", "infectious", "parasitic"],
                ["fever", "chills", "sweating", "headache", "body aches", "fatigue", "nausea"],
                ["insecticide-treated bed nets", "indoor residual spraying", "antimalarial prophylaxis", "eliminate mosquito breeding sites"],
                ["young children under 5", "pregnant women", "travelers to endemic regions"],
            ),
            (
                "Tuberculosis",
                ["respiratory", "infectious", "bacterial"],
                ["persistent cough", "cough", "fever", "night sweats", "weight loss", "fatigue"],
                ["BCG vaccination", "early detection and treatment", "good ventilation", "cough etiquette", "hand hygiene"],
                ["immunocompromised individuals", "people living with HIV", "close contacts of TB patients", "healthcare workers"],
            ),
            (
                "Influenza",
                ["respiratory", "infectious", "viral"],
                ["fever", "cough", "sore throat", "body aches", "runny nose", "fatigue", "headache"],
                ["annual influenza vaccination", "hand hygiene", "respiratory etiquette", "stay home when sick"],
                ["older adults", "young children", "pregnant women", "people with chronic medical conditions"],
            ),
            (
                "COVID-19",
                ["respiratory", "infectious", "viral"],
                ["fever", "cough", "fatigue", "loss of taste or smell", "sore throat", "headache", "body aches"],
                ["vaccination", "hand hygiene", "wearing masks in crowded spaces", "good indoor ventilation", "physical distancing"],
                ["older adults", "immunocompromised individuals", "people with chronic heart or lung disease"],
            ),
            (
                "Cholera",
                ["waterborne", "infectious", "bacterial"],
                ["acute watery diarrhea", "diarrhea", "dehydration", "vomiting", "leg cramps"],
                ["safe drinking water", "improved sanitation", "hand hygiene with soap", "oral cholera vaccines", "safe food handling"],
                ["communities without safe water", "displaced populations", "young children"],
            ),
            (
                "Measles",
                ["respiratory", "infectious", "viral"],
                ["high fever", "fever", "rash", "cough", "runny nose", "red eyes"],
                ["MMR vaccination", "isolation of infected individuals", "hand hygiene"],
                ["unvaccinated children", "pregnant women", "malnourished children"],
            ),
            (
                "Hepatitis B",
                ["infectious", "viral"],
                ["fatigue", "jaundice", "dark urine", "abdominal pain", "nausea"],
                ["hepatitis B vaccination", "safe blood transfusion screening", "sterile medical equipment"],
                ["infants born to infected mothers", "healthcare workers", "people with multiple sexual partners"],
            ),
            (
                "Diabetes",
                ["non-communicable", "metabolic"],
                ["increased thirst", "frequent urination", "fatigue", "blurred vision", "unexplained weight loss"],
                ["healthy balanced diet", "regular physical activity", "maintaining healthy body weight", "avoiding tobacco"],
                ["adults over 45", "people with family history of diabetes", "people with obesity"],
            ),
            (
                "Hypertension",
                ["non-communicable", "cardiovascular"],
                ["headache", "dizziness", "blurred vision", "nosebleeds"],
                ["reduce salt intake", "regular physical activity", "healthy diet", "limit alcohol", "avoid tobacco"],
                ["older adults", "people with high-sodium diets", "people with obesity"],
            ),
            (
                "Asthma",
                ["non-communicable", "respiratory"],
                ["wheezing", "shortness of breath", "chest tightness", "cough"],
                ["avoiding smoke and allergens", "reducing air pollution exposure", "adhering to prescribed inhalers"],
                ["children", "people exposed to tobacco smoke or air pollution", "people with allergies"],
            ),
            (
                "Rabies",
                ["zoonotic", "infectious", "viral"],
                ["fever", "headache", "tingling at wound site", "hydrophobia", "confusion"],
                ["dog vaccination", "immediate wound washing with soap and water", "post-exposure prophylaxis"],
                ["children in rural areas", "people bitten by stray animals", "veterinarians"],
            ),
        ]
        for d in diseases:
            self._add_disease(*d)

    def get_diseases(self) -> List[str]:
        return [
            data["label"]
            for _, data in self.graph.nodes(data=True)
            if data.get("entity_type") == "Disease"
        ]

    def _get_related(self, disease_node: str, relation: str) -> List[str]:
        results = []
        for _, target, edata in self.graph.out_edges(disease_node, data=True):
            if edata.get("relation") == relation:
                results.append(self.graph.nodes[target]["label"])
        return results

    def infer(self, query_text: str) -> KnowledgeInference:
        """Run forward-chaining symbolic rules over the query text."""
        lowered = query_text.lower()
        trace: List[RuleTraceItem] = []

        matched_diseases: List[str] = []
        categories_set: Set[str] = set()
        preventions_set: Set[str] = set()
        risk_groups_set: Set[str] = set()

        # Check direct disease mentions or symptom overlaps
        disease_nodes = [
            n for n, d in self.graph.nodes(data=True) if d.get("entity_type") == "Disease"
        ]
        symptom_nodes = [
            n for n, d in self.graph.nodes(data=True) if d.get("entity_type") == "Symptom"
        ]

        detected_symptoms = [
            self.graph.nodes[s]["label"]
            for s in symptom_nodes
            if s in lowered
        ]

        for d_node in disease_nodes:
            d_label = self.graph.nodes[d_node]["label"]
            d_symptoms = self._get_related(d_node, "has_symptom")
            overlapping = [s for s in d_symptoms if s.lower() in lowered]

            if d_node in lowered or len(overlapping) >= 1:
                matched_diseases.append(d_label)
                cats = self._get_related(d_node, "belongs_to")
                prevs = self._get_related(d_node, "prevented_by")
                risks = self._get_related(d_node, "high_risk")

                categories_set.update(cats)
                preventions_set.update(prevs)
                risk_groups_set.update(risks)

                # Rule 1: Symptom overlap or topic match -> include disease category as reading topic
                if overlapping:
                    trace.append(
                        RuleTraceItem(
                            rule_id="R1_SYMPTOM_OVERLAP",
                            rule_name="Symptom Overlap Topic Inclusion",
                            condition=f"Reported symptoms {overlapping} overlap with {d_label}",
                            conclusion=f"Include {d_label} (categories: {', '.join(cats)}) as an informational topic (not a diagnosis).",
                            matched_entities=[d_label] + overlapping,
                        )
                    )
                else:
                    trace.append(
                        RuleTraceItem(
                            rule_id="R1_TOPIC_MATCH",
                            rule_name="Direct Disease Topic Match",
                            condition=f"Query explicitly mentions {d_label}",
                            conclusion=f"Retrieve WHO facts and categories ({', '.join(cats)}) for {d_label}.",
                            matched_entities=[d_label],
                        )
                    )

        # Rule 2: Vector-borne -> include vector-control measures
        include_vector_control = "vector-borne" in {c.lower() for c in categories_set}
        if include_vector_control:
            vector_measures = [
                m for m in preventions_set
                if any(k in m.lower() for k in ["mosquito", "vector", "standing water", "bed net", "spraying"])
            ]
            trace.append(
                RuleTraceItem(
                    rule_id="R2_VECTOR_BORNE_CONTROL",
                    rule_name="Vector-Borne Prevention Rule",
                    condition="Matched disease belongs to category 'vector-borne'",
                    conclusion=f"Include vector-control prevention measures: {', '.join(vector_measures) or 'mosquito/vector control'}.",
                    matched_entities=["vector-borne"] + vector_measures,
                )
            )

        # Rule 3: High-risk groups -> add dedicated At-risk groups section
        include_at_risk = len(risk_groups_set) > 0
        if include_at_risk:
            trace.append(
                RuleTraceItem(
                    rule_id="R3_HIGH_RISK_GROUPS",
                    rule_name="At-Risk Groups Section Rule",
                    condition="Topic has documented high-risk populations",
                    conclusion="Add dedicated 'At-risk groups' section to the report.",
                    matched_entities=sorted(risk_groups_set),
                )
            )

        # Rule 4: Respiratory / hand hygiene
        if "respiratory" in {c.lower() for c in categories_set} or "hand hygiene" in lowered:
            preventions_set.add("hand hygiene")
            trace.append(
                RuleTraceItem(
                    rule_id="R4_HYGIENE_PREVENTION",
                    rule_name="Respiratory & Hand Hygiene Rule",
                    condition="Topic involves respiratory or infectious transmission",
                    conclusion="Include hand hygiene and respiratory etiquette prevention measures.",
                    matched_entities=["respiratory", "hand hygiene"],
                )
            )

        return KnowledgeInference(
            matched_diseases=sorted(set(matched_diseases)),
            disease_categories=sorted(categories_set),
            prevention_measures=sorted(preventions_set),
            high_risk_groups=sorted(risk_groups_set),
            include_at_risk_section=include_at_risk,
            include_vector_control_section=include_vector_control,
            reasoning_trace=trace,
        )

