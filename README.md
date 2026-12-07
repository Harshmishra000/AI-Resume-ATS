# AI Resume ATS

An AI-powered resume analysis application that evaluates how well a resume matches a job description and provides actionable feedback to improve its quality, keyword relevance, and ATS compatibility.

## Features

- **Resume Upload:** Upload resumes in PDF and DOCX formats.
- **Resume Analysis:** Extracts and analyzes resume content.
- **ATS Score:** Evaluates resumes across multiple categories.
- **Job Description Matching:** Compares resume content with the provided job description.
- **Keyword Analysis:** Identifies relevant and missing keywords.
- **Skill Validation:** Evaluates the relevance of skills against job requirements.
- **AI-Powered Feedback:** Generates suggestions to improve resume quality.
- **Resume Export:** Supports downloading improved resumes and reports.
- **Analysis History:** Stores previous analysis results for future reference.
- **Authentication:** Secure user authentication and data management.

## Tech Stack

**Frontend**
- Python
- Streamlit

**Backend**
- Python
- FastAPI
- Uvicorn

**AI & NLP**
- Groq API
- spaCy
- RapidFuzz

**Database & Authentication**
- Supabase

**Document Processing**
- pdfplumber
- PyPDF2
- python-docx
- filetype

**Report Generation**
- WeasyPrint
- Jinja2

**Deployment**
- Render

## ATS Scoring System

The application evaluates resumes using the following scoring categories:

| Category | Weight |
|---|---:|
| Formatting | 20% |
| Keywords | 25% |
| Content Quality | 25% |
| Skill Validation | 15% |
| ATS Compatibility | 15% |

### Job Description Matching

Job description matching combines:

- Keyword Overlap: 60%
- Lexical Text Similarity: 40%

The similarity calculation uses RapidFuzz-based text matching.

## Project Structure

  AI-Resume-ATS/
    ├── backend/
    │   ├── api/
    │   ├── core/
    │   ├── database/
    │   ├── models/
    │   ├── services/
    │   ├── templates/
    │   ├── utils/
    │   └── main.py
    │
    ├── frontend/
    │   ├── assets/
    │   ├── views/
    │   ├── service.py
    │   └── streamlit_app.py
    │
    ├── requirements.txt
    └── README.md

## Installation & Setup

### 1. Clone the Repository

Clone the repository from GitHub:

https://github.com/Harshmishra000/AI-Resume-ATS

### 2. Create a Virtual Environment

  python -m venv venv

Activate it on Windows:

  venv\Scripts\activate

### 3. Install Dependencies

  pip install -r requirements.txt

### 4. Download the spaCy Model

  python -m spacy download en_core_web_sm

### 5. Configure Environment Variables

Create a `.env` file in the project root and configure the required Supabase and Groq credentials.

Keep all credentials private. Never commit the `.env` file to GitHub.

### 6. Run the Backend

   uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

### 7. Run the Frontend

  streamlit run frontend/streamlit_app.py

## Deployment

The application uses Render for deployment.

- Backend: FastAPI service.
- Frontend: Streamlit service.
- Required environment variables must be configured securely in the deployment dashboard.
- The backend installs the required spaCy model during the build process.

## Important Notes

- Resume analysis supports PDF and DOCX documents.
- Scanned PDFs may not produce accurate text extraction.
- Job description similarity uses lightweight lexical matching rather than transformer-based semantic embeddings.
- Analysis results are automated suggestions and should be reviewed before using them in job applications.
- Keep API keys, database credentials, and authentication secrets private.

## Author

**Harsh Mishra**

GitHub: https://github.com/Harshmishra000
Try the application: https://ai-resume-ats-frontend-o3f6.onrender.com
