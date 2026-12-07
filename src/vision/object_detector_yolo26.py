from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort


class YOLO26ObjectDetector:
    """
    Simple POC-style YOLO object detector.

    Backward-compatible public interface:
        detector = YOLO26ObjectDetector()
        detections = detector.detect(frame)
        detector.close()

    Monitored classes:
        0  -> PERSON
        67 -> CELL_PHONE
        73 -> BOOK

    This version intentionally does NOT use:
        - phone temporal tracking
        - phone movement validation
        - phone/person proximity rules
        - phone edge rules
        - phone geometry heuristics
        - static-background suppression

    It behaves like the earlier POC:
        model inference -> class threshold -> coordinate conversion -> NMS -> detections
    """

    MONITORED_CLASSES = {
        0: "PERSON",
        67: "CELL_PHONE",
        73: "BOOK",
    }

    CLASS_THRESHOLDS = {
        0: 0.45,
        67: 0.35,
        73: 0.35,
    }

    DEFAULT_THRESHOLD = 0.45
    DEFAULT_INPUT_WIDTH = 640
    DEFAULT_INPUT_HEIGHT = 640
    DEFAULT_NMS_THRESHOLD = 0.45

    PERSON_CLASS_ID = 0
    PHONE_CLASS_ID = 67
    BOOK_CLASS_ID = 73

    def __init__(
        self,
        model_path=None,
        nms_threshold=DEFAULT_NMS_THRESHOLD,
        intra_op_num_threads=1,
        inter_op_num_threads=1,
    ):
        if model_path is None:
            project_root = Path(__file__).resolve().parents[2]
            model_path = project_root / "models" / "yolov8n.onnx"

        self.model_path = Path(model_path)

        if not self.model_path.exists():
            raise RuntimeError(f"YOLOv8n ONNX model not found: {self.model_path}")

        self.nms_threshold = float(nms_threshold)

        if not 0.0 <= self.nms_threshold <= 1.0:
            raise ValueError("nms_threshold must be between 0.0 and 1.0.")

        session_options = ort.SessionOptions()
        session_options.graph_optimization_level = (
            ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        )
        session_options.intra_op_num_threads = int(intra_op_num_threads)
        session_options.inter_op_num_threads = int(inter_op_num_threads)

        self.session = ort.InferenceSession(
            str(self.model_path),
            sess_options=session_options,
            providers=["CPUExecutionProvider"],
        )

        inputs = self.session.get_inputs()
        if not inputs:
            raise RuntimeError("YOLOv8n ONNX model has no inputs.")

        self.input = inputs[0]
        self.input_name = self.input.name
        input_shape = self.input.shape

        self.input_height = self.DEFAULT_INPUT_HEIGHT
        self.input_width = self.DEFAULT_INPUT_WIDTH

        if len(input_shape) >= 4:
            if isinstance(input_shape[2], int):
                self.input_height = int(input_shape[2])
            if isinstance(input_shape[3], int):
                self.input_width = int(input_shape[3])

        outputs = self.session.get_outputs()
        self.output_names = [output.name for output in outputs]

        if not self.output_names:
            raise RuntimeError("YOLOv8n ONNX model has no outputs.")

        self.closed = False

        print("[OBJECT DETECTOR] YOLOv8n POC-style detector loaded successfully.")
        print(f"[OBJECT DETECTOR] Model: {self.model_path}")
        print("[OBJECT DETECTOR] " f"Input: {self.input_width}x{self.input_height}")
        print("[OBJECT DETECTOR] " f"Output(s): {self.output_names}")
        print("[OBJECT DETECTOR] " f"Providers: {self.session.get_providers()}")
        print("[OBJECT DETECTOR] " "Monitored classes: PERSON, CELL_PHONE, BOOK")
        print(
            "[OBJECT DETECTOR] "
            "POC-style filtering enabled: "
            "PERSON>=0.45, CELL_PHONE>=0.35, BOOK>=0.35"
        )

    def _letterbox(self, frame):
        frame_height, frame_width = frame.shape[:2]

        if frame_height <= 0 or frame_width <= 0:
            raise ValueError("Invalid frame dimensions.")

        scale = min(
            self.input_width / float(frame_width),
            self.input_height / float(frame_height),
        )

        resized_width = max(1, int(round(frame_width * scale)))
        resized_height = max(1, int(round(frame_height * scale)))

        resized = cv2.resize(
            frame,
            (resized_width, resized_height),
            interpolation=cv2.INTER_LINEAR,
        )

        canvas = np.full(
            (self.input_height, self.input_width, 3),
            114,
            dtype=np.uint8,
        )

        pad_x = (self.input_width - resized_width) // 2
        pad_y = (self.input_height - resized_height) // 2

        canvas[
            pad_y : pad_y + resized_height,
            pad_x : pad_x + resized_width,
        ] = resized

        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        blob = rgb.astype(np.float32) / 255.0
        blob = np.transpose(blob, (2, 0, 1))
        blob = np.expand_dims(blob, axis=0)
        blob = np.ascontiguousarray(blob, dtype=np.float32)

        return blob, scale, pad_x, pad_y

    def _prepare_output(self, output):
        if output is None:
            return np.empty((0, 84), dtype=np.float32)

        predictions = np.asarray(output)
        predictions = np.squeeze(predictions)

        if predictions.ndim != 2:
            return np.empty((0, 84), dtype=np.float32)

        if predictions.shape[0] < predictions.shape[1] and predictions.shape[0] <= 100:
            predictions = predictions.T

        return predictions.astype(np.float32, copy=False)

    def _convert_box(
        self,
        center_x,
        center_y,
        width,
        height,
        scale,
        pad_x,
        pad_y,
        original_width,
        original_height,
    ):
        x1 = (center_x - width / 2.0 - pad_x) / scale
        y1 = (center_y - height / 2.0 - pad_y) / scale
        x2 = (center_x + width / 2.0 - pad_x) / scale
        y2 = (center_y + height / 2.0 - pad_y) / scale

        x1 = max(0.0, min(float(original_width - 1), x1))
        y1 = max(0.0, min(float(original_height - 1), y1))
        x2 = max(0.0, min(float(original_width - 1), x2))
        y2 = max(0.0, min(float(original_height - 1), y2))

        return (
            int(round(x1)),
            int(round(y1)),
            int(round(x2)),
            int(round(y2)),
        )

    def detect(self, frame):
        if self.closed:
            return []
        if frame is None:
            return []
        if not isinstance(frame, np.ndarray):
            return []
        if frame.ndim != 3:
            return []
        if frame.shape[2] != 3:
            return []

        original_height, original_width = frame.shape[:2]

        if original_width <= 0 or original_height <= 0:
            return []

        blob, scale, pad_x, pad_y = self._letterbox(frame)

        outputs = self.session.run(
            None,
            {self.input_name: blob},
        )

        if not outputs:
            return []

        predictions = self._prepare_output(outputs[0])

        if predictions.size == 0:
            return []

        boxes = []
        scores = []
        class_ids = []

        for prediction in predictions:
            if prediction.shape[0] < 5:
                continue

            center_x = float(prediction[0])
            center_y = float(prediction[1])
            width = float(prediction[2])
            height = float(prediction[3])

            if width <= 0.0 or height <= 0.0:
                continue

            class_scores = prediction[4:]

            if class_scores is None or len(class_scores) == 0:
                continue

            class_id = int(np.argmax(class_scores))

            if class_id not in self.MONITORED_CLASSES:
                continue

            confidence = float(class_scores[class_id])

            if not np.isfinite(confidence):
                continue

            threshold = float(
                self.CLASS_THRESHOLDS.get(
                    class_id,
                    self.DEFAULT_THRESHOLD,
                )
            )

            if confidence < threshold:
                continue

            x1, y1, x2, y2 = self._convert_box(
                center_x,
                center_y,
                width,
                height,
                scale,
                pad_x,
                pad_y,
                original_width,
                original_height,
            )

            box_width = x2 - x1
            box_height = y2 - y1

            if box_width <= 0 or box_height <= 0:
                continue

            boxes.append(
                [
                    int(x1),
                    int(y1),
                    int(box_width),
                    int(box_height),
                ]
            )
            scores.append(confidence)
            class_ids.append(class_id)

        if not boxes:
            return []

        # Intentionally mirrors the old POC: one simple NMS pass over
        # all monitored detections, without phone-specific post-filtering.
        indexes = cv2.dnn.NMSBoxes(
            boxes,
            scores,
            score_threshold=0.01,
            nms_threshold=self.nms_threshold,
        )

        if indexes is None or len(indexes) == 0:
            return []

        indexes = np.asarray(indexes).reshape(-1)
        detections = []

        for index in indexes:
            index = int(index)

            if index < 0 or index >= len(boxes):
                continue

            x, y, width, height = boxes[index]
            class_id = class_ids[index]

            detections.append(
                {
                    "class_id": int(class_id),
                    "label": self.MONITORED_CLASSES[class_id],
                    "confidence": float(scores[index]),
                    "x": int(x),
                    "y": int(y),
                    "x2": int(x + width),
                    "y2": int(y + height),
                }
            )

        detections.sort(
            key=lambda detection: detection["confidence"],
            reverse=True,
        )

        return detections

    def close(self):
        if self.closed:
            return

        self.session = None
        self.closed = True

        print("[OBJECT DETECTOR] YOLO26n POC-style detector closed.")


# Optional alias for compatibility with the old POC class name.
ObjectDetector = YOLO26ObjectDetector
