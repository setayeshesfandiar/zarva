from rest_framework.views import exception_handler as drf_exception_handler


def api_exception_handler(exc, context):
    """Normalize DRF-generated errors to Zarva's stable API envelope."""
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    data = response.data
    if isinstance(data, dict) and isinstance(data.get("error"), dict):
        error = data["error"]
        response.data = {
            "error": {
                "code": error.get("code") or "API_ERROR",
                "message": error.get("message") or "درخواست قابل انجام نیست.",
                "details": error.get("details") or {},
            }
        }
        return response

    if isinstance(data, dict) and "detail" in data:
        message = str(data["detail"])
        details = {}
        code = "API_ERROR"
    else:
        message = "اطلاعات ارسالی معتبر نیست."
        details = data if isinstance(data, dict) else {"non_field_errors": data}
        code = "VALIDATION_ERROR"

    if response.status_code == 401:
        code = "AUTHENTICATION_REQUIRED"
        message = "برای انجام این درخواست باید وارد شوید."
    elif response.status_code == 403:
        code = "PERMISSION_DENIED"
        if isinstance(data, dict) and "detail" in data:
            message = str(data["detail"])
    elif response.status_code == 404:
        code = "NOT_FOUND"
        message = "مورد درخواستی پیدا نشد."
    elif response.status_code == 429:
        code = "RATE_LIMITED"
        message = "تعداد درخواست‌ها بیش از حد مجاز است. کمی بعد دوباره تلاش کنید."
    elif response.status_code >= 500:
        code = "INTERNAL_ERROR"
        message = "خطای داخلی سرور رخ داد."

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return response
