import hashlib
import sys
from pathlib import Path

EXPECTED_MODELS = {
    Path("src/models/blaze_face_short_range.tflite"): (
        "B4578F35940BF5A1A655214A1CCE5CAB13EBA73C1297CD78E1A04C2380B0152F"
    ),
    Path("models/face_landmarker.task"): (
        "64184E229B263107BC2B804C6625DB1341FF2BB731874B0BCC2FE6544E0BC9FF"
    ),
    Path("models/pose_landmarker.task"): (
        "5134A3AAD27A58B93DA0088D431F366DA362B44E3CCFBE3462B3827A839011B1"
    ),
    Path("models/yolov8n.onnx"): (
        "B2BC52F40E8E1C532427D5BDE3575A5D5B571B739FAB2C6DF443733ED1589CBD"
    ),
}


def calculate_sha256(file_path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()

    with file_path.open("rb") as file_handle:
        while True:
            chunk = file_handle.read(chunk_size)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest().upper()


def main():
    failed = False

    for model_path, expected_hash in EXPECTED_MODELS.items():
        if not model_path.is_file():
            print(f"[MODEL CHECK] MISSING: {model_path}")
            failed = True
            continue

        if model_path.stat().st_size <= 0:
            print(f"[MODEL CHECK] EMPTY: {model_path}")
            failed = True
            continue

        actual_hash = calculate_sha256(model_path)

        if actual_hash != expected_hash:
            print(f"[MODEL CHECK] HASH MISMATCH: {model_path}")
            print(f"Expected: {expected_hash}")
            print(f"Actual:   {actual_hash}")
            failed = True
            continue

        print(f"[MODEL CHECK] OK: {model_path}")

    if failed:
        print()
        print("[MODEL CHECK] Verification failed.")
        sys.exit(1)

    print()
    print("[MODEL CHECK] All production models verified successfully.")


if __name__ == "__main__":
    main()
