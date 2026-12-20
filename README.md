# ResumeMatch Job Finder

A resume-first Flask application. Upload a PDF to extract technical skills, infer job titles, estimate experience, create a short extractive summary, and search public job feeds. Results are ranked with a transparent keyword-based match score.

## Features
- PDF resume upload (4 MB limit; selectable text PDFs)
- Section-aware skill extraction and role suggestions
- Experience estimate from employment date ranges or explicit resume statements
- Extractive summary based on resume text (no fabricated claims)
- Date filters: 24 hours, 3 days, 1 week, 2 weeks, 1 month, or any time
- Public job feeds: Arbeitnow and Remotive
- External search links for Google Jobs, LinkedIn, Indeed, Naukri and Foundit
- No API key and no database required

## Local setup (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. To run with Gunicorn on Linux:

```bash
gunicorn app:app
```

## Vercel

The included `vercel.json` configures the Flask entry point. Push the project folder to GitHub and import the repository into Vercel. No environment variables are required for the public feeds. Serverless execution limits and cold starts may affect feed searches.

## Important limitations
- Scanned/image-only PDFs are not OCR'd. Use a PDF with selectable text.
- Resume analysis and match scores are heuristics, not a validated AI model. Always review detected skills, experience and job fit.
- Experience date ranges are estimates; overlapping employment periods are counted once, but internships, education dates and unusual resume layouts can still affect extraction.
- Arbeitnow and Remotive are independent public feeds and may contain few India-based jobs. Location filtering is approximate; remote listings may be retained.
- LinkedIn, Indeed, Naukri and Foundit are opened as external search links. This app does not scrape or import their restricted listings.
- Recruiter email/phone fields are shown only when matching text appears in a public job description; automatic extraction may produce false positives.
- Resume text is processed in memory and is not stored in a database by this app. Do not upload sensitive documents to a deployment you do not control.

## Project structure

```text
resumematch_job_finder/
├── app.py
├── job_finder.py
├── resume_analyzer.py
├── requirements.txt
├── vercel.json
├── README.md
├── .gitignore
├── templates/
│   └── index.html
└── static/
    └── style.css
```
