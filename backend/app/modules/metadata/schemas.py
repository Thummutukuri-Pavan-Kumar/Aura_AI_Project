from pydantic import BaseModel, ConfigDict, Field


class MetadataCreate(BaseModel):
    """Validate metadata creation requests."""

    key: str = Field(
        min_length=1,
        max_length=100,
    )

    value: str = Field(
        min_length=1,
        max_length=500,
    )


class MetadataResponse(BaseModel):
    """Define the metadata API response."""

    id: int
    key: str
    value: str

    model_config = ConfigDict(from_attributes=True)
