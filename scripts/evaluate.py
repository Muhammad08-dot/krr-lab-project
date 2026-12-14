"""PRD Section 11 Evaluation Script: Retrieval, KRR Reasoning, and Demo Scenarios."""
from src.agents.parent_agent import ParentAgent
from src.agents.report_agent import ReportAgent
from src.agents.research_agent import ResearchAgent
from src.grounding import measure_grounding
from src.krr.knowledge_base import HealthKnowledgeGraph
from src.rag.retriever import WhoRetriever

RETRIEVAL_BENCHMARK = [
    ("dengue symptoms and mosquito transmission", "who-dengue"),
    ("malaria global deaths and bed nets", "who-malaria"),
    ("tuberculosis persistent cough and BCG vaccine", "who-tuberculosis"),
    ("seasonal influenza vaccination", "who-influenza"),
    ("covid-19 respiratory symptoms and masks", "who-covid19"),
    ("cholera watery diarrhea and safe water", "who-cholera"),
    ("measles rash and MMR immunization", "who-measles"),
    ("hepatitis b liver infection and jaundice", "who-hepatitis-b"),
    ("diabetes blood glucose and healthy diet", "who-diabetes"),
    ("hypertension high blood pressure and salt", "who-hypertension"),
    ("asthma wheezing and inhalers", "who-asthma"),
    ("rabies dog bite and wound washing", "who-rabies"),
    ("hand hygiene soap and alcohol rub", "who-hand-hygiene"),
    ("vector-borne disease standing water", "who-dengue"),
    ("night sweats and weight loss lung infection", "who-tuberculosis"),
    ("dehydration from contaminated water", "who-cholera"),
    ("type 2 diabetes physical activity", "who-diabetes"),
    ("children chronic wheezing air pollution", "who-asthma"),
    ("post-exposure prophylaxis animal bite", "who-rabies"),
    ("annual flu shot for older adults", "who-influenza"),
]


def main() -> None:
    retriever = WhoRetriever()
    kb = HealthKnowledgeGraph()
    parent = ParentAgent()

    hits = 0
    for query, expected_doc in RETRIEVAL_BENCHMARK:
        results = retriever.retrieve(query, top_k=3)
        if any(r.doc_id == expected_doc for r in results):
            hits += 1

    retrieval_acc = hits / len(RETRIEVAL_BENCHMARK)
    print(f"Retrieval Top-3 Accuracy: {hits}/{len(RETRIEVAL_BENCHMARK)} ({retrieval_acc:.0%}) [Target >= 80%]")

    # KRR check
    krr_passed = 0
    for disease in kb.get_diseases():
        inf = kb.infer(disease)
        if disease in inf.matched_diseases and inf.prevention_measures:
            krr_passed += 1
    print(f"KRR Reasoning Coverage: {krr_passed}/{len(kb.get_diseases())} diseases")

    # Demo scenarios
    s1 = parent.run("Make a Word report on dengue: symptoms, prevention, and statistics.")
    s2 = parent.run("report about fever")
    s3 = parent.run("Prepare a PowerPoint on tuberculosis prevention for students")
    print(f"Demo 1 (Dengue DOCX): {s1.get('output_path')}")
    print(f"Demo 2 (Vague -> Clarify): needs_clarification={s2.get('needs_clarification')}")
    print(f"Demo 3 (TB PPTX): {s3.get('output_path')}")

    # Grounding metric
    res = ResearchAgent().run("dengue symptoms prevention")
    draft = ReportAgent().draft("dengue", res)
    cited, total, pct, unsourced = measure_grounding(draft)
    print(f"Grounding: {cited}/{total} claims ({pct}%) — target >=95%")
    if pct < 95.0 and unsourced:
        print(f"Unsourced sections: {unsourced}")


if __name__ == "__main__":
    main()

