"""Consistent API error format: {"success": false, "message": ..., "errors": {...}}."""
import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "error_dict") else exc.messages
        exc = ValidationError(detail=detail)
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response({"success": False, "message": "An unexpected server error occurred.", "errors": {}}, status=500)
    data = response.data
    if isinstance(data, dict) and set(data.keys()) <= {"detail", "code", "messages"} and "detail" in data:
        message, errors = str(data["detail"]), {}
    elif isinstance(data, dict):
        message, errors = "Unable to process request.", data
    elif isinstance(data, list):
        message, errors = "Unable to process request.", {"non_field_errors": data}
    else:
        message, errors = "Unable to process request.", {}
    response.data = {"success": False, "message": message, "errors": errors}
    return response


def error_response(message: str, status: int = 400, errors: dict | None = None) -> Response:
    return Response({"success": False, "message": message, "errors": errors or {}}, status=status)
