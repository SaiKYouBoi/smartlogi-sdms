from app.core.exceptions import AppError


class ChatbotUnavailableError(AppError):
    status_code = 503
    code = "CHATBOT_UNAVAILABLE"


class ChatbotTimeoutError(AppError):
    status_code = 504
    code = "CHATBOT_TIMEOUT"


class ChatbotInvalidResponseError(AppError):
    status_code = 502
    code = "CHATBOT_INVALID_RESPONSE"