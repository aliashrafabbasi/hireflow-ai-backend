import json

from groq import BadRequestError, Groq, RateLimitError

from app.core.config import settings
from app.core.exceptions import LLMRateLimitError
from app.prompts.job_prompt import JOB_ANALYSIS_PROMPT
from app.prompts.resume_prompt import RESUME_ANALYSIS_PROMPT

client = Groq(
    api_key=settings.GROQ_API_KEY,
)


MAX_RESUME_CHARS = 20000


def analyze_resume(
    resume_text: str,
) -> dict:
    # Very long CVs can exceed the model's context / token limits.
    resume_text = (resume_text or "")[:MAX_RESUME_CHARS]
    try:
        response = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": RESUME_ANALYSIS_PROMPT,
                },
                {
                    "role": "user",
                    "content": resume_text,
                },
            ],
            temperature=0,
            response_format={
                "type": "json_object",
            },
        )
    except RateLimitError as e:
        raise LLMRateLimitError(
            "Groq daily token limit reached. Wait and retry, or upgrade Groq tier."
        ) from e

    content = response.choices[0].message.content
    return json.loads(content)


def _job_completion(user_content: str):
    return client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": JOB_ANALYSIS_PROMPT,
            },
            {
                "role": "user",
                "content": user_content,
            },
        ],
        temperature=0,
        response_format={
            "type": "json_object",
        },
    )


def analyze_job_description(
    job_description: str,
) -> dict:
    try:
        try:
            response = _job_completion(job_description)
        except BadRequestError:
            # The model answered with text instead of JSON (usually a very short JD).
            # Retry once with an explicit instruction to infer the skills.
            response = _job_completion(
                f"Job title / description:\n{job_description}\n\n"
                "If this is short or vague, infer the typical requirements for this role. "
                'Respond ONLY with JSON: {"skills": [{"name": "...", '
                '"source": "stated|inferred", "importance": "required|preferred"}]}'
            )
    except RateLimitError as e:
        raise LLMRateLimitError(
            "Groq daily token limit reached. Wait and retry, or upgrade Groq tier."
        ) from e
    except BadRequestError as e:
        raise LLMRateLimitError(
            "AI could not analyze this job description. Add a bit more detail and retry."
        ) from e

    content = response.choices[0].message.content
    return json.loads(content)
