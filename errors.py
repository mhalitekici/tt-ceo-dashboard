"""Application errors with stable operational result codes."""


class DashboardError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class ConfigError(DashboardError):
    def __init__(self, message: str) -> None:
        super().__init__("CONFIG_ERROR", message)
