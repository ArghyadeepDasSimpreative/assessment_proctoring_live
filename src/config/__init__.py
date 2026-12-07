# from src.config.settings import settings

# __all__ = [
#     "settings",
# ]


from .settings import (
    initialize_runtime_settings,
    is_frozen_application,
    require_runtime_settings,
    settings,
)

__all__ = [
    "initialize_runtime_settings",
    "is_frozen_application",
    "require_runtime_settings",
    "settings",
]
