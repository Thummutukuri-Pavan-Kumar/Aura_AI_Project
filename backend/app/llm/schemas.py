
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LLMMessageRole = Literal["system", "developer", "user", "assistant"]


class LLMMessage(BaseModel):
    """A normalized message sent to an LLM provider."""

    model_config = ConfigDict(frozen=True)

    role: LLMMessageRole
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("Message content cannot be blank.")

        return normalized


class LLMRequest(BaseModel):
    """Provider-independent generation request."""

    model_config = ConfigDict(frozen=True)

    messages: list[LLMMessage] = Field(min_length=1)
    instructions: str | None = None
    max_output_tokens: int | None = Field(default=None, gt=0)


class LLMResponse(BaseModel):
    """Normalized response returned by an LLM provider."""

    model_config = ConfigDict(frozen=True)

    content: str
    provider: str
    model: str
    response_id: str
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
