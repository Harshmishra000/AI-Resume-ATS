import streamlit as st


def render():
    """Render the resources page"""
    
    st.title("📚 Resources & Tips")
    st.markdown("Learn how to optimize your resume for ATS systems")
    
    # ATS Tips
    st.markdown("## 🎯 ATS Optimization Tips")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### ✅ Do's
        - Use standard section headings
        - Include relevant keywords from job description
        - Use simple, clean formatting
        - List skills explicitly
        - Quantify achievements with numbers
        - Use standard fonts (Arial, Calibri, Times New Roman)
        - Save as PDF or DOCX
        """)
    
    with col2:
        st.markdown("""
        ### ❌ Don'ts
        - Avoid tables and text boxes
        - Don't use headers/footers for important info
        - Avoid images and graphics
        - Don't use unusual fonts
        - Avoid columns (use single column layout)
        - Don't keyword stuff
        - Avoid abbreviations without spelling out first
        """)
    
    st.markdown("---")
    
    # Common ATS Keywords
    st.markdown("## 🔑 Common ATS Keywords by Industry")
    
    tab1, tab2, tab3 = st.tabs(["💻 Tech", "💼 Business", "🎨 Creative"])
    
    with tab1:
        st.markdown("""
        **Software Development:**
        - Programming languages (Python, Java, JavaScript)
        - Frameworks (React, Django, Spring)
        - Tools (Git, Docker, Kubernetes)
        - Methodologies (Agile, Scrum, CI/CD)
        """)
    
    with tab2:
        st.markdown("""
        **Business & Management:**
        - Project management
        - Stakeholder engagement
        - Budget management
        - Strategic planning
        - Team leadership
        """)
    
    with tab3:
        st.markdown("""
        **Creative & Design:**
        - Adobe Creative Suite
        - UI/UX Design
        - Wireframing & Prototyping
        - Brand identity
        - Visual communication
        """)
    
    st.markdown("---")
    
    # Resume Templates
   
    # ATS-Friendly Resume Generator
    st.markdown("## 📄 ATS-Friendly Resume Templates")
    st.markdown(
        "Convert your analyzed resume into a clean, professional "
        "ATS-compatible format. Your original resume details will be preserved."
    )

    analysis = st.session_state.get("scorer_analysis")
    access_token = st.session_state.get("access_token")

    parsed_resume = (
        analysis.get("parsed_resume", {})
        if isinstance(analysis, dict)
        else {}
    )

    if not parsed_resume:
        st.info(
            "Please upload and analyze your resume on the ATS Scorer page "
            "first. Your extracted resume details will appear here."
        )

    elif not access_token:
        st.warning("Please log in again to generate your resume.")

    else:
        st.markdown("### Resume Preview")

        preview_sections = [
            ("Contact Information", [
                ("Name", "name"),
                ("Email", "email"),
                ("Phone", "phone"),
                ("LinkedIn", "linkedin"),
                ("GitHub", "github"),
            ]),
            ("Professional Summary", [
                ("Summary", "professional_summary"),
            ]),
        ]

        for section_title, fields in preview_sections:
            section_values = [
                (label, parsed_resume.get(key))
                for label, key in fields
                if parsed_resume.get(key)
            ]

            if section_values:
                st.markdown(f"**{section_title}**")
                for label, value in section_values:
                    st.markdown(f"**{label}:** {value}")

        for key, section_title in [
            ("experience", "Experience"),
            ("projects", "Projects"),
            ("education", "Education"),
            ("skills", "Skills"),
            ("certifications", "Certifications"),
        ]:
            items = parsed_resume.get(key, [])

            if items:
                st.markdown(f"**{section_title}**")
                for item in items:
                    if isinstance(item, dict):
                        details = [
                            str(value).strip()
                            for value in item.values()
                            if value and not isinstance(value, (dict, list))
                        ]
                        if details:
                            st.markdown(" • ".join(details))

                        description = item.get("description", [])
                        if isinstance(description, list):
                            for point in description:
                                if point:
                                    st.markdown(f"- {point}")
                        elif description:
                            st.markdown(f"- {description}")

                    elif item:
                        st.markdown(f"- {item}")

        st.markdown("---")

        if st.button(
            "Generate ATS-Friendly Resume",
            type="primary",
            key="generate_ats_resume",
        ):
            from frontend.service import api_client

            try:
                with st.spinner("Generating your professional resume..."):
                    docx_bytes = api_client.generate_resume_docx(
                        parsed_resume,
                        access_token,
                    )

                    pdf_bytes = api_client.generate_resume_pdf(
                        parsed_resume,
                        access_token,
                    )

                    st.session_state["generated_resume_docx"] = docx_bytes
                    st.session_state["generated_resume_pdf"] = pdf_bytes

                st.success("Your ATS-friendly resume is ready!")

            except Exception as exc:
                st.error(f"Resume generation failed: {exc}")

        if (
            st.session_state.get("generated_resume_docx")
            and st.session_state.get("generated_resume_pdf")
        ):
            st.markdown("### Download Your Resume")

            download_col1, download_col2 = st.columns(2)

            with download_col1:
                st.download_button(
                    "Download DOCX",
                    data=st.session_state["generated_resume_docx"],
                    file_name="ATS_Friendly_Resume.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    key="download_resume_docx",
                    use_container_width=True,
                )

            with download_col2:
                st.download_button(
                    "Download PDF",
                    data=st.session_state["generated_resume_pdf"],
                    file_name="ATS_Friendly_Resume.pdf",
                    mime="application/pdf",
                    key="download_resume_pdf",
                    use_container_width=True,
                )
