from pydantic import BaseModel, Field, model_validator


class DriverCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=7, max_length=25)


class DriverUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, min_length=7, max_length=25)
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> "DriverUpdate":
        if not self.model_fields_set or all(
            getattr(self, field) is None
            for field in self.model_fields_set
        ):
            raise ValueError("At least one non-null field must be provided")
        return self


class Driver(BaseModel):
    id: str
    name: str
    phone: str
    is_active: bool = True
    created_at: str