from fastapi import Request
from core.exceptions import BusinessLogicError, ConflictError, ForbiddenError, NotFoundError
from core.responses import OrjsonJSONResponse


async def business_logic_exception_handler(_request: Request, exc: BusinessLogicError) -> OrjsonJSONResponse:
    """Вернуть HTTP-ответ для доменных ошибок."""
    status = 400
    if isinstance(exc, NotFoundError):
        status = 404
    elif isinstance(exc, ConflictError):
        status = 409
    elif isinstance(exc, ForbiddenError):
        status = 403
    return OrjsonJSONResponse(status_code=status, content={"detail": exc.message})
