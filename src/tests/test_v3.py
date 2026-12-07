# import os
# import queue
# import time
# from datetime import datetime, timezone

# import cv2

# from src.vision.face_detector_mediapipe import MediaPipeFaceDetector
# from src.vision.face_landmarker import FaceLandmarker
# from src.vision.gaze_tracker import GazeTracker
# from src.vision.head_tracker import HeadTracker
# from src.vision.pose_landmarker import PoseLandmarker

# try:
#     from src.vision.object_detector_phone_gate import YOLO26ObjectDetector
# except ImportError:
#     from src.vision.object_detector_yolo26 import YOLO26ObjectDetector

# from src.vision.phone_verification import MobileNetPhoneVerifier

# from src.core.posture_monitor import PostureMonitor
# from src.core.anomaly_manager import AnomalyManager
# from src.core.audio_device_manager import AudioDeviceManager
# from src.core.voice_activity_detector import VoiceActivityDetector
# from src.core.audio_monitor import AudioMonitor

# CAMERA_INDEX = 0
# CAMERA_WIDTH = 640
# CAMERA_HEIGHT = 480

# WINDOW_NAME = "Skolariq Proctoring - Production Engine Preview Test V3"


# # Voice detection tuning for test_v3.
# # Human speech starts a logical incident, but speech by itself is NOT immediately
# # a violation. Only cumulative HUMAN-SPEECH time counts toward the threshold.
# # Short pauses are excluded from the speech total and preserve the same incident.
# # The incident ends only after 5 continuous seconds without human speech.
# VOICE_TRIGGER_SECONDS = 1.5
# VOICE_SMOOTHING_WINDOW_SECONDS = 0.06
# VOICE_DETECTOR_SILENCE_RESET_SECONDS = 5.0
# # Kept for backward compatibility with existing status/metadata consumers.
# VOICE_SHORT_GAP_GRACE_SECONDS = 5.0
# VOICE_INCIDENT_END_SILENCE_SECONDS = 5.0

# PHONE_LABEL = "CELL_PHONE"
# BOOK_LABEL = "BOOK"

# PHONE_CROP_PADDING_RATIO = 0.30

# PHONE_GATE_1_COLOR = (0, 165, 255)
# PHONE_GATE_2_COLOR = (0, 200, 0)
# PHONE_GATE_2_REJECTED_COLOR = (0, 0, 255)
# PHONE_GATE_2_TEXT_COLOR = (255, 255, 255)
# PHONE_GATE_2_INSET_PIXELS = 5


# ANOMALY_ORDER = [
#     "NO_FACE",
#     "MULTIPLE_FACES",
#     "GAZE_AWAY",
#     "HEAD_AWAY",
#     "PHONE_DETECTED",
#     "BOOK_DETECTED",
#     "EXTRA_PERSON",
#     "BODY_LEAN_LEFT",
#     "BODY_LEAN_RIGHT",
#     "LEFT_ARM_RAISED",
#     "RIGHT_ARM_RAISED",
#     "UNUSUAL_ARM_MOVEMENT",
#     "UPPER_BODY_NOT_VISIBLE",
#     "VOICE_DETECTED",
# ]


# class NoEvidenceStore:
#     """
#     EvidenceStore-compatible test double.

#     It deliberately writes NOTHING to disk. Frames and audio buffers are not
#     copied or persisted. A tiny metadata-only marker is returned so the real
#     AnomalyManager keeps its normal confirmed/cooldown/capture-once behavior
#     and the preview UI can still show a violation immediately.
#     """

#     def __init__(
#         self,
#         student_id=None,
#         exam_id=None,
#         schedule_id=None,
#         session_id=None,
#         *args,
#         **kwargs,
#     ):
#         self.student_id = student_id
#         self.exam_id = exam_id
#         self.schedule_id = schedule_id
#         self.session_id = session_id
#         self.closed = False

#     def _build_marker(
#         self,
#         event_type,
#         evidence_type,
#         metadata=None,
#     ):
#         captured_at = datetime.now(timezone.utc).isoformat()

#         return {
#             "event_type": str(event_type or "").upper().strip(),
#             "evidence_type": evidence_type,
#             "file_path": None,
#             "image_path": None,
#             "audio_path": None,
#             "metadata_path": None,
#             "client_captured_at": captured_at,
#             "metadata": dict(metadata or {}),
#             "event": {
#                 "event_type": str(event_type or "").upper().strip(),
#                 "captured_at": captured_at,
#                 "evidence_disabled": True,
#             },
#             "evidence_disabled": True,
#         }

#     def capture(
#         self,
#         frame,
#         event_type,
#         metadata=None,
#         *args,
#         **kwargs,
#     ):
#         # Intentionally do not copy, encode, save, or retain `frame`.
#         return self._build_marker(
#             event_type=event_type,
#             evidence_type="image",
#             metadata=metadata,
#         )

#     def capture_audio(
#         self,
#         pcm,
#         sample_rate,
#         channels=1,
#         sample_width=2,
#         event_type="VOICE_DETECTED",
#         metadata=None,
#         *args,
#         **kwargs,
#     ):
#         # Intentionally do not copy, encode, save, or retain `pcm`.
#         return self._build_marker(
#             event_type=event_type,
#             evidence_type="audio",
#             metadata=metadata,
#         )

#     def close(self):
#         self.closed = True
#         return True


# def open_camera():

#     if os.name == "nt":

#         camera = cv2.VideoCapture(
#             CAMERA_INDEX,
#             cv2.CAP_DSHOW,
#         )

#     else:

#         camera = cv2.VideoCapture(CAMERA_INDEX)

#     if not camera.isOpened():

#         raise RuntimeError(f"Unable to open camera index {CAMERA_INDEX}.")

#     camera.set(
#         cv2.CAP_PROP_FRAME_WIDTH,
#         CAMERA_WIDTH,
#     )

#     camera.set(
#         cv2.CAP_PROP_FRAME_HEIGHT,
#         CAMERA_HEIGHT,
#     )

#     success, frame = camera.read()

#     if not success or frame is None:

#         camera.release()

#         raise RuntimeError("Camera opened but failed to provide a valid frame.")

#     return camera


# def get_face_coordinates(
#     face,
# ):

#     x = None
#     y = None
#     width = None
#     height = None

#     if isinstance(
#         face,
#         dict,
#     ):

#         if "x" in face and "y" in face and "x2" in face and "y2" in face:

#             x = int(face["x"])

#             y = int(face["y"])

#             width = int(face["x2"] - face["x"])

#             height = int(face["y2"] - face["y"])

#         elif "x" in face and "y" in face and "w" in face and "h" in face:

#             x = int(face["x"])

#             y = int(face["y"])

#             width = int(face["w"])

#             height = int(face["h"])

#         elif "x" in face and "y" in face and "width" in face and "height" in face:

#             x = int(face["x"])

#             y = int(face["y"])

#             width = int(face["width"])

#             height = int(face["height"])

#         elif "bbox" in face and len(face["bbox"]) >= 4:

#             x = int(face["bbox"][0])

#             y = int(face["bbox"][1])

#             width = int(face["bbox"][2])

#             height = int(face["bbox"][3])

#     elif isinstance(
#         face,
#         (
#             list,
#             tuple,
#         ),
#     ):

#         if len(face) >= 4:

#             x = int(face[0])

#             y = int(face[1])

#             width = int(face[2])

#             height = int(face[3])

#     if x is None or y is None or width is None or height is None:

#         return None

#     return {
#         "x": x,
#         "y": y,
#         "width": width,
#         "height": height,
#     }


# def get_object_anomalies(
#     object_detections,
# ):

#     phone_detections = []
#     book_detections = []
#     person_detections = []

#     for detection in object_detections:

#         if not isinstance(
#             detection,
#             dict,
#         ):

#             continue

#         label = str(
#             detection.get(
#                 "label",
#                 "",
#             )
#         ).upper()

#         if label == "CELL_PHONE":

#             phone_detections.append(detection)

#         elif label == "BOOK":

#             book_detections.append(detection)

#         elif label == "PERSON":

#             person_detections.append(detection)

#     return {
#         "phone_detected": bool(phone_detections),
#         "book_detected": bool(book_detections),
#         "extra_person_detected": (len(person_detections) > 1),
#         "phone_detections": phone_detections,
#         "book_detections": book_detections,
#         "person_detections": person_detections,
#     }


# def draw_face_box(
#     frame,
#     face,
#     mirrored=False,
# ):

#     coordinates = get_face_coordinates(face)

#     if coordinates is None:

#         return None

#     x = coordinates["x"]

#     y = coordinates["y"]

#     width = coordinates["width"]

#     height = coordinates["height"]

#     frame_width = frame.shape[1]

#     frame_height = frame.shape[0]

#     if mirrored:

#         x = frame_width - (x + width)

#     x1 = max(
#         0,
#         x,
#     )

#     y1 = max(
#         0,
#         y,
#     )

#     x2 = min(
#         frame_width - 1,
#         x + width,
#     )

#     y2 = min(
#         frame_height - 1,
#         y + height,
#     )

#     if x2 <= x1 or y2 <= y1:

#         return None

#     cv2.rectangle(
#         frame,
#         (
#             x1,
#             y1,
#         ),
#         (
#             x2,
#             y2,
#         ),
#         (
#             0,
#             255,
#             0,
#         ),
#         2,
#     )

#     return {
#         "x": x1,
#         "y": y1,
#         "x2": x2,
#         "y2": y2,
#     }


# def draw_object_box(
#     frame,
#     detection,
#     mirrored=False,
# ):

#     if not isinstance(
#         detection,
#         dict,
#     ):

#         return

#     try:

#         x1 = int(detection["x"])

#         y1 = int(detection["y"])

#         x2 = int(detection["x2"])

#         y2 = int(detection["y2"])

#         label = str(
#             detection.get(
#                 "label",
#                 "OBJECT",
#             )
#         )

#         confidence = float(
#             detection.get(
#                 "confidence",
#                 0.0,
#             )
#         )

#     except (
#         KeyError,
#         TypeError,
#         ValueError,
#     ):

#         return

#     if mirrored:

#         frame_width = frame.shape[1]

#         old_x1 = x1
#         old_x2 = x2

#         x1 = frame_width - old_x2

#         x2 = frame_width - old_x1

#     x1 = max(
#         0,
#         min(
#             frame.shape[1] - 1,
#             x1,
#         ),
#     )

#     x2 = max(
#         0,
#         min(
#             frame.shape[1] - 1,
#             x2,
#         ),
#     )

#     y1 = max(
#         0,
#         min(
#             frame.shape[0] - 1,
#             y1,
#         ),
#     )

#     y2 = max(
#         0,
#         min(
#             frame.shape[0] - 1,
#             y2,
#         ),
#     )

#     if x2 <= x1 or y2 <= y1:

#         return

#     cv2.rectangle(
#         frame,
#         (
#             x1,
#             y1,
#         ),
#         (
#             x2,
#             y2,
#         ),
#         (
#             0,
#             165,
#             255,
#         ),
#         2,
#     )

#     cv2.putText(
#         frame,
#         (f"{label} " f"{confidence:.2f}"),
#         (
#             x1,
#             max(
#                 18,
#                 y1 - 6,
#             ),
#         ),
#         cv2.FONT_HERSHEY_SIMPLEX,
#         0.45,
#         (
#             0,
#             165,
#             255,
#         ),
#         2,
#         cv2.LINE_AA,
#     )


# def crop_phone_candidate(
#     frame,
#     detection,
#     padding_ratio=PHONE_CROP_PADDING_RATIO,
# ):
#     if frame is None or not isinstance(detection, dict):
#         return None

#     frame_height, frame_width = frame.shape[:2]

#     try:
#         x1 = int(detection.get("x", 0))
#         y1 = int(detection.get("y", 0))
#         x2 = int(detection.get("x2", x1))
#         y2 = int(detection.get("y2", y1))
#     except (TypeError, ValueError):
#         return None

#     box_width = max(1, x2 - x1)
#     box_height = max(1, y2 - y1)

#     pad_x = int(round(box_width * float(padding_ratio)))
#     pad_y = int(round(box_height * float(padding_ratio)))

#     x1 = max(0, x1 - pad_x)
#     y1 = max(0, y1 - pad_y)
#     x2 = min(frame_width, x2 + pad_x)
#     y2 = min(frame_height, y2 + pad_y)

#     if x2 <= x1 or y2 <= y1:
#         return None

#     crop = frame[y1:y2, x1:x2]

#     if crop is None or crop.size == 0:
#         return None

#     return crop.copy()


# def get_phone_detection_source(
#     detection,
# ):
#     if not isinstance(detection, dict):
#         return "FULL FRAME"

#     source = str(
#         detection.get(
#             "detection_source",
#             "full_frame",
#         )
#     ).lower()

#     is_partial = bool(
#         detection.get(
#             "is_partial_candidate",
#             False,
#         )
#     )

#     if source == "tile" or is_partial:
#         return "PARTIAL / TILE"

#     return "FULL FRAME"


# def get_phone_gate_2_result(
#     verification,
# ):
#     if not isinstance(verification, dict):
#         return False

#     if "is_phone" in verification:
#         return bool(
#             verification.get(
#                 "is_phone",
#                 False,
#             )
#         )

#     try:
#         phone_rank = int(
#             verification.get(
#                 "phone_rank",
#                 1000,
#             )
#         )
#     except (TypeError, ValueError):
#         phone_rank = 1000

#     return phone_rank <= 5


# def verify_phone_candidates(
#     frame,
#     object_detections,
#     phone_verifier,
# ):
#     gate_results = []
#     confirmed_phone_detections = []

#     if not isinstance(object_detections, list):
#         object_detections = []

#     for detection in object_detections:
#         if not isinstance(detection, dict):
#             continue

#         label = str(
#             detection.get(
#                 "label",
#                 "",
#             )
#         ).upper()

#         if label != PHONE_LABEL:
#             continue

#         verification = {
#             "is_phone": False,
#             "phone_probability": 0.0,
#             "phone_rank": 1000,
#             "mode": "invalid",
#         }

#         crop = crop_phone_candidate(
#             frame,
#             detection,
#         )

#         if crop is not None and phone_verifier is not None:
#             try:
#                 result = phone_verifier.classify_crop(crop)

#                 if isinstance(result, dict):
#                     verification = result

#             except Exception as error:
#                 print(
#                     "[PHONE GATE 2] Verification error:",
#                     error,
#                 )

#         gate_2_confirmed = get_phone_gate_2_result(verification)

#         annotated_detection = dict(detection)

#         annotated_detection["gate1_passed"] = True

#         annotated_detection["gate2_confirmed"] = bool(gate_2_confirmed)

#         annotated_detection["phone_verification"] = {
#             "is_phone": bool(gate_2_confirmed),
#             "phone_probability": float(
#                 verification.get(
#                     "phone_probability",
#                     0.0,
#                 )
#                 or 0.0
#             ),
#             "phone_rank": int(
#                 verification.get(
#                     "phone_rank",
#                     1000,
#                 )
#                 or 1000
#             ),
#             "mode": str(
#                 verification.get(
#                     "mode",
#                     "unknown",
#                 )
#             ),
#         }

#         gate_results.append(
#             {
#                 "detection": annotated_detection,
#                 "verification": verification,
#                 "gate_2_confirmed": bool(gate_2_confirmed),
#             }
#         )

#         if gate_2_confirmed:
#             confirmed_phone_detections.append(annotated_detection)

#     anomaly_object_detections = []

#     for detection in object_detections:
#         if not isinstance(detection, dict):
#             continue

#         label = str(
#             detection.get(
#                 "label",
#                 "",
#             )
#         ).upper()

#         if label == PHONE_LABEL:
#             continue

#         anomaly_object_detections.append(detection)

#     anomaly_object_detections.extend(confirmed_phone_detections)

#     return (
#         gate_results,
#         confirmed_phone_detections,
#         anomaly_object_detections,
#     )


# def draw_phone_gate_box(
#     frame,
#     gate_result,
# ):
#     if not isinstance(gate_result, dict):
#         return

#     detection = gate_result.get("detection")

#     if not isinstance(detection, dict):
#         return

#     verification = gate_result.get(
#         "verification",
#         {},
#     )

#     if not isinstance(
#         verification,
#         dict,
#     ):
#         verification = {}

#     try:
#         x1 = int(detection["x"])
#         y1 = int(detection["y"])
#         x2 = int(detection["x2"])
#         y2 = int(detection["y2"])
#     except (
#         KeyError,
#         TypeError,
#         ValueError,
#     ):
#         return

#     frame_height, frame_width = frame.shape[:2]

#     x1 = max(
#         0,
#         min(
#             frame_width - 1,
#             x1,
#         ),
#     )

#     x2 = max(
#         0,
#         min(
#             frame_width - 1,
#             x2,
#         ),
#     )

#     y1 = max(
#         0,
#         min(
#             frame_height - 1,
#             y1,
#         ),
#     )

#     y2 = max(
#         0,
#         min(
#             frame_height - 1,
#             y2,
#         ),
#     )

#     if x2 <= x1 or y2 <= y1:
#         return

#     source_text = get_phone_detection_source(detection)

#     gate_2_confirmed = bool(
#         gate_result.get(
#             "gate_2_confirmed",
#             False,
#         )
#     )

#     try:
#         phone_probability = float(
#             verification.get(
#                 "phone_probability",
#                 0.0,
#             )
#             or 0.0
#         )
#     except (
#         TypeError,
#         ValueError,
#     ):
#         phone_probability = 0.0

#     try:
#         phone_rank = int(
#             verification.get(
#                 "phone_rank",
#                 1000,
#             )
#             or 1000
#         )
#     except (
#         TypeError,
#         ValueError,
#     ):
#         phone_rank = 1000

#     verification_mode = str(
#         verification.get(
#             "mode",
#             "unknown",
#         )
#     )

#     try:
#         yolo_confidence = float(
#             detection.get(
#                 "confidence",
#                 0.0,
#             )
#             or 0.0
#         )
#     except (
#         TypeError,
#         ValueError,
#     ):
#         yolo_confidence = 0.0

#     #
#     # GATE 1
#     # Always visible whenever YOLO produced a phone candidate.
#     #
#     cv2.rectangle(
#         frame,
#         (
#             x1,
#             y1,
#         ),
#         (
#             x2,
#             y2,
#         ),
#         PHONE_GATE_1_COLOR,
#         3,
#     )

#     gate_1_text = f"G1 PHONE [{source_text}] " f"YOLO={yolo_confidence:.2f}"

#     gate_1_y = max(
#         18,
#         y1 - 7,
#     )

#     cv2.putText(
#         frame,
#         gate_1_text,
#         (
#             x1,
#             gate_1_y,
#         ),
#         cv2.FONT_HERSHEY_SIMPLEX,
#         0.40,
#         PHONE_GATE_1_COLOR,
#         2,
#         cv2.LINE_AA,
#     )

#     #
#     # GATE 2 status
#     #
#     if gate_2_confirmed:
#         gate_2_color = PHONE_GATE_2_COLOR

#         gate_2_status = "G2 YES"

#     else:
#         gate_2_color = PHONE_GATE_2_REJECTED_COLOR

#         gate_2_status = "G2 NO"

#     gate_2_text = (
#         f"{gate_2_status} "
#         f"| rank={phone_rank} "
#         f"| p={phone_probability:.4f} "
#         f"| {verification_mode}"
#     )

#     #
#     # Show Gate-2 information even when rejected.
#     # This is the important calibration/debug information.
#     #
#     text_size, baseline = cv2.getTextSize(
#         gate_2_text,
#         cv2.FONT_HERSHEY_SIMPLEX,
#         0.40,
#         1,
#     )

#     text_width, text_height = text_size

#     text_x = x1

#     preferred_y = y2 + 20

#     if preferred_y + baseline < frame_height:
#         text_y = preferred_y
#     else:
#         text_y = max(
#             text_height + 5,
#             y1 + text_height + 8,
#         )

#     background_x1 = max(
#         0,
#         text_x - 2,
#     )

#     background_y1 = max(
#         0,
#         text_y - text_height - 5,
#     )

#     background_x2 = min(
#         frame_width - 1,
#         text_x + text_width + 5,
#     )

#     background_y2 = min(
#         frame_height - 1,
#         text_y + baseline + 3,
#     )

#     cv2.rectangle(
#         frame,
#         (
#             background_x1,
#             background_y1,
#         ),
#         (
#             background_x2,
#             background_y2,
#         ),
#         gate_2_color,
#         -1,
#     )

#     cv2.putText(
#         frame,
#         gate_2_text,
#         (
#             text_x,
#             text_y,
#         ),
#         cv2.FONT_HERSHEY_SIMPLEX,
#         0.40,
#         PHONE_GATE_2_TEXT_COLOR,
#         1,
#         cv2.LINE_AA,
#     )

#     #
#     # Only a confirmed Gate-2 phone receives the green
#     # inner/subset box.
#     #
#     if not gate_2_confirmed:
#         return

#     inset = PHONE_GATE_2_INSET_PIXELS

#     inner_x1 = min(
#         x2,
#         x1 + inset,
#     )

#     inner_y1 = min(
#         y2,
#         y1 + inset,
#     )

#     inner_x2 = max(
#         inner_x1,
#         x2 - inset,
#     )

#     inner_y2 = max(
#         inner_y1,
#         y2 - inset,
#     )

#     if inner_x2 <= inner_x1 or inner_y2 <= inner_y1:
#         return

#     cv2.rectangle(
#         frame,
#         (
#             inner_x1,
#             inner_y1,
#         ),
#         (
#             inner_x2,
#             inner_y2,
#         ),
#         PHONE_GATE_2_COLOR,
#         3,
#     )


# def get_preview_point(
#     landmark,
#     width,
#     height,
#     minimum_visibility=0.50,
# ):

#     if landmark is None:

#         return None

#     if (
#         getattr(
#             landmark,
#             "visibility",
#             0.0,
#         )
#         < minimum_visibility
#     ):

#         return None

#     raw_x = int(landmark.x * width)

#     raw_y = int(landmark.y * height)

#     return (
#         raw_x,
#         raw_y,
#     )


# def draw_pose(
#     frame,
#     pose_result,
# ):

#     if not pose_result.get(
#         "valid",
#         False,
#     ):

#         return

#     landmarks = pose_result.get("landmarks")

#     if landmarks is None or len(landmarks) < 17:

#         return

#     height, width = frame.shape[:2]

#     indexes = [
#         11,
#         12,
#         13,
#         14,
#         15,
#         16,
#     ]

#     points = {}

#     for index in indexes:

#         point = get_preview_point(
#             landmarks[index],
#             width,
#             height,
#         )

#         points[index] = point

#         if point is not None:

#             cv2.circle(
#                 frame,
#                 point,
#                 5,
#                 (
#                     255,
#                     0,
#                     255,
#                 ),
#                 -1,
#             )

#     connections = [
#         (
#             11,
#             12,
#         ),
#         (
#             11,
#             13,
#         ),
#         (
#             13,
#             15,
#         ),
#         (
#             12,
#             14,
#         ),
#         (
#             14,
#             16,
#         ),
#     ]

#     for (
#         start,
#         end,
#     ) in connections:

#         start_point = points.get(start)

#         end_point = points.get(end)

#         if start_point is not None and end_point is not None:

#             cv2.line(
#                 frame,
#                 start_point,
#                 end_point,
#                 (
#                     255,
#                     0,
#                     255,
#                 ),
#                 2,
#             )


# def draw_anomaly_panel(
#     frame,
#     results,
# ):

#     panel_height = min(
#         40 + (len(ANOMALY_ORDER) * 22),
#         frame.shape[0] - 5,
#     )

#     x1 = frame.shape[1] - 335

#     y1 = 5

#     x2 = frame.shape[1] - 5

#     y2 = y1 + panel_height

#     overlay = frame.copy()

#     cv2.rectangle(
#         overlay,
#         (
#             x1,
#             y1,
#         ),
#         (
#             x2,
#             y2,
#         ),
#         (
#             0,
#             0,
#             0,
#         ),
#         -1,
#     )

#     cv2.addWeighted(
#         overlay,
#         0.72,
#         frame,
#         0.28,
#         0,
#         frame,
#     )

#     cv2.putText(
#         frame,
#         "ANOMALY STATUS",
#         (
#             x1 + 10,
#             y1 + 22,
#         ),
#         cv2.FONT_HERSHEY_SIMPLEX,
#         0.50,
#         (
#             255,
#             255,
#             255,
#         ),
#         2,
#         cv2.LINE_AA,
#     )

#     y = y1 + 45

#     for event_type in ANOMALY_ORDER:

#         result = results.get(
#             event_type,
#             {},
#         )

#         confirmed = bool(
#             result.get(
#                 "confirmed",
#                 False,
#             )
#         )

#         active = bool(
#             result.get(
#                 "active",
#                 False,
#             )
#         )

#         captured = bool(
#             result.get(
#                 "captured",
#                 False,
#             )
#         )

#         if captured:

#             status = "VIOLATION"

#             text_color = (
#                 0,
#                 0,
#                 255,
#             )

#         elif confirmed:

#             status = "CONFIRMED"

#             text_color = (
#                 0,
#                 165,
#                 255,
#             )

#         elif active:

#             status = "ACTIVE"

#             text_color = (
#                 0,
#                 255,
#                 255,
#             )

#         else:

#             status = "NORMAL"

#             text_color = (
#                 0,
#                 255,
#                 0,
#             )

#         cv2.putText(
#             frame,
#             (f"{event_type.replace('_', ' ')}: " f"{status}"),
#             (
#                 x1 + 10,
#                 y,
#             ),
#             cv2.FONT_HERSHEY_SIMPLEX,
#             0.36,
#             text_color,
#             1,
#             cv2.LINE_AA,
#         )

#         y += 22

#         if y >= frame.shape[0] - 8:

#             break


# def draw_top_status(
#     frame,
#     face_count,
#     landmark_valid,
#     gaze_result,
#     head_result,
#     pose_result,
#     posture_result,
#     object_anomalies,
#     phone_gate_results=None,
# ):

#     cv2.rectangle(
#         frame,
#         (
#             0,
#             0,
#         ),
#         (
#             335,
#             186,
#         ),
#         (
#             0,
#             0,
#             0,
#         ),
#         -1,
#     )

#     if face_count == 0:

#         face_text = "NO FACE"

#     elif face_count == 1:

#         face_text = "SINGLE FACE"

#     else:

#         face_text = f"MULTIPLE FACES " f"({face_count})"

#     if not isinstance(
#         phone_gate_results,
#         list,
#     ):
#         phone_gate_results = []

#     gate_1_count = len(phone_gate_results)

#     gate_2_count = sum(
#         1
#         for item in phone_gate_results
#         if isinstance(item, dict)
#         and bool(
#             item.get(
#                 "gate_2_confirmed",
#                 False,
#             )
#         )
#     )

#     best_phone_rank = None
#     best_phone_probability = 0.0

#     for item in phone_gate_results:
#         if not isinstance(
#             item,
#             dict,
#         ):
#             continue

#         verification = item.get(
#             "verification",
#             {},
#         )

#         if not isinstance(
#             verification,
#             dict,
#         ):
#             continue

#         try:
#             current_rank = int(
#                 verification.get(
#                     "phone_rank",
#                     1000,
#                 )
#                 or 1000
#             )
#         except (
#             TypeError,
#             ValueError,
#         ):
#             current_rank = 1000

#         try:
#             current_probability = float(
#                 verification.get(
#                     "phone_probability",
#                     0.0,
#                 )
#                 or 0.0
#             )
#         except (
#             TypeError,
#             ValueError,
#         ):
#             current_probability = 0.0

#         if best_phone_rank is None or current_rank < best_phone_rank:
#             best_phone_rank = current_rank

#             best_phone_probability = current_probability

#     if best_phone_rank is None:
#         phone_gate_text = "Phone Gates: " "G1=0 G2=0"

#     else:
#         phone_gate_text = (
#             "Phone Gates: "
#             f"G1={gate_1_count} "
#             f"G2={gate_2_count} "
#             f"rank={best_phone_rank} "
#             f"p={best_phone_probability:.3f}"
#         )

#     rows = [
#         (
#             f"Face: {face_text}",
#             22,
#             0.45,
#         ),
#         (
#             "Landmarks: " f"{'VALID' if landmark_valid else 'NOT AVAILABLE'}",
#             44,
#             0.40,
#         ),
#         (
#             "Gaze: "
#             f"{gaze_result.get('direction', 'UNKNOWN')} "
#             "| away="
#             f"{gaze_result.get('away', False)}",
#             66,
#             0.38,
#         ),
#         (
#             "Head: "
#             f"{head_result.get('direction', 'UNKNOWN')} "
#             "| away="
#             f"{head_result.get('away', False)}",
#             88,
#             0.38,
#         ),
#         (
#             "Pose: "
#             f"{'VALID' if pose_result.get('valid', False) else 'INVALID'} "
#             "| upper_body="
#             f"{posture_result.get('upper_body_visible', False)}",
#             110,
#             0.36,
#         ),
#         (
#             "Arms: "
#             f"L={posture_result.get('left_arm_raised', False)} "
#             f"R={posture_result.get('right_arm_raised', False)} "
#             f"Move={posture_result.get('unusual_arm_movement', False)}",
#             132,
#             0.34,
#         ),
#         (
#             "Objects: "
#             f"P={len(object_anomalies['person_detections'])} "
#             f"Phone={object_anomalies['phone_detected']} "
#             f"Book={object_anomalies['book_detected']}",
#             154,
#             0.31,
#         ),
#         (
#             phone_gate_text,
#             176,
#             0.29,
#         ),
#     ]

#     for (
#         text,
#         y,
#         scale,
#     ) in rows:

#         cv2.putText(
#             frame,
#             text,
#             (
#                 10,
#                 y,
#             ),
#             cv2.FONT_HERSHEY_SIMPLEX,
#             scale,
#             (
#                 255,
#                 255,
#                 255,
#             ),
#             1,
#             cv2.LINE_AA,
#         )


# def draw_audio_status(
#     frame,
#     audio_status,
#     voice_anomaly_result,
# ):
#     panel_width = min(
#         300,
#         frame.shape[1] - 10,
#     )
#     panel_height = 138
#     x1 = 5
#     y1 = max(
#         170,
#         frame.shape[0] - panel_height - 5,
#     )
#     x2 = x1 + panel_width
#     y2 = min(
#         frame.shape[0] - 5,
#         y1 + panel_height,
#     )

#     overlay = frame.copy()
#     cv2.rectangle(
#         overlay,
#         (x1, y1),
#         (x2, y2),
#         (0, 0, 0),
#         -1,
#     )
#     cv2.addWeighted(
#         overlay,
#         0.72,
#         frame,
#         0.28,
#         0,
#         frame,
#     )

#     if not isinstance(audio_status, dict):
#         audio_status = {}
#     if not isinstance(voice_anomaly_result, dict):
#         voice_anomaly_result = {}

#     active_microphone = audio_status.get("active_microphone")
#     microphone_name = (
#         active_microphone.get("name") if isinstance(active_microphone, dict) else None
#     )
#     if not microphone_name:
#         microphone_name = "Unavailable"
#     microphone_name = str(microphone_name)
#     if len(microphone_name) > 34:
#         microphone_name = microphone_name[:31] + "..."

#     microphone_available = bool(audio_status.get("microphone_available", False))
#     calibrating = bool(audio_status.get("calibrating", False))
#     voice_active = bool(audio_status.get("voice_active", False))
#     voice_confirmed = bool(audio_status.get("voice_confirmed", False))

#     voice_duration = float(audio_status.get("voice_duration_seconds", 0.0) or 0.0)
#     cumulative_voice_duration = float(
#         audio_status.get(
#             "cumulative_voice_duration_seconds",
#             voice_duration,
#         )
#         or 0.0
#     )

#     whisper_candidate = bool(audio_status.get("whisper_candidate", False))
#     detection_source = audio_status.get("detection_source") or "-"
#     dbfs = float(audio_status.get("dbfs", -100.0) or -100.0)
#     noise_floor = float(audio_status.get("noise_floor_dbfs", -60.0) or -60.0)

#     evidence_captured = bool(voice_anomaly_result.get("captured", False))
#     incident_active = bool(
#         audio_status.get("incident_active", False)
#         or voice_anomaly_result.get("_voice_incident_active", False)
#     )
#     incident_confirmed = bool(
#         voice_anomaly_result.get("confirmed", False) or voice_confirmed
#     )
#     incident_silence = float(
#         audio_status.get(
#             "silence_duration_seconds",
#             voice_anomaly_result.get("silence_duration_seconds", 0.0),
#         )
#         or 0.0
#     )

#     required_voice_duration = float(
#         audio_status.get(
#             "required_voice_duration_seconds",
#             VOICE_TRIGGER_SECONDS,
#         )
#         or VOICE_TRIGGER_SECONDS
#     )

#     if calibrating:
#         voice_text = "CALIBRATING"
#         voice_color = (0, 255, 255)
#     elif incident_active and incident_confirmed:
#         voice_text = "VIOLATION / HOLD" if incident_silence > 0.0 else "VIOLATION"
#         voice_color = (0, 0, 255)
#     elif incident_active:
#         # Human speech has been detected, but cumulative speech has NOT yet
#         # crossed the anomaly threshold. This is tracking, not a violation.
#         voice_text = "TRACKING / HOLD" if incident_silence > 0.0 else "TRACKING"
#         voice_color = (0, 255, 255)
#     elif evidence_captured:
#         voice_text = "VIOLATION"
#         voice_color = (0, 0, 255)
#     elif voice_active:
#         voice_text = "SPEECH"
#         voice_color = (0, 255, 255)
#     else:
#         voice_text = "QUIET"
#         voice_color = (0, 255, 0)

#     microphone_color = (0, 255, 0) if microphone_available else (0, 0, 255)

#     if incident_active:
#         progress_text = (
#             f"Speech: {cumulative_voice_duration:.2f}/{required_voice_duration:.2f}s "
#             f"| gap={incident_silence:.2f}s"
#         )
#     else:
#         progress_text = (
#             f"Speech: {cumulative_voice_duration:.2f}/{required_voice_duration:.2f}s"
#         )

#     rows = [
#         ("AUDIO STATUS", y1 + 20, 0.46, (255, 255, 255), 2),
#         (f"Mic: {microphone_name}", y1 + 42, 0.32, microphone_color, 1),
#         (f"Voice: {voice_text}", y1 + 64, 0.36, voice_color, 1),
#         (progress_text, y1 + 86, 0.31, (255, 255, 255), 1),
#         (
#             f"Source: {detection_source} | whisper={whisper_candidate}",
#             y1 + 108,
#             0.31,
#             (255, 255, 255),
#             1,
#         ),
#         (
#             f"Level: {dbfs:.1f} dBFS | noise={noise_floor:.1f}",
#             y1 + 130,
#             0.30,
#             (255, 255, 255),
#             1,
#         ),
#     ]

#     for text, y, scale, color, thickness in rows:
#         cv2.putText(
#             frame,
#             text,
#             (x1 + 10, y),
#             cv2.FONT_HERSHEY_SIMPLEX,
#             scale,
#             color,
#             thickness,
#             cv2.LINE_AA,
#         )


# def empty_voice_anomaly_result():
#     return {
#         "event_type": "VOICE_DETECTED",
#         # `active` means anomaly-active for the AnomalyManager/UI. Human speech
#         # tracking before the cumulative threshold intentionally leaves this False.
#         "active": False,
#         "confirmed": False,
#         "captured": False,
#         "duration": 0.0,
#         "required_duration": VOICE_TRIGGER_SECONDS,
#         "cooldown": 0.0,
#         "cooldown_remaining": 0.0,
#         "evidence": None,
#         "api_violation": None,
#         "incident_duration_seconds": 0.0,
#         "cumulative_voice_duration_seconds": 0.0,
#         "silence_duration_seconds": 0.0,
#         "short_gap_grace_seconds": VOICE_SHORT_GAP_GRACE_SECONDS,
#         "incident_end_silence_seconds": VOICE_INCIDENT_END_SILENCE_SECONDS,
#         "_voice_incident_active": False,
#         "_voice_incident_started_at": None,
#         "_voice_last_activity_at": None,
#         "_voice_silence_started_at": None,
#         "_voice_speech_active": False,
#         "_voice_incident_captured": False,
#         "_voice_incident_number": 0,
#         "_voice_core_incident_events_seen": False,
#     }


# def configure_voice_anomaly_for_test(anomaly_manager):
#     """
#     Configure the AnomalyManager to accept a VOICE_DETECTED event immediately
#     AFTER the core VoiceActivityDetector has already accumulated the configured
#     amount of actual human speech.

#     Human speech itself is not an anomaly here. The core detector owns the
#     cumulative-speech threshold and the 5-second continuous-silence boundary.
#     """
#     rules = getattr(anomaly_manager, "rules", None)
#     if not isinstance(rules, dict):
#         print(
#             "[AUDIO] Warning: AnomalyManager rules are not exposed; "
#             "core-confirmed voice events will use the manager defaults."
#         )
#         return False

#     voice_rule = rules.get("VOICE_DETECTED")
#     if not isinstance(voice_rule, dict):
#         print(
#             "[AUDIO] Warning: VOICE_DETECTED anomaly rule is unavailable; "
#             "core-confirmed voice events will use the manager defaults."
#         )
#         return False

#     # The cumulative threshold is already enforced by VoiceActivityDetector. Do
#     # not make AnomalyManager wait another 3 seconds after confirmation arrives.
#     voice_rule["duration"] = 0.0
#     voice_rule["minimum_audio_duration"] = 0.0
#     voice_rule["recovery_grace"] = 0.0
#     voice_rule["capture_once_per_incident"] = True

#     print(
#         "[AUDIO] VOICE_DETECTED uses cumulative human-speech confirmation "
#         f"| speech_threshold={VOICE_TRIGGER_SECONDS:.1f}s "
#         f"| incident_end_silence={VOICE_INCIDENT_END_SILENCE_SECONDS:.1f}s "
#         "| pause_time_excluded=True"
#     )
#     return True


# def _start_voice_tracking_incident(
#     result,
#     now,
#     incident_number=None,
#     core_event=False,
# ):
#     if result.get("_voice_incident_active", False):
#         if core_event:
#             result["_voice_core_incident_events_seen"] = True
#         return result

#     previous_number = int(result.get("_voice_incident_number", 0) or 0)
#     if incident_number is None:
#         incident_number = previous_number + 1
#     else:
#         try:
#             incident_number = int(incident_number)
#         except (TypeError, ValueError):
#             incident_number = previous_number + 1

#     result.update(
#         {
#             "active": False,
#             "confirmed": False,
#             "captured": False,
#             "duration": 0.0,
#             "required_duration": VOICE_TRIGGER_SECONDS,
#             "incident_duration_seconds": 0.0,
#             "cumulative_voice_duration_seconds": 0.0,
#             "silence_duration_seconds": 0.0,
#             "_voice_incident_active": True,
#             "_voice_incident_started_at": now,
#             "_voice_last_activity_at": now,
#             "_voice_silence_started_at": None,
#             "_voice_speech_active": True,
#             "_voice_incident_captured": False,
#             "_voice_incident_number": incident_number,
#         }
#     )
#     if core_event:
#         result["_voice_core_incident_events_seen"] = True

#     print(
#         "[AUDIO][VOICE TRACKING STARTED] "
#         f"incident={incident_number} "
#         f"threshold={VOICE_TRIGGER_SECONDS:.1f}s cumulative speech"
#     )
#     return result


# def _refresh_voice_tracking_state(result, now):
#     if not result.get("_voice_incident_active", False):
#         result["silence_duration_seconds"] = 0.0
#         return result

#     silence_started_at = result.get("_voice_silence_started_at")
#     if silence_started_at is None:
#         result["silence_duration_seconds"] = 0.0
#     else:
#         try:
#             result["silence_duration_seconds"] = max(
#                 0.0,
#                 float(now) - float(silence_started_at),
#             )
#         except (TypeError, ValueError):
#             result["silence_duration_seconds"] = 0.0

#     result["required_duration"] = VOICE_TRIGGER_SECONDS
#     result["short_gap_grace_seconds"] = VOICE_SHORT_GAP_GRACE_SECONDS
#     result["incident_end_silence_seconds"] = VOICE_INCIDENT_END_SILENCE_SECONDS

#     # Before the cumulative threshold, this is TRACKING only, not an anomaly.
#     if not result.get("confirmed", False):
#         result["active"] = False
#     else:
#         # Once confirmed, short pauses do not deactivate the anomaly.
#         result["active"] = True

#     return result


# def _close_voice_tracking_incident(
#     result,
#     anomaly_manager,
#     now,
#     cumulative_voice_duration=None,
#     continuous_silence=None,
#     confirmed=None,
#     ended_by_core=False,
# ):
#     if not result.get("_voice_incident_active", False):
#         return result

#     incident_number = int(result.get("_voice_incident_number", 0) or 0)
#     was_confirmed = bool(
#         result.get("confirmed", False) if confirmed is None else confirmed
#     )

#     if cumulative_voice_duration is None:
#         cumulative_voice_duration = float(
#             result.get("cumulative_voice_duration_seconds", 0.0) or 0.0
#         )
#     else:
#         cumulative_voice_duration = float(cumulative_voice_duration or 0.0)

#     if continuous_silence is None:
#         continuous_silence = float(result.get("silence_duration_seconds", 0.0) or 0.0)
#     else:
#         continuous_silence = float(continuous_silence or 0.0)

#     ended_result = None
#     if was_confirmed:
#         ended_result = anomaly_manager.update_audio(
#             event_type="VOICE_DETECTED",
#             active=False,
#             audio_evidence=None,
#             metadata={
#                 "incident_number": incident_number,
#                 "cumulative_voice_duration_seconds": round(
#                     cumulative_voice_duration,
#                     3,
#                 ),
#                 "continuous_silence_seconds": round(continuous_silence, 3),
#                 "confirmation_threshold_seconds": VOICE_TRIGGER_SECONDS,
#                 "pause_time_excluded": True,
#                 "ended_by_core_incident_event": bool(ended_by_core),
#             },
#         )

#     fresh = empty_voice_anomaly_result()
#     fresh["_voice_incident_number"] = incident_number
#     fresh["_voice_core_incident_events_seen"] = bool(
#         result.get("_voice_core_incident_events_seen", False) or ended_by_core
#     )

#     if isinstance(ended_result, dict):
#         fresh["cooldown"] = float(ended_result.get("cooldown", 0.0) or 0.0)
#         fresh["cooldown_remaining"] = float(
#             ended_result.get("cooldown_remaining", 0.0) or 0.0
#         )

#     print(
#         "[AUDIO][VOICE INCIDENT ENDED] "
#         f"incident={incident_number} "
#         f"cumulative_speech={cumulative_voice_duration:.2f}s "
#         f"continuous_silence={continuous_silence:.2f}s "
#         f"anomaly={was_confirmed}"
#     )
#     return fresh


# def _legacy_finish_voice_incident_if_needed(
#     result,
#     anomaly_manager,
#     now,
# ):
#     """Fallback for older AudioMonitor versions without INCIDENT_ENDED."""
#     result = _refresh_voice_tracking_state(result, now)

#     if not result.get("_voice_incident_active", False):
#         return result

#     if result.get("_voice_core_incident_events_seen", False):
#         return result

#     silence_elapsed = float(result.get("silence_duration_seconds", 0.0) or 0.0)
#     if silence_elapsed < VOICE_INCIDENT_END_SILENCE_SECONDS:
#         return result

#     return _close_voice_tracking_incident(
#         result=result,
#         anomaly_manager=anomaly_manager,
#         now=now,
#         continuous_silence=silence_elapsed,
#         ended_by_core=False,
#     )


# def process_audio_events(
#     audio_event_queue,
#     anomaly_manager,
#     current_result,
# ):
#     """
#     Convert AudioMonitor events into the preview's VOICE_DETECTED state.

#     Required behavior:
#     - Proper human speech starts TRACKING, not an anomaly.
#     - Only actual detected human-speech frames contribute to cumulative speech.
#     - Silence/pause time contributes zero seconds to the anomaly threshold.
#     - Speech returning before 5 continuous seconds of silence continues the same
#       incident and continues from the previous cumulative speech total.
#     - The anomaly is confirmed only once cumulative speech reaches the configured threshold.
#     - Once confirmed, it remains the same anomaly through short pauses.
#     - The logical incident ends only after 5 continuous seconds without speech.
#     - No evidence media is written because NoEvidenceStore remains in use.

#     New AudioMonitor versions emit VOICE_INCIDENT_STARTED/ENDED. Legacy
#     VOICE_ACTIVITY_STARTED/ENDED behavior is retained as a fallback.
#     """
#     result = dict(current_result or empty_voice_anomaly_result())
#     now = time.monotonic()
#     result = _legacy_finish_voice_incident_if_needed(
#         result=result,
#         anomaly_manager=anomaly_manager,
#         now=now,
#     )

#     while True:
#         try:
#             payload = audio_event_queue.get_nowait()
#         except queue.Empty:
#             break

#         if not isinstance(payload, dict):
#             continue

#         event_type = str(payload.get("event_type", "")).upper().strip()
#         now = time.monotonic()

#         if event_type == "VOICE_INCIDENT_STARTED":
#             result = _start_voice_tracking_incident(
#                 result=result,
#                 now=now,
#                 incident_number=payload.get("incident_number"),
#                 core_event=True,
#             )
#             continue

#         if event_type == "VOICE_ACTIVITY_STARTED":
#             if not result.get("_voice_incident_active", False):
#                 result = _start_voice_tracking_incident(
#                     result=result,
#                     now=now,
#                     incident_number=payload.get("incident_number"),
#                     core_event=False,
#                 )

#             result["_voice_speech_active"] = True
#             result["_voice_last_activity_at"] = now
#             result["_voice_silence_started_at"] = None
#             result["silence_duration_seconds"] = 0.0
#             continue

#         if event_type == "VOICE_ACTIVITY_ENDED":
#             if result.get("_voice_incident_active", False):
#                 result["_voice_speech_active"] = False
#                 if result.get("_voice_silence_started_at") is None:
#                     result["_voice_silence_started_at"] = now
#                     print(
#                         "[AUDIO][VOICE PAUSE] "
#                         "Speech stopped; cumulative speech is preserved. "
#                         f"Waiting {VOICE_INCIDENT_END_SILENCE_SECONDS:.1f}s "
#                         "of continuous silence before ending the incident."
#                     )
#                 result = _refresh_voice_tracking_state(result, now)
#             continue

#         if event_type == "VOICE_DETECTED":
#             if not result.get("_voice_incident_active", False):
#                 result = _start_voice_tracking_incident(
#                     result=result,
#                     now=now,
#                     incident_number=payload.get("incident_number"),
#                     core_event=False,
#                 )

#             cumulative_voice_duration = float(
#                 payload.get(
#                     "cumulative_voice_duration_seconds",
#                     payload.get("voice_duration_seconds", VOICE_TRIGGER_SECONDS),
#                 )
#                 or 0.0
#             )
#             result["cumulative_voice_duration_seconds"] = cumulative_voice_duration
#             result["incident_duration_seconds"] = cumulative_voice_duration
#             result["duration"] = cumulative_voice_duration
#             result["_voice_last_activity_at"] = now
#             result["_voice_silence_started_at"] = None
#             result["_voice_speech_active"] = True
#             result["silence_duration_seconds"] = 0.0

#             audio_evidence = payload.get("evidence_audio")
#             metadata = {
#                 key: value
#                 for key, value in payload.items()
#                 if key not in {"event_type", "evidence_audio"}
#             }
#             metadata.update(
#                 {
#                     "incident_number": result.get("_voice_incident_number", 0),
#                     "cumulative_voice_duration_seconds": round(
#                         cumulative_voice_duration,
#                         3,
#                     ),
#                     "confirmation_threshold_seconds": VOICE_TRIGGER_SECONDS,
#                     "incident_end_silence_seconds": (
#                         VOICE_INCIDENT_END_SILENCE_SECONDS
#                     ),
#                     "pause_time_excluded": True,
#                     "evidence_file_saving_disabled": True,
#                 }
#             )

#             manager_result = anomaly_manager.update_audio(
#                 event_type="VOICE_DETECTED",
#                 active=True,
#                 audio_evidence=audio_evidence,
#                 metadata=metadata,
#             )
#             if not isinstance(manager_result, dict):
#                 manager_result = {}

#             result["active"] = True
#             result["confirmed"] = True
#             result["captured"] = bool(
#                 result.get("_voice_incident_captured", False)
#                 or manager_result.get("captured", False)
#             )
#             result["_voice_incident_captured"] = result["captured"]
#             result["evidence"] = manager_result.get("evidence")
#             result["api_violation"] = manager_result.get("api_violation")
#             result["cooldown"] = float(manager_result.get("cooldown", 0.0) or 0.0)
#             result["cooldown_remaining"] = float(
#                 manager_result.get("cooldown_remaining", 0.0) or 0.0
#             )

#             print(
#                 "[AUDIO][VOICE VIOLATION CONFIRMED] "
#                 f"incident={result.get('_voice_incident_number', 0)} "
#                 f"cumulative_speech={cumulative_voice_duration:.2f}s "
#                 f"threshold={VOICE_TRIGGER_SECONDS:.1f}s"
#             )
#             continue

#         if event_type == "VOICE_INCIDENT_ENDED":
#             result["_voice_core_incident_events_seen"] = True
#             cumulative_voice_duration = float(
#                 payload.get(
#                     "cumulative_voice_duration_seconds",
#                     result.get("cumulative_voice_duration_seconds", 0.0),
#                 )
#                 or 0.0
#             )
#             continuous_silence = float(
#                 payload.get(
#                     "continuous_silence_seconds",
#                     result.get("silence_duration_seconds", 0.0),
#                 )
#                 or 0.0
#             )
#             result = _close_voice_tracking_incident(
#                 result=result,
#                 anomaly_manager=anomaly_manager,
#                 now=now,
#                 cumulative_voice_duration=cumulative_voice_duration,
#                 continuous_silence=continuous_silence,
#                 confirmed=bool(
#                     payload.get(
#                         "confirmed",
#                         result.get("confirmed", False),
#                     )
#                 ),
#                 ended_by_core=True,
#             )
#             continue

#         if event_type in {
#             "MIC_UNAVAILABLE",
#             "MIC_CHANGE_REQUIRED",
#             "MIC_STREAM_ERROR",
#             "MIC_DEVICE_LIST_CHANGED",
#             "DEFAULT_MIC_CHANGED",
#             "MIC_RECOVERED",
#             "MIC_DEVICE_CHANGED",
#             "MIC_CHANGE_FAILED",
#             "MIC_INPUT_OVERFLOW",
#             "AUDIO_MONITOR_ERROR",
#             "VOICE_DETECTION_ERROR",
#         }:
#             safe_payload = {
#                 key: value for key, value in payload.items() if key != "evidence_audio"
#             }
#             print(f"[AUDIO][{event_type}]", safe_payload)

#     now = time.monotonic()
#     result = _legacy_finish_voice_incident_if_needed(
#         result=result,
#         anomaly_manager=anomaly_manager,
#         now=now,
#     )
#     result = _refresh_voice_tracking_state(result, now)
#     return result


# def print_instructions():

#     print()

#     print("=" * 80)

#     print("SKOLARIQ PRODUCTION PROCTORING ENGINE PREVIEW TEST V3")

#     print("=" * 80)

#     print()

#     print(
#         "This test uses the same camera, microphone, "
#         "detectors and anomaly manager intended for the native "
#         "proctor application. Evidence files are NOT saved in test_v3."
#     )

#     print()

#     print(
#         "Kiosk, keyboard lockdown, authentication, REST "
#         "submission and Socket.IO transport are omitted."
#     )

#     print()

#     print("Q : Quit")

#     print()

#     print("FACE")

#     print("  No face              -> NO_FACE")

#     print("  Second face          -> MULTIPLE_FACES (MediaPipe Face Detector)")

#     print("  Second person        -> EXTRA_PERSON (YOLO)")

#     print()

#     print("GAZE")

#     print("  Look away            -> GAZE_AWAY")

#     print()

#     print("HEAD")

#     print("  Turn head away       -> HEAD_AWAY")

#     print()

#     print("OBJECTS")

#     print("  Show phone           -> ORANGE Gate 1 -> GREEN Gate 2 -> PHONE_DETECTED")

#     print("  Show book            -> BOOK_DETECTED")

#     print("  Second person        -> EXTRA_PERSON")

#     print()

#     print("POSTURE")

#     print("  Lean LEFT            -> BODY_LEAN_LEFT")

#     print("  Lean RIGHT           -> BODY_LEAN_RIGHT")

#     print("  Raise LEFT arm       -> LEFT_ARM_RAISED")

#     print("  Raise RIGHT arm      -> RIGHT_ARM_RAISED")

#     print("  Move arms rapidly    -> UNUSUAL_ARM_MOVEMENT")

#     print("  Upper body hidden    -> UPPER_BODY_NOT_VISIBLE")

#     print()

#     print("AUDIO")

#     print("  Valid human speech   -> starts TRACKING; not a violation yet")

#     print(
#         f"  Cumulative speech    -> VOICE_DETECTED only after {VOICE_TRIGGER_SECONDS:.1f} sec"
#     )

#     print("  Quiet whisper        -> whisper-sensitive human-speech tracking")

#     print("  Pauses under 5 sec   -> same incident; pause time is NOT counted")

#     print("  5 sec full silence   -> current voice incident ends")

#     print()

#     print("=" * 80)

#     print()


# def main():

#     camera = None

#     face_detector = None

#     face_landmarker = None

#     gaze_tracker = None

#     head_tracker = None

#     pose_landmarker = None

#     posture_monitor = None

#     object_detector = None

#     phone_verifier = None

#     evidence_store = None

#     anomaly_manager = None

#     audio_device_manager = None

#     voice_activity_detector = None

#     audio_monitor = None

#     audio_event_queue = queue.Queue()

#     audio_anomaly_result = empty_voice_anomaly_result()

#     try:

#         print_instructions()

#         print("[TEST] Performing mandatory camera and microphone check...")

#         print("[CAMERA] Starting camera...")

#         camera = open_camera()

#         print("[CAMERA] Camera opened successfully.")

#         print("[MICROPHONE] Discovering microphone devices...")

#         audio_device_manager = AudioDeviceManager()

#         microphone_selection = audio_device_manager.select_default_microphone()

#         if not microphone_selection.get("success"):

#             raise RuntimeError(
#                 "No valid physical microphone could be selected. "
#                 f"Reason: "
#                 f"{microphone_selection.get('reason', 'UNKNOWN')}"
#             )

#         selected_microphone = microphone_selection["device"]

#         print(
#             "[MICROPHONE] Selected and validated: "
#             f"{selected_microphone.get('name')} "
#             f"| index="
#             f"{selected_microphone.get('index')} "
#             f"| sample_rate="
#             f"{selected_microphone.get('sample_rate')}"
#         )

#         print("[VOICE] Initializing voice activity detector...")

#         voice_activity_detector = VoiceActivityDetector(
#             frame_duration_ms=30,
#             required_voice_duration=VOICE_TRIGGER_SECONDS,
#             aggressiveness=1,
#             calibration_seconds=1.0,
#             smoothing_window_seconds=VOICE_SMOOTHING_WINDOW_SECONDS,
#             minimum_voice_ratio=0.40,
#             silence_reset_seconds=VOICE_DETECTOR_SILENCE_RESET_SECONDS,
#             whisper_noise_margin_db=6.0,
#             whisper_absolute_floor_db=-58.0,
#         )

#         print("[VOICE] Voice activity detector initialized.")

#         print("[MEDIAPIPE FACE DETECTOR] Loading face detector...")

#         face_detector = MediaPipeFaceDetector()

#         print("[MEDIAPIPE FACE DETECTOR] Face detector loaded successfully.")

#         print("[FACE LANDMARKER] Loading MediaPipe Face Landmarker...")

#         face_landmarker = FaceLandmarker()

#         print("[FACE LANDMARKER] MediaPipe model loaded successfully.")

#         print("[GAZE] Initializing gaze tracker...")

#         gaze_tracker = GazeTracker()

#         print("[GAZE] Gaze tracker initialized.")

#         print("[HEAD] Initializing head tracker...")

#         head_tracker = HeadTracker()

#         print("[HEAD] Head tracker initialized.")

#         print("[POSE] Loading MediaPipe Pose Landmarker...")

#         pose_landmarker = PoseLandmarker()

#         print("[POSE] Pose Landmarker loaded successfully.")

#         print("[POSTURE] Initializing posture monitor...")

#         posture_monitor = PostureMonitor()

#         print("[POSTURE] Posture monitor initialized.")

#         print("[PHONE GATE 1] Loading YOLO phone/object detector...")

#         object_detector = YOLO26ObjectDetector()

#         print("[PHONE GATE 1] Object detector loaded successfully.")

#         print("[PHONE GATE 2] Loading MobileNet phone verifier...")

#         phone_verifier = MobileNetPhoneVerifier()

#         print("[PHONE GATE 2] MobileNet verifier loaded successfully.")

#         print("[EVIDENCE] Evidence file saving is DISABLED for test_v3.")

#         evidence_store = NoEvidenceStore(
#             student_id="local_test",
#             exam_id="local_test",
#             schedule_id="local_test",
#             session_id="local_test",
#         )

#         print("[EVIDENCE] No-write evidence adapter initialized.")

#         print("[ANOMALY] Initializing anomaly manager...")

#         anomaly_manager = AnomalyManager(evidence_store=evidence_store)

#         configure_voice_anomaly_for_test(anomaly_manager)

#         print("[ANOMALY] Anomaly manager initialized.")

#         print("[AUDIO] Starting audio monitor...")

#         audio_monitor = AudioMonitor(
#             device_manager=audio_device_manager,
#             voice_detector=voice_activity_detector,
#             event_callback=audio_event_queue.put,
#             device_poll_interval=2.0,
#             evidence_buffer_seconds=8.0,
#             reconnect_interval=2.0,
#         )

#         if not audio_monitor.start():

#             raise RuntimeError("Unable to start audio monitor.")

#         print("[AUDIO] Audio monitor started successfully.")

#         print()

#         print("[TEST] Production-equivalent detection pipeline initialized.")

#         print("[TEST] Starting full detection loop with camera preview.")

#         print()

#         cv2.namedWindow(
#             WINDOW_NAME,
#             cv2.WINDOW_NORMAL,
#         )

#         cv2.resizeWindow(
#             WINDOW_NAME,
#             1100,
#             720,
#         )

#         frame_count = 0

#         last_log_time = 0.0

#         while True:

#             success, frame = camera.read()

#             if not success or frame is None:

#                 print("[CAMERA] Failed to read frame.")

#                 time.sleep(0.05)

#                 continue

#             frame_count += 1

#             audio_anomaly_result = process_audio_events(
#                 audio_event_queue=audio_event_queue,
#                 anomaly_manager=anomaly_manager,
#                 current_result=audio_anomaly_result,
#             )

#             try:

#                 faces = face_detector.detect(frame)

#                 if faces is None:

#                     faces = []

#             except Exception as error:

#                 print(
#                     "[MEDIAPIPE FACE DETECTOR] Detection error:",
#                     error,
#                 )

#                 faces = []

#             face_count = len(faces)

#             try:

#                 landmark_result = face_landmarker.process(frame)

#             except Exception as error:

#                 print(
#                     "[FACE LANDMARKER] Processing error:",
#                     error,
#                 )

#                 landmark_result = {
#                     "valid": False,
#                     "landmarks": None,
#                     "face_count": 0,
#                 }

#             landmark_valid = bool(
#                 landmark_result.get(
#                     "valid",
#                     False,
#                 )
#             )

#             landmarks = landmark_result.get("landmarks") if landmark_result else None

#             if landmarks is not None and landmark_valid:

#                 try:

#                     gaze_result = gaze_tracker.process(
#                         landmarks,
#                         frame.shape,
#                     )

#                 except Exception as error:

#                     print(
#                         "[GAZE] Processing error:",
#                         error,
#                     )

#                     gaze_result = {
#                         "direction": "UNKNOWN",
#                         "valid": False,
#                         "calibrated": False,
#                         "away": False,
#                         "away_duration": 0.0,
#                     }

#             else:

#                 gaze_result = {
#                     "direction": "UNKNOWN",
#                     "valid": False,
#                     "calibrated": getattr(
#                         gaze_tracker,
#                         "calibrated",
#                         False,
#                     ),
#                     "away": False,
#                     "away_duration": 0.0,
#                 }

#             if landmarks is not None and landmark_valid:

#                 try:

#                     head_result = head_tracker.process(
#                         landmarks,
#                         frame.shape,
#                     )

#                 except Exception as error:

#                     print(
#                         "[HEAD] Processing error:",
#                         error,
#                     )

#                     head_result = {
#                         "direction": "UNKNOWN",
#                         "valid": False,
#                         "yaw": None,
#                         "pitch": None,
#                         "roll": None,
#                         "away": False,
#                         "away_duration": 0.0,
#                     }

#             else:

#                 head_result = {
#                     "direction": "UNKNOWN",
#                     "valid": False,
#                     "yaw": None,
#                     "pitch": None,
#                     "roll": None,
#                     "away": False,
#                     "away_duration": 0.0,
#                 }

#             try:

#                 pose_result = pose_landmarker.process(frame)

#             except Exception as error:

#                 print(
#                     "[POSE] Processing error:",
#                     error,
#                 )

#                 pose_result = {
#                     "valid": False,
#                     "pose_count": 0,
#                     "landmarks": None,
#                     "world_landmarks": None,
#                 }

#             try:

#                 posture_result = posture_monitor.process(
#                     pose_result,
#                     frame.shape,
#                 )

#             except Exception as error:

#                 print(
#                     "[POSTURE] Processing error:",
#                     error,
#                 )

#                 posture_result = {
#                     "valid": False,
#                     "upper_body_visible": False,
#                     "leaning_left": False,
#                     "leaning_right": False,
#                     "left_arm_raised": False,
#                     "right_arm_raised": False,
#                     "unusual_arm_movement": False,
#                     "left_arm_movement": 0.0,
#                     "right_arm_movement": 0.0,
#                 }

#             try:

#                 object_detections = object_detector.detect(frame)

#                 if object_detections is None:

#                     object_detections = []

#             except Exception as error:

#                 print(
#                     "[PHONE GATE 1] Detection error:",
#                     error,
#                 )

#                 object_detections = []

#             (
#                 phone_gate_results,
#                 confirmed_phone_detections,
#                 anomaly_object_detections,
#             ) = verify_phone_candidates(
#                 frame=frame,
#                 object_detections=object_detections,
#                 phone_verifier=phone_verifier,
#             )

#             object_anomaly_state = get_object_anomalies(anomaly_object_detections)

#             anomaly_metadata = {
#                 "frame_number": frame_count,
#                 "face_count": face_count,
#                 "landmark_valid": landmark_valid,
#                 "gaze": {
#                     "direction": gaze_result.get(
#                         "direction",
#                         "UNKNOWN",
#                     ),
#                     "valid": gaze_result.get(
#                         "valid",
#                         False,
#                     ),
#                     "calibrated": gaze_result.get(
#                         "calibrated",
#                         False,
#                     ),
#                     "away": gaze_result.get(
#                         "away",
#                         False,
#                     ),
#                     "away_duration": gaze_result.get(
#                         "away_duration",
#                         0.0,
#                     ),
#                 },
#                 "head": {
#                     "direction": head_result.get(
#                         "direction",
#                         "UNKNOWN",
#                     ),
#                     "valid": head_result.get(
#                         "valid",
#                         False,
#                     ),
#                     "yaw": head_result.get("yaw"),
#                     "pitch": head_result.get("pitch"),
#                     "roll": head_result.get("roll"),
#                     "away": head_result.get(
#                         "away",
#                         False,
#                     ),
#                     "away_duration": head_result.get(
#                         "away_duration",
#                         0.0,
#                     ),
#                 },
#                 "pose": {
#                     "valid": posture_result.get(
#                         "valid",
#                         False,
#                     ),
#                     "pose_count": pose_result.get(
#                         "pose_count",
#                         0,
#                     ),
#                     "upper_body_visible": posture_result.get(
#                         "upper_body_visible",
#                         False,
#                     ),
#                     "leaning_left": posture_result.get(
#                         "leaning_left",
#                         False,
#                     ),
#                     "leaning_right": posture_result.get(
#                         "leaning_right",
#                         False,
#                     ),
#                     "left_arm_raised": posture_result.get(
#                         "left_arm_raised",
#                         False,
#                     ),
#                     "right_arm_raised": posture_result.get(
#                         "right_arm_raised",
#                         False,
#                     ),
#                     "unusual_arm_movement": posture_result.get(
#                         "unusual_arm_movement",
#                         False,
#                     ),
#                     "left_arm_movement": posture_result.get(
#                         "left_arm_movement",
#                         0.0,
#                     ),
#                     "right_arm_movement": posture_result.get(
#                         "right_arm_movement",
#                         0.0,
#                     ),
#                     "shoulder_center_x": posture_result.get("shoulder_center_x"),
#                     "shoulder_width": posture_result.get("shoulder_width"),
#                 },
#                 "objects": anomaly_object_detections,
#                 "object_gate1_detections": object_detections,
#                 "phone_gate_results": [
#                     {
#                         "detection": item.get("detection"),
#                         "gate_2_confirmed": bool(
#                             item.get(
#                                 "gate_2_confirmed",
#                                 False,
#                             )
#                         ),
#                     }
#                     for item in phone_gate_results
#                 ],
#             }

#             anomaly_results = anomaly_manager.update_many(
#                 anomalies={
#                     "NO_FACE": (face_count == 0),
#                     "MULTIPLE_FACES": (face_count > 1),
#                     "GAZE_AWAY": bool(
#                         gaze_result.get(
#                             "away",
#                             False,
#                         )
#                     ),
#                     "HEAD_AWAY": bool(
#                         head_result.get(
#                             "away",
#                             False,
#                         )
#                     ),
#                     "PHONE_DETECTED": object_anomaly_state["phone_detected"],
#                     "BOOK_DETECTED": object_anomaly_state["book_detected"],
#                     "EXTRA_PERSON": object_anomaly_state["extra_person_detected"],
#                     "BODY_LEAN_LEFT": bool(
#                         posture_result.get(
#                             "leaning_left",
#                             False,
#                         )
#                     ),
#                     "BODY_LEAN_RIGHT": bool(
#                         posture_result.get(
#                             "leaning_right",
#                             False,
#                         )
#                     ),
#                     "LEFT_ARM_RAISED": bool(
#                         posture_result.get(
#                             "left_arm_raised",
#                             False,
#                         )
#                     ),
#                     "RIGHT_ARM_RAISED": bool(
#                         posture_result.get(
#                             "right_arm_raised",
#                             False,
#                         )
#                     ),
#                     "UNUSUAL_ARM_MOVEMENT": bool(
#                         posture_result.get(
#                             "unusual_arm_movement",
#                             False,
#                         )
#                     ),
#                     "UPPER_BODY_NOT_VISIBLE": (
#                         posture_result.get(
#                             "valid",
#                             False,
#                         )
#                         and not posture_result.get(
#                             "upper_body_visible",
#                             False,
#                         )
#                     ),
#                 },
#                 frame=frame,
#                 metadata=anomaly_metadata,
#             )

#             anomaly_results["VOICE_DETECTED"] = dict(audio_anomaly_result)

#             if audio_monitor is not None:

#                 audio_status = audio_monitor.get_status()

#             else:

#                 audio_status = {
#                     "running": False,
#                     "microphone_available": False,
#                     "active_microphone": None,
#                     "calibrating": False,
#                     "voice_active": False,
#                     "voice_confirmed": False,
#                     "voice_duration_seconds": 0.0,
#                     "whisper_candidate": False,
#                     "detection_source": None,
#                     "dbfs": -100.0,
#                     "noise_floor_dbfs": -60.0,
#                 }

#             preview_frame = frame.copy()

#             for face in faces:

#                 draw_face_box(
#                     preview_frame,
#                     face,
#                     mirrored=False,
#                 )

#             for detection in object_detections:

#                 if (
#                     str(
#                         detection.get(
#                             "label",
#                             "",
#                         )
#                     ).upper()
#                     == PHONE_LABEL
#                 ):

#                     continue

#                 draw_object_box(
#                     preview_frame,
#                     detection,
#                     mirrored=False,
#                 )

#             for phone_gate_result in phone_gate_results:

#                 draw_phone_gate_box(
#                     preview_frame,
#                     phone_gate_result,
#                 )

#             draw_pose(
#                 preview_frame,
#                 pose_result,
#             )

#             draw_top_status(
#                 preview_frame,
#                 face_count,
#                 landmark_valid,
#                 gaze_result,
#                 head_result,
#                 pose_result,
#                 posture_result,
#                 object_anomaly_state,
#                 phone_gate_results=phone_gate_results,
#             )

#             draw_anomaly_panel(
#                 preview_frame,
#                 anomaly_results,
#             )

#             draw_audio_status(
#                 preview_frame,
#                 audio_status,
#                 audio_anomaly_result,
#             )

#             current_time = time.time()

#             if current_time - last_log_time >= 1.0:

#                 if face_count == 0:

#                     print("[DETECTION] NO FACE")

#                 elif face_count == 1:

#                     print("[DETECTION] SINGLE FACE")

#                 else:

#                     print("[DETECTION] " f"MULTIPLE FACES: " f"{face_count}")

#                 if landmark_valid:

#                     print("[FACE LANDMARKER] VALID")

#                 else:

#                     print("[FACE LANDMARKER] NOT AVAILABLE")

#                 print(
#                     "[GAZE] "
#                     f"{gaze_result.get('direction', 'UNKNOWN')} "
#                     "| valid="
#                     f"{gaze_result.get('valid', False)} "
#                     "| calibrated="
#                     f"{gaze_result.get('calibrated', False)} "
#                     "| away="
#                     f"{gaze_result.get('away', False)}"
#                 )

#                 print(
#                     "[HEAD] "
#                     f"{head_result.get('direction', 'UNKNOWN')} "
#                     "| yaw="
#                     f"{head_result.get('yaw')} "
#                     "| pitch="
#                     f"{head_result.get('pitch')} "
#                     "| roll="
#                     f"{head_result.get('roll')} "
#                     "| away="
#                     f"{head_result.get('away', False)}"
#                 )

#                 print(
#                     "[POSE] "
#                     f"valid="
#                     f"{posture_result.get('valid', False)} "
#                     "| upper_body="
#                     f"{posture_result.get('upper_body_visible', False)} "
#                     "| lean_left="
#                     f"{posture_result.get('leaning_left', False)} "
#                     "| lean_right="
#                     f"{posture_result.get('leaning_right', False)} "
#                     "| left_arm="
#                     f"{posture_result.get('left_arm_raised', False)} "
#                     "| right_arm="
#                     f"{posture_result.get('right_arm_raised', False)} "
#                     "| unusual_movement="
#                     f"{posture_result.get('unusual_arm_movement', False)}"
#                 )

#                 if object_detections:

#                     for detection in object_detections:

#                         label = str(
#                             detection.get(
#                                 "label",
#                                 "OBJECT",
#                             )
#                         ).upper()

#                         if label == PHONE_LABEL:

#                             source_text = get_phone_detection_source(detection)

#                             matching_gate_result = next(
#                                 (
#                                     item
#                                     for item in phone_gate_results
#                                     if item.get("detection", {}).get("x")
#                                     == detection.get("x")
#                                     and item.get("detection", {}).get("y")
#                                     == detection.get("y")
#                                     and item.get("detection", {}).get("x2")
#                                     == detection.get("x2")
#                                     and item.get("detection", {}).get("y2")
#                                     == detection.get("y2")
#                                 ),
#                                 None,
#                             )

#                             gate_2_confirmed = bool(
#                                 matching_gate_result
#                                 and matching_gate_result.get(
#                                     "gate_2_confirmed",
#                                     False,
#                                 )
#                             )

#                             verification = (
#                                 matching_gate_result.get(
#                                     "verification",
#                                     {},
#                                 )
#                                 if isinstance(
#                                     matching_gate_result,
#                                     dict,
#                                 )
#                                 else {}
#                             )

#                             if not isinstance(
#                                 verification,
#                                 dict,
#                             ):
#                                 verification = {}

#                             try:
#                                 phone_rank = int(
#                                     verification.get(
#                                         "phone_rank",
#                                         1000,
#                                     )
#                                     or 1000
#                                 )
#                             except (
#                                 TypeError,
#                                 ValueError,
#                             ):
#                                 phone_rank = 1000

#                             try:
#                                 phone_probability = float(
#                                     verification.get(
#                                         "phone_probability",
#                                         0.0,
#                                     )
#                                     or 0.0
#                                 )
#                             except (
#                                 TypeError,
#                                 ValueError,
#                             ):
#                                 phone_probability = 0.0

#                             verification_mode = str(
#                                 verification.get(
#                                     "mode",
#                                     "unknown",
#                                 )
#                             )

#                             print(
#                                 "[PHONE] "
#                                 f"gate1={source_text} "
#                                 f"| gate2="
#                                 f"{'CONFIRMED' if gate_2_confirmed else 'REJECTED'} "
#                                 f"| yolo="
#                                 f"{float(detection.get('confidence', 0.0)):.3f} "
#                                 f"| mnet_rank={phone_rank} "
#                                 f"| mnet_probability={phone_probability:.6f} "
#                                 f"| mode={verification_mode} "
#                                 "| box=("
#                                 f"{detection.get('x')},"
#                                 f"{detection.get('y')},"
#                                 f"{detection.get('x2')},"
#                                 f"{detection.get('y2')}"
#                                 ")"
#                             )

#                         else:

#                             print(
#                                 "[OBJECT] "
#                                 f"{detection.get('label', 'OBJECT')} "
#                                 "| confidence="
#                                 f"{float(detection.get('confidence', 0.0)):.3f} "
#                                 "| box=("
#                                 f"{detection.get('x')},"
#                                 f"{detection.get('y')},"
#                                 f"{detection.get('x2')},"
#                                 f"{detection.get('y2')}"
#                                 ")"
#                             )

#                 else:

#                     print("[OBJECT] No monitored objects detected.")

#                 active_microphone = audio_status.get("active_microphone") or {}

#                 print(
#                     "[AUDIO] "
#                     f"mic="
#                     f"{active_microphone.get('name', 'Unavailable')} "
#                     "| available="
#                     f"{audio_status.get('microphone_available', False)} "
#                     "| calibrating="
#                     f"{audio_status.get('calibrating', False)} "
#                     "| voice_active="
#                     f"{audio_status.get('voice_active', False)} "
#                     "| voice_confirmed="
#                     f"{audio_status.get('voice_confirmed', False)} "
#                     "| duration="
#                     f"{float(audio_status.get('voice_duration_seconds', 0.0)):.2f}s "
#                     "| whisper="
#                     f"{audio_status.get('whisper_candidate', False)} "
#                     "| source="
#                     f"{audio_status.get('detection_source')} "
#                     "| dbfs="
#                     f"{float(audio_status.get('dbfs', -100.0)):.1f}"
#                 )

#                 for (
#                     event_type,
#                     result,
#                 ) in anomaly_results.items():

#                     if result.get(
#                         "confirmed",
#                         False,
#                     ):

#                         cooldown_remaining = float(
#                             result.get(
#                                 "cooldown_remaining",
#                                 0.0,
#                             )
#                         )

#                         print(
#                             "[ANOMALY] "
#                             f"{event_type} "
#                             "| confirmed=True "
#                             "| captured="
#                             f"{result.get('captured', False)} "
#                             "| cooldown_remaining="
#                             f"{cooldown_remaining:.1f}s"
#                         )

#                 last_log_time = current_time

#             cv2.imshow(
#                 WINDOW_NAME,
#                 preview_frame,
#             )

#             key = cv2.waitKey(1) & 0xFF

#             if key in (
#                 ord("q"),
#                 ord("Q"),
#             ):

#                 print("[TEST] Q pressed.")

#                 break

#     except KeyboardInterrupt:

#         print()

#         print("[TEST] Keyboard interrupt.")

#     except Exception as error:

#         print()

#         print(
#             "[TEST] Fatal error:",
#             error,
#         )

#     finally:

#         print()

#         print("[TEST] Cleaning up...")

#         if audio_monitor is not None:

#             try:

#                 audio_monitor.close()

#             except Exception as error:

#                 print(
#                     "[AUDIO] Cleanup error:",
#                     error,
#                 )

#         if anomaly_manager is not None:

#             try:

#                 anomaly_manager.close()

#             except Exception as error:

#                 print(
#                     "[ANOMALY] Cleanup error:",
#                     error,
#                 )

#         if evidence_store is not None:

#             try:

#                 evidence_store.close()

#             except Exception as error:

#                 print(
#                     "[EVIDENCE] Cleanup error:",
#                     error,
#                 )

#         if posture_monitor is not None:

#             try:

#                 posture_monitor.reset()

#             except Exception as error:

#                 print(
#                     "[POSTURE] Cleanup error:",
#                     error,
#                 )

#         if camera is not None:

#             try:

#                 camera.release()

#             except Exception as error:

#                 print(
#                     "[CAMERA] Cleanup error:",
#                     error,
#                 )

#         if phone_verifier is not None:

#             try:

#                 phone_verifier.close()

#             except Exception as error:

#                 print(
#                     "[PHONE GATE 2] Cleanup error:",
#                     error,
#                 )

#         if object_detector is not None:

#             try:

#                 object_detector.close()

#             except Exception as error:

#                 print(
#                     "[PHONE GATE 1] Cleanup error:",
#                     error,
#                 )

#         if pose_landmarker is not None:

#             try:

#                 pose_landmarker.close()

#             except Exception as error:

#                 print(
#                     "[POSE] Cleanup error:",
#                     error,
#                 )

#         if gaze_tracker is not None:

#             try:

#                 gaze_tracker.close()

#             except Exception as error:

#                 print(
#                     "[GAZE] Cleanup error:",
#                     error,
#                 )

#         if head_tracker is not None:

#             try:

#                 head_tracker.close()

#             except Exception as error:

#                 print(
#                     "[HEAD] Cleanup error:",
#                     error,
#                 )

#         if face_landmarker is not None:

#             try:

#                 face_landmarker.close()

#             except Exception as error:

#                 print(
#                     "[FACE LANDMARKER] Cleanup error:",
#                     error,
#                 )

#         if face_detector is not None:

#             try:

#                 face_detector.close()

#             except Exception as error:

#                 print(
#                     "[MEDIAPIPE FACE DETECTOR] Cleanup error:",
#                     error,
#                 )

#         try:

#             cv2.destroyAllWindows()

#         except Exception:

#             pass

#         print("[TEST] Finished.")


# if __name__ == "__main__":

#     main()


import os
import hashlib
import sys
import threading
from pathlib import Path
import queue
import time
from datetime import datetime, timezone

import cv2

# Locate the source project regardless of the working directory.
PROJECT_ROOT = next(
    (
        root
        for root in (
            Path(__file__).resolve().parent,
            *Path(__file__).resolve().parents,
            Path.cwd(),
        )
        if (root / "src" / "config.py").is_file() or (root / "src" / "config").is_dir()
    ),
    Path.cwd(),
)
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Match production: settings must be initialized before detector imports.
from src.config import initialize_runtime_settings

initialize_runtime_settings()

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

CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

WINDOW_NAME = "Skolariq Proctoring - Production Engine Preview Test V3"


# Voice detection tuning for test_v3.
# Human speech starts a logical incident, but speech by itself is NOT immediately
# a violation. Only cumulative HUMAN-SPEECH time counts toward the threshold.
# Short pauses are excluded from the speech total and preserve the same incident.
# The incident ends only after 5 continuous seconds without human speech.
VOICE_TRIGGER_SECONDS = 1.5
VOICE_SMOOTHING_WINDOW_SECONDS = 0.06
VOICE_DETECTOR_SILENCE_RESET_SECONDS = 5.0
# Kept for backward compatibility with existing status/metadata consumers.
VOICE_SHORT_GAP_GRACE_SECONDS = 5.0
VOICE_INCIDENT_END_SILENCE_SECONDS = 5.0
VOICE_EVIDENCE_PRE_ROLL_SECONDS = 0.75

ANOMALY_ORDER = [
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
    "VOICE_DETECTED",
]


class NoEvidenceStore:
    """
    EvidenceStore-compatible test double.

    It deliberately writes NOTHING to disk. Frames and audio buffers are not
    copied or persisted. A tiny metadata-only marker is returned so the real
    AnomalyManager keeps its normal confirmed/cooldown/capture-once behavior
    and the preview UI can still show a violation immediately.
    """

    def __init__(
        self,
        student_id=None,
        exam_id=None,
        schedule_id=None,
        session_id=None,
        *args,
        **kwargs,
    ):
        self.student_id = student_id
        self.exam_id = exam_id
        self.schedule_id = schedule_id
        self.session_id = session_id
        self.closed = False

    def _build_marker(
        self,
        event_type,
        evidence_type,
        metadata=None,
    ):
        captured_at = datetime.now(timezone.utc).isoformat()

        return {
            "event_type": str(event_type or "").upper().strip(),
            "evidence_type": evidence_type,
            "file_path": None,
            "image_path": None,
            "audio_path": None,
            "metadata_path": None,
            "client_captured_at": captured_at,
            "metadata": dict(metadata or {}),
            "event": {
                "event_type": str(event_type or "").upper().strip(),
                "captured_at": captured_at,
                "evidence_disabled": True,
            },
            "evidence_disabled": True,
        }

    def capture(
        self,
        frame,
        event_type,
        metadata=None,
        *args,
        **kwargs,
    ):
        # Intentionally do not copy, encode, save, or retain `frame`.
        return self._build_marker(
            event_type=event_type,
            evidence_type="image",
            metadata=metadata,
        )

    def capture_audio(
        self,
        pcm,
        sample_rate,
        channels=1,
        sample_width=2,
        event_type="VOICE_DETECTED",
        metadata=None,
        *args,
        **kwargs,
    ):
        # Intentionally do not copy, encode, save, or retain `pcm`.
        return self._build_marker(
            event_type=event_type,
            evidence_type="audio",
            metadata=metadata,
        )

    def update_context(self, *args, **kwargs):
        for key in ("student_id", "exam_id", "schedule_id", "session_id"):
            if key in kwargs:
                setattr(self, key, kwargs[key])

    def close(self):
        self.closed = True
        return True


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

    model_paths = {
        key: (PROJECT_ROOT / relative).resolve()
        for key, relative in REQUIRED_PRODUCTION_MODEL_FILES.items()
    }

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


def open_camera():

    if os.name == "nt":

        camera = cv2.VideoCapture(
            CAMERA_INDEX,
            cv2.CAP_DSHOW,
        )

    else:

        camera = cv2.VideoCapture(CAMERA_INDEX)

    if not camera.isOpened():

        raise RuntimeError(f"Unable to open camera index {CAMERA_INDEX}.")

    camera.set(
        cv2.CAP_PROP_FRAME_WIDTH,
        CAMERA_WIDTH,
    )

    camera.set(
        cv2.CAP_PROP_FRAME_HEIGHT,
        CAMERA_HEIGHT,
    )

    success, frame = camera.read()

    if not success or frame is None:

        camera.release()

        raise RuntimeError("Camera opened but failed to provide a valid frame.")

    return camera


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

            phone_detections.append(detection)

        elif label == "BOOK":

            book_detections.append(detection)

        elif label == "PERSON":

            person_detections.append(detection)

    return {
        "phone_detected": bool(phone_detections),
        "book_detected": bool(book_detections),
        "extra_person_detected": (len(person_detections) > 1),
        "phone_detections": phone_detections,
        "book_detections": book_detections,
        "person_detections": person_detections,
    }


def draw_face_box(
    frame,
    face,
    mirrored=False,
):

    coordinates = get_face_coordinates(face)

    if coordinates is None:

        return None

    x = coordinates["x"]

    y = coordinates["y"]

    width = coordinates["width"]

    height = coordinates["height"]

    frame_width = frame.shape[1]

    frame_height = frame.shape[0]

    if mirrored:

        x = frame_width - (x + width)

    x1 = max(
        0,
        x,
    )

    y1 = max(
        0,
        y,
    )

    x2 = min(
        frame_width - 1,
        x + width,
    )

    y2 = min(
        frame_height - 1,
        y + height,
    )

    if x2 <= x1 or y2 <= y1:

        return None

    cv2.rectangle(
        frame,
        (
            x1,
            y1,
        ),
        (
            x2,
            y2,
        ),
        (
            0,
            255,
            0,
        ),
        2,
    )

    return {
        "x": x1,
        "y": y1,
        "x2": x2,
        "y2": y2,
    }


def draw_object_box(
    frame,
    detection,
    mirrored=False,
):

    if not isinstance(
        detection,
        dict,
    ):

        return

    try:

        x1 = int(detection["x"])

        y1 = int(detection["y"])

        x2 = int(detection["x2"])

        y2 = int(detection["y2"])

        label = str(
            detection.get(
                "label",
                "OBJECT",
            )
        )

        confidence = float(
            detection.get(
                "confidence",
                0.0,
            )
        )

    except (
        KeyError,
        TypeError,
        ValueError,
    ):

        return

    if mirrored:

        frame_width = frame.shape[1]

        old_x1 = x1
        old_x2 = x2

        x1 = frame_width - old_x2

        x2 = frame_width - old_x1

    x1 = max(
        0,
        min(
            frame.shape[1] - 1,
            x1,
        ),
    )

    x2 = max(
        0,
        min(
            frame.shape[1] - 1,
            x2,
        ),
    )

    y1 = max(
        0,
        min(
            frame.shape[0] - 1,
            y1,
        ),
    )

    y2 = max(
        0,
        min(
            frame.shape[0] - 1,
            y2,
        ),
    )

    if x2 <= x1 or y2 <= y1:

        return

    cv2.rectangle(
        frame,
        (
            x1,
            y1,
        ),
        (
            x2,
            y2,
        ),
        (
            0,
            165,
            255,
        ),
        2,
    )

    cv2.putText(
        frame,
        (f"{label} " f"{confidence:.2f}"),
        (
            x1,
            max(
                18,
                y1 - 6,
            ),
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (
            0,
            165,
            255,
        ),
        2,
        cv2.LINE_AA,
    )


def get_preview_point(
    landmark,
    width,
    height,
    minimum_visibility=0.50,
):

    if landmark is None:

        return None

    if (
        getattr(
            landmark,
            "visibility",
            0.0,
        )
        < minimum_visibility
    ):

        return None

    raw_x = int(landmark.x * width)

    raw_y = int(landmark.y * height)

    return (
        raw_x,
        raw_y,
    )


def draw_pose(
    frame,
    pose_result,
):

    if not pose_result.get(
        "valid",
        False,
    ):

        return

    landmarks = pose_result.get("landmarks")

    if landmarks is None or len(landmarks) < 17:

        return

    height, width = frame.shape[:2]

    indexes = [
        11,
        12,
        13,
        14,
        15,
        16,
    ]

    points = {}

    for index in indexes:

        point = get_preview_point(
            landmarks[index],
            width,
            height,
        )

        points[index] = point

        if point is not None:

            cv2.circle(
                frame,
                point,
                5,
                (
                    255,
                    0,
                    255,
                ),
                -1,
            )

    connections = [
        (
            11,
            12,
        ),
        (
            11,
            13,
        ),
        (
            13,
            15,
        ),
        (
            12,
            14,
        ),
        (
            14,
            16,
        ),
    ]

    for (
        start,
        end,
    ) in connections:

        start_point = points.get(start)

        end_point = points.get(end)

        if start_point is not None and end_point is not None:

            cv2.line(
                frame,
                start_point,
                end_point,
                (
                    255,
                    0,
                    255,
                ),
                2,
            )


def draw_anomaly_panel(
    frame,
    results,
):

    panel_height = min(
        40 + (len(ANOMALY_ORDER) * 22),
        frame.shape[0] - 5,
    )

    x1 = frame.shape[1] - 335

    y1 = 5

    x2 = frame.shape[1] - 5

    y2 = y1 + panel_height

    overlay = frame.copy()

    cv2.rectangle(
        overlay,
        (
            x1,
            y1,
        ),
        (
            x2,
            y2,
        ),
        (
            0,
            0,
            0,
        ),
        -1,
    )

    cv2.addWeighted(
        overlay,
        0.72,
        frame,
        0.28,
        0,
        frame,
    )

    cv2.putText(
        frame,
        "ANOMALY STATUS",
        (
            x1 + 10,
            y1 + 22,
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.50,
        (
            255,
            255,
            255,
        ),
        2,
        cv2.LINE_AA,
    )

    y = y1 + 45

    for event_type in ANOMALY_ORDER:

        result = results.get(
            event_type,
            {},
        )

        confirmed = bool(
            result.get(
                "confirmed",
                False,
            )
        )

        active = bool(
            result.get(
                "active",
                False,
            )
        )

        captured = bool(
            result.get(
                "captured",
                False,
            )
        )

        if captured:

            status = "VIOLATION"

            text_color = (
                0,
                0,
                255,
            )

        elif confirmed:

            status = "CONFIRMED"

            text_color = (
                0,
                165,
                255,
            )

        elif active:

            status = "ACTIVE"

            text_color = (
                0,
                255,
                255,
            )

        else:

            status = "NORMAL"

            text_color = (
                0,
                255,
                0,
            )

        cv2.putText(
            frame,
            (f"{event_type.replace('_', ' ')}: " f"{status}"),
            (
                x1 + 10,
                y,
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            text_color,
            1,
            cv2.LINE_AA,
        )

        y += 22

        if y >= frame.shape[0] - 8:

            break


def draw_top_status(
    frame,
    face_count,
    landmark_valid,
    gaze_result,
    head_result,
    pose_result,
    posture_result,
    object_anomalies,
    phone_gate_results=None,
):

    cv2.rectangle(
        frame,
        (
            0,
            0,
        ),
        (
            335,
            186,
        ),
        (
            0,
            0,
            0,
        ),
        -1,
    )

    if face_count == 0:

        face_text = "NO FACE"

    elif face_count == 1:

        face_text = "SINGLE FACE"

    else:

        face_text = f"MULTIPLE FACES " f"({face_count})"

    phone_gate_text = "Object model: YOLOv8n (direct detection)"

    rows = [
        (
            f"Face: {face_text}",
            22,
            0.45,
        ),
        (
            "Landmarks: " f"{'VALID' if landmark_valid else 'NOT AVAILABLE'}",
            44,
            0.40,
        ),
        (
            "Gaze: "
            f"{gaze_result.get('direction', 'UNKNOWN')} "
            "| away="
            f"{gaze_result.get('away', False)}",
            66,
            0.38,
        ),
        (
            "Head: "
            f"{head_result.get('direction', 'UNKNOWN')} "
            "| away="
            f"{head_result.get('away', False)}",
            88,
            0.38,
        ),
        (
            "Pose: "
            f"{'VALID' if pose_result.get('valid', False) else 'INVALID'} "
            "| upper_body="
            f"{posture_result.get('upper_body_visible', False)}",
            110,
            0.36,
        ),
        (
            "Arms: "
            f"L={posture_result.get('left_arm_raised', False)} "
            f"R={posture_result.get('right_arm_raised', False)} "
            f"Move={posture_result.get('unusual_arm_movement', False)}",
            132,
            0.34,
        ),
        (
            "Objects: "
            f"P={len(object_anomalies['person_detections'])} "
            f"Phone={object_anomalies['phone_detected']} "
            f"Book={object_anomalies['book_detected']}",
            154,
            0.31,
        ),
        (
            phone_gate_text,
            176,
            0.29,
        ),
    ]

    for (
        text,
        y,
        scale,
    ) in rows:

        cv2.putText(
            frame,
            text,
            (
                10,
                y,
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            (
                255,
                255,
                255,
            ),
            1,
            cv2.LINE_AA,
        )


def draw_audio_status(
    frame,
    audio_status,
    voice_anomaly_result,
):
    panel_width = min(
        300,
        frame.shape[1] - 10,
    )
    panel_height = 138
    x1 = 5
    y1 = max(
        170,
        frame.shape[0] - panel_height - 5,
    )
    x2 = x1 + panel_width
    y2 = min(
        frame.shape[0] - 5,
        y1 + panel_height,
    )

    overlay = frame.copy()
    cv2.rectangle(
        overlay,
        (x1, y1),
        (x2, y2),
        (0, 0, 0),
        -1,
    )
    cv2.addWeighted(
        overlay,
        0.72,
        frame,
        0.28,
        0,
        frame,
    )

    if not isinstance(audio_status, dict):
        audio_status = {}
    if not isinstance(voice_anomaly_result, dict):
        voice_anomaly_result = {}

    active_microphone = audio_status.get("active_microphone")
    microphone_name = (
        active_microphone.get("name") if isinstance(active_microphone, dict) else None
    )
    if not microphone_name:
        microphone_name = "Unavailable"
    microphone_name = str(microphone_name)
    if len(microphone_name) > 34:
        microphone_name = microphone_name[:31] + "..."

    microphone_available = bool(audio_status.get("microphone_available", False))
    calibrating = bool(audio_status.get("calibrating", False))
    voice_active = bool(audio_status.get("voice_active", False))
    voice_confirmed = bool(audio_status.get("voice_confirmed", False))

    voice_duration = float(audio_status.get("voice_duration_seconds", 0.0) or 0.0)
    cumulative_voice_duration = float(
        audio_status.get(
            "cumulative_voice_duration_seconds",
            voice_duration,
        )
        or 0.0
    )

    whisper_candidate = bool(audio_status.get("whisper_candidate", False))
    detection_source = audio_status.get("detection_source") or "-"
    dbfs = float(audio_status.get("dbfs", -100.0) or -100.0)
    noise_floor = float(audio_status.get("noise_floor_dbfs", -60.0) or -60.0)

    evidence_captured = bool(voice_anomaly_result.get("captured", False))
    incident_active = bool(
        audio_status.get("incident_active", False)
        or voice_anomaly_result.get("_voice_incident_active", False)
    )
    incident_confirmed = bool(
        voice_anomaly_result.get("confirmed", False) or voice_confirmed
    )
    incident_silence = float(
        audio_status.get(
            "silence_duration_seconds",
            voice_anomaly_result.get("silence_duration_seconds", 0.0),
        )
        or 0.0
    )

    required_voice_duration = float(
        audio_status.get(
            "required_voice_duration_seconds",
            VOICE_TRIGGER_SECONDS,
        )
        or VOICE_TRIGGER_SECONDS
    )

    if calibrating:
        voice_text = "CALIBRATING"
        voice_color = (0, 255, 255)
    elif incident_active and incident_confirmed:
        voice_text = "VIOLATION / HOLD" if incident_silence > 0.0 else "VIOLATION"
        voice_color = (0, 0, 255)
    elif incident_active:
        # Human speech has been detected, but cumulative speech has NOT yet
        # crossed the anomaly threshold. This is tracking, not a violation.
        voice_text = "TRACKING / HOLD" if incident_silence > 0.0 else "TRACKING"
        voice_color = (0, 255, 255)
    elif evidence_captured:
        voice_text = "VIOLATION"
        voice_color = (0, 0, 255)
    elif voice_active:
        voice_text = "SPEECH"
        voice_color = (0, 255, 255)
    else:
        voice_text = "QUIET"
        voice_color = (0, 255, 0)

    microphone_color = (0, 255, 0) if microphone_available else (0, 0, 255)

    if incident_active:
        progress_text = (
            f"Speech: {cumulative_voice_duration:.2f}/{required_voice_duration:.2f}s "
            f"| gap={incident_silence:.2f}s"
        )
    else:
        progress_text = (
            f"Speech: {cumulative_voice_duration:.2f}/{required_voice_duration:.2f}s"
        )

    rows = [
        ("AUDIO STATUS", y1 + 20, 0.46, (255, 255, 255), 2),
        (f"Mic: {microphone_name}", y1 + 42, 0.32, microphone_color, 1),
        (f"Voice: {voice_text}", y1 + 64, 0.36, voice_color, 1),
        (progress_text, y1 + 86, 0.31, (255, 255, 255), 1),
        (
            f"Source: {detection_source} | whisper={whisper_candidate}",
            y1 + 108,
            0.31,
            (255, 255, 255),
            1,
        ),
        (
            f"Level: {dbfs:.1f} dBFS | noise={noise_floor:.1f}",
            y1 + 130,
            0.30,
            (255, 255, 255),
            1,
        ),
    ]

    for text, y, scale, color, thickness in rows:
        cv2.putText(
            frame,
            text,
            (x1 + 10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            color,
            thickness,
            cv2.LINE_AA,
        )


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


def _process_production_audio_events(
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
                    "| preview marker only; no evidence saved."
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


def configure_voice_anomaly_for_test(anomaly_manager):
    return configure_voice_anomaly_for_production(anomaly_manager)


def process_audio_events(
    audio_event_queue,
    anomaly_manager,
    current_result,
    anomaly_manager_lock=None,
    force_finalize=False,
):
    result, _ = _process_production_audio_events(
        audio_event_queue=audio_event_queue,
        anomaly_manager=anomaly_manager,
        current_result=current_result,
        anomaly_manager_lock=anomaly_manager_lock,
        voice_incident_recorder=None,
        evidence_store=None,
        force_finalize=force_finalize,
        finalize_reason="PREVIEW_STOP" if force_finalize else None,
    )
    return result


def print_instructions():

    print()

    print("=" * 80)

    print("SKOLARIQ PRODUCTION PROCTORING ENGINE PREVIEW TEST V3")

    print("=" * 80)

    print()

    print(
        "This test uses the same camera, microphone, "
        "detectors and anomaly manager intended for the native "
        "proctor application. Evidence files are NOT saved in test_v3."
    )

    print()

    print(
        "Kiosk, keyboard lockdown, authentication, REST "
        "submission and Socket.IO transport are omitted."
    )

    print()

    print("Q / Esc : Quit")

    print()

    print("FACE")

    print("  No face              -> NO_FACE")

    print("  Second face          -> MULTIPLE_FACES (MediaPipe Face Detector)")

    print("  Second person        -> EXTRA_PERSON (YOLO)")

    print()

    print("GAZE")

    print("  Look away            -> GAZE_AWAY")

    print()

    print("HEAD")

    print("  Turn head away       -> HEAD_AWAY")

    print()

    print("OBJECTS")

    print("  Show phone           -> YOLO direct detection -> PHONE_DETECTED")

    print("  Show book            -> BOOK_DETECTED")

    print("  Second person        -> EXTRA_PERSON")

    print()

    print("POSTURE")

    print("  Lean LEFT            -> BODY_LEAN_LEFT")

    print("  Lean RIGHT           -> BODY_LEAN_RIGHT")

    print("  Raise LEFT arm       -> LEFT_ARM_RAISED")

    print("  Raise RIGHT arm      -> RIGHT_ARM_RAISED")

    print("  Move arms rapidly    -> UNUSUAL_ARM_MOVEMENT")

    print("  Upper body hidden    -> UPPER_BODY_NOT_VISIBLE")

    print()

    print("AUDIO")

    print("  Valid human speech   -> starts TRACKING; not a violation yet")

    print(
        f"  Cumulative speech    -> VOICE_DETECTED only after {VOICE_TRIGGER_SECONDS:.1f} sec"
    )

    print("  Quiet whisper        -> whisper-sensitive human-speech tracking")

    print("  Pauses under 5 sec   -> same incident; pause time is NOT counted")

    print("  5 sec full silence   -> current voice incident ends")

    print()

    print("=" * 80)

    print()


def main():

    camera = None

    face_detector = None

    face_landmarker = None

    gaze_tracker = None

    head_tracker = None

    pose_landmarker = None

    posture_monitor = None

    object_detector = None

    evidence_store = None

    anomaly_manager = None

    audio_device_manager = None

    voice_activity_detector = None

    audio_monitor = None

    audio_event_queue = queue.Queue()

    audio_anomaly_result = empty_voice_anomaly_result()
    audio_state = {"result": audio_anomaly_result}
    audio_stop = threading.Event()
    audio_thread = None
    anomaly_lock = threading.RLock()

    try:

        print_instructions()
        valid, model_paths, invalid = validate_required_production_models()
        if not valid:
            raise RuntimeError(f"Production model validation failed: {invalid}")

        print("[TEST] Performing mandatory camera and microphone check...")

        print("[CAMERA] Starting camera...")

        camera = open_camera()

        print("[CAMERA] Camera opened successfully.")

        print("[MICROPHONE] Discovering microphone devices...")

        audio_device_manager = AudioDeviceManager()

        microphone_selection = audio_device_manager.select_default_microphone()

        if not microphone_selection.get("success"):

            raise RuntimeError(
                "No valid physical microphone could be selected. "
                f"Reason: "
                f"{microphone_selection.get('reason', 'UNKNOWN')}"
            )

        selected_microphone = microphone_selection["device"]

        print(
            "[MICROPHONE] Selected and validated: "
            f"{selected_microphone.get('name')} "
            f"| index="
            f"{selected_microphone.get('index')} "
            f"| sample_rate="
            f"{selected_microphone.get('sample_rate')}"
        )

        print("[VOICE] Initializing voice activity detector...")

        voice_activity_detector = VoiceActivityDetector(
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

        print("[VOICE] Voice activity detector initialized.")

        print("[MEDIAPIPE FACE DETECTOR] Loading face detector...")

        face_detector = MediaPipeFaceDetector(model_path=model_paths["face_detector"])

        print("[MEDIAPIPE FACE DETECTOR] Face detector loaded successfully.")

        print("[FACE LANDMARKER] Loading MediaPipe Face Landmarker...")

        face_landmarker = FaceLandmarker(model_path=model_paths["face_landmarker"])

        print("[FACE LANDMARKER] MediaPipe model loaded successfully.")

        print("[GAZE] Initializing gaze tracker...")

        gaze_tracker = GazeTracker()

        print("[GAZE] Gaze tracker initialized.")

        print("[HEAD] Initializing head tracker...")

        head_tracker = HeadTracker()

        print("[HEAD] Head tracker initialized.")

        print("[POSE] Loading MediaPipe Pose Landmarker...")

        pose_landmarker = PoseLandmarker(model_path=model_paths["pose_landmarker"])

        print("[POSE] Pose Landmarker loaded successfully.")

        print("[POSTURE] Initializing posture monitor...")

        posture_monitor = PostureMonitor()

        print("[POSTURE] Posture monitor initialized.")

        print("[YOLO26] Loading YOLO phone/object detector...")

        object_detector = YOLO26ObjectDetector(
            model_path=model_paths["object_detector"]
        )

        print("[YOLO26] Object detector loaded successfully.")

        print("[EVIDENCE] Evidence file saving is DISABLED for test_v3.")

        evidence_store = NoEvidenceStore(
            student_id="local_test",
            exam_id="local_test",
            schedule_id="local_test",
            session_id="local_test",
        )

        print("[EVIDENCE] No-write evidence adapter initialized.")

        print("[ANOMALY] Initializing anomaly manager...")

        anomaly_manager = AnomalyManager(evidence_store=evidence_store)

        configure_voice_anomaly_for_test(anomaly_manager)

        print("[ANOMALY] Anomaly manager initialized.")

        print("[AUDIO] Starting audio monitor...")

        audio_monitor = AudioMonitor(
            device_manager=audio_device_manager,
            voice_detector=voice_activity_detector,
            event_callback=audio_event_queue.put,
            device_poll_interval=2.0,
            evidence_buffer_seconds=8.0,
            reconnect_interval=2.0,
        )

        if not audio_monitor.start():

            raise RuntimeError("Unable to start audio monitor.")

        print("[AUDIO] Audio monitor started successfully.")

        def audio_worker():
            try:
                while not audio_stop.is_set():
                    audio_state["result"] = process_audio_events(
                        audio_event_queue,
                        anomaly_manager,
                        audio_state["result"],
                        anomaly_lock,
                    )
                    audio_stop.wait(0.01)
            except Exception as error:
                print("[AUDIO] Preview worker failed:", error)
                audio_stop.set()
            finally:
                audio_state["result"] = process_audio_events(
                    audio_event_queue,
                    anomaly_manager,
                    audio_state["result"],
                    anomaly_lock,
                    True,
                )

        audio_thread = threading.Thread(
            target=audio_worker, name="PreviewAudio", daemon=True
        )
        audio_thread.start()

        print()

        print(
            "[TEST] Production detection models initialized in no-evidence preview mode."
        )

        print("[TEST] Starting full detection loop with camera preview.")

        print()

        cv2.namedWindow(
            WINDOW_NAME,
            cv2.WINDOW_NORMAL,
        )

        cv2.resizeWindow(
            WINDOW_NAME,
            1100,
            720,
        )

        frame_count = 0

        last_log_time = 0.0

        while not audio_stop.is_set():

            success, frame = camera.read()

            if not success or frame is None:

                print("[CAMERA] Failed to read frame.")

                if cv2.waitKey(50) & 0xFF in (27, ord("q"), ord("Q")):
                    break
                try:
                    if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                        break
                except cv2.error:
                    break
                continue

            frame_count += 1

            try:
                faces = face_detector.detect(frame)

                if faces is None:
                    faces = []

            except Exception as error:
                print(
                    "[MEDIAPIPE FACE DETECTOR] Detection error:",
                    error,
                )

                faces = []

            face_count = len(faces)

            try:
                landmark_result = face_landmarker.process(frame)

            except Exception as error:
                print(
                    "[FACE LANDMARKER] Processing error:",
                    error,
                )

                landmark_result = {
                    "valid": False,
                    "landmarks": None,
                    "face_count": 0,
                }

            landmark_valid = bool(
                landmark_result.get(
                    "valid",
                    False,
                )
            )

            landmarks = landmark_result.get("landmarks") if landmark_result else None

            # Keep production face-count behavior aligned with test_v2.
            # NO_FACE and MULTIPLE_FACES come from the MediaPipe face detector only.
            # Face Landmarker remains responsible for landmarks/gaze/head tracking.
            face_presence = {
                "decision": (
                    "NO_FACE"
                    if face_count == 0
                    else ("MULTIPLE_FACES" if face_count > 1 else "SINGLE_FACE")
                ),
                "no_face": (face_count == 0),
                "face_count": face_count,
                "landmark_valid": landmark_valid,
                "landmark_face_count": (
                    landmark_result.get("face_count", 0)
                    if isinstance(
                        landmark_result,
                        dict,
                    )
                    else 0
                ),
                "mediapipe_face_present": (face_count > 0),
            }

            no_face_detected = face_count == 0

            if landmarks is not None and landmark_valid:
                try:
                    gaze_result = gaze_tracker.process(
                        landmarks,
                        frame.shape,
                    )

                except Exception as error:
                    print(
                        "[GAZE] Processing error:",
                        error,
                    )

                    gaze_result = {
                        "direction": "UNKNOWN",
                        "valid": False,
                        "calibrated": False,
                        "away": False,
                        "away_duration": 0.0,
                    }

            else:
                gaze_result = {
                    "direction": "UNKNOWN",
                    "valid": False,
                    "calibrated": getattr(
                        gaze_tracker,
                        "calibrated",
                        False,
                    ),
                    "away": False,
                    "away_duration": 0.0,
                }

            if landmarks is not None and landmark_valid:
                try:
                    head_result = head_tracker.process(
                        landmarks,
                        frame.shape,
                    )

                except Exception as error:
                    print(
                        "[HEAD] Processing error:",
                        error,
                    )

                    head_result = {
                        "direction": "UNKNOWN",
                        "valid": False,
                        "yaw": None,
                        "pitch": None,
                        "roll": None,
                        "away": False,
                        "away_duration": 0.0,
                    }

            else:
                head_result = {
                    "direction": "UNKNOWN",
                    "valid": False,
                    "yaw": None,
                    "pitch": None,
                    "roll": None,
                    "away": False,
                    "away_duration": 0.0,
                }

            try:
                pose_result = pose_landmarker.process(frame)

            except Exception as error:
                print(
                    "[POSE] Processing error:",
                    error,
                )

                pose_result = {
                    "valid": False,
                    "pose_count": 0,
                    "landmarks": None,
                    "world_landmarks": None,
                }

            try:
                posture_result = posture_monitor.process(
                    pose_result,
                    frame.shape,
                )

            except Exception as error:
                print(
                    "[POSTURE] Processing error:",
                    error,
                )

                posture_result = {
                    "valid": False,
                    "upper_body_visible": False,
                    "leaning_left": False,
                    "leaning_right": False,
                    "left_arm_raised": False,
                    "right_arm_raised": False,
                    "unusual_arm_movement": False,
                    "left_arm_movement": 0.0,
                    "right_arm_movement": 0.0,
                }

            try:
                object_detections = object_detector.detect(frame)

                if object_detections is None:
                    object_detections = []

            except Exception as error:
                print(
                    "[YOLO26] Detection error:",
                    error,
                )

                object_detections = []

            object_anomalies = get_object_anomalies(object_detections)

            # Build lightweight, event-specific evidence regions once per frame.
            # The AnomalyManager draws only the regions belonging to the violation
            # that is actually being captured, so saved evidence stays clean and
            # does not contain unrelated detector boxes.
            face_evidence_regions = []

            for face in faces:
                coordinates = get_face_coordinates(face)

                if not isinstance(coordinates, dict):
                    continue

                try:
                    face_x = int(coordinates.get("x"))
                    face_y = int(coordinates.get("y"))
                    face_width = int(coordinates.get("width"))
                    face_height = int(coordinates.get("height"))
                except (TypeError, ValueError):
                    continue

                if face_width <= 0 or face_height <= 0:
                    continue

                face_evidence_regions.append(
                    {
                        "x": face_x,
                        "y": face_y,
                        "width": face_width,
                        "height": face_height,
                        "evidence_label": "FACE",
                    }
                )

            phone_evidence_regions = [
                dict(detection)
                for detection in object_anomalies.get(
                    "phone_detections",
                    [],
                )
                if isinstance(detection, dict)
            ]

            book_evidence_regions = [
                dict(detection)
                for detection in object_anomalies.get(
                    "book_detections",
                    [],
                )
                if isinstance(detection, dict)
            ]

            person_evidence_regions = [
                dict(detection)
                for detection in object_anomalies.get(
                    "person_detections",
                    [],
                )
                if isinstance(detection, dict)
            ]

            evidence_regions = {
                "PHONE_DETECTED": phone_evidence_regions,
                "BOOK_DETECTED": book_evidence_regions,
                "MULTIPLE_FACES": face_evidence_regions,
                "EXTRA_PERSON": person_evidence_regions,
            }

            anomaly_metadata = {
                "frame_number": frame_count,
                "face_count": face_count,
                "landmark_valid": landmark_valid,
                "faces": face_evidence_regions,
                "face_presence": {
                    "decision": face_presence.get(
                        "decision",
                        "UNKNOWN",
                    ),
                    "no_face": no_face_detected,
                    "face_count": face_count,
                    "mediapipe_face_present": (face_count > 0),
                    "landmark_valid": landmark_valid,
                    "landmark_face_count": face_presence.get(
                        "landmark_face_count",
                        0,
                    ),
                },
                "gaze": {
                    "direction": gaze_result.get(
                        "direction",
                        "UNKNOWN",
                    ),
                    "valid": gaze_result.get(
                        "valid",
                        False,
                    ),
                    "calibrated": gaze_result.get(
                        "calibrated",
                        False,
                    ),
                    "away": gaze_result.get(
                        "away",
                        False,
                    ),
                    "away_duration": gaze_result.get(
                        "away_duration",
                        0.0,
                    ),
                },
                "head": {
                    "direction": head_result.get(
                        "direction",
                        "UNKNOWN",
                    ),
                    "valid": head_result.get(
                        "valid",
                        False,
                    ),
                    "yaw": head_result.get("yaw"),
                    "pitch": head_result.get("pitch"),
                    "roll": head_result.get("roll"),
                    "away": head_result.get(
                        "away",
                        False,
                    ),
                    "away_duration": head_result.get(
                        "away_duration",
                        0.0,
                    ),
                },
                "pose": {
                    "valid": posture_result.get(
                        "valid",
                        False,
                    ),
                    "pose_count": pose_result.get(
                        "pose_count",
                        0,
                    ),
                    "upper_body_visible": posture_result.get(
                        "upper_body_visible",
                        False,
                    ),
                    "leaning_left": posture_result.get(
                        "leaning_left",
                        False,
                    ),
                    "leaning_right": posture_result.get(
                        "leaning_right",
                        False,
                    ),
                    "left_arm_raised": posture_result.get(
                        "left_arm_raised",
                        False,
                    ),
                    "right_arm_raised": posture_result.get(
                        "right_arm_raised",
                        False,
                    ),
                    "unusual_arm_movement": posture_result.get(
                        "unusual_arm_movement",
                        False,
                    ),
                    "left_arm_movement": posture_result.get(
                        "left_arm_movement",
                        0.0,
                    ),
                    "right_arm_movement": posture_result.get(
                        "right_arm_movement",
                        0.0,
                    ),
                    "shoulder_center_x": posture_result.get("shoulder_center_x"),
                    "shoulder_width": posture_result.get("shoulder_width"),
                },
                "objects": object_detections,
            }

            with anomaly_lock:
                anomaly_results = anomaly_manager.update_many(
                    anomalies={
                        "NO_FACE": no_face_detected,
                        "MULTIPLE_FACES": (face_count > 1),
                        "GAZE_AWAY": bool(
                            gaze_result.get(
                                "away",
                                False,
                            )
                        ),
                        "HEAD_AWAY": bool(
                            head_result.get(
                                "away",
                                False,
                            )
                        ),
                        "PHONE_DETECTED": object_anomalies["phone_detected"],
                        "BOOK_DETECTED": object_anomalies["book_detected"],
                        "EXTRA_PERSON": object_anomalies["extra_person_detected"],
                        "BODY_LEAN_LEFT": bool(
                            posture_result.get(
                                "leaning_left",
                                False,
                            )
                        ),
                        "BODY_LEAN_RIGHT": bool(
                            posture_result.get(
                                "leaning_right",
                                False,
                            )
                        ),
                        "LEFT_ARM_RAISED": bool(
                            posture_result.get(
                                "left_arm_raised",
                                False,
                            )
                        ),
                        "RIGHT_ARM_RAISED": bool(
                            posture_result.get(
                                "right_arm_raised",
                                False,
                            )
                        ),
                        "UNUSUAL_ARM_MOVEMENT": bool(
                            posture_result.get(
                                "unusual_arm_movement",
                                False,
                            )
                        ),
                        "UPPER_BODY_NOT_VISIBLE": (
                            posture_result.get(
                                "valid",
                                False,
                            )
                            and not posture_result.get(
                                "upper_body_visible",
                                False,
                            )
                        ),
                    },
                    frame=frame,
                    metadata=anomaly_metadata,
                    evidence_regions=evidence_regions,
                )

            audio_anomaly_result = dict(audio_state["result"])
            anomaly_results["VOICE_DETECTED"] = dict(audio_anomaly_result)

            if audio_monitor is not None:

                audio_status = audio_monitor.get_status()

            else:

                audio_status = {
                    "running": False,
                    "microphone_available": False,
                    "active_microphone": None,
                    "calibrating": False,
                    "voice_active": False,
                    "voice_confirmed": False,
                    "voice_duration_seconds": 0.0,
                    "whisper_candidate": False,
                    "detection_source": None,
                    "dbfs": -100.0,
                    "noise_floor_dbfs": -60.0,
                }

            preview_frame = frame.copy()

            for face in faces:

                draw_face_box(
                    preview_frame,
                    face,
                    mirrored=False,
                )

            for detection in object_detections:
                draw_object_box(preview_frame, detection, mirrored=False)

            draw_pose(
                preview_frame,
                pose_result,
            )

            draw_top_status(
                preview_frame,
                face_count,
                landmark_valid,
                gaze_result,
                head_result,
                pose_result,
                posture_result,
                object_anomalies,
            )

            draw_anomaly_panel(
                preview_frame,
                anomaly_results,
            )

            draw_audio_status(
                preview_frame,
                audio_status,
                audio_anomaly_result,
            )

            current_time = time.time()

            if current_time - last_log_time >= 1.0:

                if face_count == 0:

                    print("[DETECTION] NO FACE")

                elif face_count == 1:

                    print("[DETECTION] SINGLE FACE")

                else:

                    print("[DETECTION] " f"MULTIPLE FACES: " f"{face_count}")

                if landmark_valid:

                    print("[FACE LANDMARKER] VALID")

                else:

                    print("[FACE LANDMARKER] NOT AVAILABLE")

                print(
                    "[GAZE] "
                    f"{gaze_result.get('direction', 'UNKNOWN')} "
                    "| valid="
                    f"{gaze_result.get('valid', False)} "
                    "| calibrated="
                    f"{gaze_result.get('calibrated', False)} "
                    "| away="
                    f"{gaze_result.get('away', False)}"
                )

                print(
                    "[HEAD] "
                    f"{head_result.get('direction', 'UNKNOWN')} "
                    "| yaw="
                    f"{head_result.get('yaw')} "
                    "| pitch="
                    f"{head_result.get('pitch')} "
                    "| roll="
                    f"{head_result.get('roll')} "
                    "| away="
                    f"{head_result.get('away', False)}"
                )

                print(
                    "[POSE] "
                    f"valid="
                    f"{posture_result.get('valid', False)} "
                    "| upper_body="
                    f"{posture_result.get('upper_body_visible', False)} "
                    "| lean_left="
                    f"{posture_result.get('leaning_left', False)} "
                    "| lean_right="
                    f"{posture_result.get('leaning_right', False)} "
                    "| left_arm="
                    f"{posture_result.get('left_arm_raised', False)} "
                    "| right_arm="
                    f"{posture_result.get('right_arm_raised', False)} "
                    "| unusual_movement="
                    f"{posture_result.get('unusual_arm_movement', False)}"
                )

                for detection in object_detections:
                    print(
                        "[OBJECT]", detection.get("label"), detection.get("confidence")
                    )
                if not object_detections:
                    print("[OBJECT] No monitored objects detected.")

                active_microphone = audio_status.get("active_microphone") or {}

                print(
                    "[AUDIO] "
                    f"mic="
                    f"{active_microphone.get('name', 'Unavailable')} "
                    "| available="
                    f"{audio_status.get('microphone_available', False)} "
                    "| calibrating="
                    f"{audio_status.get('calibrating', False)} "
                    "| voice_active="
                    f"{audio_status.get('voice_active', False)} "
                    "| voice_confirmed="
                    f"{audio_status.get('voice_confirmed', False)} "
                    "| duration="
                    f"{float(audio_status.get('voice_duration_seconds', 0.0)):.2f}s "
                    "| whisper="
                    f"{audio_status.get('whisper_candidate', False)} "
                    "| source="
                    f"{audio_status.get('detection_source')} "
                    "| dbfs="
                    f"{float(audio_status.get('dbfs', -100.0)):.1f}"
                )

                for (
                    event_type,
                    result,
                ) in anomaly_results.items():

                    if result.get(
                        "confirmed",
                        False,
                    ):

                        cooldown_remaining = float(
                            result.get(
                                "cooldown_remaining",
                                0.0,
                            )
                        )

                        print(
                            "[ANOMALY] "
                            f"{event_type} "
                            "| confirmed=True "
                            "| captured="
                            f"{result.get('captured', False)} "
                            "| cooldown_remaining="
                            f"{cooldown_remaining:.1f}s"
                        )

                last_log_time = current_time

            cv2.imshow(
                WINDOW_NAME,
                preview_frame,
            )

            key = cv2.waitKey(1) & 0xFF

            if key in (
                ord("q"),
                ord("Q"),
                27,
            ):

                print("[TEST] Exit requested.")

                break

            try:
                if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                    break
            except cv2.error:
                break

    except KeyboardInterrupt:

        print()

        print("[TEST] Keyboard interrupt.")

    except Exception as error:

        print()

        print(
            "[TEST] Fatal error:",
            error,
        )

    finally:

        print()

        print("[TEST] Cleaning up...")

        if audio_monitor is not None:

            try:

                audio_monitor.close()

            except Exception as error:

                print(
                    "[AUDIO] Cleanup error:",
                    error,
                )

        audio_stop.set()
        if audio_thread is not None:
            audio_thread.join()

        if anomaly_manager is not None:

            try:

                anomaly_manager.close()

            except Exception as error:

                print(
                    "[ANOMALY] Cleanup error:",
                    error,
                )

        if evidence_store is not None:

            try:

                evidence_store.close()

            except Exception as error:

                print(
                    "[EVIDENCE] Cleanup error:",
                    error,
                )

        if posture_monitor is not None:

            try:

                posture_monitor.reset()

            except Exception as error:

                print(
                    "[POSTURE] Cleanup error:",
                    error,
                )

        if camera is not None:

            try:

                camera.release()

            except Exception as error:

                print(
                    "[CAMERA] Cleanup error:",
                    error,
                )

        if object_detector is not None:

            try:

                object_detector.close()

            except Exception as error:

                print(
                    "[YOLO26] Cleanup error:",
                    error,
                )

        if pose_landmarker is not None:

            try:

                pose_landmarker.close()

            except Exception as error:

                print(
                    "[POSE] Cleanup error:",
                    error,
                )

        if gaze_tracker is not None:

            try:

                gaze_tracker.close()

            except Exception as error:

                print(
                    "[GAZE] Cleanup error:",
                    error,
                )

        if head_tracker is not None:

            try:

                head_tracker.close()

            except Exception as error:

                print(
                    "[HEAD] Cleanup error:",
                    error,
                )

        if face_landmarker is not None:

            try:

                face_landmarker.close()

            except Exception as error:

                print(
                    "[FACE LANDMARKER] Cleanup error:",
                    error,
                )

        if face_detector is not None:

            try:

                face_detector.close()

            except Exception as error:

                print(
                    "[MEDIAPIPE FACE DETECTOR] Cleanup error:",
                    error,
                )

        try:

            cv2.destroyAllWindows()

        except Exception:

            pass

        print("[TEST] Finished.")


if __name__ == "__main__":

    main()
