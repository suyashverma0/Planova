from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class PlanovaException(Exception):
    """Base application exception for predictable error responses."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST, code: str = "bad_request"):
        self.message = message
        self.status_code = status_code
        self.code = code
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
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )
