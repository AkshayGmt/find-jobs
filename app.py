
"""ResumeMatch Job Finder - Flask application.

Integrates:
- resume_analyzer.py: PDF extraction, skills, roles, experience and matching
- job_finder.py: live job search, filtering and job-board links
"""

import os

from flask import Flask, Response, jsonify, request

from job_finder import (
    SOURCES,
    get_platform_link_groups,
    search_public_jobs,
)

from resume_analyzer import (
    analyze_resume,
    filter_jobs_by_date,
    rank_jobs,
)


app = Flask(__name__)

# ---------------------------------------------------------
# Application configuration
# ---------------------------------------------------------

app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024

MAX_JOBS_SEARCHED = 300
MAX_JOBS_RETURNED = 150
DESCRIPTION_LIMIT = 1800

DEFAULT_DATE_RANGE = "Last 1 week"

ALLOWED_DATE_RANGES = {
    "Last 24 hours",
    "Last 3 days",
    "Last 1 week",
    "Last 2 weeks",
    "Last 1 month",
    "Any time",
}


# ---------------------------------------------------------
# Utility functions
# ---------------------------------------------------------

def error(message, status=400):
    return jsonify({"error": message}), status


def public_profile(profile):
    """Return resume information safe to send to the frontend."""

    keys = (
        "skills",
        "skill_weights",
        "roles",
        "role_sources",
        "titles_found",
        "experience_years",
        "experience_label",
        "experience_note",
        "sections_found",
        "summary",
    )

    return {
        key: profile.get(key)
        for key in keys
    }


def clean_roles(roles):
    """Validate manually entered job titles."""

    if isinstance(roles, str):
        roles = roles.split(",")

    if not isinstance(roles, list):
        return []

    cleaned = []

    for role in roles:
        if not isinstance(role, str):
            continue

        role = role.strip()[:80]

        if role and role.lower() not in [r.lower() for r in cleaned]:
            cleaned.append(role)

    return cleaned[:6]


def clean_profile(raw):
    """Validate profile information received from the frontend."""

    if not isinstance(raw, dict):
        raw = {}

    skills = [
        str(skill)[:60]
        for skill in (raw.get("skills") or [])[:80]
        if isinstance(skill, str)
    ]

    weights = raw.get("skill_weights")

    if not isinstance(weights, dict):
        weights = {}

    clean_weights = {}

    for key, value in list(weights.items())[:120]:
        try:
            clean_weights[str(key)[:60].lower()] = max(
                0.1,
                min(5.0, float(value))
            )
        except (TypeError, ValueError):
            continue

    years = raw.get("experience_years")

    try:
        years = float(years) if years is not None else None

        if years is not None and not 0 <= years <= 50:
            years = None

    except (TypeError, ValueError):
        years = None

    return {
        "skills": skills,
        "skill_weights": clean_weights,
        "roles": [],
        "experience_years": years,
    }


def clean_date_range(value):
    """Accept only date ranges supported by resume_analyzer.py."""

    value = str(value or DEFAULT_DATE_RANGE).strip()

    if value not in ALLOWED_DATE_RANGES:
        return DEFAULT_DATE_RANGE

    return value


# ---------------------------------------------------------
# Job search and matching pipeline
# ---------------------------------------------------------

def search_and_rank(
    profile,
    roles,
    location="",
    date_range=DEFAULT_DATE_RANGE,
    include_undated=False,
):
    """
    Search public job sources, filter posting dates,
    and rank jobs against the resume profile.
    """

    roles = clean_roles(roles)

    if not roles:
        return {
            "jobs": [],
            "errors": [],
            "groups": {},
            "searched_roles": [],
        }

    location = str(location or "").strip()[:200]
    date_range = clean_date_range(date_range)

    # 1. Search live public job sources.
    jobs, errors = search_public_jobs(
        roles,
        location,
        max_results=MAX_JOBS_SEARCHED,
    )

    # 2. Filter jobs using the uploaded analyzer's date logic.
    jobs = filter_jobs_by_date(
        jobs,
        date_range,
        include_undated=include_undated,
    )

    # 3. Rank jobs against resume skills and experience.
    matching_profile = {
        **profile,
        "roles": roles,
    }

    ranked_jobs = rank_jobs(
        jobs,
        matching_profile,
        min_score=0,
    )

    # 4. Limit response size.
    trimmed_jobs = []

    for job in ranked_jobs[:MAX_JOBS_RETURNED]:

        item = dict(job)

        item["description"] = (
            item.get("description") or ""
        )[:DESCRIPTION_LIMIT]

        trimmed_jobs.append(item)

    # 5. Generate external job-board search links.
    groups = get_platform_link_groups(
        roles,
        location,
    )

    return {
        "jobs": trimmed_jobs,
        "errors": errors,
        "groups": groups,
        "searched_roles": roles,
        "total_jobs": len(trimmed_jobs),
        "date_range": date_range,
        "location": location,
    }


# ---------------------------------------------------------
# Main page
# ---------------------------------------------------------

@app.get("/")
def index():

    template_path = os.path.join(
        app.root_path,
        "templates",
        "index.html",
    )

    with open(template_path, encoding="utf-8") as file:
        return Response(
            file.read(),
            mimetype="text/html",
        )


# ---------------------------------------------------------
# Health API
# ---------------------------------------------------------

@app.get("/api/health")
def health():

    return jsonify({
        "ok": True,
        "application": "ResumeMatch Job Finder",
        "sources": SOURCES,
        "api_key_required": False,
        "optional_api": "Adzuna",
    })


# ---------------------------------------------------------
# Resume upload and analysis API
# ---------------------------------------------------------

@app.post("/api/analyze")
def api_analyze():

    upload = request.files.get("resume")

    if not upload or not upload.filename:
        return error("Please upload your PDF resume.")

    data = upload.read()

    if not data.startswith(b"%PDF"):
        return error("That file is not a valid PDF.")

    location = (
        request.form.get("location") or ""
    ).strip()[:200]

    date_range = clean_date_range(
        request.form.get("date_range")
    )

    include_undated = (
        request.form.get("include_undated") == "true"
    )

    try:

        # Analyze resume using resume_analyzer.py.
        profile = analyze_resume(data)

        # Search and rank jobs using both uploaded modules.
        result = search_and_rank(
            profile=profile,
            roles=profile.get("roles", []),
            location=location,
            date_range=date_range,
            include_undated=include_undated,
        )

        result["profile"] = public_profile(profile)

        return jsonify(result)

    except ValueError as exc:

        return error(str(exc))

    except Exception:

        app.logger.exception(
            "Resume analysis and job search failed"
        )

        return error(
            "The resume could not be processed or job sources are temporarily unavailable.",
            500,
        )


# ---------------------------------------------------------
# Manual job search API
# ---------------------------------------------------------

@app.post("/api/search")
def api_search():

    body = request.get_json(silent=True) or {}

    roles = clean_roles(
        body.get("roles")
    )

    if not roles:
        return error("Enter at least one valid job title.")

    profile = clean_profile(
        body.get("profile")
    )

    location = str(
        body.get("location") or ""
    ).strip()[:200]

    date_range = clean_date_range(
        body.get("date_range")
    )

    include_undated = (
        body.get("include_undated") is True
    )

    try:

        return jsonify(
            search_and_rank(
                profile=profile,
                roles=roles,
                location=location,
                date_range=date_range,
                include_undated=include_undated,
            )
        )

    except Exception:

        app.logger.exception(
            "Manual job search failed"
        )

        return error(
            "Job search failed. Please try again shortly.",
            502,
        )


# ---------------------------------------------------------
# Error handlers
# ---------------------------------------------------------

@app.errorhandler(413)
def too_large(_):

    return error(
        "Please upload a PDF smaller than 4 MB.",
        413,
    )


@app.errorhandler(404)
def not_found(_):

    return error(
        "API endpoint not found.",
        404,
    )


# ---------------------------------------------------------
# Application entry point
# ---------------------------------------------------------

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv("FLASK_DEBUG") == "1",
    )
