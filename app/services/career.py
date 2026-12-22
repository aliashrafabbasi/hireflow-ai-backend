import json
from uuid import UUID

from groq import APIStatusError, BadRequestError, RateLimitError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import LLMRateLimitError
from app.models.user import User
from app.prompts.career_prompt import CAREER_ANALYSIS_PROMPT
from app.prompts.career_chat_prompt import CAREER_CHAT_PROMPT
from app.repositories import job as job_repository
from app.repositories import resume as resume_repository
from app.repositories import resume_skill as resume_skill_repository
from app.services.llm import client
from app.repositories import match_result as match_result_repository
from app.services.matching import _normalize_skills, calculate_match

MATCH_SCORE_THRESHOLD = 60.0


def _get_owned_resume(db: Session, resume_id: UUID, user: User):
    resume = resume_repository.get_resume_by_id(db, resume_id)
    if not resume or resume.user_id != user.id:
        raise ValueError("Resume not found")
    return resume


def match_existing_jobs(
    db: Session,
    resume_id: UUID,
    user: User,
) -> dict:
    _get_owned_resume(db, resume_id, user)
    jobs = job_repository.get_jobs(db)
    if not jobs:
        raise LookupError("No existing jobs are available")

    resume_skills = _normalize_skills(
        resume_skill_repository.get_resume_skills(db, resume_id)
    )
    cached_map = match_result_repository.get_match_results_by_resume_map(
        db, resume_id
    )

    qualified_jobs = []
    has_db_changes = False

    for job in jobs:
        cached_row = cached_map.get(job.id)
        match = calculate_match(
            db,
            resume_id,
            job.id,
            resume_skills=resume_skills,
            job=job,
            existing_match=cached_row,
            commit=False,
        )
        has_db_changes = True
        if match.match_score > MATCH_SCORE_THRESHOLD:
            qualified_jobs.append(
                {
                    "job_id": job.id,
                    "job_title": job.title,
                    "company": job.company,
                    "match_score": match.match_score,
                    "matched_skills": match.matched_skills or [],
                    "missing_skills": match.missing_skills or [],
                    "summary": match.explanation,
                }
            )

    if has_db_changes:
        db.commit()

    qualified_jobs.sort(key=lambda item: item["match_score"], reverse=True)
    if not qualified_jobs:
        raise LookupError("This resume does not match any existing job above 60%")

    return {
        "resume_id": resume_id,
        "score_threshold": MATCH_SCORE_THRESHOLD,
        "qualified_jobs": qualified_jobs,
    }


def get_ai_career_suggestions(
    db: Session,
    resume_id: UUID,
    user: User,
) -> dict:
    resume = _get_owned_resume(db, resume_id, user)
    skills = [
        skill.skill
        for skill in resume_skill_repository.get_resume_skills(db, resume_id)
        if skill.skill
    ]
    resume_text = (resume.extracted_text or "").strip()[:6000]

    if not skills and not resume_text:
        raise ValueError("Resume has not been processed yet")

    try:
        response = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {"role": "system", "content": CAREER_ANALYSIS_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Resume skills: {json.dumps(skills)}\n\n"
                        f"Resume text:\n{resume_text}"
                    ),
                },
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
    except RateLimitError as exc:
        raise LLMRateLimitError(
            "Groq daily token limit reached. Wait and retry, or upgrade Groq tier."
        ) from exc

    analysis = json.loads(response.choices[0].message.content)
    suggestions = analysis.get("career_suggestions")
    if not isinstance(suggestions, list):
        raise ValueError("AI returned an invalid career suggestion response")

    return {
        "resume_id": resume_id,
        "career_suggestions": suggestions,
    }


# Groq's free tier allows ~8000 tokens per request (input + reply). Budget the
# INPUT in characters (~3 chars/token worst case) so we always stay under it.
MAX_INPUT_CHARS = 16000
MAX_HISTORY_CHARS = 8000
CHAT_MAX_TOKENS = 1200


def _trim_history(history: list, budget: int = MAX_HISTORY_CHARS) -> list[dict]:
    """Keep the NEWEST turns that fit the budget, so long chats never break."""
    kept: list[dict] = []
    used = 0
    for item in reversed(history):
        content = item.content
        if len(content) > budget:
            content = content[:budget]
        if used + len(content) > budget:
            break
        used += len(content)
        kept.append({"role": item.role, "content": content})
    kept.reverse()
    return kept


def _build_chat_messages(
    db: Session,
    user: User,
    message: str,
    history: list,
    resume_id: UUID | None = None,
) -> list[dict]:
    """All database work happens here, BEFORE any streaming starts."""
    context = "No CV was selected. Give general career advice."
    if resume_id:
        resume = _get_owned_resume(db, resume_id, user)
        skills = [
            skill.skill
            for skill in resume_skill_repository.get_resume_skills(db, resume_id)
            if skill.skill
        ]
        context = (
            f"Selected CV skills: {json.dumps(skills)}\n\n"
            f"Selected CV text:\n{(resume.extracted_text or '').strip()[:4000]}"
        )

    messages = [{"role": "system", "content": CAREER_CHAT_PROMPT}]
    messages.append({"role": "system", "content": f"Career context:\n{context}"})
    # History only gets what is left after the prompt, CV context and new message.
    spent = len(CAREER_CHAT_PROMPT) + len(context) + len(message)
    budget = max(0, min(MAX_HISTORY_CHARS, MAX_INPUT_CHARS - spent))
    messages.extend(_trim_history(history, budget))
    messages.append({"role": "user", "content": message})
    return messages


def _chat_model() -> str:
    return settings.GROQ_CHAT_MODEL or settings.GROQ_MODEL


def _create_chat(messages: list[dict], *, stream: bool):
    """Call Groq with low reasoning effort (gpt-oss only); map big errors to friendly ones."""
    kwargs = dict(
        model=_chat_model(),
        messages=messages,
        temperature=0.35,
        max_tokens=CHAT_MAX_TOKENS,
        stream=stream,
    )
    try:
        if "gpt-oss" in kwargs["model"]:
            try:
                # Low "thinking" effort = much faster replies for chat-style advice.
                return client.chat.completions.create(
                    extra_body={"reasoning_effort": "low"}, **kwargs
                )
            except BadRequestError:
                pass
        return client.chat.completions.create(**kwargs)
    except RateLimitError as exc:  # must come before APIStatusError (its parent)
        raise LLMRateLimitError(
            "Groq daily token limit reached. Wait and retry, or upgrade Groq tier."
        ) from exc
    except APIStatusError as exc:
        if exc.status_code == 413:
            raise LLMRateLimitError(
                "This message plus chat history is too large for the AI right now. "
                "Send a shorter message or start a new chat."
            ) from exc
        raise


def chat_with_career_coach(
    db: Session,
    user: User,
    message: str,
    history: list,
    resume_id: UUID | None = None,
) -> str:
    """Give private career advice, optionally grounded in the user's own CV."""
    messages = _build_chat_messages(db, user, message, history, resume_id)
    response = _create_chat(messages, stream=False)
    return (response.choices[0].message.content or "").strip()


def open_career_chat_stream(
    db: Session,
    user: User,
    message: str,
    history: list,
    resume_id: UUID | None = None,
):
    """Return an iterator of text pieces. Errors that happen BEFORE the first
    piece (bad CV id, rate limit, too large) are raised here, so the endpoint can
    still answer with a proper HTTP status."""
    messages = _build_chat_messages(db, user, message, history, resume_id)
    stream = _create_chat(messages, stream=True)

    def pieces():
        try:
            for chunk in stream:
                if not chunk.choices:
                    continue
                text = getattr(chunk.choices[0].delta, "content", None)
                if text:
                    yield text
        except Exception:  # connection dropped half-way: tell the user, don't crash
            yield "\n\n_(The reply was interrupted. Please send your message again.)_"

    return pieces()
