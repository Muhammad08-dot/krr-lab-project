import html
from typing import Optional
from src.progress import ProgressTracker, WORKFLOW_STEPS

_OWNER_COLORS = {
    "Parent": "#8b5cf6",         # purple
    "Research Agent": "#14b8a6", # teal
    "Report Agent": "#f97316",   # coral
    "User": "#64748b",           # gray
}

_MAIN_FLOW = [
    "user_input",
    "safety_check",
    "prescription_read",
    "clarify",
    "research",
    "medicine_schedule",
    "report_draft",
    "verify",
    "export",
]


def render_workflow(tracker_state: Optional[ProgressTracker]) -> str:
    """Render a theme-safe HTML/CSS live workflow diagram for Streamlit."""
    if tracker_state is None:
        tracker_state = ProgressTracker()

    steps = tracker_state.steps
    retry_n = tracker_state.retry_count
    redraft_n = tracker_state.redraft_count

    css = """
    <style>
      .wf-wrap { font-family: system-ui, -apple-system, sans-serif; padding: 6px 2px; }
      @keyframes wf-pulse {
        0%   { box-shadow: 0 0 0 0 rgba(139, 92, 246, 0.55); }
        70%  { box-shadow: 0 0 0 10px rgba(139, 92, 246, 0); }
        100% { box-shadow: 0 0 0 0 rgba(139, 92, 246, 0); }
      }
      .wf-node {
        border-radius: 10px;
        padding: 9px 12px;
        margin: 0 auto;
        max-width: 520px;
        transition: all 0.2s ease;
        border: 2px solid rgba(148, 163, 184, 0.45);
        background: rgba(148, 163, 184, 0.08);
      }
      .wf-node.pending { opacity: 0.62; border-style: solid; }
      .wf-node.active {
        opacity: 1;
        border-width: 2.5px;
        background: rgba(139, 92, 246, 0.14);
        animation: wf-pulse 1.4s infinite;
      }
      .wf-node.done { opacity: 1; background: rgba(20, 184, 166, 0.12); }
      .wf-node.skipped { opacity: 0.55; border-style: dashed; }
      .wf-node.failed { opacity: 1; border-color: #ef4444 !important; background: rgba(239, 68, 68, 0.14); }
      .wf-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 600; }
      .wf-badge { font-size: 11px; padding: 2px 7px; border-radius: 999px; font-weight: 600; }
      .wf-sub { font-size: 12px; margin-top: 4px; opacity: 0.88; }
      .wf-arrow { text-align: center; font-size: 13px; line-height: 18px; opacity: 0.65; margin: 2px 0; }
      .wf-loop { font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 999px; border: 1px solid rgba(148,163,184,0.5); display: inline-block; margin-left: 6px; }
      .wf-legend { display: flex; flex-wrap: wrap; gap: 12px; justify-content: center; margin-top: 10px; font-size: 12px; opacity: 0.85; }
      .wf-dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }
    </style>
    """

    parts = [css, '<div class="wf-wrap">']

    for idx, sid in enumerate(_MAIN_FLOW):
        st = steps[sid]
        color = _OWNER_COLORS.get(st.owner, "#64748b")
        status = st.status
        border_style = f"border-color: {color};" if status in {"active", "done"} else ""

        if status == "active":
            badge = f'<span class="wf-badge" style="background:{color};color:#fff;">Working...</span>'
        elif status == "done":
            badge = f'<span class="wf-badge" style="background:{color};color:#fff;">✓ Done</span>'
        elif status == "skipped":
            badge = '<span class="wf-badge" style="border:1px dashed #94a3b8;">skipped</span>'
        elif status == "failed":
            badge = '<span class="wf-badge" style="background:#ef4444;color:#fff;">Failed</span>'
        else:
            badge = '<span class="wf-badge" style="opacity:0.6;">pending</span>'

        sub_html = f'<div class="wf-sub">{html.escape(st.message)}</div>' if st.message else ""
        parts.append(
            f'<div class="wf-node {status}" style="{border_style}">'
            f'<div class="wf-head"><span>{html.escape(st.label)} <small style="opacity:0.7;">({html.escape(st.owner)})</small></span>{badge}</div>'
            f'{sub_html}'
            f'</div>'
        )

        # Emergency branch indicator after safety_check
        if sid == "safety_check":
            em = steps["emergency_stop"]
            if em.status in {"active", "done", "failed"}:
                em_color = _OWNER_COLORS["Parent"]
                parts.append('<div class="wf-arrow">↳ Emergency Branch</div>')
                parts.append(
                    f'<div class="wf-node {em.status}" style="border-color:{em_color};">'
                    f'<div class="wf-head"><span>{html.escape(em.label)} (Parent)</span>'
                    f'<span class="wf-badge" style="background:#ef4444;color:#fff;">HALT</span></div>'
                    f'<div class="wf-sub">{html.escape(em.message)}</div></div>'
                )

        if idx < len(_MAIN_FLOW) - 1:
            loop_tag = ""
            if sid == "research":
                loop_tag = f'<span class="wf-loop">↻ Retry {retry_n}/2</span>'
            elif sid == "verify":
                loop_tag = f'<span class="wf-loop">↺ Re-draft {redraft_n}/2</span>'
            parts.append(f'<div class="wf-arrow">↓{loop_tag}</div>')

    # Legend
    parts.append('<div class="wf-legend">')
    for owner, col in _OWNER_COLORS.items():
        parts.append(f'<span><span class="wf-dot" style="background:{col};"></span>{html.escape(owner)}</span>')
    parts.append("</div></div>")
    return "".join(parts)

