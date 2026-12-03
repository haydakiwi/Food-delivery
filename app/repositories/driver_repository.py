from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.repositories.json_repository import JsonRepository, RepositoryDataError
from app.schemas.driver import Driver, DriverCreate, DriverUpdate


class DriverDataError(RepositoryDataError):
    """Raised when the driver data file is missing or malformed."""


class DriverRepository(JsonRepository):
    entity_name = "driver"
    id_prefix = "driver"
    error_class = DriverDataError
    required_fields = ("name", "phone", "is_active", "created_at")

    def create(self, data: DriverCreate | dict[str, Any]) -> dict[str, Any]:
        try:
            driver = data if isinstance(data, DriverCreate) else DriverCreate(**data)
        except ValidationError as exc:
            raise ValueError(str(exc)) from exc

        record = {
            **driver.model_dump(),
            "is_active": True,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        return self._insert(record)

    def update(
        self,
        driver_id: str,
        data: DriverUpdate | dict[str, Any],
    ) -> dict[str, Any] | None:
        try:
            update = data if isinstance(data, DriverUpdate) else DriverUpdate(**data)
        except ValidationError as exc:
            raise ValueError(str(exc)) from exc

        changes = update.model_dump(exclude_unset=True)
        updated = self._update_record(driver_id, changes)

        if updated is None:
            return None

        try:
            return Driver(**updated).model_dump()
        except ValidationError as exc:
            raise DriverDataError(
                f"Updated driver '{driver_id}' is invalid: {exc}"
            ) from exc

    def _load(self) -> list[dict[str, Any]]:
        drivers = super()._load()

        for index, driver in enumerate(drivers):
            try:
                Driver(**driver)
            except ValidationError as exc:
                raise DriverDataError(
                    f"Driver at position {index} is invalid: "
                    f"{exc.errors()[0]['msg']}"
                ) from exc

        return drivers
