from .schemas import Error, ErrorCode

MESSAGES: dict[ErrorCode, str] = {
    "capacity_exceeded": "Espera a que terminen los análisis y vuelve a intentarlo.",
    "upload_timeout": "Se agotó el plazo de recepción de la subida.",
    "empty_file": "El archivo está vacío.",
    "bad_extension": "Selecciona un archivo con extensión .aoe2record.",
    "too_large": "El archivo supera el tamaño máximo permitido.",
    "invalid_header": "La cabecera de la grabación no es válida.",
    "header_too_large": "La cabecera descomprimida supera el límite permitido.",
    "unreadable_recording": "No se pudo leer la grabación.",
    "analysis_timeout": "El análisis superó el tiempo máximo.",
    "analysis_memory": "El análisis superó el límite de memoria.",
    "analysis_failed": "No se pudo completar el análisis.",
    "not_found": "No se encontró el recurso.",
    "bad_request": "Envía un único archivo en el campo file del formulario.",
    "outdated_analysis": "Esta partida se analizó con una versión anterior del motor; vuelve a subir la grabación.",
}
STATUS: dict[ErrorCode, int] = {
    "capacity_exceeded": 503, "upload_timeout": 408, "empty_file": 422, "bad_extension": 415, "too_large": 413,
    "invalid_header": 422, "header_too_large": 422, "unreadable_recording": 422,
    "analysis_timeout": 500, "analysis_memory": 500, "analysis_failed": 500,
    "not_found": 404, "bad_request": 400, "outdated_analysis": 409,
}


class ApiError(Exception):
    def __init__(self, code: ErrorCode, message: str | None = None, *, status: int | None = None):
        self.detail = Error(code=code, message=message or MESSAGES[code])
        self.status = status if status is not None else STATUS[code]
        super().__init__(self.detail.message)
