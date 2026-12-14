from pathlib import Path
import streamlit as st

from src.agents.parent_agent import ParentAgent
from src.safety import MEDICAL_DISCLAIMER
from src.schemas import OutputFormat
from src.vision_analyzer import analyze_prescription_image

st.set_page_config(page_title="WHO-Grounded Health Report Generator", page_icon="🏥", layout="wide")
st.title("WHO-Grounded Multi-Agent Health Report Generator")
st.caption(MEDICAL_DISCLAIMER)

if "parent_agent" not in st.session_state:
    st.session_state.parent_agent = ParentAgent()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "rx_result" not in st.session_state:
    st.session_state.rx_result = None

with st.sidebar:
    st.header("Report Settings")
    fmt_choice = st.selectbox("Preferred Format", ["auto", "pdf", "docx", "pptx"])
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
        if rx.get("suggested_topic"):
            if st.button(f"Generate WHO Report: {rx['suggested_topic']}"):
                auto_prompt = (
                    f"Make a detailed health report on {rx['suggested_topic']}: "
                    "symptoms, prevention, and risk groups."
                )
                selected_fmt = None if fmt_choice == "auto" else OutputFormat(fmt_choice)
                st.session_state.messages.append({"role": "user", "content": auto_prompt})
                res = st.session_state.parent_agent.run(auto_prompt, output_format=selected_fmt)
                st.session_state.messages.append({"role": "assistant", "content": res["final_response"]})
                st.rerun()

    st.markdown("---")
    st.markdown("**Demo Scenarios:**")
    st.markdown("- *Make a Word report on dengue: symptoms, prevention, and statistics.*")
    st.markdown("- *report about fever* (triggers clarifying question)")
    st.markdown("- *Prepare a PowerPoint on tuberculosis prevention for students*")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask for a WHO-grounded health report or describe symptoms...")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    selected_fmt = None if fmt_choice == "auto" else OutputFormat(fmt_choice)
    result = st.session_state.parent_agent.run(prompt, output_format=selected_fmt)

    with st.chat_message("assistant"):
        st.markdown(result["final_response"])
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
