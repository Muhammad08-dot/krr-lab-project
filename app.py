from pathlib import Path
import streamlit as st

from src.agents.parent_agent import ParentAgent
from src.safety import MEDICAL_DISCLAIMER
from src.schemas import OutputFormat

st.set_page_config(page_title="WHO-Grounded Health Report Generator", page_icon="🏥", layout="wide")
st.title("WHO-Grounded Multi-Agent Health Report Generator")
st.caption(MEDICAL_DISCLAIMER)

if "parent_agent" not in st.session_state:
    st.session_state.parent_agent = ParentAgent()
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Report Settings")
    fmt_choice = st.selectbox("Preferred Format", ["auto", "pdf", "docx", "pptx"])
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

