
import requests
import streamlit as st

from frontend.service import api_client


def _show_backend_error(exc: Exception) -> None:
    if isinstance(exc, requests.ConnectionError):
        st.error("Could not reach the backend. Is it running on port 8000?")
    elif isinstance(exc, requests.HTTPError) and exc.response is not None:
        st.error(
            f"Backend returned {exc.response.status_code}: "
            f"{exc.response.text}"
        )
    else:
        st.error(f"Unexpected error: {exc}")


def render() -> None:
    st.title("Analysis History")
    st.markdown("Past analyses saved against your account.")

    access_token = st.session_state.get("access_token")

    if not access_token:
        st.warning("Sign in from the sidebar to view your history.")
        return

    try:
        history = api_client.get_history(access_token)

    except requests.RequestException as exc:
        _show_backend_error(exc)
        return

    if not history:
        st.info(
            "No analyses yet for this account. "
            "Run a scoring on the ATS Scorer page first."
        )

        if st.button("Go to ATS Scorer"):
            st.session_state.current_view = "scorer"
            st.rerun()

        return

    st.markdown(f"**Total analyses:** {len(history)}")
    st.markdown("---")

    for idx, entry in enumerate(history):

        filename = entry.get("filename", "resume")
        analysis = entry.get("analysis_result", {}) or {}

        ats_score = float(
            analysis.get(
                "ATS_score",
                analysis.get(
                    "ats_score",
                    entry.get("ats_score", 0),
                ),
            ) or 0
        )

        created_at = entry.get("created_at", "")
        entry_id = entry.get("id")

        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 1, 1])

            with col1:
                st.markdown(f"**{filename}**")
                st.caption(f"Analysis Date: {created_at}")

            with col2:
                st.metric("ATS Score", f"{ats_score:.0f}/100")

            with col3:
                if entry_id:
                    if st.button(
                        "Delete",
                        key=f"delete_{idx}",
                        type="secondary",
                        use_container_width=True,
                    ):
                        try:
                            api_client.delete_history_entry(
                                str(entry_id),
                                access_token,
                            )

                            st.success("Deleted successfully.")
                            st.rerun()

                        except requests.RequestException as exc:
                            _show_backend_error(exc)
