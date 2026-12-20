from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


class PlanovaException(Exception):
    """Base application exception for predictable error responses."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "bad_request",
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.code = code
        # Optional machine-readable context (e.g. the tasks blocking a completion). It is only
        # serialized when present, so existing error responses keep their exact shape.
        self.details = details
        super().__init__(message)


class NotFoundError(PlanovaException):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message=message, status_code=status.HTTP_404_NOT_FOUND, code="not_found")


class UnauthorizedError(PlanovaException):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message=message, status_code=status.HTTP_401_UNAUTHORIZED, code="unauthorized")


class ForbiddenError(PlanovaException):
    def __init__(self, message: str = "You do not have permission to access this resource"):
        super().__init__(message=message, status_code=status.HTTP_403_FORBIDDEN, code="forbidden")


class ConflictError(PlanovaException):
    def __init__(self, message: str = "Resource conflict"):
        super().__init__(message=message, status_code=status.HTTP_409_CONFLICT, code="conflict")


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""

    @app.exception_handler(PlanovaException)
    async def planova_exception_handler(_request: Request, exc: PlanovaException) -> JSONResponse:
        content: dict[str, Any] = {"detail": exc.message, "code": exc.code}
        if exc.details is not None:
            content["details"] = jsonable_encoder(exc.details)
        return JSONResponse(status_code=exc.status_code, content=content)
