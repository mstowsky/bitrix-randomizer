"""Shared HTTP transport for the Bitrix24 REST API."""

from enum import StrEnum

import httpx

from app.core.error_logging import error_logging_service


def _classify_bitrix_api_error(error_code: str) -> tuple[str, str]:
    """Return a diagnostic category and a safe troubleshooting hint."""
    diagnostics = {
        "BITRIX_REST_V3_EXCEPTION_ENTITYNOTFOUNDEXCEPTION": (
            "entity_not_found",
            "Сделка не найдена или была удалена. Проверьте существование сделки.",
        ),
        "BITRIX_REST_V3_EXCEPTION_UNKNOWNDTOPROPERTYEXCEPTION": (
            "unknown_field",
            (
                "Поле сделки не найдено или недоступно. "
                "Обновите настройки робота и выберите существующее поле."
            ),
        ),
        "BITRIX_REST_V3_EXCEPTION_VALIDATION_REQUESTVALIDATIONEXCEPTION": (
            "request_validation",
            "Bitrix24 отклонил структуру запроса. Проверьте параметры и конфигурацию робота.",
        ),
        "BITRIX_REST_V3_EXCEPTION_DTOVALIDATIONEXCEPTION": (
            "field_value_validation",
            "Bitrix24 отклонил значение или формат поля. Проверьте тип и допустимые значения поля.",
        ),
        "BITRIX_REST_V3_EXCEPTION_VALIDATION_DTOVALIDATIONEXCEPTION": (
            "field_value_validation",
            "Bitrix24 отклонил значение или формат поля. Проверьте тип и допустимые значения поля.",
        ),
        "ACCESS_DENIED": (
            "access_denied",
            (
                "Bitrix24 отказал в доступе. Проверьте права пользователя "
                "и доступность REST API на портале."
            ),
        ),
        "insufficient_scope": (
            "insufficient_permissions",
            "Текущему токену не хватает прав для выполнения операции.",
        ),
        "user_access_error": (
            "user_access_denied",
            "Пользователь не имеет необходимого доступа к приложению или операции.",
        ),
        "NO_AUTH_FOUND": (
            "authorization_error",
            "Bitrix24 не принял данные авторизации. Проверьте подключение портала.",
        ),
        "INVALID_CREDENTIALS": (
            "authorization_error",
            "Bitrix24 отклонил учётные данные. Проверьте авторизацию приложения.",
        ),
        "expired_token": (
            "authorization_error",
            "Срок действия токена истёк. Проверьте обновление авторизации портала.",
        ),
        "QUERY_LIMIT_EXCEEDED": (
            "rate_limit",
            "Превышен лимит REST-запросов Bitrix24. Повторите операцию позднее.",
        ),
        "BITRIX_REST_V3_EXCEPTION_RATELIMITEXCEPTION": (
            "rate_limit",
            "Bitrix24 ограничил частоту запросов. Повторите операцию позднее.",
        ),
        "INTERNAL_SERVER_ERROR": (
            "bitrix_server_error",
            "Внутренняя ошибка Bitrix24. Повторите операцию позднее.",
        ),
        "ERROR_UNEXPECTED_ANSWER": (
            "bitrix_server_error",
            (
                "Bitrix24 вернул неожиданный ответ. Проверьте состояние "
                "портала и повторите операцию позднее."
            ),
        ),
        "OVERLOAD_LIMIT": (
            "bitrix_overload",
            "REST API Bitrix24 временно перегружен. Повторите операцию позднее.",
        ),
    }

    return diagnostics.get(
        error_code,
        (
            "unknown_bitrix_error",
            (
                "Bitrix24 отклонил запрос. Изучите код ошибки "
                "и диагностические данные validation в журнале."
            ),
        ),
    )


class Bitrix24APIVersion(StrEnum):
    """Supported Bitrix24 REST API versions."""

    V2 = "v2"
    V3 = "v3"


class Bitrix24APIError(Exception):
    """Error raised when a Bitrix24 REST request fails."""

    def __init__(
        self,
        *,
        method: str,
        error_code: str,
        description: str,
        status_code: int | None = None,
        validation: list[dict[str, str]] | None = None,
    ) -> None:
        self.method = method
        self.error_code = error_code
        self.description = description
        self.status_code = status_code
        self.logged = False
        self.validation = validation or []

        message = f"Bitrix24 API error in {method}: {error_code}"
        if description:
            message += f" — {description}"
        if status_code is not None:
            message += f" (HTTP {status_code})"

        super().__init__(message)


class Bitrix24RESTClient:
    """Shared HTTP client for Bitrix24 REST API versions 2.0 and 3.0."""

    # REST API version for each confirmed method.
    # Methods absent from this registry use REST API 2.0.
    API_VERSION_BY_METHOD = {
        # REST API 3.0
        "crm.deal.field.list": Bitrix24APIVersion.V3,
        "crm.deal.get": Bitrix24APIVersion.V3,
        "crm.deal.update": Bitrix24APIVersion.V3,
        "crm.deal.addfieldvalue": Bitrix24APIVersion.V3,
        # REST API 2.0
        "event.get": Bitrix24APIVersion.V2,
        "event.bind": Bitrix24APIVersion.V2,
        "bizproc.robot.add": Bitrix24APIVersion.V2,
        "bizproc.robot.update": Bitrix24APIVersion.V2,
        "bizproc.robot.list": Bitrix24APIVersion.V2,
        "bizproc.event.send": Bitrix24APIVersion.V2,
    }

    DEFAULT_API_VERSION = Bitrix24APIVersion.V2

    @classmethod
    def _resolve_version(cls, method: str) -> Bitrix24APIVersion:
        """Resolve the REST API version for a method."""
        return cls.API_VERSION_BY_METHOD.get(
            method,
            cls.DEFAULT_API_VERSION,
        )

    def __init__(self, timeout: float = 15.0) -> None:
        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero.")

        self.timeout = timeout

    @staticmethod
    def _build_url(
        client_endpoint: str,
        method: str,
        version: Bitrix24APIVersion,
    ) -> str:
        """Build a REST method URL for the selected API version."""
        if not client_endpoint:
            raise ValueError("Bitrix24 client endpoint is required.")

        if not method:
            raise ValueError("Bitrix24 REST method is required.")

        endpoint = client_endpoint.rstrip("/")

        if version == Bitrix24APIVersion.V2:
            return f"{endpoint}/{method}"

        if endpoint.endswith("/rest"):
            endpoint = endpoint[:-5]

        return f"{endpoint}/rest/api/{method}"

    @staticmethod
    def _raise_for_api_error(
        *,
        method: str,
        response_data: dict[str, object],
        status_code: int,
    ) -> None:
        """Detect REST errors returned by either API version."""
        error = response_data.get("error")

        if not error:
            return

        validation: list[dict[str, str]] = []

        if isinstance(error, dict):
            error_code = str(error.get("code", "BITRIX_API_ERROR"))
            description = str(error.get("message", ""))
            validation_data = error.get("validation")

            if isinstance(validation_data, list):
                for item in validation_data:
                    if not isinstance(item, dict):
                        continue

                    field = item.get("field")
                    message = item.get("message")

                    if isinstance(field, str) and isinstance(message, str):
                        validation.append(
                            {
                                "field": field,
                                "message": message,
                            }
                        )
        else:
            error_code = str(error)
            description = str(response_data.get("error_description", ""))

        raise Bitrix24APIError(
            method=method,
            error_code=error_code,
            description=description,
            status_code=status_code,
            validation=validation,
        )

    async def call(
        self,
        *,
        client_endpoint: str,
        access_token: str,
        method: str,
        params: dict[str, object] | None = None,
        idempotency_key: str | None = None,
        portal_id: str | None = None,
    ) -> dict[str, object]:
        """Send a REST request and centrally log Bitrix24 API errors."""
        try:
            return await self._call(
                client_endpoint=client_endpoint,
                access_token=access_token,
                method=method,
                params=params,
                idempotency_key=idempotency_key,
            )
        except Bitrix24APIError as exc:
            if not exc.logged:
                context = {
                    "rest_method": exc.method,
                    "error_code": exc.error_code,
                }

                if portal_id is not None:
                    context["portal_id"] = portal_id

                error_category, error_hint = _classify_bitrix_api_error(
                    exc.error_code,
                )

                context["error_category"] = error_category
                context["error_hint"] = error_hint

                request_params = params or {}

                deal_id = request_params.get("id")
                if isinstance(deal_id, int):
                    context["deal_id"] = deal_id

                if exc.method == "crm.deal.update":
                    fields = request_params.get("fields")

                    if isinstance(fields, dict) and len(fields) == 1:
                        target_field = next(iter(fields))

                        if isinstance(target_field, str):
                            context["target_field"] = target_field

                elif exc.method == "crm.deal.addfieldvalue":
                    target_field = request_params.get("fieldName")

                    if isinstance(target_field, str):
                        context["target_field"] = target_field

                if exc.validation:
                    context["validation"] = exc.validation

                if exc.status_code is not None:
                    context["http_status"] = exc.status_code

                error_logging_service.log_error(
                    error=exc,
                    module="bitrix24_rest",
                    operation="request",
                    context=context,
                )

                exc.logged = True

            raise

    async def _call(
        self,
        *,
        client_endpoint: str,
        access_token: str,
        method: str,
        params: dict[str, object] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, object]:
        """Send an authenticated REST request and return its JSON object."""
        if not access_token:
            raise ValueError("Bitrix24 access token is required.")

        if params and "auth" in params:
            raise ValueError("Request parameters must not contain auth.")

        version = self._resolve_version(method)
        url = self._build_url(client_endpoint, method, version)

        payload: dict[str, object] = dict(params or {})
        payload["auth"] = access_token

        headers = {"Accept": "application/json"}

        if idempotency_key:
            if version != Bitrix24APIVersion.V3:
                raise ValueError("Idempotency-Key is supported only by REST API 3.0.")
            headers["Idempotency-Key"] = idempotency_key

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    json=payload,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise Bitrix24APIError(
                method=method,
                error_code="HTTP_TRANSPORT_ERROR",
                description="Failed to communicate with Bitrix24.",
            ) from exc

        try:
            response_data = response.json()
        except ValueError as exc:
            if not response.is_success:
                raise Bitrix24APIError(
                    method=method,
                    error_code="HTTP_ERROR",
                    description="Bitrix24 returned an unsuccessful HTTP status.",
                    status_code=response.status_code,
                ) from exc

            raise Bitrix24APIError(
                method=method,
                error_code="INVALID_JSON",
                description="Bitrix24 returned an invalid JSON response.",
                status_code=response.status_code,
            ) from exc

        if not isinstance(response_data, dict):
            raise Bitrix24APIError(
                method=method,
                error_code="INVALID_RESPONSE",
                description="Bitrix24 response must be a JSON object.",
                status_code=response.status_code,
            )

        self._raise_for_api_error(
            method=method,
            response_data=response_data,
            status_code=response.status_code,
        )

        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise Bitrix24APIError(
                method=method,
                error_code="HTTP_ERROR",
                description="Bitrix24 returned an unsuccessful HTTP status.",
                status_code=response.status_code,
            ) from exc

        return response_data
