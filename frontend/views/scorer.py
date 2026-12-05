
from typing import Optional

import requests
import streamlit as st

from frontend.service import api_client
from frontend.components.score_display import display_overall_score
from frontend.components.strengths_issues import (
    display_strengths,
    display_critical_issues,
)
from frontend.components.jd_comparison import display_jd_comparison
from frontend.components.detailed_feedback import display_detailed_feedback
from frontend.components.action_items import display_action_items
from frontend.components.recommendations import display_recommendations


def _read_jd(jd_file, jd_text: str) -> str:
    if jd_text:
        return jd_text.strip()

    if jd_file is None:
        return ""

    if jd_file.name.lower().endswith(".txt"):
        return jd_file.getvalue().decode("utf-8", errors="ignore")

    st.warning("Please upload a .txt JD file or paste the JD text.")
    return ""


def _show_backend_error(exc: Exception) -> None:
    if isinstance(exc, requests.ConnectionError):
        st.error("Could not reach backend. Check whether uvicorn is running.")
    elif isinstance(exc, requests.Timeout):
        st.error("Backend took too long to respond. Check server logs.")
    elif isinstance(exc, requests.HTTPError) and exc.response is not None:
        try:
            detail = exc.response.json().get("detail", exc.response.text)
        except ValueError:
            detail = exc.response.text
        st.error(f"Backend error {exc.response.status_code}: {detail}")
    else:
        st.error(f"Unexpected error: {exc}")


def _get_issues(analysis: dict) -> list:
    return [
        issue
        for issue in (analysis.get("detailed_feedback") or [])
        if isinstance(issue, dict)
    ]


def _collect_actions(analysis: dict) -> list:
    severity_rank = {
        "critical": 0,
        "high": 1,
        "medium": 2,
        "low": 3,
    }

    actions = []

    for issue in _get_issues(analysis):
        severity = str(issue.get("severity_level", "medium")).lower()
        title = issue.get("issue_title", "General improvement")
        issue_actions = issue.get("action_items") or []

        if not issue_actions and issue.get("how_to_fix"):
            issue_actions = [issue["how_to_fix"]]

        for action in issue_actions:
            if action:
                actions.append((severity, title, str(action)))

    if not actions:
        fallback = (
            analysis.get("critical_issues")
            or analysis.get("issues_summary")
            or analysis.get("suggestions")
            or []
        )
        for item in fallback:
            actions.append(("medium", "General improvement", str(item)))

    actions.sort(key=lambda item: severity_rank.get(item[0], 99))
    return actions


def _summary_text(analysis: dict) -> str:
    score = analysis.get("ATS_score", analysis.get("ats_score", 0))

    lines = [
        "ATS RESUME ANALYSIS SUMMARY",
        "=" * 35,
        f"ATS Score: {float(score or 0):.0f}/100",
        "",
        "STRENGTHS",
    ]

    strengths = analysis.get("strengths") or []
    lines.extend(
        [f"- {item}" for item in strengths]
        if strengths else ["- No data available"]
    )

    lines.extend(["", "CRITICAL ISSUES"])
    issues = (
        analysis.get("critical_issues")
        or analysis.get("issues_summary")
        or []
    )
    lines.extend(
        [f"- {item}" for item in issues]
        if issues else ["- No data available"]
    )

    lines.extend(["", "SUGGESTIONS"])
    suggestions = analysis.get("suggestions") or []
    lines.extend(
        [f"- {item}" for item in suggestions]
        if suggestions else ["- No data available"]
    )

    return "\n".join(lines)


def _checklist_text(analysis: dict) -> str:
    lines = [
        "ATS RESUME IMPROVEMENT CHECKLIST",
        "=" * 40,
        "",
    ]

    issues = _get_issues(analysis)

    for issue in issues:
        title = issue.get("issue_title", "Resume improvement")
        lines.append(f"[ ] {title}")

        actions = issue.get("action_items") or []
        if not actions and issue.get("how_to_fix"):
            actions = [issue["how_to_fix"]]

        for action in actions:
            lines.append(f"    [ ] {action}")

        lines.append("")

    if not issues:
        fallback = (
            analysis.get("critical_issues")
            or analysis.get("issues_summary")
            or analysis.get("suggestions")
            or []
        )
        for item in fallback:
            lines.append(f"[ ] {item}")

    if len(lines) <= 4:
        lines.append("[ ] Review resume formatting and content.")

    lines.extend(["", "Complete these tasks before applying for jobs."])
    return "\n".join(lines)


def _quick_action_text(analysis: dict) -> str:
    actions = _collect_actions(analysis)

    lines = [
        "ATS RESUME QUICK ACTION PLAN",
        "=" * 35,
        "",
    ]

    if not actions:
        return "\n".join(lines + ["No specific action items available."])

    for index, (severity, title, action) in enumerate(actions, start=1):
        lines.append(f"{index}. [{severity.upper()}] {title}")
        lines.append(f"   Action: {action}")
        lines.append("")

    return "\n".join(lines)


def _render_upload_area(analysis_mode: str):
    left, right = st.columns(2)

    with left:
        st.markdown("### Upload Resume")
        resume_file = st.file_uploader(
            "Choose your resume file",
            type=["pdf", "doc", "docx"],
            help="Supported: PDF, DOC, DOCX (max 5 MB)",
            key="resume_upload",
        )

        if resume_file:
            st.success(
                f"{resume_file.name} ({resume_file.size / 1024:.1f} KB)"
            )

    jd_file: Optional[object] = None
    jd_text = ""

    with right:
        st.markdown("### Job Description")

        if analysis_mode == "Job Description Comparison":
            jd_method = st.radio(
                "Input method:",
                ["Paste Text", "Upload .txt File"],
                horizontal=True,
                key="jd_input_method",
            )

            if jd_method == "Upload .txt File":
                jd_file = st.file_uploader(
                    "Choose JD file (.txt only)",
                    type=["txt"],
                    key="jd_upload",
                )
                if jd_file:
                    st.success(jd_file.name)
            else:
                jd_text = st.text_area(
                    "Paste job description text:",
                    height=200,
                    placeholder="Paste the JD here...",
                    key="jd_text",
                )
                if jd_text:
                    st.success(f"{len(jd_text)} characters")
        else:
            st.info(
                "Switch to Job Description Comparison mode "
                "to enable JD matching."
            )

    return resume_file, jd_file, jd_text


def _render_fallback_details(analysis: dict) -> None:
    """Display available analysis fields if detailed feedback is empty."""

    detailed_feedback = _get_issues(analysis)

    if detailed_feedback:
        display_detailed_feedback(analysis)
    else:
        st.info(
            "Individual detailed feedback was not returned by the backend. "
            "Showing other available analysis details."
        )

    sections = [
        ("Issues Summary", analysis.get("issues_summary")),
        ("Critical Issues", analysis.get("critical_issues")),
        ("Improvement Suggestions", analysis.get("suggestions")),
        ("Warnings", analysis.get("warnings")),
        ("Strengths", analysis.get("strengths")),
        ("Detected Skills", analysis.get("skills")),
        ("Matched Keywords", analysis.get("matched_keywords")),
        ("Missing Keywords", analysis.get("missing_keywords")),
    ]

    has_content = bool(detailed_feedback)

    for heading, items in sections:
        if items:
            has_content = True
            st.markdown(f"#### {heading}")
            for item in items:
                st.markdown(f"- {item}")

    interpretation = analysis.get("interpretation")
    if interpretation:
        has_content = True
        st.markdown(
            f"#### Score Interpretation\n\n{interpretation}"
        )

    if not has_content:
        st.warning("No detailed analysis data was returned by the backend.")
        st.write("Available response fields:", list(analysis.keys()))


def _display_analysis(analysis: dict) -> None:
    display_overall_score(analysis)
    st.markdown("---")

    display_strengths(analysis.get("strengths") or [])
    st.markdown("---")

    display_critical_issues(analysis)
    st.markdown("---")

    jd_comparison = (
        analysis.get("jd_comparison")
        or analysis.get("jd_match_analysis")
    )

    if jd_comparison:
        display_jd_comparison(jd_comparison)
        st.markdown("---")

    with st.expander(
        "Detailed Analysis - View Full Feedback",
        expanded=True,
    ):
         _render_fallback_details(analysis)

    detailed_feedback = analysis.get("detailed_feedback") or []
    has_action_items = any(
            issue.get("action_items")
            for issue in detailed_feedback
            if isinstance(issue, dict)
        ) or bool(analysis.get("suggestions"))

    has_recommendations = bool(analysis.get("suggestions"))

    if has_action_items:
        st.markdown("---")

    display_action_items(analysis)

    if has_action_items and has_recommendations:
        st.markdown("---")

    display_recommendations(analysis)


def _render_export_buttons(analysis: dict) -> None:
    st.markdown("---")
    st.markdown("## Export Results")
    st.caption(
        "Download your ATS report, summary, improvement checklist "
        "and prioritized action plan."
    )

    if st.button(
        "Generate PDF Report",
        use_container_width=True,
        type="primary",
        key="generate_pdf_report",
    ):
        try:
            with st.spinner("Generating PDF report..."):
                pdf_bytes = api_client.generate_pdf(
                    analysis,
                    access_token=st.session_state["access_token"],
                )

            st.session_state["scorer_pdf_bytes"] = pdf_bytes
            st.success("PDF report generated successfully.")

        except requests.RequestException as exc:
            _show_backend_error(exc)

    col1, col2 = st.columns(2)

    with col1:
        if st.session_state.get("scorer_pdf_bytes"):
            st.download_button(
                "Download PDF",
                data=st.session_state["scorer_pdf_bytes"],
                file_name="ats_resume_report.pdf",
                mime="application/pdf",
                use_container_width=True,
                key="download_pdf_report",
            )

        st.download_button(
            "Download Summary",
            data=_summary_text(analysis),
            file_name="ats_summary.txt",
            mime="text/plain",
            use_container_width=True,
            key="download_summary",
        )

    with col2:
        st.download_button(
            "Download Checklist",
            data=_checklist_text(analysis),
            file_name="ats_improvement_checklist.txt",
            mime="text/plain",
            use_container_width=True,
            key="download_checklist",
        )

        st.download_button(
            "Download Quick Action",
            data=_quick_action_text(analysis),
            file_name="ats_quick_action_plan.txt",
            mime="text/plain",
            use_container_width=True,
            key="download_quick_action",
        )


def render() -> None:
    st.title("ATS Resume Scorer")
    st.markdown(
        "Upload your resume and optionally a job description "
        "for a comprehensive analysis."
    )

    with st.sidebar:
        st.markdown("---")
        st.markdown("## Analysis Options")
        st.info(
            "**General ATS Score:** Resume only - overall compatibility.\n\n"
            "**JD Comparison:** Resume + job description - targeted match analysis."
        )

    st.markdown("---")

    analysis_mode = st.radio(
        "Select Analysis Mode:",
        [
            "General ATS Score",
            "Job Description Comparison",
        ],
        horizontal=True,
    )

    st.markdown("---")

    resume_file, jd_file, jd_text = _render_upload_area(analysis_mode)

    st.markdown("---")

    # Restore previous analysis after navigating to another page.
    if not resume_file:
        st.info("Upload your resume to begin.")
        analysis = st.session_state.get("scorer_analysis")

        if analysis:
            _display_analysis(analysis)
            _render_export_buttons(analysis)
        return

    access_token = st.session_state.get("access_token")
    if not access_token:
        st.warning("Sign in from the sidebar to analyze a resume.")
        return

    _, mid, _ = st.columns([1, 2, 1])

    with mid:
        analyze = st.button(
            "Analyze Resume",
            use_container_width=True,
            type="primary",
        )

    if not analyze:
        analysis = st.session_state.get("scorer_analysis")

        if analysis:
            _display_analysis(analysis)
            _render_export_buttons(analysis)
        return

    st.session_state.pop("scorer_pdf_bytes", None)
    st.session_state.pop("scorer_analysis", None)

    job_description = (
        _read_jd(jd_file, jd_text)
        if analysis_mode == "Job Description Comparison"
        else ""
    )

    try:
        with st.spinner(
            "Analyzing your resume... this can take 10-30 seconds."
        ):
            analysis = api_client.analyze_resume(
                resume_file=resume_file,
                access_token=access_token,
                job_description=job_description,
            )

    except requests.RequestException as exc:
        _show_backend_error(exc)
        return

    st.session_state["original_resume_file"] = {
        "name": resume_file.name,
        "type": resume_file.type,
        "data": resume_file.getvalue(),
    }

    st.session_state["scorer_analysis"] = analysis
    st.success("Analysis complete!")

    _display_analysis(analysis)
    _render_export_buttons(analysis)
