"""Public API errors. Never serialize raw upstream exceptions or secrets."""


class ApiError(Exception):
    def __init__(self, status, code, detail, *, errors=None, extra=None):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.errors = errors
        self.extra = extra


def invalid(field, message):
    raise ApiError(400, "INVALID_PARAMETER", "입력값을 확인해 주세요.",
                   errors=[{"field": field, "message": message}])


def not_found(detail="해당 대상을 찾을 수 없습니다."):
    raise ApiError(404, "NOT_FOUND", detail)
