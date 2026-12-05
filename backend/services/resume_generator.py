
import html
from io import BytesIO
from typing import Any, Dict, List

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from weasyprint import HTML


def _clean(value: Any) -> str:
    if value is None:
        return ""

    if isinstance(value, list):
        return ", ".join(
            _clean(item) for item in value if _clean(item)
        )

    if isinstance(value, dict):
        return ""

    return str(value).strip()


def _get_list(data: Dict[str, Any], key: str) -> List:
    value = data.get(key, [])
    return value if isinstance(value, list) else []


def _add_docx_section(document, heading: str):
    document.add_heading(heading, level=2)


def _add_docx_bullet(document, text: str):
    if text:
        document.add_paragraph(text, style="List Bullet")


def _build_docx(parsed_resume: Dict[str, Any]) -> bytes:
    document = Document()

    section = document.sections[0]
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)

    styles = document.styles
    styles["Normal"].font.name = "Arial"
    styles["Normal"].font.size = Pt(10)
    styles["Heading 2"].font.name = "Arial"
    styles["Heading 2"].font.size = Pt(12)
    styles["Heading 2"].font.bold = True

    name = _clean(parsed_resume.get("name"))

    if name:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(name)
        run.bold = True
        run.font.name = "Arial"
        run.font.size = Pt(20)

    contact_parts = [
        _clean(parsed_resume.get("email")),
        _clean(parsed_resume.get("phone")),
        _clean(parsed_resume.get("linkedin")),
        _clean(parsed_resume.get("github")),
    ]

    contact_line = " | ".join(
        item for item in contact_parts if item
    )

    if contact_line:
        paragraph = document.add_paragraph(contact_line)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    summary = _clean(parsed_resume.get("professional_summary"))

    if summary:
        _add_docx_section(document, "PROFESSIONAL SUMMARY")
        document.add_paragraph(summary)

    experience = _get_list(parsed_resume, "experience")

    if experience:
        _add_docx_section(document, "EXPERIENCE")

        for item in experience:
            if not isinstance(item, dict):
                continue

            title = _clean(item.get("job_title"))
            company = _clean(item.get("company"))

            dates = " - ".join(
                part for part in [
                    _clean(item.get("start_date")),
                    _clean(item.get("end_date")),
                ] if part
            )

            heading = " | ".join(
                part for part in [title, company] if part
            )

            if heading:
                document.add_paragraph(heading, style="Heading 3")

            if dates:
                document.add_paragraph(dates)

            description = item.get("description", [])

            if isinstance(description, list):
                for point in description:
                    _add_docx_bullet(document, _clean(point))
            else:
                _add_docx_bullet(document, _clean(description))

    projects = _get_list(parsed_resume, "projects")

    if projects:
        _add_docx_section(document, "PROJECTS")

        for item in projects:
            if not isinstance(item, dict):
                continue

            title = _clean(item.get("title"))
            description = _clean(item.get("description"))
            technologies = _clean(item.get("technologies"))

            if title:
                document.add_paragraph(title, style="Heading 3")

            if description:
                document.add_paragraph(description)

            if technologies:
                paragraph = document.add_paragraph()
                run = paragraph.add_run("Technologies: ")
                run.bold = True
                paragraph.add_run(technologies)

    education = _get_list(parsed_resume, "education")

    if education:
        _add_docx_section(document, "EDUCATION")

        for item in education:
            if not isinstance(item, dict):
                continue

            line = " | ".join(
                part for part in [
                    _clean(item.get("degree")),
                    _clean(item.get("institution")),
                    _clean(item.get("year")),
                ] if part
            )

            if line:
                document.add_paragraph(line)

    skills = _get_list(parsed_resume, "skills")

    if skills:
        _add_docx_section(document, "SKILLS")
        document.add_paragraph(_clean(skills))

    certifications = _get_list(parsed_resume, "certifications")

    if certifications:
        _add_docx_section(document, "CERTIFICATIONS")

        for certification in certifications:
            _add_docx_bullet(document, _clean(certification))

    output = BytesIO()
    document.save(output)

    return output.getvalue()


def _build_html(parsed_resume: Dict[str, Any]) -> str:

    def esc(value: Any) -> str:
        return html.escape(_clean(value))

    parts = []

    name = esc(parsed_resume.get("name"))

    if name:
        parts.append(f"<h1>{name}</h1>")

    contact_parts = [
        esc(parsed_resume.get("email")),
        esc(parsed_resume.get("phone")),
        esc(parsed_resume.get("linkedin")),
        esc(parsed_resume.get("github")),
    ]

    contact_line = " | ".join(
        item for item in contact_parts if item
    )

    if contact_line:
        parts.append(
            f'<div class="contact">{contact_line}</div>'
        )

    def add_heading(title: str):
        parts.append(f"<h2>{title}</h2>")

    summary = esc(parsed_resume.get("professional_summary"))

    if summary:
        add_heading("PROFESSIONAL SUMMARY")
        parts.append(f"<p>{summary}</p>")

    experience = _get_list(parsed_resume, "experience")

    if experience:
        add_heading("EXPERIENCE")

        for item in experience:
            if not isinstance(item, dict):
                continue

            title = esc(item.get("job_title"))
            company = esc(item.get("company"))

            dates = " - ".join(
                part for part in [
                    esc(item.get("start_date")),
                    esc(item.get("end_date")),
                ] if part
            )

            heading = " | ".join(
                part for part in [title, company] if part
            )

            if heading:
                parts.append(f"<h3>{heading}</h3>")

            if dates:
                parts.append(
                    f'<p class="date">{dates}</p>'
                )

            description = item.get("description", [])

            if isinstance(description, list):
                points = description
            else:
                points = [description]

            bullet_items = [
                f"<li>{esc(point)}</li>"
                for point in points if _clean(point)
            ]

            if bullet_items:
                parts.append(
                    "<ul>" + "".join(bullet_items) + "</ul>"
                )

    projects = _get_list(parsed_resume, "projects")

    if projects:
        add_heading("PROJECTS")

        for item in projects:
            if not isinstance(item, dict):
                continue

            title = esc(item.get("title"))
            description = esc(item.get("description"))
            technologies = esc(item.get("technologies"))

            if title:
                parts.append(f"<h3>{title}</h3>")

            if description:
                parts.append(f"<p>{description}</p>")

            if technologies:
                parts.append(
                    f"<p><strong>Technologies:</strong> "
                    f"{technologies}</p>"
                )

    education = _get_list(parsed_resume, "education")

    if education:
        add_heading("EDUCATION")

        for item in education:
            if not isinstance(item, dict):
                continue

            line = " | ".join(
                part for part in [
                    esc(item.get("degree")),
                    esc(item.get("institution")),
                    esc(item.get("year")),
                ] if part
            )

            if line:
                parts.append(f"<p>{line}</p>")

    skills = _get_list(parsed_resume, "skills")

    if skills:
        add_heading("SKILLS")
        parts.append(f"<p>{esc(skills)}</p>")

    certifications = _get_list(parsed_resume, "certifications")

    if certifications:
        add_heading("CERTIFICATIONS")

        items = [
            f"<li>{esc(item)}</li>"
            for item in certifications if _clean(item)
        ]

        if items:
            parts.append(
                "<ul>" + "".join(items) + "</ul>"
            )

    body = "\n".join(parts)

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{
                size: A4;
                margin: 16mm 17mm;
            }}

            body {{
                font-family: Arial, Helvetica, sans-serif;
                color: #222;
                font-size: 10pt;
                line-height: 1.4;
            }}

            h1 {{
                font-size: 21pt;
                text-align: center;
                margin: 0 0 5px;
            }}

            .contact {{
                text-align: center;
                font-size: 9pt;
                margin-bottom: 15px;
                overflow-wrap: anywhere;
            }}

            h2 {{
                font-size: 12pt;
                border-bottom: 1px solid #333;
                padding-bottom: 3px;
                margin-top: 15px;
                margin-bottom: 7px;
            }}

            h3 {{
                font-size: 10.5pt;
                margin: 8px 0 2px;
            }}

            p {{
                margin: 3px 0 5px;
            }}

            .date {{
                color: #444;
                font-size: 9pt;
            }}

            ul {{
                margin: 3px 0 7px;
                padding-left: 18px;
            }}

            li {{
                margin-bottom: 3px;
            }}
        </style>
    </head>
    <body>
        {body}
    </body>
    </html>
    """


def generate_resume_docx(parsed_resume: Dict[str, Any]) -> bytes:
    """Generate an ATS-friendly DOCX resume."""
    return _build_docx(parsed_resume)


def generate_resume_pdf(parsed_resume: Dict[str, Any]) -> bytes:
    """Generate an ATS-friendly PDF resume."""
    resume_html = _build_html(parsed_resume)
    return HTML(string=resume_html).write_pdf()
