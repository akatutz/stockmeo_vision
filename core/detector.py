import cv2
import numpy as np
import onnxruntime as ort

from core.config import (
    DETECTOR_CONFIDENCE,
    DETECTOR_IMAGE_SIZE,
    DETECTOR_NMS_IOU,
    DETECTOR_PROVIDER,
    DETECTOR_THREADS,
    DML_DEVICE_ID,
    MODEL_PATH,
    OPENCV_THREADS,
)
from utils.log import log
from utils.screen import ScreenCapturer


class CatChessDetector:
    CLASSES = [
        "board",
        "white_king", "white_queen", "white_rook",
        "white_bishop", "white_knight", "white_pawn",
        "black_king", "black_queen", "black_rook",
        "black_bishop", "black_knight", "black_pawn",
    ]

    def __init__(self):
        model_path = str(MODEL_PATH)
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"[!] Model not found: {model_path}")

        self.screen = ScreenCapturer()
        self.conf = DETECTOR_CONFIDENCE
        self.imgsz = DETECTOR_IMAGE_SIZE
        cv2.setNumThreads(OPENCV_THREADS)

        self.session = self._create_session(model_path)
        self.input_name = self.session.get_inputs()[0].name

        self._blob = np.zeros((1, 3, self.imgsz, self.imgsz), dtype=np.float32)

        warmup_runs = 8 if "DmlExecutionProvider" in self.session.get_providers() else 3
        for _ in range(warmup_runs):
            self.session.run(None, {self.input_name: self._blob})

        log(
            f"[*] ONNX detector ready. "
            f"provider_request={DETECTOR_PROVIDER} "
            f"threads={DETECTOR_THREADS} opencv_threads={cv2.getNumThreads()} "
            f"imgsz={self.imgsz} providers={self.session.get_providers()}"
        )
        log(f"[*] Classes: {self.CLASSES}")

    def _create_session(self, model_path):
        requested = DETECTOR_PROVIDER
        available = ort.get_available_providers()

        if requested in ("dml", "directml", "auto"):
            if "DmlExecutionProvider" in available:
                opts = ort.SessionOptions()
                opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                opts.enable_mem_pattern = False
                opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                try:
                    return ort.InferenceSession(
                        model_path,
                        opts,
                        providers=[
                            ("DmlExecutionProvider", {"device_id": DML_DEVICE_ID}),
                            "CPUExecutionProvider",
                        ],
                    )
                except Exception as e:
                    log(f"[!] DirectML session failed, falling back to CPU: {e}")
            elif requested in ("dml", "directml"):
                log("[!] DirectML requested but DmlExecutionProvider is unavailable.")

        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.intra_op_num_threads = DETECTOR_THREADS
        opts.inter_op_num_threads = 1
        opts.execution_mode = ort.ExecutionMode.ORT_PARALLEL
        return ort.InferenceSession(
            model_path,
            opts,
            providers=["CPUExecutionProvider"],
        )

    def _preprocess(self, img):
        h, w = img.shape[:2]
        resized = cv2.resize(
            img,
            (self.imgsz, self.imgsz),
            interpolation=cv2.INTER_LINEAR,
        )
        np.divide(
            resized[:, :, ::-1].transpose(2, 0, 1),
            255.0,
            out=self._blob[0],
            casting="unsafe",
        )
        return w, h

    def _postprocess(self, output, orig_w, orig_h):
        pred = output[0].T

        boxes = pred[:, :4]
        class_probs = pred[:, 4:]

        class_ids = class_probs.argmax(axis=1)
        confidences = class_probs[np.arange(len(class_probs)), class_ids]

        mask = confidences >= self.conf
        boxes = boxes[mask]
        class_ids = class_ids[mask]
        confidences = confidences[mask]

        if len(boxes) == 0:
            return []

        scale_x = orig_w / self.imgsz
        scale_y = orig_h / self.imgsz

        detections = []
        for (cx, cy, cw, ch), cls_id, score in zip(boxes, class_ids, confidences):
            x1 = (cx - cw / 2) * scale_x
            y1 = (cy - ch / 2) * scale_y
            x2 = (cx + cw / 2) * scale_x
            y2 = (cy + ch / 2) * scale_y
            idx = int(cls_id)
            label = self.CLASSES[idx] if idx < len(self.CLASSES) else "unknown"
            detections.append({
                "label": label,
                "box": [x1, y1, x2, y2],
                "score": float(score),
            })

        return self._nms(detections)

    def _nms(self, detections):
        if DETECTOR_NMS_IOU <= 0 or len(detections) <= 1:
            return detections

        kept = []
        by_label = {}
        for det in detections:
            if det["label"] == "board":
                kept.append(det)
                continue
            by_label.setdefault(det["label"], []).append(det)

        for items in by_label.values():
            selected = []
            items.sort(key=lambda d: d.get("score", 0.0), reverse=True)
            for det in items:
                overlaps = (
                    self._iou(det["box"], old["box"]) >= DETECTOR_NMS_IOU
                    for old in selected
                )
                if not any(overlaps):
                    selected.append(det)
            kept.extend(selected)

        return kept

    @staticmethod
    def _iou(a, b):
        x1 = max(a[0], b[0])
        y1 = max(a[1], b[1])
        x2 = min(a[2], b[2])
        y2 = min(a[3], b[3])
        inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        if inter <= 0:
            return 0.0
        area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
        area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
        union = area_a + area_b - inter
        return inter / union if union > 0 else 0.0

    def detect(self):
        img = self.screen.capture()
        if img is None:
            return [], None

        orig_w, orig_h = self._preprocess(img)
        outputs = self.session.run(None, {self.input_name: self._blob})
        detections = self._postprocess(outputs[0], orig_w, orig_h)

        return detections, img
