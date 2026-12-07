import argparse
import hashlib
import os
import queue
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import cv2
import numpy as np

from src.config import initialize_runtime_settings, settings

WINDOW_NAME = "Skolariq | Assessment Setup Trial"
CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480


REQUIRED_PRODUCTION_MODEL_FILES = {
    "face_detector": Path("src") / "models" / "blaze_face_short_range.tflite",
    "face_landmarker": Path("models") / "face_landmarker.task",
    "pose_landmarker": Path("models") / "pose_landmarker.task",
    "object_detector": Path("models") / "yolov8n.onnx",
}

REQUIRED_PRODUCTION_MODEL_SHA256 = {
    "face_detector": (
        "B4578F35940BF5A1A655214A1CCE5CAB13EBA73C1297CD78E1A04C2380B0152F"
    ),
    "face_landmarker": (
        "64184E229B263107BC2B804C6625DB1341FF2BB731874B0BCC2FE6544E0BC9FF"
    ),
    "pose_landmarker": (
        "5134A3AAD27A58B93DA0088D431F366DA362B44E3CCFBE3462B3827A839011B1"
    ),
    "object_detector": (
        "B2BC52F40E8E1C532427D5BDE3575A5D5B571B739FAB2C6DF443733ED1589CBD"
    ),
}

VOICE_TRIGGER_SECONDS = 1.5

VOICE_SMOOTHING_WINDOW_SECONDS = 0.06

VOICE_DETECTOR_SILENCE_RESET_SECONDS = 5.0

VOICE_SHORT_GAP_GRACE_SECONDS = 5.0

VOICE_INCIDENT_END_SILENCE_SECONDS = 5.0

VOICE_EVIDENCE_PRE_ROLL_SECONDS = 0.75


def get_runtime_resource_root():
    """
    Return the root that contains packaged/source application resources.

    Development:
        <project-root>/

    PyInstaller onedir:
        <installed-app>/_internal/
    """

    is_frozen = bool(
        getattr(
            sys,
            "frozen",
            False,
        )
    )

    if is_frozen:
        bundle_directory = getattr(
            sys,
            "_MEIPASS",
            None,
        )

        if bundle_directory:
            return Path(bundle_directory).resolve()

        return Path(sys.executable).resolve().parent

    try:
        return Path(__file__).resolve().parents[1]

    except Exception:
        return Path.cwd().resolve()


def get_required_production_model_paths():
    resource_root = get_runtime_resource_root()

    return {
        key: (resource_root / relative_path).resolve()
        for key, relative_path in REQUIRED_PRODUCTION_MODEL_FILES.items()
    }


def calculate_file_sha256(
    file_path,
    chunk_size=1024 * 1024,
):
    """
    Calculate the complete SHA-256 fingerprint of a file.

    The file is read in chunks instead of being loaded completely into RAM.
    This keeps startup memory usage small even for larger model files.
    """

    digest = hashlib.sha256()

    with Path(file_path).open("rb") as file_handle:

        while True:
            chunk = file_handle.read(chunk_size)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest().upper()


def validate_required_production_models():
    """
    Validate every external model required by the production pipeline.

    Startup is allowed only when each required model:

    1. Exists.
    2. Is a regular file.
    3. Contains data.
    4. Has the exact approved SHA-256 fingerprint.

    This detects:

    - deleted model files;
    - empty replacement files;
    - corrupted model files;
    - modified model files;
    - another file renamed to the expected filename;
    - another version of the model being substituted.

    Returns:
        (
            is_valid,
            model_paths,
            invalid_models,
        )
    """

    model_paths = get_required_production_model_paths()

    invalid_models = []

    for (
        model_key,
        model_path,
    ) in model_paths.items():

        expected_hash = (
            str(
                REQUIRED_PRODUCTION_MODEL_SHA256.get(
                    model_key,
                    "",
                )
                or ""
            )
            .strip()
            .upper()
        )

        failure_reason = None

        actual_hash = None

        file_size = None

        try:
            if not model_path.is_file():
                failure_reason = "MISSING"

            else:
                file_size = int(model_path.stat().st_size)

                if file_size <= 0:
                    failure_reason = "EMPTY"

                elif not expected_hash:
                    failure_reason = "EXPECTED_HASH_MISSING"

                else:
                    actual_hash = calculate_file_sha256(model_path)

                    if actual_hash != expected_hash:
                        failure_reason = "HASH_MISMATCH"

        except Exception as error:
            failure_reason = "VALIDATION_ERROR"

            print(
                "[MODEL VALIDATION] "
                "Model validation exception "
                f"| key={model_key} "
                f"| path={model_path} "
                f"| error={error}"
            )

        if failure_reason is None:
            print(
                "[MODEL VALIDATION] VERIFIED "
                f"| key={model_key} "
                f"| path={model_path} "
                f"| size={file_size} "
                f"| sha256={actual_hash}"
            )

        if failure_reason is not None:
            print(
                "[MODEL VALIDATION] FAILED "
                f"| key={model_key} "
                f"| reason={failure_reason} "
                f"| path={model_path} "
                f"| size={file_size} "
                f"| expected_sha256={expected_hash or None} "
                f"| actual_sha256={actual_hash}"
            )

            invalid_models.append(
                {
                    "key": model_key,
                    "path": model_path,
                    "reason": failure_reason,
                    "size": file_size,
                    "expected_sha256": expected_hash or None,
                    "actual_sha256": actual_hash,
                }
            )

    return (
        len(invalid_models) == 0,
        model_paths,
        invalid_models,
    )


def get_face_coordinates(
    face,
):
    x = None
    y = None
    width = None
    height = None

    if isinstance(
        face,
        dict,
    ):

        if "x" in face and "y" in face and "x2" in face and "y2" in face:
            x = int(face["x"])

            y = int(face["y"])

            width = int(face["x2"] - face["x"])

            height = int(face["y2"] - face["y"])

        elif "x" in face and "y" in face and "w" in face and "h" in face:
            x = int(face["x"])

            y = int(face["y"])

            width = int(face["w"])

            height = int(face["h"])

        elif "x" in face and "y" in face and "width" in face and "height" in face:
            x = int(face["x"])

            y = int(face["y"])

            width = int(face["width"])

            height = int(face["height"])

        elif "bbox" in face and len(face["bbox"]) >= 4:
            x = int(face["bbox"][0])

            y = int(face["bbox"][1])

            width = int(face["bbox"][2])

            height = int(face["bbox"][3])

    elif isinstance(
        face,
        (
            list,
            tuple,
        ),
    ):
        if len(face) >= 4:
            x = int(face[0])

            y = int(face[1])

            width = int(face[2])

            height = int(face[3])

    if x is None or y is None or width is None or height is None:
        return None

    return {
        "x": x,
        "y": y,
        "width": width,
        "height": height,
    }


def get_object_anomalies(
    object_detections,
):
    phone_detected = False

    book_detected = False

    extra_person_detected = False

    phone_detections = []

    book_detections = []

    person_detections = []

    for detection in object_detections:

        if not isinstance(
            detection,
            dict,
        ):
            continue

        label = str(
            detection.get(
                "label",
                "",
            )
        ).upper()

        if label == "CELL_PHONE":

            phone_detected = True

            phone_detections.append(detection)

        elif label == "BOOK":

            book_detected = True

            book_detections.append(detection)

        elif label == "PERSON":

            person_detections.append(detection)

    if len(person_detections) > 1:
        extra_person_detected = True

    return {
        "phone_detected": phone_detected,
        "book_detected": book_detected,
        "extra_person_detected": extra_person_detected,
        "phone_detections": phone_detections,
        "book_detections": book_detections,
        "person_detections": person_detections,
    }


def empty_voice_anomaly_result():
    return {
        "event_type": "VOICE_DETECTED",
        # `active` means anomaly-active. Human speech before the cumulative
        # threshold is TRACKING only and deliberately remains inactive.
        "active": False,
        "confirmed": False,
        "captured": False,
        "duration": 0.0,
        "required_duration": VOICE_TRIGGER_SECONDS,
        "cooldown": 0.0,
        "cooldown_remaining": 0.0,
        "evidence": None,
        "api_violation": None,
        "incident_duration_seconds": 0.0,
        "cumulative_voice_duration_seconds": 0.0,
        "silence_duration_seconds": 0.0,
        "short_gap_grace_seconds": VOICE_SHORT_GAP_GRACE_SECONDS,
        "incident_end_silence_seconds": VOICE_INCIDENT_END_SILENCE_SECONDS,
        "completed_audio_evidence": None,
        "_voice_incident_active": False,
        "_voice_incident_started_at": None,
        "_voice_last_activity_at": None,
        "_voice_silence_started_at": None,
        "_voice_speech_active": False,
        "_voice_incident_captured": False,
        "_voice_incident_number": 0,
        "_voice_core_incident_events_seen": False,
        "_voice_incident_client_captured_at": None,
        "_voice_incident_initial_metadata": {},
    }


def configure_voice_anomaly_for_production(
    anomaly_manager,
):
    """
    Match the validated test_v2 VOICE_DETECTED confirmation behavior.

    VoiceActivityDetector owns:
    - human-speech classification,
    - cumulative speech accumulation,
    - the 1.5-second confirmation threshold,
    - the 5-second continuous-silence incident boundary.

    Therefore AnomalyManager must accept the already-confirmed VOICE_DETECTED
    event immediately instead of applying another multi-second confirmation.
    """
    rules = getattr(
        anomaly_manager,
        "rules",
        None,
    )

    if not isinstance(
        rules,
        dict,
    ):
        print(
            "[AUDIO] Warning: AnomalyManager rules are not exposed; "
            "core-confirmed voice events will use the manager defaults."
        )
        return False

    voice_rule = rules.get("VOICE_DETECTED")

    if not isinstance(
        voice_rule,
        dict,
    ):
        print(
            "[AUDIO] Warning: VOICE_DETECTED anomaly rule is unavailable; "
            "core-confirmed voice events will use the manager defaults."
        )
        return False

    # The cumulative speech threshold is already enforced by
    # VoiceActivityDetector. Do not apply a second duration gate here.
    voice_rule["duration"] = 0.0
    voice_rule["minimum_audio_duration"] = 0.0
    voice_rule["recovery_grace"] = 0.0
    voice_rule["capture_once_per_incident"] = True

    print(
        "[AUDIO] VOICE_DETECTED uses cumulative human-speech confirmation "
        f"| speech_threshold={VOICE_TRIGGER_SECONDS:.1f}s "
        f"| incident_end_silence={VOICE_INCIDENT_END_SILENCE_SECONDS:.1f}s "
        "| pause_time_excluded=True"
    )

    return True


def _voice_incident_elapsed(
    result,
    now,
):
    started_at = result.get("_voice_incident_started_at")

    if started_at is None:
        return 0.0

    try:
        return max(
            0.0,
            float(now) - float(started_at),
        )

    except (
        TypeError,
        ValueError,
    ):
        return 0.0


def _voice_silence_elapsed(
    result,
    now,
):
    silence_started_at = result.get("_voice_silence_started_at")

    if silence_started_at is None:
        return 0.0

    try:
        return max(
            0.0,
            float(now) - float(silence_started_at),
        )

    except (
        TypeError,
        ValueError,
    ):
        return 0.0


def _start_voice_tracking_incident(
    result,
    now,
    voice_incident_recorder=None,
    incident_number=None,
    core_event=False,
):
    """
    Start a logical voice incident without declaring a violation.

    This mirrors test_v2: speech can be tracked before the cumulative
    confirmation threshold is reached.
    """
    if result.get(
        "_voice_incident_active",
        False,
    ):
        if core_event:
            result["_voice_core_incident_events_seen"] = True

        return result

    previous_number = int(
        result.get(
            "_voice_incident_number",
            0,
        )
        or 0
    )

    if incident_number is None:
        incident_number = previous_number + 1

    else:
        try:
            incident_number = int(incident_number)

        except (
            TypeError,
            ValueError,
        ):
            incident_number = previous_number + 1

    result.update(
        {
            "active": False,
            "confirmed": False,
            "captured": False,
            "duration": 0.0,
            "required_duration": VOICE_TRIGGER_SECONDS,
            "incident_duration_seconds": 0.0,
            "cumulative_voice_duration_seconds": 0.0,
            "silence_duration_seconds": 0.0,
            "completed_audio_evidence": None,
            "_voice_incident_active": True,
            "_voice_incident_started_at": now,
            "_voice_last_activity_at": now,
            "_voice_silence_started_at": None,
            "_voice_speech_active": True,
            "_voice_incident_captured": False,
            "_voice_incident_number": incident_number,
            "_voice_incident_client_captured_at": None,
            "_voice_incident_initial_metadata": {},
        }
    )

    if core_event:
        result["_voice_core_incident_events_seen"] = True

    if voice_incident_recorder is not None:
        try:
            recorder_started = voice_incident_recorder.start()

            if not recorder_started:
                print(
                    "[AUDIO][VOICE EVIDENCE WARNING] "
                    "Incident recorder could not start from pre-roll. "
                    "Tracking will continue."
                )

        except Exception as error:
            print(
                "[AUDIO][VOICE EVIDENCE WARNING] " "Unable to start incident recorder:",
                error,
            )

    print(
        "[AUDIO][VOICE TRACKING STARTED] "
        f"incident={incident_number} "
        f"| threshold={VOICE_TRIGGER_SECONDS:.1f}s cumulative speech"
    )

    return result


def _refresh_voice_tracking_state(
    result,
    now,
):
    if not result.get(
        "_voice_incident_active",
        False,
    ):
        result["silence_duration_seconds"] = 0.0
        return result

    silence_started_at = result.get("_voice_silence_started_at")

    if silence_started_at is None:
        result["silence_duration_seconds"] = 0.0

    else:
        try:
            result["silence_duration_seconds"] = max(
                0.0,
                float(now) - float(silence_started_at),
            )

        except (
            TypeError,
            ValueError,
        ):
            result["silence_duration_seconds"] = 0.0

    result["required_duration"] = VOICE_TRIGGER_SECONDS
    result["short_gap_grace_seconds"] = VOICE_SHORT_GAP_GRACE_SECONDS
    result["incident_end_silence_seconds"] = VOICE_INCIDENT_END_SILENCE_SECONDS

    if not result.get(
        "confirmed",
        False,
    ):
        # Human speech is being tracked, but it has not yet accumulated enough
        # actual speech time to be a violation.
        result["active"] = False

    else:
        # After confirmation, natural pauses remain part of the same incident.
        result["active"] = True

    return result


def _get_evidence_capture_timestamp(
    evidence,
):
    if not isinstance(
        evidence,
        dict,
    ):
        return None

    event_payload = evidence.get("event")

    if isinstance(
        event_payload,
        dict,
    ):
        captured_at = event_payload.get("captured_at")

        if captured_at:
            return captured_at

    captured_at = evidence.get("client_captured_at")

    if captured_at:
        return captured_at

    return None


def _build_completed_voice_api_violation(
    completed_evidence,
    result,
    incident_number,
    incident_duration,
    silence_elapsed,
    recorded_audio,
    forced_finalize=False,
    finalize_reason=None,
):
    if not isinstance(
        completed_evidence,
        dict,
    ):
        return None

    file_path = completed_evidence.get("file_path") or completed_evidence.get(
        "audio_path"
    )

    if not file_path:
        return None

    initial_metadata = result.get(
        "_voice_incident_initial_metadata",
        {},
    )

    if not isinstance(
        initial_metadata,
        dict,
    ):
        initial_metadata = {}

    metadata = dict(initial_metadata)

    cumulative_voice_duration = float(
        result.get(
            "cumulative_voice_duration_seconds",
            result.get(
                "duration",
                0.0,
            ),
        )
        or 0.0
    )

    metadata.update(
        {
            "incident_number": incident_number,
            "incident_duration_seconds": round(
                incident_duration,
                3,
            ),
            "cumulative_voice_duration_seconds": round(
                cumulative_voice_duration,
                3,
            ),
            "confirmation_threshold_seconds": VOICE_TRIGGER_SECONDS,
            "pause_time_excluded": True,
            "continuous_silence_seconds": round(
                silence_elapsed,
                3,
            ),
            "recorded_audio_duration_seconds": (
                recorded_audio.get("duration_seconds")
                if isinstance(
                    recorded_audio,
                    dict,
                )
                else None
            ),
            "recording_started_on_incident_start": True,
            "continuous_audio_evidence": True,
            "evidence_write_deferred_until_incident_end": True,
            "voice_incident_end_silence_seconds": (VOICE_INCIDENT_END_SILENCE_SECONDS),
            "voice_evidence_pre_roll_seconds": (VOICE_EVIDENCE_PRE_ROLL_SECONDS),
            "evidence_type": "audio",
            "audio_sample_rate": completed_evidence.get("sample_rate"),
            "audio_channels": completed_evidence.get(
                "channels",
                1,
            ),
            "audio_sample_width": completed_evidence.get(
                "sample_width",
                2,
            ),
            "sample_rate_change_detected": bool(
                recorded_audio.get(
                    "sample_rate_change_detected",
                    False,
                )
                if isinstance(
                    recorded_audio,
                    dict,
                )
                else False
            ),
            "forced_incident_finalize": bool(forced_finalize),
        }
    )

    if finalize_reason:
        metadata["voice_incident_finalize_reason"] = str(finalize_reason)

    client_captured_at = result.get("_voice_incident_client_captured_at")

    if not client_captured_at:
        client_captured_at = _get_evidence_capture_timestamp(completed_evidence)

    if not client_captured_at:
        client_captured_at = datetime.now(timezone.utc).isoformat()

    return {
        "violation_type": "VOICE_DETECTED",
        "client_captured_at": client_captured_at,
        "metadata": metadata,
        "file_path": str(file_path),
    }


def _update_audio_anomaly_with_lock(
    anomaly_manager,
    anomaly_manager_lock=None,
    **kwargs,
):
    if anomaly_manager_lock is None:
        return anomaly_manager.update_audio(**kwargs)

    with anomaly_manager_lock:
        return anomaly_manager.update_audio(**kwargs)


def _finalize_voice_incident(
    result,
    anomaly_manager,
    now,
    voice_incident_recorder=None,
    evidence_store=None,
    anomaly_manager_lock=None,
    cumulative_voice_duration=None,
    continuous_silence=None,
    confirmed=None,
    force=False,
    finalize_reason=None,
    ended_by_core=False,
):
    """
    Close one logical voice incident.

    Unconfirmed tracking incidents are discarded without evidence/API/socket
    violation creation. Confirmed incidents persist the held WAV and create the
    final file-backed REST violation while the real-time socket notification has
    already been emitted at confirmation time.
    """
    if not result.get(
        "_voice_incident_active",
        False,
    ):
        return (
            result,
            None,
        )

    incident_number = int(
        result.get(
            "_voice_incident_number",
            0,
        )
        or 0
    )

    was_confirmed = bool(
        result.get(
            "confirmed",
            False,
        )
        if confirmed is None
        else confirmed
    )

    if cumulative_voice_duration is None:
        cumulative_voice_duration = float(
            result.get(
                "cumulative_voice_duration_seconds",
                result.get(
                    "duration",
                    0.0,
                ),
            )
            or 0.0
        )

    else:
        cumulative_voice_duration = float(cumulative_voice_duration or 0.0)

    if continuous_silence is None:
        continuous_silence = _voice_silence_elapsed(
            result,
            now,
        )

    else:
        continuous_silence = float(continuous_silence or 0.0)

    result["cumulative_voice_duration_seconds"] = cumulative_voice_duration
    result["duration"] = cumulative_voice_duration

    incident_duration = _voice_incident_elapsed(
        result,
        now,
    )

    completed_evidence = None
    completed_api_violation = None
    recorded_audio = None

    if was_confirmed:
        if voice_incident_recorder is not None:
            try:
                recorded_audio = voice_incident_recorder.stop()

            except Exception as error:
                print(
                    "[AUDIO][VOICE EVIDENCE STOP ERROR] "
                    f"incident={incident_number} "
                    f"| error={error}"
                )

        should_persist_audio = bool(
            result.get(
                "_voice_incident_captured",
                False,
            )
        )

        if (
            should_persist_audio
            and isinstance(
                recorded_audio,
                dict,
            )
            and recorded_audio.get("pcm")
            and evidence_store is not None
        ):
            persist_audio = getattr(
                evidence_store,
                "persist_audio",
                None,
            )

            if callable(persist_audio):
                evidence_metadata = {
                    "incident_number": incident_number,
                    "incident_duration_seconds": round(
                        incident_duration,
                        3,
                    ),
                    "cumulative_voice_duration_seconds": round(
                        cumulative_voice_duration,
                        3,
                    ),
                    "confirmation_threshold_seconds": VOICE_TRIGGER_SECONDS,
                    "pause_time_excluded": True,
                    "continuous_silence_seconds": round(
                        continuous_silence,
                        3,
                    ),
                    "recorded_audio_duration_seconds": recorded_audio.get(
                        "duration_seconds"
                    ),
                    "recording_started_on_incident_start": True,
                    "continuous_audio_evidence": True,
                    "evidence_write_deferred_until_incident_end": True,
                    "voice_incident_end_silence_seconds": (
                        VOICE_INCIDENT_END_SILENCE_SECONDS
                    ),
                    "voice_evidence_pre_roll_seconds": (
                        VOICE_EVIDENCE_PRE_ROLL_SECONDS
                    ),
                    "sample_rate_change_detected": bool(
                        recorded_audio.get(
                            "sample_rate_change_detected",
                            False,
                        )
                    ),
                    "forced_incident_finalize": bool(force),
                    "ended_by_core_incident_event": bool(ended_by_core),
                }

                if finalize_reason:
                    evidence_metadata["voice_incident_finalize_reason"] = str(
                        finalize_reason
                    )

                try:
                    completed_evidence = persist_audio(
                        pcm=recorded_audio["pcm"],
                        sample_rate=recorded_audio["sample_rate"],
                        channels=recorded_audio.get(
                            "channels",
                            1,
                        ),
                        sample_width=recorded_audio.get(
                            "sample_width",
                            2,
                        ),
                        event_type="VOICE_DETECTED",
                        metadata=evidence_metadata,
                    )

                    if completed_evidence:
                        completed_api_violation = _build_completed_voice_api_violation(
                            completed_evidence=completed_evidence,
                            result=result,
                            incident_number=incident_number,
                            incident_duration=incident_duration,
                            silence_elapsed=continuous_silence,
                            recorded_audio=recorded_audio,
                            forced_finalize=force,
                            finalize_reason=finalize_reason,
                        )

                        print(
                            "[AUDIO][VOICE EVIDENCE SAVED] "
                            f"incident={incident_number} "
                            f"| cumulative_speech="
                            f"{cumulative_voice_duration:.2f}s "
                            f"| recorded_duration="
                            f"{float(recorded_audio.get('duration_seconds', 0.0)):.2f}s "
                            f"| path="
                            f"{completed_evidence.get('audio_path')}"
                        )

                except Exception as error:
                    print(
                        "[AUDIO][VOICE EVIDENCE SAVE ERROR] "
                        f"incident={incident_number} "
                        f"| error={error}"
                    )

        elif isinstance(
            recorded_audio,
            dict,
        ) and recorded_audio.get("pcm"):
            print(
                "[AUDIO][VOICE EVIDENCE NOT PERSISTED] "
                f"incident={incident_number} "
                "| anomaly evidence cooldown/capture-once did not arm "
                "a new evidence capture."
            )

        ended_result = _update_audio_anomaly_with_lock(
            anomaly_manager=anomaly_manager,
            anomaly_manager_lock=anomaly_manager_lock,
            event_type="VOICE_DETECTED",
            active=False,
            audio_evidence=None,
            metadata={
                "incident_number": incident_number,
                "cumulative_voice_duration_seconds": round(
                    cumulative_voice_duration,
                    3,
                ),
                "confirmation_threshold_seconds": VOICE_TRIGGER_SECONDS,
                "pause_time_excluded": True,
                "continuous_silence_seconds": round(
                    continuous_silence,
                    3,
                ),
                "ended_by_core_incident_event": bool(ended_by_core),
                "forced_incident_finalize": bool(force),
                "voice_incident_finalize_reason": (
                    str(finalize_reason) if finalize_reason else None
                ),
            },
        )

    else:
        # Tracking never reached the cumulative speech threshold, therefore it
        # must not become an anomaly and must not persist evidence.
        if voice_incident_recorder is not None:
            try:
                voice_incident_recorder.discard()

            except Exception:
                pass

        ended_result = None

    fresh = empty_voice_anomaly_result()
    fresh["_voice_incident_number"] = incident_number
    fresh["_voice_core_incident_events_seen"] = bool(
        result.get(
            "_voice_core_incident_events_seen",
            False,
        )
        or ended_by_core
    )

    if isinstance(
        ended_result,
        dict,
    ):
        fresh["cooldown"] = float(
            ended_result.get(
                "cooldown",
                0.0,
            )
            or 0.0
        )

        fresh["cooldown_remaining"] = float(
            ended_result.get(
                "cooldown_remaining",
                0.0,
            )
            or 0.0
        )

    fresh["completed_audio_evidence"] = completed_evidence

    print(
        "[AUDIO][VOICE INCIDENT ENDED] "
        f"incident={incident_number} "
        f"| cumulative_speech={cumulative_voice_duration:.2f}s "
        f"| continuous_silence={continuous_silence:.2f}s "
        f"| anomaly={was_confirmed} "
        f"| forced={bool(force)}"
    )

    return (
        fresh,
        completed_api_violation,
    )


def _legacy_finish_voice_incident_if_needed(
    result,
    anomaly_manager,
    now,
    voice_incident_recorder=None,
    evidence_store=None,
    anomaly_manager_lock=None,
):
    """
    Local 5-second silence safeguard for the validated test_v2 incident model.

    AudioMonitor may emit VOICE_INCIDENT_STARTED/ENDED, but production must not
    depend exclusively on the final INCIDENT_ENDED event. Once speech pauses,
    the local state machine tracks continuous silence itself and closes the
    incident after VOICE_INCIDENT_END_SILENCE_SECONDS.

    This preserves test_v2 behavior even if a core incident-end event is delayed
    or missed:
    - speech resumes before 5 seconds -> same incident continues;
    - cumulative human-speech duration is preserved;
    - silence is never added to the speech total;
    - 5 continuous seconds without speech -> incident closes.
    """
    result = _refresh_voice_tracking_state(
        result,
        now,
    )

    if not result.get(
        "_voice_incident_active",
        False,
    ):
        return (
            result,
            None,
        )

    silence_elapsed = float(
        result.get(
            "silence_duration_seconds",
            0.0,
        )
        or 0.0
    )

    if silence_elapsed < VOICE_INCIDENT_END_SILENCE_SECONDS:
        return (
            result,
            None,
        )

    return _finalize_voice_incident(
        result=result,
        anomaly_manager=anomaly_manager,
        now=now,
        voice_incident_recorder=voice_incident_recorder,
        evidence_store=evidence_store,
        anomaly_manager_lock=anomaly_manager_lock,
        continuous_silence=silence_elapsed,
        force=False,
        ended_by_core=False,
    )


def _finish_voice_incident_if_silent(
    result,
    anomaly_manager,
    now,
    voice_incident_recorder=None,
    evidence_store=None,
    anomaly_manager_lock=None,
    force=False,
    finalize_reason=None,
):
    """
    Backward-compatible wrapper retained for existing callers.

    Normal operation delegates to the legacy silence fallback only when the
    installed AudioMonitor does not provide logical incident boundary events.
    Shutdown force-finalization always closes the currently tracked incident.
    """
    if force:
        return _finalize_voice_incident(
            result=result,
            anomaly_manager=anomaly_manager,
            now=now,
            voice_incident_recorder=voice_incident_recorder,
            evidence_store=evidence_store,
            anomaly_manager_lock=anomaly_manager_lock,
            force=True,
            finalize_reason=finalize_reason,
            ended_by_core=False,
        )

    return _legacy_finish_voice_incident_if_needed(
        result=result,
        anomaly_manager=anomaly_manager,
        now=now,
        voice_incident_recorder=voice_incident_recorder,
        evidence_store=evidence_store,
        anomaly_manager_lock=anomaly_manager_lock,
    )


def process_audio_events(
    audio_event_queue,
    anomaly_manager,
    current_result=None,
    tracking_enabled=True,
    anomaly_manager_lock=None,
    voice_incident_recorder=None,
    evidence_store=None,
    force_finalize=False,
    finalize_reason=None,
):
    """
    Production version of the validated test_v2 voice state machine.

    Backward compatibility:
    - Existing positional arguments remain valid.
    - Recorder/evidence/finalization arguments remain optional.
    - Return value remains (result, new_api_violations).

    Detection behavior:
    - Proper human speech starts TRACKING, not a violation.
    - Only actual human-speech time contributes to the cumulative threshold.
    - Pause/silence time contributes zero seconds.
    - Speech returning before 5 continuous seconds of silence stays in the same
      logical incident and keeps the previous cumulative speech total.
    - VOICE_DETECTED is confirmed only after 1.5 seconds cumulative speech.
    - Once confirmed, short pauses do not deactivate the violation.
    - The logical incident closes after 5 continuous seconds without speech.

    Production evidence behavior:
    - Original PCM starts recording when the logical incident starts.
    - At confirmation, AnomalyManager gets the lightweight deferred-audio marker
      so the Socket.IO violation can be emitted immediately.
    - The placeholder marker is NOT queued to REST.
    - When the incident ends, the complete WAV is persisted and the final
      file-backed violation is queued for REST.
    """
    result = dict(current_result or empty_voice_anomaly_result())

    new_api_violations = []

    if audio_event_queue is None or anomaly_manager is None:
        return (
            result,
            new_api_violations,
        )

    if not tracking_enabled:
        return (
            result,
            new_api_violations,
        )

    now = time.monotonic()

    (
        result,
        completed_api_violation,
    ) = _finish_voice_incident_if_silent(
        result=result,
        anomaly_manager=anomaly_manager,
        now=now,
        voice_incident_recorder=voice_incident_recorder,
        evidence_store=evidence_store,
        anomaly_manager_lock=anomaly_manager_lock,
        force=False,
    )

    if isinstance(
        completed_api_violation,
        dict,
    ):
        new_api_violations.append(dict(completed_api_violation))

    while True:
        try:
            payload = audio_event_queue.get_nowait()

        except queue.Empty:
            break

        if not isinstance(
            payload,
            dict,
        ):
            continue

        event_type = (
            str(
                payload.get(
                    "event_type",
                    "",
                )
            )
            .upper()
            .strip()
        )

        now = time.monotonic()

        if event_type == "VOICE_INCIDENT_STARTED":
            result = _start_voice_tracking_incident(
                result=result,
                now=now,
                voice_incident_recorder=voice_incident_recorder,
                incident_number=payload.get("incident_number"),
                core_event=True,
            )

            continue

        if event_type == "VOICE_ACTIVITY_STARTED":
            if not result.get(
                "_voice_incident_active",
                False,
            ):
                result = _start_voice_tracking_incident(
                    result=result,
                    now=now,
                    voice_incident_recorder=voice_incident_recorder,
                    incident_number=payload.get("incident_number"),
                    core_event=False,
                )

            result["_voice_speech_active"] = True
            result["_voice_last_activity_at"] = now
            result["_voice_silence_started_at"] = None
            result["silence_duration_seconds"] = 0.0

            continue

        if event_type == "VOICE_ACTIVITY_ENDED":
            if result.get(
                "_voice_incident_active",
                False,
            ):
                result["_voice_speech_active"] = False

                if result.get("_voice_silence_started_at") is None:
                    result["_voice_silence_started_at"] = now

                    print(
                        "[AUDIO][VOICE PAUSE] "
                        "Speech stopped; cumulative speech is preserved. "
                        f"Waiting {VOICE_INCIDENT_END_SILENCE_SECONDS:.1f}s "
                        "of continuous silence before ending the incident."
                    )

                result = _refresh_voice_tracking_state(
                    result,
                    now,
                )

            continue

        if event_type == "VOICE_DETECTED":
            if not result.get(
                "_voice_incident_active",
                False,
            ):
                result = _start_voice_tracking_incident(
                    result=result,
                    now=now,
                    voice_incident_recorder=voice_incident_recorder,
                    incident_number=payload.get("incident_number"),
                    core_event=False,
                )

            cumulative_voice_duration = float(
                payload.get(
                    "cumulative_voice_duration_seconds",
                    payload.get(
                        "voice_duration_seconds",
                        VOICE_TRIGGER_SECONDS,
                    ),
                )
                or 0.0
            )

            result["cumulative_voice_duration_seconds"] = cumulative_voice_duration

            result["incident_duration_seconds"] = cumulative_voice_duration

            result["duration"] = cumulative_voice_duration
            result["_voice_last_activity_at"] = now
            result["_voice_silence_started_at"] = None
            result["_voice_speech_active"] = True
            result["silence_duration_seconds"] = 0.0

            audio_evidence = payload.get("evidence_audio")

            metadata = {
                key: value
                for (
                    key,
                    value,
                ) in payload.items()
                if key
                not in {
                    "event_type",
                    "evidence_audio",
                }
            }

            metadata.update(
                {
                    "incident_number": result.get(
                        "_voice_incident_number",
                        0,
                    ),
                    "cumulative_voice_duration_seconds": round(
                        cumulative_voice_duration,
                        3,
                    ),
                    "confirmation_threshold_seconds": VOICE_TRIGGER_SECONDS,
                    "incident_end_silence_seconds": (
                        VOICE_INCIDENT_END_SILENCE_SECONDS
                    ),
                    "pause_time_excluded": True,
                    "continuous_audio_evidence": True,
                    "evidence_write_deferred_until_incident_end": True,
                }
            )

            manager_result = _update_audio_anomaly_with_lock(
                anomaly_manager=anomaly_manager,
                anomaly_manager_lock=anomaly_manager_lock,
                event_type="VOICE_DETECTED",
                active=True,
                audio_evidence=audio_evidence,
                metadata=metadata,
            )

            if not isinstance(
                manager_result,
                dict,
            ):
                manager_result = {}

            previous_incident_captured = bool(
                result.get(
                    "_voice_incident_captured",
                    False,
                )
            )

            previous_client_captured_at = result.get(
                "_voice_incident_client_captured_at"
            )

            previous_initial_metadata = result.get(
                "_voice_incident_initial_metadata",
                {},
            )

            if not isinstance(
                previous_initial_metadata,
                dict,
            ):
                previous_initial_metadata = {}

            immediate_api_violation = manager_result.get("api_violation")

            if not previous_client_captured_at and isinstance(
                immediate_api_violation,
                dict,
            ):
                previous_client_captured_at = immediate_api_violation.get(
                    "client_captured_at"
                )

            if not previous_client_captured_at:
                previous_client_captured_at = (
                    payload.get("timestamp")
                    or payload.get("captured_at")
                    or datetime.now(timezone.utc).isoformat()
                )

            if not previous_initial_metadata:
                previous_initial_metadata = dict(metadata)

            # Keep the production-only tracking fields that are not returned by
            # AnomalyManager.
            manager_result["_voice_incident_active"] = True
            manager_result["_voice_incident_started_at"] = result.get(
                "_voice_incident_started_at"
            )
            manager_result["_voice_last_activity_at"] = now
            manager_result["_voice_silence_started_at"] = None
            manager_result["_voice_speech_active"] = True
            manager_result["_voice_incident_number"] = result.get(
                "_voice_incident_number",
                0,
            )
            manager_result["_voice_core_incident_events_seen"] = bool(
                result.get(
                    "_voice_core_incident_events_seen",
                    False,
                )
            )
            manager_result["_voice_incident_client_captured_at"] = (
                previous_client_captured_at
            )
            manager_result["_voice_incident_initial_metadata"] = (
                previous_initial_metadata
            )
            manager_result["_voice_incident_captured"] = bool(
                previous_incident_captured
                or manager_result.get(
                    "captured",
                    False,
                )
            )

            manager_result["active"] = True
            manager_result["confirmed"] = True
            manager_result["captured"] = bool(
                manager_result["_voice_incident_captured"]
            )
            manager_result["duration"] = cumulative_voice_duration
            manager_result["required_duration"] = VOICE_TRIGGER_SECONDS
            manager_result["incident_duration_seconds"] = cumulative_voice_duration
            manager_result["cumulative_voice_duration_seconds"] = (
                cumulative_voice_duration
            )
            manager_result["silence_duration_seconds"] = 0.0
            manager_result["short_gap_grace_seconds"] = VOICE_SHORT_GAP_GRACE_SECONDS
            manager_result["incident_end_silence_seconds"] = (
                VOICE_INCIDENT_END_SILENCE_SECONDS
            )

            # Important: this immediate api_violation belongs to the real-time
            # socket marker and intentionally has no final WAV path. It is NOT
            # appended to REST. REST receives the file-backed violation when the
            # incident is finalized.
            result = manager_result

            if result.get(
                "captured",
                False,
            ):
                print(
                    "[AUDIO][VOICE VIOLATION CONFIRMED] "
                    f"incident={result.get('_voice_incident_number', 0)} "
                    f"| cumulative_speech={cumulative_voice_duration:.2f}s "
                    f"| threshold={VOICE_TRIGGER_SECONDS:.1f}s "
                    "| socket event emitted immediately; "
                    "continuous WAV recording remains active."
                )

            else:
                print(
                    "[AUDIO][VOICE VIOLATION CONFIRMED] "
                    f"incident={result.get('_voice_incident_number', 0)} "
                    f"| cumulative_speech={cumulative_voice_duration:.2f}s "
                    f"| threshold={VOICE_TRIGGER_SECONDS:.1f}s "
                    "| no new evidence/socket marker due to "
                    "existing incident/cooldown."
                )

            continue

        if event_type == "VOICE_INCIDENT_ENDED":
            result["_voice_core_incident_events_seen"] = True

            cumulative_voice_duration = float(
                payload.get(
                    "cumulative_voice_duration_seconds",
                    result.get(
                        "cumulative_voice_duration_seconds",
                        0.0,
                    ),
                )
                or 0.0
            )

            continuous_silence = float(
                payload.get(
                    "continuous_silence_seconds",
                    result.get(
                        "silence_duration_seconds",
                        0.0,
                    ),
                )
                or 0.0
            )

            # Keep production behavior strictly aligned with test_v2's contract:
            # an incident may end only after a full 5-second stretch with no
            # further detected speech. If an early/stale core event arrives,
            # remain in HOLD and let either resumed speech continue the same
            # incident or the local silence safeguard close it at 5 seconds.
            if continuous_silence < VOICE_INCIDENT_END_SILENCE_SECONDS:
                if result.get(
                    "_voice_incident_active",
                    False,
                ):
                    result["_voice_speech_active"] = False

                    if result.get("_voice_silence_started_at") is None:
                        result["_voice_silence_started_at"] = now - max(
                            0.0, continuous_silence
                        )

                    result = _refresh_voice_tracking_state(
                        result,
                        now,
                    )

                continue

            (
                result,
                completed_api_violation,
            ) = _finalize_voice_incident(
                result=result,
                anomaly_manager=anomaly_manager,
                now=now,
                voice_incident_recorder=voice_incident_recorder,
                evidence_store=evidence_store,
                anomaly_manager_lock=anomaly_manager_lock,
                cumulative_voice_duration=cumulative_voice_duration,
                continuous_silence=continuous_silence,
                confirmed=bool(
                    payload.get(
                        "confirmed",
                        result.get(
                            "confirmed",
                            False,
                        ),
                    )
                ),
                force=False,
                ended_by_core=True,
            )

            if isinstance(
                completed_api_violation,
                dict,
            ):
                new_api_violations.append(dict(completed_api_violation))

            continue

        if event_type in {
            "MIC_UNAVAILABLE",
            "MIC_CHANGE_REQUIRED",
            "MIC_STREAM_ERROR",
            "MIC_DEVICE_LIST_CHANGED",
            "DEFAULT_MIC_CHANGED",
            "MIC_RECOVERED",
            "MIC_DEVICE_CHANGED",
            "MIC_CHANGE_FAILED",
            "MIC_INPUT_OVERFLOW",
            "AUDIO_MONITOR_ERROR",
            "VOICE_DETECTION_ERROR",
        }:
            safe_payload = {
                key: value
                for (
                    key,
                    value,
                ) in payload.items()
                if key != "evidence_audio"
            }

            print(
                f"[AUDIO][{event_type}]",
                safe_payload,
            )

    now = time.monotonic()

    (
        result,
        completed_api_violation,
    ) = _finish_voice_incident_if_silent(
        result=result,
        anomaly_manager=anomaly_manager,
        now=now,
        voice_incident_recorder=voice_incident_recorder,
        evidence_store=evidence_store,
        anomaly_manager_lock=anomaly_manager_lock,
        force=bool(force_finalize),
        finalize_reason=finalize_reason,
    )

    if isinstance(
        completed_api_violation,
        dict,
    ):
        new_api_violations.append(dict(completed_api_violation))

    result = _refresh_voice_tracking_state(
        result,
        time.monotonic(),
    )

    return (
        result,
        new_api_violations,
    )


class NoEvidenceStore:
    def _marker(self, event_type, evidence_type, metadata):
        now = datetime.now(timezone.utc).isoformat()
        return dict(
            event_type=event_type,
            evidence_type=evidence_type,
            file_path=None,
            image_path=None,
            audio_path=None,
            metadata_path=None,
            client_captured_at=now,
            event={"captured_at": now},
            metadata=dict(metadata or {}),
            evidence_disabled=True,
        )

    def capture(self, frame, event_type, metadata=None, **kwargs):
        return self._marker(event_type, "image", metadata)

    def capture_audio(
        self,
        pcm,
        sample_rate,
        channels=1,
        sample_width=2,
        event_type="VOICE_DETECTED",
        metadata=None,
        **kwargs,
    ):
        return self._marker(event_type, "audio", metadata)

    def close(self):
        pass


WIDTH, HEIGHT = 1100, 740
BG = (246, 243, 240)
NAVY = (61, 35, 20)
INK = (65, 49, 33)
MUTED = (125, 105, 90)
GREEN = (70, 130, 22)
AMBER = (0, 123, 185)
RED = (65, 54, 185)
WHITE = (255, 255, 255)
EXIT_RECT = (884, 672, 1076, 720)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def text(canvas, value, x, y, scale=0.5, color=INK, thickness=1):
    cv2.putText(canvas, str(value), (x, y), FONT, scale, color, thickness, cv2.LINE_AA)


def fill(canvas, rect, color):
    x1, y1, x2, y2 = rect
    cv2.rectangle(canvas, (x1, y1), (x2, y2), color, -1)


def fit_text(canvas, value, x, y, max_width, scale=0.5, color=INK, thickness=1):
    while (
        scale > 0.32
        and cv2.getTextSize(value, FONT, scale, thickness)[0][0] > max_width
    ):
        scale -= 0.02
    text(canvas, value, x, y, scale, color, thickness)


def row(title, status, detail):
    return title, status, detail


def build_checks(camera_ok, audio, voice, data, results, errors):
    def problem(*names):
        if any(results.get(n, {}).get("confirmed") for n in names):
            return "issue"
        if any(
            data.get("raw", {}).get(n) or results.get(n, {}).get("active")
            for n in names
        ):
            return "wait"
        return None

    def check(title, valid, good, bad, names, unavailable):
        if not valid:
            return row(title, "wait", unavailable)
        status = problem(*names)
        return row(title, status or "good", bad if status else good)

    mic_ok = bool(audio.get("microphone_available") and audio.get("running", True))
    checks = [
        row(
            "Camera",
            "good" if camera_ok else "issue",
            "Working correctly" if camera_ok else "Check camera access and connection",
        )
    ]
    checks.append(
        row(
            "Microphone",
            (
                "wait"
                if mic_ok and audio.get("calibrating")
                else "good" if mic_ok else "issue"
            ),
            (
                "Checking microphone..."
                if mic_ok and audio.get("calibrating")
                else (
                    "Connected and available"
                    if mic_ok
                    else "Connect or enable your microphone"
                )
            ),
        )
    )
    if not camera_ok:
        checks.extend(
            row(title, "wait", "Waiting for camera")
            for title in (
                "Face visibility",
                "Head and eye position",
                "Sitting posture and arms",
                "Surroundings",
            )
        )
    else:
        face_count = data.get("face_count", 0)
        face_bad = (
            "Ensure only your face is visible"
            if face_count > 1
            else "Position your face inside the camera"
        )
        checks.append(
            check(
                "Face visibility",
                "face" not in errors,
                "One face visible",
                face_bad,
                ("NO_FACE", "MULTIPLE_FACES"),
                "Checking face visibility...",
            )
        )
        gaze, head = data.get("gaze", {}), data.get("head", {})
        direction_bad = (
            "Face the screen directly"
            if problem("HEAD_AWAY")
            else "Keep your eyes on the screen"
        )
        checks.append(
            check(
                "Head and eye position",
                face_count == 1
                and bool(gaze.get("valid"))
                and bool(gaze.get("calibrated", True))
                and bool(head.get("valid"))
                and not errors.intersection({"landmarks", "gaze", "head"}),
                "Looking forward",
                direction_bad,
                ("HEAD_AWAY", "GAZE_AWAY"),
                "Look forward while we check your position",
            )
        )
        posture = data.get("posture", {})
        posture_bad = (
            "Lower your arms naturally"
            if problem("LEFT_ARM_RAISED", "RIGHT_ARM_RAISED", "UNUSUAL_ARM_MOVEMENT")
            else "Sit upright with your shoulders visible"
        )
        checks.append(
            check(
                "Sitting posture and arms",
                bool(posture.get("valid"))
                and not errors.intersection({"pose", "posture"}),
                "Position looks good",
                posture_bad,
                (
                    "BODY_LEAN_LEFT",
                    "BODY_LEAN_RIGHT",
                    "LEFT_ARM_RAISED",
                    "RIGHT_ARM_RAISED",
                    "UNUSUAL_ARM_MOVEMENT",
                    "UPPER_BODY_NOT_VISIBLE",
                ),
                "Sit back so your upper body is visible",
            )
        )
        if not posture.get("upper_body_visible") and checks[-1][1] == "good":
            checks[-1] = row(
                "Sitting posture and arms",
                "wait",
                "Keep your shoulders and upper body visible",
            )
        object_bad = (
            "Remove mobile phones from view"
            if problem("PHONE_DETECTED")
            else (
                "Remove books from view"
                if problem("BOOK_DETECTED")
                else "Ensure nobody else is in view"
            )
        )
        checks.append(
            check(
                "Surroundings",
                "objects" not in errors,
                "No restricted objects detected",
                object_bad,
                ("PHONE_DETECTED", "BOOK_DETECTED", "EXTRA_PERSON"),
                "Checking your surroundings...",
            )
        )
    if not mic_ok or audio.get("calibrating") or "audio" in errors:
        checks.append(row("Background speech", "wait", "Waiting for microphone checks"))
    elif voice.get("confirmed") or audio.get("voice_confirmed"):
        checks.append(
            row("Background speech", "issue", "Please maintain a quiet environment")
        )
    elif voice.get("_voice_incident_active") or audio.get("voice_active"):
        checks.append(
            row("Background speech", "wait", "Speech detected - remain quiet")
        )
    else:
        checks.append(row("Background speech", "good", "Quiet environment"))
    return checks


def render(frame, checks, data=None, ready=False, notice=None):
    canvas = np.full((HEIGHT, WIDTH, 3), BG, np.uint8)
    fill(canvas, (0, 0, WIDTH - 1, 92), NAVY)
    text(canvas, "Skolariq", 24, 37, 0.95, WHITE, 2)
    text(canvas, "Assessment setup trial", 26, 66, 0.54, (225, 213, 202))
    text(canvas, "PRACTICE MODE", 900, 48, 0.56, WHITE)
    fill(canvas, (24, 112, 610, 637), WHITE)
    fill(canvas, (628, 112, 1076, 637), WHITE)
    text(canvas, "Live camera preview", 42, 143, 0.65, INK, 2)
    x, y, w, h = 42, 160, 550, 412
    fill(canvas, (x, y, x + w, y + h), NAVY)
    if frame is not None:
        fh, fw = frame.shape[:2]
        scale = min(w / fw, h / fh)
        dw, dh = max(1, int(fw * scale)), max(1, int(fh * scale))
        dx, dy = x + (w - dw) // 2, y + (h - dh) // 2
        canvas[dy : dy + dh, dx : dx + dw] = cv2.resize(frame, (dw, dh))
        data = data or {}
        boxes = []
        for face in data.get("faces", []):
            try:
                f = get_face_coordinates(face)
                if f:
                    boxes.append(
                        (
                            f["x"],
                            f["y"],
                            f["x"] + f["width"],
                            f["y"] + f["height"],
                            "Face",
                            GREEN if data.get("face_count") == 1 else AMBER,
                        )
                    )
            except (ValueError, TypeError, KeyError):
                pass
        for obj in data.get("objects", []):
            if not isinstance(obj, dict):
                continue
            label = str(obj.get("label", "")).upper()
            if label not in ("CELL_PHONE", "BOOK") and not (
                label == "PERSON" and data.get("raw", {}).get("EXTRA_PERSON")
            ):
                continue
            try:
                boxes.append(
                    (
                        int(obj["x"]),
                        int(obj["y"]),
                        int(obj["x2"]),
                        int(obj["y2"]),
                        {"CELL_PHONE": "Phone", "BOOK": "Book", "PERSON": "Person"}[
                            label
                        ],
                        AMBER,
                    )
                )
            except (ValueError, TypeError, KeyError):
                pass
        for x1, y1, x2, y2, label, color in boxes:
            a, b = max(dx, min(dx + dw - 1, dx + int(x1 * scale))), max(
                dy, min(dy + dh - 1, dy + int(y1 * scale))
            )
            c, d = max(dx, min(dx + dw - 1, dx + int(x2 * scale))), max(
                dy, min(dy + dh - 1, dy + int(y2 * scale))
            )
            if c > a and d > b:
                cv2.rectangle(canvas, (a, b), (c, d), color, 2)
                text(canvas, label, a, max(dy + 15, b - 5), 0.45, WHITE, 2)
    else:
        text(canvas, "Camera preview unavailable", 125, 365, 0.68, WHITE, 2)
    text(canvas, "Keep your face and shoulders visible.", 42, 600, 0.52, MUTED)
    text(canvas, "No evidence is saved or submitted.", 42, 621, 0.43, MUTED)
    text(canvas, "Your setup checklist", 648, 143, 0.68, INK, 2)
    for i, (title, status, detail) in enumerate(checks):
        yy = 178 + i * 63
        color = {"good": GREEN, "wait": AMBER, "issue": RED}[status]
        cv2.circle(canvas, (660, yy + 5), 12, color, -1, cv2.LINE_AA)
        if status == "good":
            cv2.line(canvas, (654, yy + 5), (659, yy + 10), WHITE, 2, cv2.LINE_AA)
            cv2.line(canvas, (659, yy + 10), (667, yy), WHITE, 2, cv2.LINE_AA)
        else:
            text(canvas, "!" if status == "issue" else "-", 656, yy + 10, 0.5, WHITE, 2)
        text(canvas, title, 682, yy + 2, 0.53, INK, 2)
        fit_text(canvas, detail, 682, yy + 25, 374, 0.46, color)
        if i < len(checks) - 1:
            cv2.line(canvas, (648, yy + 40), (1057, yy + 40), (238, 235, 232), 1)
    color = GREEN if ready else AMBER
    fill(canvas, (24, 653, 1076, 729), (231, 247, 224) if ready else (224, 241, 255))
    text(
        canvas,
        "Your setup looks good!" if ready else "Let us get your setup ready",
        42,
        680,
        0.68,
        color,
        2,
    )
    fit_text(
        canvas,
        notice
        or (
            "Return to your assessment when ready."
            if ready
            else "Follow the checklist to correct any issues."
        ),
        42,
        706,
        815,
        0.51,
        INK,
    )
    fill(canvas, EXIT_RECT, NAVY)
    text(canvas, "Exit trial / Esc", 904, 703, 0.55, WHITE, 2)
    return canvas


def window_open():
    try:
        return cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) >= 1
    except cv2.error:
        return False


def run_setup_trial(launch_url=None):
    initialize_runtime_settings()
    if launch_url is not None:
        validate_trial_url(launch_url)

    from src.vision.face_detector_mediapipe import MediaPipeFaceDetector
    from src.vision.face_landmarker import FaceLandmarker
    from src.vision.gaze_tracker import GazeTracker
    from src.vision.head_tracker import HeadTracker
    from src.vision.pose_landmarker import PoseLandmarker
    from src.vision.object_detector_yolo26 import YOLO26ObjectDetector
    from src.core.posture_monitor import PostureMonitor
    from src.core.anomaly_manager import AnomalyManager
    from src.core.audio_device_manager import AudioDeviceManager
    from src.core.voice_activity_detector import VoiceActivityDetector
    from src.core.audio_monitor import AudioMonitor

    resources = []
    closing = threading.Event()
    audio_stop = threading.Event()
    audio_state = {"result": empty_voice_anomaly_result(), "error": False}
    events = queue.Queue()
    lock = threading.RLock()
    worker = None
    monitor = None
    camera = None
    ready_since = None
    window_created = False

    def mouse(event, x, y, flags, param):
        x1, y1, x2, y2 = EXIT_RECT
        if event == cv2.EVENT_LBUTTONUP and x1 <= x <= x2 and y1 <= y <= y2:
            closing.set()

    def show(canvas, delay=1):
        if closing.is_set():
            return False
        cv2.imshow(WINDOW_NAME, canvas)
        key = cv2.waitKey(delay) & 0xFF
        return (
            key not in (27, ord("q"), ord("Q"))
            and window_open()
            and not closing.is_set()
        )

    def loading(message):
        checks = [
            row(t, "wait", "Preparing...")
            for t in (
                "Camera",
                "Microphone",
                "Face visibility",
                "Head and eye position",
                "Sitting posture and arms",
                "Surroundings",
                "Background speech",
            )
        ]
        if not show(render(None, checks, notice=message)):
            raise KeyboardInterrupt

    def create(cls, *args, cleanup="close", **kwargs):
        instance = cls(*args, **kwargs)
        resources.append((instance, cleanup))
        return instance

    def attempt(name, fn, fallback, errors):
        try:
            value = fn()
            if value is None:
                raise RuntimeError("No detection result")
            return value
        except Exception as exc:
            errors.add(name)
            print(f"[TRIAL] {name}: {exc}")
            return fallback

    try:
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_AUTOSIZE)
        window_created = True
        cv2.setMouseCallback(WINDOW_NAME, mouse)
        loading("Checking required application files...")
        valid, paths, invalid = validate_required_production_models()
        if not valid:
            raise RuntimeError(
                "Required application files could not be verified. Reinstall Skolariq Proctor."
            )
        loading("Opening your camera...")
        camera = (
            cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
            if os.name == "nt"
            else cv2.VideoCapture(CAMERA_INDEX)
        )
        resources.append((camera, "release"))
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
        loading("Preparing face detection...")
        face = create(MediaPipeFaceDetector, model_path=paths["face_detector"])
        landmarks = create(FaceLandmarker, model_path=paths["face_landmarker"])
        gaze = create(GazeTracker)
        head = create(HeadTracker)
        loading("Preparing posture and surroundings checks...")
        pose = create(PoseLandmarker, model_path=paths["pose_landmarker"])
        posture = create(PostureMonitor, cleanup="reset")
        objects = create(YOLO26ObjectDetector, model_path=paths["object_detector"])
        store = create(NoEvidenceStore)
        manager = create(AnomalyManager, evidence_store=store)
        configure_voice_anomaly_for_production(manager)
        loading("Checking your microphone...")
        try:
            devices = AudioDeviceManager()
            selection = devices.select_default_microphone()
            if not selection.get("success"):
                raise RuntimeError("No valid microphone selected")
            vad = VoiceActivityDetector(
                frame_duration_ms=30,
                required_voice_duration=VOICE_TRIGGER_SECONDS,
                aggressiveness=1,
                calibration_seconds=1.0,
                smoothing_window_seconds=VOICE_SMOOTHING_WINDOW_SECONDS,
                minimum_voice_ratio=0.40,
                silence_reset_seconds=VOICE_DETECTOR_SILENCE_RESET_SECONDS,
                whisper_noise_margin_db=6.0,
                whisper_absolute_floor_db=-58.0,
            )
            monitor = AudioMonitor(
                device_manager=devices,
                voice_detector=vad,
                event_callback=events.put,
                device_poll_interval=2.0,
                evidence_buffer_seconds=8.0,
                reconnect_interval=2.0,
            )
            if not monitor.start():
                raise RuntimeError("Microphone monitor did not start")
        except Exception as exc:
            print("[TRIAL] Microphone unavailable:", exc)
            audio_state["error"] = True
            if monitor is not None:
                try:
                    monitor.close()
                except Exception:
                    pass
                monitor = None

        def audio_worker():
            try:
                while not audio_stop.is_set():
                    result, _ = process_audio_events(
                        events,
                        manager,
                        audio_state["result"],
                        anomaly_manager_lock=lock,
                    )
                    audio_state["result"] = result
                    audio_stop.wait(0.01)
            except Exception as exc:
                audio_state["error"] = True
                print("[TRIAL] Audio processing failed:", exc)

        if monitor is not None:
            worker = threading.Thread(
                target=audio_worker, name="SkolariqTrialAudio", daemon=True
            )
            worker.start()
        while not closing.is_set():
            if not window_open():
                break
            errors = set()
            ok, frame = camera.read() if camera.isOpened() else (False, None)
            ok = bool(ok and frame is not None)
            data = {}
            results = {}
            if ok:
                faces = attempt("face", lambda: face.detect(frame), [], errors)
                lm = attempt("landmarks", lambda: landmarks.process(frame), {}, errors)
                lm_points = lm.get("landmarks")
                g = (
                    attempt(
                        "gaze", lambda: gaze.process(lm_points, frame.shape), {}, errors
                    )
                    if lm.get("valid") and lm_points is not None
                    else {}
                )
                hd = (
                    attempt(
                        "head", lambda: head.process(lm_points, frame.shape), {}, errors
                    )
                    if lm.get("valid") and lm_points is not None
                    else {}
                )
                p = attempt(
                    "pose", lambda: pose.process(frame), {"valid": False}, errors
                )
                ps = attempt(
                    "posture", lambda: posture.process(p, frame.shape), {}, errors
                )
                ob = attempt("objects", lambda: objects.detect(frame), [], errors)
                oa = get_object_anomalies(ob)
                raw = {
                    "NO_FACE": len(faces) == 0,
                    "MULTIPLE_FACES": len(faces) > 1,
                    "GAZE_AWAY": bool(g.get("away")),
                    "HEAD_AWAY": bool(hd.get("away")),
                    "PHONE_DETECTED": oa["phone_detected"],
                    "BOOK_DETECTED": oa["book_detected"],
                    "EXTRA_PERSON": oa["extra_person_detected"],
                    "BODY_LEAN_LEFT": bool(ps.get("leaning_left")),
                    "BODY_LEAN_RIGHT": bool(ps.get("leaning_right")),
                    "LEFT_ARM_RAISED": bool(ps.get("left_arm_raised")),
                    "RIGHT_ARM_RAISED": bool(ps.get("right_arm_raised")),
                    "UNUSUAL_ARM_MOVEMENT": bool(ps.get("unusual_arm_movement")),
                    "UPPER_BODY_NOT_VISIBLE": bool(
                        ps.get("valid") and not ps.get("upper_body_visible")
                    ),
                }
                with lock:
                    results = manager.update_many(
                        anomalies=raw, frame=frame, metadata={"objects": ob}
                    )
                data = dict(
                    faces=faces,
                    face_count=len(faces),
                    gaze=g,
                    head=hd,
                    posture=ps,
                    objects=ob,
                    raw=raw,
                )
            else:
                with lock:
                    for name in (
                        "NO_FACE",
                        "MULTIPLE_FACES",
                        "GAZE_AWAY",
                        "HEAD_AWAY",
                        "PHONE_DETECTED",
                        "BOOK_DETECTED",
                        "EXTRA_PERSON",
                        "BODY_LEAN_LEFT",
                        "BODY_LEAN_RIGHT",
                        "LEFT_ARM_RAISED",
                        "RIGHT_ARM_RAISED",
                        "UNUSUAL_ARM_MOVEMENT",
                        "UPPER_BODY_NOT_VISIBLE",
                    ):
                        manager.reset_event(name)
            audio = (
                attempt("audio", monitor.get_status, {}, errors)
                if monitor is not None
                else {}
            )
            if audio_state["error"]:
                errors.add("audio")
            checks = build_checks(
                ok, audio, audio_state["result"], data, results, errors
            )
            now = time.monotonic()
            if all(status == "good" for _, status, _ in checks):
                if ready_since is None:
                    ready_since = now
            else:
                ready_since = None
            ready = ready_since is not None and now - ready_since >= 1.0
            notice = (
                "Hold this position for a moment..."
                if ready_since is not None and not ready
                else None
            )
            if not show(
                render(frame if ok else None, checks, data, ready, notice),
                1 if ok else 100,
            ):
                break
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print("[TRIAL] Startup or processing failed:", exc)
        if window_created and window_open():
            checks = [
                row("Setup check", "issue", "Unable to complete the setup checks")
            ]
            while show(
                render(
                    None,
                    checks,
                    notice="Close the trial and contact support if the issue persists.",
                ),
                50,
            ):
                pass
        return 1
    finally:
        closing.set()
        audio_stop.set()
        if monitor is not None:
            try:
                monitor.close()
            except Exception as exc:
                print("[TRIAL] Audio cleanup:", exc)
        if worker is not None:
            worker.join()
        for obj, method in reversed(resources):
            try:
                close = getattr(obj, method, None)
                if callable(close):
                    close()
            except Exception as exc:
                print("[TRIAL] Cleanup:", exc)
        if window_created:
            try:
                cv2.destroyWindow(WINDOW_NAME)
            except cv2.error:
                pass


def validate_trial_url(launch_url):
    scheme = (
        str(getattr(settings, "PROCTOR_TRIAL_PROTOCOL_SCHEME", None) or "")
        .strip()
        .lower()
    )
    if not scheme:
        raise ValueError("Setup trial protocol is not configured by the server.")
    parsed = urlparse(launch_url)
    if (
        parsed.scheme.lower() != scheme
        or parsed.netloc.lower() != "launch"
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid setup trial URL.")
    return True


def main():
    parser = argparse.ArgumentParser(prog="Skolariq Setup Trial")
    parser.add_argument("launch_url", nargs="?")
    parser.add_argument("--local-test", action="store_true")
    args = parser.parse_args()
    if args.local_test == bool(args.launch_url):
        parser.error("Provide a trial launch URL or --local-test.")
    try:
        return run_setup_trial(args.launch_url)
    except Exception as exc:
        print("[TRIAL] Launch failed:", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
