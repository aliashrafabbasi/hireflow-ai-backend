import json
import re

from groq import BadRequestError, RateLimitError

from app.core.config import settings
from app.prompts.match_prompt import MATCH_ANALYSIS_PROMPT
from app.services.llm import client


def _norm(skill: str) -> str:
    return re.sub(r"\s+", " ", (skill or "").strip().lower())


def _canon(skill: str) -> str:
    """Compare form that ignores spaces and punctuation: 'Node.js' == 'nodejs'."""
    return re.sub(r"[^a-z0-9+#]", "", (skill or "").lower())


def _confident_match(job_skill: str, resume_skills: list[str]) -> bool:
    """Code-only decision for OBVIOUS matches, so they never depend on the AI.

    Exact (ignoring case/punctuation), or one side contains the other as whole
    words ('Docker' in 'Docker Compose'). Very short names (SQL, C, R, Go) are
    never matched by containment, so 'R' does not match 'React'.
    """
    jn = _norm(job_skill)
    if not jn:
        return False
    jc = _canon(job_skill)
    for rs in resume_skills:
        rn = _norm(rs)
        if not rn:
            continue
        if rn == jn or (jc and _canon(rs) == jc):
            return True
        shorter, longer = sorted((rn, jn), key=len)
        if len(shorter) >= 4 and re.search(
            rf"(?<![a-z0-9]){re.escape(shorter)}(?![a-z0-9])", longer
        ):
            return True
    return False


def skill_overlap_match(
    resume_skills: list[str],
    job_skills: list[str],
    *,
    job_title: str | None = None,
) -> dict:
    """Deterministic scoring without AI (used as a fallback and for ranking)."""
    matched: list[str] = []
    missing: list[str] = []

    for job_skill in job_skills:
        if not _norm(job_skill):
            continue
        if _confident_match(job_skill, resume_skills):
            matched.append(job_skill)
        else:
            missing.append(job_skill)

    total = len(matched) + len(missing)
    score = round((len(matched) / total) * 100, 2) if total else 0.0
    title = f" for {job_title}" if job_title else ""
    return {
        "match_score": score,
        "matched_skills": matched,
        "missing_skills": missing,
        "explanation": (
            f"Skill-overlap score{title} "
            f"({len(matched)}/{total} required skills). "
            "Heuristic scoring was used (AI analysis was not run for this job)."
        ),
        "recommendations": [
            {
                "skill": s,
                "resource": "Highlight this skill on the resume or gain related experience.",
            }
            for s in missing[:5]
        ],
        "scoring_mode": "skill_overlap_fallback",
    }


def _map_to_job_skill(name: str, candidates: list[str]) -> str | None:
    """Map a skill name returned by the AI back to one of OUR job skills."""
    n = _norm(name)
    if not n:
        return None
    for c in candidates:
        if _norm(c) == n or _canon(c) == _canon(name):
            return c
    for c in candidates:
        cn = _norm(c)
        shorter, longer = sorted((n, cn), key=len)
        if len(shorter) >= 4 and shorter in longer:
            return c
    return None


def _chat(messages: list[dict]):
    kwargs = dict(
        model=settings.GROQ_MODEL,
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
    )
    try:
        # A fixed seed makes the model repeat itself (best effort on Groq's side).
        return client.chat.completions.create(seed=7, **kwargs)
    except BadRequestError:
        return client.chat.completions.create(**kwargs)


def analyze_match(
    resume_skills: list[str],
    job_skills: list[str],
    job_title: str | None = None,
    job_company: str | None = None,
    job_description: str | None = None,
) -> dict:
    """Score = matched / total, computed HERE. The AI only judges the unclear skills."""
    job_skills = [s for s in job_skills if _norm(s)]
    total = len(job_skills)
    if total == 0:
        return skill_overlap_match(resume_skills, job_skills, job_title=job_title)

    confirmed = [s for s in job_skills if _confident_match(s, resume_skills)]
    to_judge = [s for s in job_skills if s not in confirmed]

    if not to_judge:
        return {
            "match_score": 100.0,
            "matched_skills": confirmed,
            "missing_skills": [],
            "explanation": (
                f"All {total} required skills are listed on the resume, "
                "so this is a strong fit on skills."
            ),
            "recommendations": [],
            "scoring_mode": "exact",
        }

    context_parts = []
    if job_title:
        context_parts.append(f"Job title: {job_title}")
    if job_company:
        context_parts.append(f"Company: {job_company}")
    if job_description:
        desc = job_description.strip()
        if len(desc) > 1200:
            desc = desc[:1200] + "..."
        context_parts.append(f"Job description:\n{desc}")

    context_block = "\n".join(context_parts)
    if context_block:
        context_block += "\n\n"

    user_content = (
        f"{context_block}"
        f"Resume skills:\n{json.dumps(resume_skills)}\n\n"
        f"Already confirmed as matched (do not judge these again):\n"
        f"{json.dumps(confirmed)}\n\n"
        f"Skills to judge (decide matched or missing for each):\n"
        f"{json.dumps(to_judge)}\n\n"
        "Evaluate fit carefully using the job title/description domain."
    )

    try:
        response = _chat(
            [
                {"role": "system", "content": MATCH_ANALYSIS_PROMPT},
                {"role": "user", "content": user_content},
            ]
        )
    except RateLimitError:
        return skill_overlap_match(
            resume_skills,
            job_skills,
            job_title=job_title,
        )

    ai = json.loads(response.choices[0].message.content)

    ai_matched = [m for m in (ai.get("matched_skills") or []) if isinstance(m, str)]
    judged_matched: set[str] = set()
    for name in ai_matched:
        hit = _map_to_job_skill(name, to_judge)
        if hit:
            judged_matched.add(hit)

    matched = confirmed + [s for s in to_judge if s in judged_matched]
    missing = [s for s in to_judge if s not in judged_matched]
    # Keep the job's own order so results look stable.
    matched.sort(key=job_skills.index)

    recommendations = []
    for rec in ai.get("recommendations") or []:
        if isinstance(rec, dict) and _map_to_job_skill(str(rec.get("skill", "")), missing):
            recommendations.append(rec)

    return {
        "match_score": round(len(matched) / total * 100, 2),
        "matched_skills": matched,
        "missing_skills": missing,
        "explanation": ai.get("explanation") or "",
        "recommendations": recommendations,
        "scoring_mode": "ai_assisted",
    }
