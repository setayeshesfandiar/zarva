from django.http import JsonResponse
from django.db import connection, DatabaseError


def health_check(request):
    if request.method != "GET":
        return JsonResponse(
            {
                "error": {
                    "code": "METHOD_NOT_ALLOWED",
                    "message": "Only GET method is allowed.",
                    "details": {}
                }
            },
            status=405
        )

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()

        return JsonResponse({
            "data": {
                "status": "ok",
                "database": "connected"
            }
        })

    except DatabaseError:
        return JsonResponse(
            {
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "Database connection failed.",
                    "details": {}
                }
            },
            status=503
        )