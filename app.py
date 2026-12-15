from pathlib import Path
import streamlit as st

from src.agents.parent_agent import ParentAgent
from src.config import DEMO_STEP_DELAY
from src.progress import ProgressTracker
from src.safety import MEDICAL_DISCLAIMER
from src.schemas import MedicineItem, OutputFormat
from src.ui.workflow_diagram import render_workflow
from src.vision_analyzer import analyze_prescription_image

st.set_page_config(page_title="Carely — WHO-Grounded Health Report Generator", page_icon="🏥", layout="wide")
st.title("Carely: WHO-Grounded Health Report Generator (RAG, LangGraph & CrewAI)")
st.caption(MEDICAL_DISCLAIMER)

if "parent_agent" not in st.session_state:
    st.session_state.parent_agent = ParentAgent()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "rx_result" not in st.session_state:
    st.session_state.rx_result = None
if "last_tracker" not in st.session_state:
    st.session_state.last_tracker = None

with st.sidebar:
    st.header("Report Settings")
    fmt_choice = st.selectbox("Preferred Format", ["auto", "pdf", "docx", "pptx"])
    show_live_workflow = st.checkbox("Show live workflow", value=True)
    st.markdown("---")
    st.header("Doctor Prescription")
    rx_file = st.file_uploader("Upload Prescription Image", type=["png", "jpg", "jpeg", "webp"])
    if rx_file is not None:
        st.image(rx_file, caption="Uploaded Prescription", use_container_width=True)
        if st.button("Analyze Prescription"):
            with st.spinner("Reading prescription with Gemini Vision..."):
                mime = rx_file.type or "image/png"
                st.session_state.rx_result = analyze_prescription_image(rx_file.getvalue(), mime_type=mime)

    if st.session_state.rx_result:
        rx = st.session_state.rx_result
        st.markdown("**Prescription Analysis:**")
        st.info(rx["summary"])
        analysis = rx.get("analysis") or {}
        unclear = analysis.get("unclear_fields") or []
        meds_raw = analysis.get("medicines") or []
        for idx_m, m in enumerate(meds_raw):
            if m.get("unclear_fields"):
                unclear.append(f"Row {idx_m + 1} ({m.get('name') or 'medicine'}): {', '.join(m['unclear_fields'])}")
        if unclear:
            st.error("Unclear fields (please verify): " + " | ".join(unclear))
        st.caption("⚠️ Check this against your paper prescription.")

        import pandas as pd
        df_cols = ["name", "strength", "form", "dose", "frequency_raw", "timing_raw", "duration", "instructions"]
        df_rows = [{c: m.get(c, "") for c in df_cols} for m in meds_raw] or [{c: "" for c in df_cols}]
        edited_df = st.data_editor(pd.DataFrame(df_rows), num_rows="dynamic", use_container_width=True, key="rx_med_editor")

        if st.button("Confirm medicines"):
            confirmed_meds = [
                MedicineItem(
                    name=str(row.get("name", "")).strip(),
                    strength=str(row.get("strength", "")).strip(),
                    form=str(row.get("form", "")).strip(),
                    dose=str(row.get("dose", "")).strip(),
                    frequency_raw=str(row.get("frequency_raw", "")).strip(),
                    timing_raw=str(row.get("timing_raw", "")).strip(),
                    duration=str(row.get("duration", "")).strip(),
                    instructions=str(row.get("instructions", "")).strip(),
                    confidence="high",
                    unclear_fields=[],
                )
                for _, row in edited_df.iterrows()
                if str(row.get("name", "")).strip()
            ]
            topic = rx.get("suggested_topic") or "general health awareness"
            st.session_state.pending_confirmed_meds = confirmed_meds
            st.session_state.pending_auto_prompt = (
                f"Make a detailed health report on {topic}: symptoms, prevention, and risk groups."
            )
            st.rerun()

    st.markdown("---")
    st.markdown("**Demo Scenarios:**")
    st.markdown("- *Make a Word report on dengue: symptoms, prevention, and statistics.*")
    st.markdown("- *report about fever* (triggers clarifying question)")
    st.markdown("- *Prepare a PowerPoint on tuberculosis prevention for students*")


def _render_live_panel(
    tracker: ProgressTracker,
    status_ph,
    diagram_ph,
    log_ph,
    expanded: bool = True,
) -> None:
    if not show_live_workflow:
        return
    status_ph.markdown(f"**Now working:** `{tracker.current_agent}` — *{tracker.current_step_label}*")
    diagram_ph.markdown(render_workflow(tracker), unsafe_allow_html=True)
    with log_ph.container():
        with st.expander("Agent activity log", expanded=expanded):
            for ev in reversed(tracker.events):
                st.text(f"[{ev.timestamp}] [{ev.agent}] ({ev.step_id}:{ev.status}) {ev.message}")


for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if show_live_workflow and st.session_state.last_tracker is not None and not st.session_state.get("pending_auto_prompt"):
    _s_ph = st.empty()
    _d_ph = st.empty()
    _l_ph = st.empty()
    _render_live_panel(st.session_state.last_tracker, _s_ph, _d_ph, _l_ph, expanded=False)

prompt = st.chat_input("Ask for a WHO-grounded health report or describe symptoms...")
has_rx_trigger = False
if st.session_state.get("pending_auto_prompt"):
    prompt = st.session_state.pop("pending_auto_prompt")
    has_rx_trigger = True

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    status_ph = st.empty()
    diagram_ph = st.empty()
    log_ph = st.empty()

    def _on_update(tr: ProgressTracker) -> None:
        _render_live_panel(tr, status_ph, diagram_ph, log_ph, expanded=True)

    tracker = ProgressTracker(on_update=_on_update if show_live_workflow else None, step_delay=DEMO_STEP_DELAY)
    selected_fmt = None if fmt_choice == "auto" else OutputFormat(fmt_choice)
    confirmed_meds = st.session_state.pop("pending_confirmed_meds", None)
    result = st.session_state.parent_agent.run(
        prompt,
        output_format=selected_fmt,
        tracker=tracker,
        has_prescription=has_rx_trigger,
        confirmed_medicines=confirmed_meds,
    )
    st.session_state.last_tracker = tracker
    _render_live_panel(tracker, status_ph, diagram_ph, log_ph, expanded=False)

    with st.chat_message("assistant"):
        st.markdown(result["final_response"])
        sched = result.get("medicine_schedule")
        if sched and sched.rows:
            st.subheader("Doctor's Medicine Schedule (as written)")
            st.table([
                {
                    "Medicine": r.medicine,
                    "Strength": r.strength or "-",
                    "How much": r.how_much,
                    "When": r.when,
                    "Before/after meal": r.before_after_meal,
                    "Duration": r.duration,
                }
                for r in sched.rows
            ])
            cols = st.columns(4)
            for col, slot in zip(cols, ["Morning", "Afternoon", "Evening", "Night"]):
                with col:
                    st.markdown(f"**{slot}**")
                    items = sched.timeline.get(slot, [])
                    st.markdown("\n".join(f"- {it}" for it in items) if items else "_None_")
        out_path = result.get("output_path")
        if out_path and Path(out_path).exists():
            with open(out_path, "rb") as f:
                st.download_button(
                    label=f"Download {Path(out_path).name}",
                    data=f.read(),
                    file_name=Path(out_path).name,
                )
        with st.expander("Agent Execution & KRR Reasoning Log"):
            for entry in result.get("logs", []):
                st.text(f"[{entry.agent}] ({entry.step}): {entry.message}")

    st.session_state.messages.append({"role": "assistant", "content": result["final_response"]})
