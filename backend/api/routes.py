
import logging
from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from backend.api.auth import get_current_user
from backend.models.schemas import (
    AnalysisResponse,
    ComponentScores,
    JDComparison,
    SkillValidationDetails,
)

logger = logging.getLogger("ats_resume_scorer")

router = APIRouter(prefix="/api/v1", tags=["Analysis"])


@router.post("/analyze-resume", response_model=AnalysisResponse)
async def analyze_resume(
    request: Request,
    resume: UploadFile = File(..., description="Resume file - PDF or DOCX, max 5 MB"),
    job_description: str = Form("", description="Job description text (optional)"),
    user_id: str = Depends(get_current_user),
):
    warnings: List[str] = []

    nlp = request.app.state.nlp
    embedder = request.app.state.embedder

    # Parse uploaded resume
    try:
        file_bytes = await resume.read()
        filename = resume.filename or "resume"

        from backend.services.resume_parser import parse_resume_file

        resume_text, _metadata = parse_resume_file(file_bytes, filename)

        logger.info(
            f"Parsed '{filename}': {len(resume_text)} chars extracted"
        )

    except Exception as exc:
        logger.error(f"File parsing failed: {exc}")
        raise HTTPException(
            status_code=422,
            detail=f"Could not read or parse the resume: {exc}",
        )

    # Full analysis pipeline
    try:
        from backend.services.resume_analyzer import analyze_full_resume

        result = analyze_full_resume(
            resume_text=resume_text,
            nlp=nlp,
            embedder=embedder,
            job_description=job_description,
        )

    except Exception as exc:
        logger.error(f"Full analysis pipeline failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Analysis pipeline failed: {exc}",
        )

    # Convert JD comparison into schema format
    jd_comparison_result = None

    raw_jd = result.get("jd_comparison") or result.get("jd_match_analysis")

    if raw_jd:
        if hasattr(raw_jd, "model_dump"):
            raw_jd = raw_jd.model_dump()
        elif hasattr(raw_jd, "dict"):
            raw_jd = raw_jd.dict()

        jd_comparison_result = JDComparison(
            match_percentage=round(
                float(raw_jd.get("match_percentage", 0.0)), 1
            ),
            semantic_similarity=round(
                float(raw_jd.get("semantic_similarity", 0.0)), 3
            ),
            matched_keywords=raw_jd.get("matched_keywords", [])[:20],
            missing_keywords=raw_jd.get("missing_keywords", [])[:15],
            skills_gap=raw_jd.get("skills_gap", [])[:10],
        )

    # Detailed feedback
    detailed_fb = result.get("detailed_feedback", [])

    # Skill validation details
    svd_raw = result.get("skill_validation_details") or {}

    skill_val_details = SkillValidationDetails(
        validated=svd_raw.get("validated", []),
        unvalidated=svd_raw.get("unvalidated", []),
        total=svd_raw.get("total", 0),
        validated_count=svd_raw.get("validated_count", 0),
        validation_pct=svd_raw.get("validation_pct", 0.0),
    )

    # Extract critical issues and suggestions
    critical_issues = []
    suggestions = []

    for item in detailed_fb:
        if hasattr(item, "model_dump"):
            item = item.model_dump()
        elif hasattr(item, "dict"):
            item = item.dict()

        if not isinstance(item, dict):
            continue

        severity = str(
            item.get("severity_level", item.get("severity", ""))
        ).lower()

        if severity in ("critical", "high"):
            issue_title = item.get("issue_title") or item.get("title")
            if issue_title:
                critical_issues.append(issue_title)

        suggestion = item.get("how_to_fix") or item.get("suggestion")
        if suggestion:
            suggestions.append(suggestion)

    # Build complete normalized response
    try:
        response = AnalysisResponse(
            ATS_score=result["ats_score"],
            component_scores=ComponentScores(
                **result["component_scores"]
            ),
            issues_summary=result.get("issues_summary", []),
            detailed_feedback=detailed_fb,
            jd_match_analysis=jd_comparison_result,
            skill_validation_details=skill_val_details,

            # Compatibility fields
            ats_score=result["ats_score"],
            keyword_match=(
                jd_comparison_result.match_percentage
                if jd_comparison_result
                else 0.0
            ),
            missing_keywords=result.get("missing_keywords", []),
            matched_keywords=result.get("matched_keywords", []),
            skills=list(result.get("skills", [])[:20]),
            jd_comparison=jd_comparison_result,
            interpretation=result.get("interpretation", ""),

            # Dashboard fields
            strengths=result.get("strengths", []),
            critical_issues=critical_issues,
            suggestions=suggestions,
            warnings=warnings,

            parsed_resume=result.get("parsed_resume", {}),
        )

    except Exception as exc:
        logger.error(f"Response validation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Could not build analysis response: {exc}",
        )

    # Save complete normalized response to Supabase
    try:
        from backend.database.supabase_db import save_analysis

        await save_analysis(
            user_id,
            filename,
            response.model_dump(),
        )

        logger.info(f"Analysis saved to history for user: {user_id}")

    except Exception as exc:
        logger.warning(f"History save failed (non-blocking): {exc}")

    return response


@router.get("/health")
async def health_check(request: Request):
    """Check whether the API and NLP models are ready."""
    return {
        "status": "healthy",
        "nlp_loaded": request.app.state.nlp is not None,
        "embedder_loaded": request.app.state.embedder is not None,
    }


@router.get("/history")
async def get_history(
    user_id: str = Depends(get_current_user),
):
    """Return the signed-in user's past analyses."""
    from backend.database.supabase_db import get_user_history

    try:
        return await get_user_history(user_id)

    except Exception as exc:
        logger.error(f"History fetch failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Could not load history: {exc}",
        )


@router.delete("/history/{analysis_id}")
async def delete_history_entry(
    analysis_id: str,
    user_id: str = Depends(get_current_user),
):
    """Delete one analysis from the signed-in user's history."""
    from backend.database.supabase_db import delete_analysis

    try:
        success = await delete_analysis(analysis_id, user_id)

        if not success:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found or not owned by this user.",
            )

        return {"status": "deleted", "id": analysis_id}

    except HTTPException:
        raise

    except Exception as exc:
        logger.error(f"History delete failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Could not delete: {exc}",
        )


@router.post("/generate-pdf")
async def generate_pdf(
    data: AnalysisResponse,
    user_id: str = Depends(get_current_user),
):
    from backend.services.report_generator import generate_html_reports
    from backend.services.pdf_export import generate_combined_pdf

    try:
        html_docs = generate_html_reports(data.model_dump())
        pdf_bytes = generate_combined_pdf(html_docs)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=ats_report.pdf"
            },
        )

    except Exception as exc:
        logger.error(f"Failed to generate PDF: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate PDF: {exc}",
        )


@router.get("/history/{analysis_id}/pdf")
async def generate_history_pdf(
    analysis_id: str,
    user_id: str = Depends(get_current_user),
):
    from backend.database.supabase_db import get_user_history
    from backend.services.report_generator import generate_html_reports
    from backend.services.pdf_export import generate_combined_pdf

    try:
        history = await get_user_history(user_id)

        analysis_data = next(
            (
                item.get("analysis_result")
                for item in history
                if str(item.get("id")) == str(analysis_id)
            ),
            None,
        )

        if not analysis_data:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found",
            )

        html_docs = generate_html_reports(analysis_data)
        pdf_bytes = generate_combined_pdf(html_docs)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": (
                    f"attachment; filename=ats_report_{analysis_id}.pdf"
                )
            },
        )

    except HTTPException:
        raise

    except Exception as exc:
        logger.error(f"Failed to generate history PDF: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate PDF: {exc}",
        )

@router.post("/generate-resume/docx")
async def generate_resume_docx(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_docx

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        docx_bytes = generate_resume_docx(parsed_resume)

        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.docx"
            },
        )

    except Exception as exc:
        logger.error(f"Resume DOCX generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume DOCX: {exc}",
        )


@router.post("/generate-resume/pdf")
async def generate_resume_pdf(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_pdf

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        pdf_bytes = generate_resume_pdf(parsed_resume)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.pdf"
            },
        )

    except Exception as exc:
        logger.error(f"Resume PDF generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume PDF: {exc}",
        )

@router.post("/generate-resume/docx")
async def generate_resume_docx(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_docx

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        docx_bytes = generate_resume_docx(parsed_resume)

        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.docx"
            },
        )

    except Exception as exc:
        logger.error(f"Resume DOCX generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume DOCX: {exc}",
        )


@router.post("/generate-resume/pdf")
async def generate_resume_pdf(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_pdf

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        pdf_bytes = generate_resume_pdf(parsed_resume)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.pdf"
            },
        )

    except Exception as exc:
        logger.error(f"Resume PDF generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume PDF: {exc}",
        )

@router.post("/generate-resume/docx")
async def generate_resume_docx(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_docx

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        docx_bytes = generate_resume_docx(parsed_resume)

        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.docx"
            },
        )

    except Exception as exc:
        logger.error(f"Resume DOCX generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume DOCX: {exc}",
        )


@router.post("/generate-resume/pdf")
async def generate_resume_pdf(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_pdf

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        pdf_bytes = generate_resume_pdf(parsed_resume)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.pdf"
            },
        )

    except Exception as exc:
        logger.error(f"Resume PDF generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume PDF: {exc}",
        )


@router.post("/generate-resume/docx")
async def generate_resume_docx(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_docx

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        docx_bytes = generate_resume_docx(parsed_resume)

        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.docx"
            },
        )

    except Exception as exc:
        logger.error(f"Resume DOCX generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume DOCX: {exc}",
        )


@router.post("/generate-resume/pdf")
async def generate_resume_pdf(
    data: dict,
    user_id: str = Depends(get_current_user),
):
    from backend.services.resume_generator import generate_resume_pdf

    parsed_resume = data.get("parsed_resume")

    if not isinstance(parsed_resume, dict) or not parsed_resume:
        raise HTTPException(
            status_code=422,
            detail="Parsed resume data is missing.",
        )

    try:
        pdf_bytes = generate_resume_pdf(parsed_resume)

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": "attachment; filename=ats_friendly_resume.pdf"
            },
        )

    except Exception as exc:
        logger.error(f"Resume PDF generation failed: {exc}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resume PDF: {exc}",
        )
