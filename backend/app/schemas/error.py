from typing import Any

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Error body produced by ``PlanovaException`` (see app/core/exceptions.py).

    ``details`` is present only for errors that carry machine-readable context, such as the
    tasks blocking a completion or the path of a dependency cycle.
    """

    detail: str
    code: str
    details: dict[str, Any] | None = None
