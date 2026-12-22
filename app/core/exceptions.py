class LLMRateLimitError(Exception):
    """Raised when the LLM provider hits rate limits."""

    def __init__(self, message: str = "LLM rate limit exceeded. Try again later."):
        self.message = message
        super().__init__(message)


class ResumeFileError(Exception):
    """Raised when an uploaded CV cannot be accepted or read."""

    def __init__(self, message: str, status_code: int = 422):
        self.message = message
        self.status_code = status_code
        super().__init__(message)
