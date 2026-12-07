# import json
# import sys
# import urllib.error
# import urllib.request

# from pathlib import Path

# DEFAULT_RUNTIME_CONFIG_URL = (
#     "https://staging.skolariq.com/assessment" "/api/proctoring/runtime-config"
# )

# DEFAULT_RUNTIME_CONFIG_TIMEOUT_SECONDS = 10.0


# # -----------------------------------------------------------------------------
# # Backward-compatible constants
# # -----------------------------------------------------------------------------
# #
# # These names existed in older versions of settings.py.
# #
# # They are retained so code importing them does not fail, but they are NOT used
# # as runtime fallbacks anymore.
# # -----------------------------------------------------------------------------

# DEFAULT_ASSESSMENT_WEB_BASE_URL = None
# DEFAULT_SOCKET_SERVER_URL = None


# # -----------------------------------------------------------------------------
# # Runtime/application helpers
# # -----------------------------------------------------------------------------


# def is_frozen_application():
#     """
#     Returns True when running as a packaged PyInstaller application.
#     """

#     return bool(
#         getattr(
#             sys,
#             "frozen",
#             False,
#         )
#     )


# def get_application_directory():
#     """
#     Return executable directory for packaged builds.

#     Development/source execution returns the project root.
#     """

#     if is_frozen_application():
#         return Path(sys.executable).resolve().parent

#     return Path(__file__).resolve().parents[2]


# def get_project_root():
#     """
#     Return project root.

#     Retained for backward compatibility with existing imports.
#     """

#     if is_frozen_application():
#         return get_application_directory()

#     return Path(__file__).resolve().parents[2]


# PROJECT_ROOT = get_project_root()
# APPLICATION_DIR = get_application_directory()


# # -----------------------------------------------------------------------------
# # Legacy environment compatibility helpers
# # -----------------------------------------------------------------------------
# #
# # IMPORTANT:
# # These helpers DO NOT read os.environ and DO NOT load any .env file.
# #
# # They exist only so an older module importing get_env() does not immediately
# # fail with ImportError.
# #
# # Runtime proctor configuration must use the backend configuration API.
# # -----------------------------------------------------------------------------


# def get_env(
#     key,
#     default=None,
#     required=False,
# ):
#     """
#     Deprecated compatibility helper.

#     Does NOT read:
#         - .env
#         - .env.prod
#         - os.environ

#     Runtime application configuration must come from the backend API.
#     """

#     if required and (default is None or str(default).strip() == ""):
#         raise RuntimeError(
#             f"Runtime configuration '{key}' must come from the backend API."
#         )

#     return default


# def get_env_candidates():
#     """
#     Retained for backward compatibility.

#     Local environment files are intentionally disabled.
#     """

#     return []


# ENV_FILE = None
# ENV_FILENAME = None


# # -----------------------------------------------------------------------------
# # Normalization helpers
# # -----------------------------------------------------------------------------


# def normalize_public_key(
#     value,
# ):
#     """
#     Normalize escaped newline characters in asymmetric public keys.
#     """

#     if value is None:
#         return None

#     return str(value).replace(
#         "\\n",
#         "\n",
#     )


# def normalize_base_url(
#     value,
# ):
#     """
#     Normalize a URL without providing any fallback.
#     """

#     if value is None:
#         return None

#     return str(value).strip().rstrip("/")


# def parse_bool(
#     value,
#     default=False,
# ):
#     """
#     Backward-compatible boolean helper.

#     Runtime server configuration uses parse_required_bool() instead.
#     """

#     if value is None:
#         return default

#     if isinstance(
#         value,
#         bool,
#     ):
#         return value

#     normalized = str(value).strip().lower()

#     if normalized in (
#         "true",
#         "1",
#         "yes",
#         "y",
#         "on",
#     ):
#         return True

#     if normalized in (
#         "false",
#         "0",
#         "no",
#         "n",
#         "off",
#     ):
#         return False

#     return default


# def parse_required_bool(
#     value,
#     key_name,
# ):
#     """
#     Strictly parse a server-provided boolean value.

#     Invalid values block startup.
#     """

#     if isinstance(
#         value,
#         bool,
#     ):
#         return value

#     normalized = str(value).strip().lower()

#     if normalized in (
#         "true",
#         "1",
#         "yes",
#         "y",
#         "on",
#     ):
#         return True

#     if normalized in (
#         "false",
#         "0",
#         "no",
#         "n",
#         "off",
#     ):
#         return False

#     raise RuntimeError(
#         f"Runtime configuration value '{key_name}' " "must be a valid boolean."
#     )


# def parse_float(
#     value,
#     default=0.0,
# ):
#     """
#     Backward-compatible numeric helper.

#     Runtime server configuration uses parse_required_float() instead.
#     """

#     if value is None:
#         return float(default)

#     try:
#         parsed = float(str(value).strip())

#         if parsed < 0:
#             return float(default)

#         return parsed

#     except (
#         TypeError,
#         ValueError,
#     ):
#         return float(default)


# def parse_required_float(
#     value,
#     key_name,
# ):
#     """
#     Strictly parse a non-negative numeric runtime value.

#     Missing, malformed or negative values block startup.
#     """

#     if value is None:
#         raise RuntimeError(
#             f"Required runtime configuration value '{key_name}' is missing."
#         )

#     if (
#         isinstance(
#             value,
#             str,
#         )
#         and not value.strip()
#     ):
#         raise RuntimeError(
#             f"Required runtime configuration value '{key_name}' is empty."
#         )

#     try:
#         parsed = float(value)

#     except (
#         TypeError,
#         ValueError,
#     ):
#         raise RuntimeError(
#             f"Runtime configuration value '{key_name}' " "must be a valid number."
#         )

#     if parsed < 0:
#         raise RuntimeError(
#             f"Runtime configuration value '{key_name}' " "cannot be negative."
#         )

#     return parsed


# def require_runtime_value(
#     container,
#     key,
# ):
#     """
#     Return a required value from a runtime configuration object.

#     Missing, None and empty-string values are rejected.
#     """

#     if not isinstance(
#         container,
#         dict,
#     ):
#         raise RuntimeError("Runtime configuration response has an invalid structure.")

#     if key not in container:
#         raise RuntimeError(f"Required runtime configuration value '{key}' is missing.")

#     value = container.get(key)

#     if value is None:
#         raise RuntimeError(f"Required runtime configuration value '{key}' is missing.")

#     if (
#         isinstance(
#             value,
#             str,
#         )
#         and not value.strip()
#     ):
#         raise RuntimeError(f"Required runtime configuration value '{key}' is empty.")

#     return value


# # -----------------------------------------------------------------------------
# # Runtime settings
# # -----------------------------------------------------------------------------


# class Settings:
#     """
#     Central proctor runtime settings.

#     No runtime configuration is read from the local computer.

#     The object is created with uninitialized values and becomes usable only
#     after apply_runtime_config() successfully validates the backend response.
#     """

#     def __init__(
#         self,
#     ):
#         self.RUNTIME_CONFIG_LOADED = False

#         self.RUNTIME_CONFIG_SOURCE = None

#         self.APP_ENV = None

#         self.PROCTOR_PROTOCOL_SCHEME = None

#         self.PROCTOR_KIOSK_ENABLED = None

#         self.ASSESSMENT_API_BASE_URL = None

#         self.ASSESSMENT_WEB_BASE_URL = None

#         self.SOCKET_SERVER_URL = None

#         self.PROCTOR_JWT_PUBLIC_KEY = None

#         self.PROCTOR_JWT_ALGORITHM = None

#         self.PROCTOR_JWT_AUDIENCE = None

#         self.PROCTOR_JWT_ISSUER = None

#         self.EVIDENCE_COOLDOWN_NO_FACE = None

#         self.EVIDENCE_COOLDOWN_MULTIPLE_FACES = None

#         self.EVIDENCE_COOLDOWN_GAZE_AWAY = None

#         self.EVIDENCE_COOLDOWN_HEAD_AWAY = None

#         self.EVIDENCE_COOLDOWN_PHONE_DETECTED = None

#         self.EVIDENCE_COOLDOWN_BOOK_DETECTED = None

#         self.EVIDENCE_COOLDOWN_EXTRA_PERSON = None

#         self.EVIDENCE_COOLDOWN_BODY_LEAN_LEFT = None

#         self.EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT = None

#         self.EVIDENCE_COOLDOWN_LEFT_ARM_RAISED = None

#         self.EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED = None

#         self.EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT = None

#         self.EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE = None

#         # These four values were historically local constants/defaults and are
#         # not part of the current backend runtime-config contract.
#         #
#         # They remain unchanged for backward compatibility.
#         #
#         # If you later move these four to the backend as well, add them to the
#         # backend evidence_cooldowns object and make them required below.
#         self.EVIDENCE_COOLDOWN_CAMERA_OFF = 5.0

#         self.EVIDENCE_COOLDOWN_MIC_OFF = 5.0

#         self.EVIDENCE_COOLDOWN_CAMERA_ERROR = 5.0

#         self.EVIDENCE_COOLDOWN_MIC_ERROR = 5.0

#         self.PROCTORING_API_COOLDOWN_SECONDS = None

#     def apply_runtime_config(
#         self,
#         config,
#         source=None,
#     ):
#         """
#         Validate and apply the complete backend runtime configuration.

#         No partial configuration is accepted.

#         Missing or invalid required values raise RuntimeError and prevent
#         application startup.
#         """

#         if not isinstance(
#             config,
#             dict,
#         ):
#             raise RuntimeError("Runtime configuration data is invalid.")

#         app_env = require_runtime_value(
#             config,
#             "app_env",
#         )

#         socket_server_url = require_runtime_value(
#             config,
#             "socket_server_url",
#         )

#         jwt_algorithm = require_runtime_value(
#             config,
#             "proctor_jwt_algorithm",
#         )

#         jwt_audience = require_runtime_value(
#             config,
#             "proctor_jwt_audience",
#         )

#         jwt_issuer = require_runtime_value(
#             config,
#             "proctor_jwt_issuer",
#         )

#         jwt_public_key = require_runtime_value(
#             config,
#             "proctor_jwt_public_key",
#         )

#         assessment_web_base_url = require_runtime_value(
#             config,
#             "assessment_web_base_url",
#         )

#         assessment_api_base_url = require_runtime_value(
#             config,
#             "assessment_api_base_url",
#         )

#         protocol_scheme = require_runtime_value(
#             config,
#             "proctor_protocol_scheme",
#         )

#         kiosk_enabled = require_runtime_value(
#             config,
#             "proctor_kiosk_enabled",
#         )

#         evidence_cooldowns = require_runtime_value(
#             config,
#             "evidence_cooldowns",
#         )

#         proctoring_api_cooldown_seconds = require_runtime_value(
#             config,
#             "proctoring_api_cooldown_seconds",
#         )

#         if not isinstance(
#             evidence_cooldowns,
#             dict,
#         ):
#             raise RuntimeError(
#                 "Runtime configuration 'evidence_cooldowns' " "must be an object."
#             )

#         no_face = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "no_face",
#             ),
#             "evidence_cooldowns.no_face",
#         )

#         multiple_faces = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "multiple_faces",
#             ),
#             "evidence_cooldowns.multiple_faces",
#         )

#         gaze_away = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "gaze_away",
#             ),
#             "evidence_cooldowns.gaze_away",
#         )

#         head_away = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "head_away",
#             ),
#             "evidence_cooldowns.head_away",
#         )

#         phone_detected = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "phone_detected",
#             ),
#             "evidence_cooldowns.phone_detected",
#         )

#         book_detected = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "book_detected",
#             ),
#             "evidence_cooldowns.book_detected",
#         )

#         extra_person = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "extra_person",
#             ),
#             "evidence_cooldowns.extra_person",
#         )

#         body_lean_left = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "body_lean_left",
#             ),
#             "evidence_cooldowns.body_lean_left",
#         )

#         body_lean_right = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "body_lean_right",
#             ),
#             "evidence_cooldowns.body_lean_right",
#         )

#         left_arm_raised = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "left_arm_raised",
#             ),
#             "evidence_cooldowns.left_arm_raised",
#         )

#         right_arm_raised = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "right_arm_raised",
#             ),
#             "evidence_cooldowns.right_arm_raised",
#         )

#         unusual_arm_movement = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "unusual_arm_movement",
#             ),
#             "evidence_cooldowns.unusual_arm_movement",
#         )

#         upper_body_not_visible = parse_required_float(
#             require_runtime_value(
#                 evidence_cooldowns,
#                 "upper_body_not_visible",
#             ),
#             "evidence_cooldowns.upper_body_not_visible",
#         )

#         api_cooldown = parse_required_float(
#             proctoring_api_cooldown_seconds,
#             "proctoring_api_cooldown_seconds",
#         )

#         parsed_kiosk_enabled = parse_required_bool(
#             kiosk_enabled,
#             "proctor_kiosk_enabled",
#         )

#         normalized_app_env = str(app_env).strip()

#         normalized_socket_server_url = normalize_base_url(socket_server_url)

#         normalized_jwt_algorithm = str(jwt_algorithm).strip().upper()

#         normalized_jwt_audience = str(jwt_audience).strip()

#         normalized_jwt_issuer = str(jwt_issuer).strip()

#         normalized_jwt_public_key = normalize_public_key(jwt_public_key)

#         normalized_assessment_web_base_url = normalize_base_url(assessment_web_base_url)

#         normalized_assessment_api_base_url = normalize_base_url(assessment_api_base_url)

#         normalized_protocol_scheme = str(protocol_scheme).strip()

#         if not normalized_app_env:
#             raise RuntimeError("Runtime configuration value 'app_env' is empty.")

#         if not normalized_socket_server_url:
#             raise RuntimeError(
#                 "Runtime configuration value " "'socket_server_url' is empty."
#             )

#         if not normalized_jwt_algorithm:
#             raise RuntimeError(
#                 "Runtime configuration value " "'proctor_jwt_algorithm' is empty."
#             )

#         if not normalized_jwt_audience:
#             raise RuntimeError(
#                 "Runtime configuration value " "'proctor_jwt_audience' is empty."
#             )

#         if not normalized_jwt_issuer:
#             raise RuntimeError(
#                 "Runtime configuration value " "'proctor_jwt_issuer' is empty."
#             )

#         if not normalized_jwt_public_key:
#             raise RuntimeError(
#                 "Runtime configuration value " "'proctor_jwt_public_key' is empty."
#             )

#         if not normalized_assessment_web_base_url:
#             raise RuntimeError(
#                 "Runtime configuration value " "'assessment_web_base_url' is empty."
#             )

#         if not normalized_assessment_api_base_url:
#             raise RuntimeError(
#                 "Runtime configuration value " "'assessment_api_base_url' is empty."
#             )

#         if not normalized_protocol_scheme:
#             raise RuntimeError(
#                 "Runtime configuration value " "'proctor_protocol_scheme' is empty."
#             )

#         # ---------------------------------------------------------------------
#         # Apply only after EVERYTHING has successfully validated.
#         #
#         # This prevents a partially applied runtime configuration.
#         # ---------------------------------------------------------------------

#         self.APP_ENV = normalized_app_env

#         self.SOCKET_SERVER_URL = normalized_socket_server_url

#         self.PROCTOR_JWT_ALGORITHM = normalized_jwt_algorithm

#         self.PROCTOR_JWT_AUDIENCE = normalized_jwt_audience

#         self.PROCTOR_JWT_ISSUER = normalized_jwt_issuer

#         self.PROCTOR_JWT_PUBLIC_KEY = normalized_jwt_public_key

#         self.ASSESSMENT_WEB_BASE_URL = normalized_assessment_web_base_url

#         self.ASSESSMENT_API_BASE_URL = normalized_assessment_api_base_url

#         self.PROCTOR_PROTOCOL_SCHEME = normalized_protocol_scheme

#         self.PROCTOR_KIOSK_ENABLED = parsed_kiosk_enabled

#         self.EVIDENCE_COOLDOWN_NO_FACE = no_face

#         self.EVIDENCE_COOLDOWN_MULTIPLE_FACES = multiple_faces

#         self.EVIDENCE_COOLDOWN_GAZE_AWAY = gaze_away

#         self.EVIDENCE_COOLDOWN_HEAD_AWAY = head_away

#         self.EVIDENCE_COOLDOWN_PHONE_DETECTED = phone_detected

#         self.EVIDENCE_COOLDOWN_BOOK_DETECTED = book_detected

#         self.EVIDENCE_COOLDOWN_EXTRA_PERSON = extra_person

#         self.EVIDENCE_COOLDOWN_BODY_LEAN_LEFT = body_lean_left

#         self.EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT = body_lean_right

#         self.EVIDENCE_COOLDOWN_LEFT_ARM_RAISED = left_arm_raised

#         self.EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED = right_arm_raised

#         self.EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT = unusual_arm_movement

#         self.EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE = upper_body_not_visible

#         self.PROCTORING_API_COOLDOWN_SECONDS = api_cooldown

#         self.RUNTIME_CONFIG_LOADED = True

#         self.RUNTIME_CONFIG_SOURCE = source

#         print("[CONFIG] Runtime configuration applied successfully.")

#         if source:

#             print(
#                 "[CONFIG] Runtime configuration source:",
#                 source,
#             )


# settings = Settings()


# # -----------------------------------------------------------------------------
# # Runtime configuration API
# # -----------------------------------------------------------------------------


# def get_runtime_config_url():
#     """
#     Return the fixed backend bootstrap configuration endpoint.

#     This intentionally does NOT read:

#         SKOLARIQ_RUNTIME_CONFIG_URL
#         os.environ
#         .env
#         .env.prod

#     The bootstrap URL is compiled into the application and is not secret.
#     """

#     return DEFAULT_RUNTIME_CONFIG_URL


# def fetch_runtime_config(
#     config_url=None,
#     timeout=DEFAULT_RUNTIME_CONFIG_TIMEOUT_SECONDS,
# ):
#     """
#     Fetch complete proctor runtime configuration from backend.

#     Any network, HTTP, JSON or backend validation error blocks startup.
#     """

#     url = (
#         str(config_url).strip() if config_url is not None else get_runtime_config_url()
#     )

#     if not url:
#         raise RuntimeError("Proctor runtime configuration endpoint is not configured.")

#     print("[CONFIG] Requesting runtime configuration...")

#     print(
#         "[CONFIG] Runtime configuration endpoint:",
#         url,
#     )

#     request = urllib.request.Request(
#         url=url,
#         method="GET",
#         headers={
#             "Accept": "application/json",
#             "User-Agent": "SkolariqProctor/1.0",
#             "Cache-Control": "no-cache",
#             "Pragma": "no-cache",
#         },
#     )

#     try:

#         with urllib.request.urlopen(
#             request,
#             timeout=float(timeout),
#         ) as response:

#             status_code = getattr(
#                 response,
#                 "status",
#                 200,
#             )

#             raw_body = response.read()

#     except urllib.error.HTTPError as error:

#         try:

#             error_body = error.read().decode(
#                 "utf-8",
#                 errors="replace",
#             )

#         except Exception:

#             error_body = ""

#         raise RuntimeError(
#             "Unable to retrieve proctor runtime configuration. "
#             f"Server returned HTTP {error.code}. "
#             f"{error_body[:500]}"
#         ) from error

#     except urllib.error.URLError as error:

#         reason = getattr(
#             error,
#             "reason",
#             error,
#         )

#         raise RuntimeError(
#             "Unable to connect to the proctor configuration server. "
#             f"Reason: {reason}"
#         ) from error

#     except TimeoutError as error:

#         raise RuntimeError(
#             "Timed out while retrieving proctor runtime configuration."
#         ) from error

#     except Exception as error:

#         raise RuntimeError(
#             "Unexpected error while retrieving "
#             "proctor runtime configuration: "
#             f"{error}"
#         ) from error

#     if status_code < 200 or status_code >= 300:

#         raise RuntimeError(
#             "Unable to retrieve proctor runtime configuration. "
#             f"Server returned HTTP {status_code}."
#         )

#     try:

#         decoded_body = raw_body.decode(
#             "utf-8",
#         )

#         payload = json.loads(decoded_body)

#     except Exception as error:

#         raise RuntimeError(
#             "The proctor configuration server returned invalid JSON."
#         ) from error

#     if not isinstance(
#         payload,
#         dict,
#     ):

#         raise RuntimeError(
#             "The proctor configuration server returned "
#             "an invalid response structure."
#         )

#     if payload.get("success") is not True:

#         message = payload.get("message")

#         code = payload.get("code")

#         missing_keys = payload.get("missing_keys")

#         if not message:

#             message = (
#                 "The proctor configuration server rejected "
#                 "the configuration request."
#             )

#         error_parts = [str(message)]

#         if code:

#             error_parts.append(f"code={code}")

#         if (
#             isinstance(
#                 missing_keys,
#                 list,
#             )
#             and missing_keys
#         ):

#             error_parts.append(
#                 "missing=" + ", ".join(str(item) for item in missing_keys)
#             )

#         raise RuntimeError(" | ".join(error_parts))

#     config = payload.get("data")

#     if not isinstance(
#         config,
#         dict,
#     ):

#         raise RuntimeError(
#             "The proctor configuration server returned "
#             "an invalid configuration payload."
#         )

#     return (
#         config,
#         url,
#     )


# # -----------------------------------------------------------------------------
# # Runtime initialization
# # -----------------------------------------------------------------------------


# def initialize_runtime_settings(
#     config_url=None,
#     timeout=DEFAULT_RUNTIME_CONFIG_TIMEOUT_SECONDS,
#     force_remote=None,
# ):
#     """
#     Initialize runtime configuration.

#     IMPORTANT:

#     Development:
#         backend API is mandatory.

#     Frozen/installed:
#         backend API is mandatory.

#     force_remote is retained only for backward-compatible function signatures.
#     Its value is intentionally ignored.

#     Local .env/.env.prod configuration is NEVER used.
#     """

#     if settings.RUNTIME_CONFIG_LOADED:

#         print("[CONFIG] Runtime configuration is already initialized.")

#         return settings

#     config, source = fetch_runtime_config(
#         config_url=config_url,
#         timeout=timeout,
#     )

#     settings.apply_runtime_config(
#         config=config,
#         source=source,
#     )

#     require_runtime_settings()

#     return settings


# def require_runtime_settings():
#     """
#     Fail closed if backend runtime configuration was not loaded.

#     Applies to BOTH development and frozen/installed applications.
#     """

#     if not settings.RUNTIME_CONFIG_LOADED:

#         raise RuntimeError(
#             "Proctor runtime configuration has not been initialized "
#             "from the backend."
#         )

#     required_attributes = {
#         "APP_ENV": settings.APP_ENV,
#         "SOCKET_SERVER_URL": settings.SOCKET_SERVER_URL,
#         "PROCTOR_JWT_ALGORITHM": settings.PROCTOR_JWT_ALGORITHM,
#         "PROCTOR_JWT_AUDIENCE": settings.PROCTOR_JWT_AUDIENCE,
#         "PROCTOR_JWT_ISSUER": settings.PROCTOR_JWT_ISSUER,
#         "PROCTOR_JWT_PUBLIC_KEY": settings.PROCTOR_JWT_PUBLIC_KEY,
#         "ASSESSMENT_WEB_BASE_URL": settings.ASSESSMENT_WEB_BASE_URL,
#         "ASSESSMENT_API_BASE_URL": settings.ASSESSMENT_API_BASE_URL,
#         "PROCTOR_PROTOCOL_SCHEME": settings.PROCTOR_PROTOCOL_SCHEME,
#         "PROCTOR_KIOSK_ENABLED": settings.PROCTOR_KIOSK_ENABLED,
#         "EVIDENCE_COOLDOWN_NO_FACE": settings.EVIDENCE_COOLDOWN_NO_FACE,
#         "EVIDENCE_COOLDOWN_MULTIPLE_FACES": (settings.EVIDENCE_COOLDOWN_MULTIPLE_FACES),
#         "EVIDENCE_COOLDOWN_GAZE_AWAY": (settings.EVIDENCE_COOLDOWN_GAZE_AWAY),
#         "EVIDENCE_COOLDOWN_HEAD_AWAY": (settings.EVIDENCE_COOLDOWN_HEAD_AWAY),
#         "EVIDENCE_COOLDOWN_PHONE_DETECTED": (settings.EVIDENCE_COOLDOWN_PHONE_DETECTED),
#         "EVIDENCE_COOLDOWN_BOOK_DETECTED": (settings.EVIDENCE_COOLDOWN_BOOK_DETECTED),
#         "EVIDENCE_COOLDOWN_EXTRA_PERSON": (settings.EVIDENCE_COOLDOWN_EXTRA_PERSON),
#         "EVIDENCE_COOLDOWN_BODY_LEAN_LEFT": (settings.EVIDENCE_COOLDOWN_BODY_LEAN_LEFT),
#         "EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT": (
#             settings.EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT
#         ),
#         "EVIDENCE_COOLDOWN_LEFT_ARM_RAISED": (
#             settings.EVIDENCE_COOLDOWN_LEFT_ARM_RAISED
#         ),
#         "EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED": (
#             settings.EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED
#         ),
#         "EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT": (
#             settings.EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT
#         ),
#         "EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE": (
#             settings.EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE
#         ),
#         "PROCTORING_API_COOLDOWN_SECONDS": (settings.PROCTORING_API_COOLDOWN_SECONDS),
#     }

#     missing_attributes = []

#     for (
#         key,
#         value,
#     ) in required_attributes.items():

#         if value is None:

#             missing_attributes.append(key)

#             continue

#         if (
#             isinstance(
#                 value,
#                 str,
#             )
#             and not value.strip()
#         ):

#             missing_attributes.append(key)

#     if missing_attributes:

#         raise RuntimeError(
#             "Required backend runtime configuration is incomplete. "
#             "Missing values: " + ", ".join(missing_attributes)
#         )

#     return settings


import json
import re
import sys
import urllib.error
import urllib.request

from pathlib import Path

DEFAULT_RUNTIME_CONFIG_URL = "http://localhost:4000/api/proctoring/runtime-config"

# DEFAULT_RUNTIME_CONFIG_URL = "https://staging.skolariq.com/assessment/api/proctoring/runtime-config"

DEFAULT_RUNTIME_CONFIG_TIMEOUT_SECONDS = 10.0

DEFAULT_ASSESSMENT_WEB_BASE_URL = None
DEFAULT_SOCKET_SERVER_URL = None


def is_frozen_application():
    return bool(getattr(sys, "frozen", False))


def get_application_directory():
    if is_frozen_application():
        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parents[2]


def get_project_root():
    if is_frozen_application():
        return get_application_directory()

    return Path(__file__).resolve().parents[2]


PROJECT_ROOT = get_project_root()
APPLICATION_DIR = get_application_directory()


def get_env(
    key,
    default=None,
    required=False,
):
    if required and (default is None or str(default).strip() == ""):
        raise RuntimeError(
            f"Runtime configuration '{key}' must come from the backend API."
        )

    return default


def get_env_candidates():
    return []


ENV_FILE = None
ENV_FILENAME = None


def normalize_public_key(value):
    if value is None:
        return None

    return str(value).replace("\\n", "\n")


def normalize_base_url(value):
    if value is None:
        return None

    return str(value).strip().rstrip("/")


def parse_bool(
    value,
    default=False,
):
    if value is None:
        return default

    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()

    if normalized in (
        "true",
        "1",
        "yes",
        "y",
        "on",
    ):
        return True

    if normalized in (
        "false",
        "0",
        "no",
        "n",
        "off",
    ):
        return False

    return default


def parse_required_bool(
    value,
    key_name,
):
    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()

    if normalized in (
        "true",
        "1",
        "yes",
        "y",
        "on",
    ):
        return True

    if normalized in (
        "false",
        "0",
        "no",
        "n",
        "off",
    ):
        return False

    raise RuntimeError(
        f"Runtime configuration value '{key_name}' " "must be a valid boolean."
    )


def parse_float(
    value,
    default=0.0,
):
    if value is None:
        return float(default)

    try:
        parsed = float(str(value).strip())

        if parsed < 0:
            return float(default)

        return parsed

    except (
        TypeError,
        ValueError,
    ):
        return float(default)


def parse_required_float(
    value,
    key_name,
):
    if value is None:
        raise RuntimeError(
            f"Required runtime configuration value " f"'{key_name}' is missing."
        )

    if isinstance(value, str) and not value.strip():
        raise RuntimeError(
            f"Required runtime configuration value " f"'{key_name}' is empty."
        )

    try:
        parsed = float(value)

    except (
        TypeError,
        ValueError,
    ):
        raise RuntimeError(
            f"Runtime configuration value " f"'{key_name}' must be a valid number."
        )

    if parsed < 0:
        raise RuntimeError(
            f"Runtime configuration value " f"'{key_name}' cannot be negative."
        )

    return parsed


def require_runtime_value(
    container,
    key,
):
    if not isinstance(container, dict):
        raise RuntimeError("Runtime configuration response has an invalid structure.")

    if key not in container:
        raise RuntimeError(
            f"Required runtime configuration value " f"'{key}' is missing."
        )

    value = container.get(key)

    if value is None:
        raise RuntimeError(
            f"Required runtime configuration value " f"'{key}' is missing."
        )

    if isinstance(value, str) and not value.strip():
        raise RuntimeError(
            f"Required runtime configuration value " f"'{key}' is empty."
        )

    return value


def normalize_trial_protocol_scheme(
    value,
    examination_protocol_scheme,
):
    if value is None:
        return None

    if not isinstance(value, str):
        raise RuntimeError(
            "Runtime configuration value "
            "'proctor_trial_protocol_scheme' must be a string."
        )

    normalized = value.strip().lower()

    if not normalized:
        return None

    if not re.fullmatch(
        r"[a-zA-Z][a-zA-Z0-9+.\-]*",
        normalized,
    ):
        raise RuntimeError(
            "Runtime configuration value "
            "'proctor_trial_protocol_scheme' "
            "must be a valid custom protocol scheme."
        )

    examination_protocol = str(examination_protocol_scheme or "").strip().lower()

    if normalized == examination_protocol:
        raise RuntimeError(
            "The proctor trial protocol must be different "
            "from the examination protocol."
        )

    return normalized


class Settings:

    def __init__(self):
        self.RUNTIME_CONFIG_LOADED = False

        self.RUNTIME_CONFIG_SOURCE = None

        self.APP_ENV = None

        self.PROCTOR_PROTOCOL_SCHEME = None

        self.PROCTOR_TRIAL_PROTOCOL_SCHEME = None

        self.PROCTOR_KIOSK_ENABLED = None

        self.ASSESSMENT_API_BASE_URL = None

        self.ASSESSMENT_WEB_BASE_URL = None

        self.SOCKET_SERVER_URL = None

        self.PROCTOR_JWT_PUBLIC_KEY = None

        self.PROCTOR_JWT_ALGORITHM = None

        self.PROCTOR_JWT_AUDIENCE = None

        self.PROCTOR_JWT_ISSUER = None

        self.EVIDENCE_COOLDOWN_NO_FACE = None

        self.EVIDENCE_COOLDOWN_MULTIPLE_FACES = None

        self.EVIDENCE_COOLDOWN_GAZE_AWAY = None

        self.EVIDENCE_COOLDOWN_HEAD_AWAY = None

        self.EVIDENCE_COOLDOWN_PHONE_DETECTED = None

        self.EVIDENCE_COOLDOWN_BOOK_DETECTED = None

        self.EVIDENCE_COOLDOWN_EXTRA_PERSON = None

        self.EVIDENCE_COOLDOWN_BODY_LEAN_LEFT = None

        self.EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT = None

        self.EVIDENCE_COOLDOWN_LEFT_ARM_RAISED = None

        self.EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED = None

        self.EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT = None

        self.EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE = None

        self.EVIDENCE_COOLDOWN_CAMERA_OFF = 5.0

        self.EVIDENCE_COOLDOWN_MIC_OFF = 5.0

        self.EVIDENCE_COOLDOWN_CAMERA_ERROR = 5.0

        self.EVIDENCE_COOLDOWN_MIC_ERROR = 5.0

        self.PROCTORING_API_COOLDOWN_SECONDS = None

    def apply_runtime_config(
        self,
        config,
        source=None,
    ):
        if not isinstance(config, dict):
            raise RuntimeError("Runtime configuration data is invalid.")

        app_env = require_runtime_value(
            config,
            "app_env",
        )

        socket_server_url = require_runtime_value(
            config,
            "socket_server_url",
        )

        jwt_algorithm = require_runtime_value(
            config,
            "proctor_jwt_algorithm",
        )

        jwt_audience = require_runtime_value(
            config,
            "proctor_jwt_audience",
        )

        jwt_issuer = require_runtime_value(
            config,
            "proctor_jwt_issuer",
        )

        jwt_public_key = require_runtime_value(
            config,
            "proctor_jwt_public_key",
        )

        assessment_web_base_url = require_runtime_value(
            config,
            "assessment_web_base_url",
        )

        assessment_api_base_url = require_runtime_value(
            config,
            "assessment_api_base_url",
        )

        protocol_scheme = require_runtime_value(
            config,
            "proctor_protocol_scheme",
        )

        trial_protocol_scheme = config.get("proctor_trial_protocol_scheme")

        kiosk_enabled = require_runtime_value(
            config,
            "proctor_kiosk_enabled",
        )

        evidence_cooldowns = require_runtime_value(
            config,
            "evidence_cooldowns",
        )

        proctoring_api_cooldown_seconds = require_runtime_value(
            config,
            "proctoring_api_cooldown_seconds",
        )

        if not isinstance(evidence_cooldowns, dict):
            raise RuntimeError(
                "Runtime configuration " "'evidence_cooldowns' must be an object."
            )

        no_face = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "no_face",
            ),
            "evidence_cooldowns.no_face",
        )

        multiple_faces = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "multiple_faces",
            ),
            "evidence_cooldowns.multiple_faces",
        )

        gaze_away = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "gaze_away",
            ),
            "evidence_cooldowns.gaze_away",
        )

        head_away = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "head_away",
            ),
            "evidence_cooldowns.head_away",
        )

        phone_detected = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "phone_detected",
            ),
            "evidence_cooldowns.phone_detected",
        )

        book_detected = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "book_detected",
            ),
            "evidence_cooldowns.book_detected",
        )

        extra_person = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "extra_person",
            ),
            "evidence_cooldowns.extra_person",
        )

        body_lean_left = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "body_lean_left",
            ),
            "evidence_cooldowns.body_lean_left",
        )

        body_lean_right = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "body_lean_right",
            ),
            "evidence_cooldowns.body_lean_right",
        )

        left_arm_raised = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "left_arm_raised",
            ),
            "evidence_cooldowns.left_arm_raised",
        )

        right_arm_raised = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "right_arm_raised",
            ),
            "evidence_cooldowns.right_arm_raised",
        )

        unusual_arm_movement = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "unusual_arm_movement",
            ),
            "evidence_cooldowns.unusual_arm_movement",
        )

        upper_body_not_visible = parse_required_float(
            require_runtime_value(
                evidence_cooldowns,
                "upper_body_not_visible",
            ),
            "evidence_cooldowns.upper_body_not_visible",
        )

        api_cooldown = parse_required_float(
            proctoring_api_cooldown_seconds,
            "proctoring_api_cooldown_seconds",
        )

        parsed_kiosk_enabled = parse_required_bool(
            kiosk_enabled,
            "proctor_kiosk_enabled",
        )

        normalized_app_env = str(app_env).strip()

        normalized_socket_server_url = normalize_base_url(socket_server_url)

        normalized_jwt_algorithm = str(jwt_algorithm).strip().upper()

        normalized_jwt_audience = str(jwt_audience).strip()

        normalized_jwt_issuer = str(jwt_issuer).strip()

        normalized_jwt_public_key = normalize_public_key(jwt_public_key)

        normalized_assessment_web_base_url = normalize_base_url(assessment_web_base_url)

        normalized_assessment_api_base_url = normalize_base_url(assessment_api_base_url)

        normalized_protocol_scheme = str(protocol_scheme).strip()

        normalized_trial_protocol_scheme = normalize_trial_protocol_scheme(
            trial_protocol_scheme,
            normalized_protocol_scheme,
        )

        if not normalized_app_env:
            raise RuntimeError("Runtime configuration value 'app_env' is empty.")

        if not normalized_socket_server_url:
            raise RuntimeError(
                "Runtime configuration value " "'socket_server_url' is empty."
            )

        if not normalized_jwt_algorithm:
            raise RuntimeError(
                "Runtime configuration value " "'proctor_jwt_algorithm' is empty."
            )

        if not normalized_jwt_audience:
            raise RuntimeError(
                "Runtime configuration value " "'proctor_jwt_audience' is empty."
            )

        if not normalized_jwt_issuer:
            raise RuntimeError(
                "Runtime configuration value " "'proctor_jwt_issuer' is empty."
            )

        if not normalized_jwt_public_key:
            raise RuntimeError(
                "Runtime configuration value " "'proctor_jwt_public_key' is empty."
            )

        if not normalized_assessment_web_base_url:
            raise RuntimeError(
                "Runtime configuration value " "'assessment_web_base_url' is empty."
            )

        if not normalized_assessment_api_base_url:
            raise RuntimeError(
                "Runtime configuration value " "'assessment_api_base_url' is empty."
            )

        if not normalized_protocol_scheme:
            raise RuntimeError(
                "Runtime configuration value " "'proctor_protocol_scheme' is empty."
            )

        self.APP_ENV = normalized_app_env

        self.SOCKET_SERVER_URL = normalized_socket_server_url

        self.PROCTOR_JWT_ALGORITHM = normalized_jwt_algorithm

        self.PROCTOR_JWT_AUDIENCE = normalized_jwt_audience

        self.PROCTOR_JWT_ISSUER = normalized_jwt_issuer

        self.PROCTOR_JWT_PUBLIC_KEY = normalized_jwt_public_key

        self.ASSESSMENT_WEB_BASE_URL = normalized_assessment_web_base_url

        self.ASSESSMENT_API_BASE_URL = normalized_assessment_api_base_url

        self.PROCTOR_PROTOCOL_SCHEME = normalized_protocol_scheme

        self.PROCTOR_TRIAL_PROTOCOL_SCHEME = normalized_trial_protocol_scheme

        self.PROCTOR_KIOSK_ENABLED = parsed_kiosk_enabled

        self.EVIDENCE_COOLDOWN_NO_FACE = no_face

        self.EVIDENCE_COOLDOWN_MULTIPLE_FACES = multiple_faces

        self.EVIDENCE_COOLDOWN_GAZE_AWAY = gaze_away

        self.EVIDENCE_COOLDOWN_HEAD_AWAY = head_away

        self.EVIDENCE_COOLDOWN_PHONE_DETECTED = phone_detected

        self.EVIDENCE_COOLDOWN_BOOK_DETECTED = book_detected

        self.EVIDENCE_COOLDOWN_EXTRA_PERSON = extra_person

        self.EVIDENCE_COOLDOWN_BODY_LEAN_LEFT = body_lean_left

        self.EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT = body_lean_right

        self.EVIDENCE_COOLDOWN_LEFT_ARM_RAISED = left_arm_raised

        self.EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED = right_arm_raised

        self.EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT = unusual_arm_movement

        self.EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE = upper_body_not_visible

        self.PROCTORING_API_COOLDOWN_SECONDS = api_cooldown

        self.RUNTIME_CONFIG_LOADED = True

        self.RUNTIME_CONFIG_SOURCE = source

        print("[CONFIG] Runtime configuration applied successfully.")

        if source:
            print(
                "[CONFIG] Runtime configuration source:",
                source,
            )


settings = Settings()


def get_runtime_config_url():
    return DEFAULT_RUNTIME_CONFIG_URL


def fetch_runtime_config(
    config_url=None,
    timeout=DEFAULT_RUNTIME_CONFIG_TIMEOUT_SECONDS,
):
    url = (
        str(config_url).strip() if config_url is not None else get_runtime_config_url()
    )

    if not url:
        raise RuntimeError(
            "Proctor runtime configuration endpoint " "is not configured."
        )

    print("[CONFIG] Requesting runtime configuration...")

    print(
        "[CONFIG] Runtime configuration endpoint:",
        url,
    )

    request = urllib.request.Request(
        url=url,
        method="GET",
        headers={
            "Accept": "application/json",
            "User-Agent": "SkolariqProctor/1.0",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=float(timeout),
        ) as response:

            status_code = getattr(
                response,
                "status",
                200,
            )

            raw_body = response.read()

    except urllib.error.HTTPError as error:

        try:
            error_body = error.read().decode(
                "utf-8",
                errors="replace",
            )

        except Exception:
            error_body = ""

        raise RuntimeError(
            "Unable to retrieve proctor runtime configuration. "
            f"Server returned HTTP {error.code}. "
            f"{error_body[:500]}"
        ) from error

    except urllib.error.URLError as error:

        reason = getattr(
            error,
            "reason",
            error,
        )

        raise RuntimeError(
            "Unable to connect to the proctor configuration server. "
            f"Reason: {reason}"
        ) from error

    except TimeoutError as error:

        raise RuntimeError(
            "Timed out while retrieving proctor runtime configuration."
        ) from error

    except Exception as error:

        raise RuntimeError(
            "Unexpected error while retrieving "
            "proctor runtime configuration: "
            f"{error}"
        ) from error

    if status_code < 200 or status_code >= 300:
        raise RuntimeError(
            "Unable to retrieve proctor runtime configuration. "
            f"Server returned HTTP {status_code}."
        )

    try:
        decoded_body = raw_body.decode("utf-8")

        payload = json.loads(decoded_body)

    except Exception as error:
        raise RuntimeError(
            "The proctor configuration server returned invalid JSON."
        ) from error

    if not isinstance(payload, dict):
        raise RuntimeError(
            "The proctor configuration server returned "
            "an invalid response structure."
        )

    if payload.get("success") is not True:

        message = payload.get("message")

        code = payload.get("code")

        missing_keys = payload.get("missing_keys")

        if not message:
            message = (
                "The proctor configuration server rejected "
                "the configuration request."
            )

        error_parts = [str(message)]

        if code:
            error_parts.append(f"code={code}")

        if isinstance(missing_keys, list) and missing_keys:
            error_parts.append(
                "missing=" + ", ".join(str(item) for item in missing_keys)
            )

        raise RuntimeError(" | ".join(error_parts))

    config = payload.get("data")

    if not isinstance(config, dict):
        raise RuntimeError(
            "The proctor configuration server returned "
            "an invalid configuration payload."
        )

    return (
        config,
        url,
    )


def initialize_runtime_settings(
    config_url=None,
    timeout=DEFAULT_RUNTIME_CONFIG_TIMEOUT_SECONDS,
    force_remote=None,
):
    if settings.RUNTIME_CONFIG_LOADED:
        print("[CONFIG] Runtime configuration is already initialized.")

        return settings

    config, source = fetch_runtime_config(
        config_url=config_url,
        timeout=timeout,
    )

    settings.apply_runtime_config(
        config=config,
        source=source,
    )

    require_runtime_settings()

    return settings


def require_runtime_settings():
    if not settings.RUNTIME_CONFIG_LOADED:
        raise RuntimeError(
            "Proctor runtime configuration has not been initialized "
            "from the backend."
        )

    required_attributes = {
        "APP_ENV": settings.APP_ENV,
        "SOCKET_SERVER_URL": (settings.SOCKET_SERVER_URL),
        "PROCTOR_JWT_ALGORITHM": (settings.PROCTOR_JWT_ALGORITHM),
        "PROCTOR_JWT_AUDIENCE": (settings.PROCTOR_JWT_AUDIENCE),
        "PROCTOR_JWT_ISSUER": (settings.PROCTOR_JWT_ISSUER),
        "PROCTOR_JWT_PUBLIC_KEY": (settings.PROCTOR_JWT_PUBLIC_KEY),
        "ASSESSMENT_WEB_BASE_URL": (settings.ASSESSMENT_WEB_BASE_URL),
        "ASSESSMENT_API_BASE_URL": (settings.ASSESSMENT_API_BASE_URL),
        "PROCTOR_PROTOCOL_SCHEME": (settings.PROCTOR_PROTOCOL_SCHEME),
        "PROCTOR_KIOSK_ENABLED": (settings.PROCTOR_KIOSK_ENABLED),
        "EVIDENCE_COOLDOWN_NO_FACE": (settings.EVIDENCE_COOLDOWN_NO_FACE),
        "EVIDENCE_COOLDOWN_MULTIPLE_FACES": (settings.EVIDENCE_COOLDOWN_MULTIPLE_FACES),
        "EVIDENCE_COOLDOWN_GAZE_AWAY": (settings.EVIDENCE_COOLDOWN_GAZE_AWAY),
        "EVIDENCE_COOLDOWN_HEAD_AWAY": (settings.EVIDENCE_COOLDOWN_HEAD_AWAY),
        "EVIDENCE_COOLDOWN_PHONE_DETECTED": (settings.EVIDENCE_COOLDOWN_PHONE_DETECTED),
        "EVIDENCE_COOLDOWN_BOOK_DETECTED": (settings.EVIDENCE_COOLDOWN_BOOK_DETECTED),
        "EVIDENCE_COOLDOWN_EXTRA_PERSON": (settings.EVIDENCE_COOLDOWN_EXTRA_PERSON),
        "EVIDENCE_COOLDOWN_BODY_LEAN_LEFT": (settings.EVIDENCE_COOLDOWN_BODY_LEAN_LEFT),
        "EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT": (
            settings.EVIDENCE_COOLDOWN_BODY_LEAN_RIGHT
        ),
        "EVIDENCE_COOLDOWN_LEFT_ARM_RAISED": (
            settings.EVIDENCE_COOLDOWN_LEFT_ARM_RAISED
        ),
        "EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED": (
            settings.EVIDENCE_COOLDOWN_RIGHT_ARM_RAISED
        ),
        "EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT": (
            settings.EVIDENCE_COOLDOWN_UNUSUAL_ARM_MOVEMENT
        ),
        "EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE": (
            settings.EVIDENCE_COOLDOWN_UPPER_BODY_NOT_VISIBLE
        ),
        "PROCTORING_API_COOLDOWN_SECONDS": (settings.PROCTORING_API_COOLDOWN_SECONDS),
    }

    missing_attributes = []

    for key, value in required_attributes.items():

        if value is None:
            missing_attributes.append(key)
            continue

        if isinstance(value, str) and not value.strip():
            missing_attributes.append(key)

    if missing_attributes:
        raise RuntimeError(
            "Required backend runtime configuration is incomplete. "
            "Missing values: " + ", ".join(missing_attributes)
        )

    return settings
