from pydantic import BaseModel, ConfigDict, Field, model_validator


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


class MetadataUpdate(BaseModel):
    """Validate fields that can be updated on a metadata record."""

    key: str | None = Field(default=None, min_length=1, max_length=100)
    value: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_update_fields(self):
        """Reject empty updates and explicitly supplied null values."""

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Update fields cannot be null.")

        return self


class MetadataResponse(BaseModel):
    """Define the metadata API response."""

    id: int
    key: str
    value: str

    model_config = ConfigDict(from_attributes=True)


class MetadataListResponse(BaseModel):
    """Define the paginated metadata response."""

    items: list[MetadataResponse]
    total: int
    limit: int
    offset: int
