import time
from dataclasses import dataclass

import cv2
import numpy as np

from core.config import BOARD_OBSTRUCTION_SAMPLE_SIZE


@dataclass
class ActiveBoard:
    board_id: int
    box: list
    detections: list
    occupied_squares: dict
    fen: str | None
    stable_count: int
    piece_count: int
    board_count: int
    changed: bool

    def emit_key(self, is_flipped=False):
        rounded = tuple(int(round(v / 32.0) * 32) for v in self.box)
        return self.board_id, self.fen, rounded, bool(is_flipped)

    def scene_key(self, is_flipped=False):
        return self.board_id, bool(is_flipped)


class BoardManager:
    def __init__(self, expire_sec=1.5):
        self.expire_sec = expire_sec
        self._next_id = 1
        self._boards = {}
        self._active_id = None

    def update(self, detections, image, mouse_pos, is_flipped, logic):
        now = time.monotonic()
        self._expire(now)

        board_inputs = self._dedupe_boards(detections)
        matched_ids = self._match_board_ids(board_inputs)
        pieces = [d for d in detections if d.get("label") in logic.label_map]

        for board_det, board_id in zip(board_inputs, matched_ids):
            box = board_det["box"]

            record = self._boards.get(board_id)
            if record is None:
                record = {
                    "id": board_id,
                    "box": box,
                    "last_seen": now,
                    "last_signature": None,
                    "last_fen_candidate": None,
                    "stable_count": 0,
                }
                self._boards[board_id] = record
            else:
                record["box"] = self._smooth_box(record["box"], box)
                record["last_seen"] = now

            board_pieces = self._pieces_for_board(pieces, record["box"])
            signature = self._signature(image, record["box"])
            changed = self._signature_changed(record["last_signature"], signature)
            if signature is not None:
                record["last_signature"] = signature

            board_detections = [{"label": "board", "box": record["box"]}] + board_pieces
            occupied_squares = logic.get_occupied_squares(
                board_detections,
                board_box=record["box"],
                is_flipped=is_flipped,
            )
            current_turn = logic.detect_turn(board_detections)
            fen = logic.get_fen(
                board_detections,
                is_flipped=is_flipped,
                current_turn=current_turn,
                board_box=record["box"],
            )

            if fen and fen == record["last_fen_candidate"]:
                record["stable_count"] += 1
            else:
                record["last_fen_candidate"] = fen
                record["stable_count"] = 1 if fen else 0

            record["detections"] = board_detections
            record["fen"] = fen
            record["occupied_squares"] = occupied_squares
            record["piece_count"] = len(occupied_squares)
            record["changed"] = changed
            record["obstructed"] = self._is_board_obstructed(image, record["box"])

        self._expire(now)
        if not self._boards:
            self._active_id = None
            return None

        self._active_id = self._choose_active(mouse_pos)
        active = self._boards.get(self._active_id)
        if not active:
            return None

        return ActiveBoard(
            board_id=active["id"],
            box=active["box"],
            detections=active.get("detections", []),
            occupied_squares=active.get("occupied_squares", {}),
            fen=active.get("fen"),
            stable_count=active.get("stable_count", 0),
            piece_count=active.get("piece_count", 0),
            board_count=len(self._boards),
            changed=active.get("changed", False),
        )

    def _dedupe_boards(self, detections):
        boards = []
        for det in detections:
            if det.get("label") != "board":
                continue
            box = self._valid_box(det.get("box"))
            if not box:
                continue
            boards.append({
                "label": "board",
                "box": box,
                "score": float(det.get("score", 0.5)),
            })

        boards.sort(key=lambda d: (d["score"], self._area(d["box"])), reverse=True)
        clusters = []
        for board in boards:
            for cluster in clusters:
                if self._iou(board["box"], cluster["box"]) >= 0.45:
                    cluster["items"].append(board)
                    cluster["box"] = self._merge_boxes(cluster["items"])
                    cluster["score"] = max(cluster["score"], board["score"])
                    break
            else:
                clusters.append({
                    "box": board["box"],
                    "score": board["score"],
                    "items": [board],
                })

        return [
            {"label": "board", "box": cluster["box"], "score": cluster["score"]}
            for cluster in clusters
        ]

    def _match_board_ids(self, board_inputs):
        assigned_inputs = {}
        used_board_ids = set()
        candidates = []

        for index, board_det in enumerate(board_inputs):
            box = board_det["box"]
            for board_id, record in self._boards.items():
                iou = self._iou(box, record["box"])
                if iou >= 0.35:
                    candidates.append((iou, index, board_id))

        candidates.sort(reverse=True)
        for _iou, index, board_id in candidates:
            if index in assigned_inputs or board_id in used_board_ids:
                continue
            assigned_inputs[index] = board_id
            used_board_ids.add(board_id)

        matched_ids = []
        for index in range(len(board_inputs)):
            board_id = assigned_inputs.get(index)
            if board_id is None:
                board_id = self._next_id
                self._next_id += 1
            matched_ids.append(board_id)
        return matched_ids

    def _choose_active(self, mouse_pos):
        mouse_hits = []
        if mouse_pos is not None:
            for board_id, record in self._boards.items():
                if record.get("obstructed"):
                    continue
                if self._point_in_box(mouse_pos, record["box"]):
                    mouse_hits.append((self._active_score(record, mouse_pos), board_id))
            if mouse_hits:
                return max(mouse_hits)[1]

        if self._active_id in self._boards:
            active = self._boards[self._active_id]
            if active.get("piece_count", 0) >= 2 and not active.get("obstructed"):
                return self._active_id

        scored = [
            (self._active_score(record, mouse_pos), board_id)
            for board_id, record in self._boards.items()
            if not record.get("obstructed")
        ]
        if not scored:
            return None
        return max(scored)[1]

    def _active_score(self, record, mouse_pos):
        box = record["box"]
        score = min(self._area(box) / 1000.0, 500.0)
        score += min(record.get("piece_count", 0), 32) * 20
        if record.get("changed"):
            score += 250
        if record["id"] == self._active_id:
            score += 300
        if mouse_pos is not None and self._point_in_box(mouse_pos, box):
            score += 10000
        return score

    def _is_board_obstructed(self, image, box):
        if image is None:
            return False

        h, w = image.shape[:2]
        x1, y1, x2, y2 = [int(round(v)) for v in box]
        x1 = max(0, min(w - 1, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h - 1, y1))
        y2 = max(0, min(h, y2))
        if x2 <= x1 or y2 <= y1:
            return True

        roi = image[y1:y2, x1:x2]
        if roi.size == 0:
            return True

        downsampled = False
        sample_size = max(0, BOARD_OBSTRUCTION_SAMPLE_SIZE)
        max_dim = max(roi.shape[:2])
        if sample_size and max_dim > sample_size:
            scale = sample_size / float(max_dim)
            roi = cv2.resize(
                roi,
                (
                    max(1, int(round(roi.shape[1] * scale))),
                    max(1, int(round(roi.shape[0] * scale))),
                ),
                interpolation=cv2.INTER_AREA,
            )
            downsampled = True

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        red_mask = (
            ((hsv[:, :, 0] < 8) | (hsv[:, :, 0] > 170))
            & (hsv[:, :, 1] > 120)
            & (hsv[:, :, 2] > 120)
        )
        red_ratio_threshold = 0.03
        component_threshold = 0.02
        if downsampled:
            pixel_slack = 1.0 / float(max(1, min(roi.shape[:2])))
            red_ratio_threshold = max(0.015, red_ratio_threshold - pixel_slack)
            component_threshold = max(0.01, component_threshold - pixel_slack)

        if float(np.mean(red_mask)) < red_ratio_threshold:
            return False

        component_count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(
            red_mask.astype(np.uint8),
            connectivity=8,
        )
        if component_count <= 1:
            return False

        largest = max(stats[1:, cv2.CC_STAT_AREA]) / float(red_mask.size)
        return largest >= component_threshold

    def _expire(self, now):
        expired = [
            board_id
            for board_id, record in self._boards.items()
            if now - record["last_seen"] > self.expire_sec
        ]
        for board_id in expired:
            self._boards.pop(board_id, None)
        if self._active_id in expired:
            self._active_id = None

    def _pieces_for_board(self, pieces, board_box):
        x1, y1, x2, y2 = board_box
        margin_x = (x2 - x1) * 0.04
        margin_y = (y2 - y1) * 0.04
        expanded = [x1 - margin_x, y1 - margin_y, x2 + margin_x, y2 + margin_y]

        inside = []
        for piece in pieces:
            box = piece.get("box")
            if not box:
                continue
            cx = (box[0] + box[2]) / 2
            cy = (box[1] + box[3]) / 2
            if self._point_in_box((cx, cy), expanded):
                inside.append(piece)
        return inside

    def _signature(self, image, box):
        if image is None:
            return None
        h, w = image.shape[:2]
        x1, y1, x2, y2 = [int(round(v)) for v in box]
        x1 = max(0, min(w - 1, x1))
        x2 = max(0, min(w, x2))
        y1 = max(0, min(h - 1, y1))
        y2 = max(0, min(h, y2))
        if x2 <= x1 or y2 <= y1:
            return None

        roi = image[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        small = cv2.resize(roi, (16, 16), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    def _signature_changed(self, old, new):
        if old is None or new is None:
            return True
        diff = np.mean(np.abs(old.astype(np.int16) - new.astype(np.int16)))
        return diff >= 3.0

    @staticmethod
    def _valid_box(box):
        if not box or len(box) != 4:
            return None
        x1, y1, x2, y2 = [float(v) for v in box]
        if x2 <= x1 or y2 <= y1:
            return None
        width = x2 - x1
        height = y2 - y1
        if width < 80 or height < 80:
            return None
        aspect = width / height
        if aspect < 0.75 or aspect > 1.33:
            return None
        return [x1, y1, x2, y2]

    @staticmethod
    def _smooth_box(old, new):
        return [old[i] * 0.65 + new[i] * 0.35 for i in range(4)]

    @staticmethod
    def _merge_boxes(items):
        total = sum(max(0.01, item.get("score", 0.01)) for item in items)
        merged = []
        for idx in range(4):
            merged.append(
                sum(
                    item["box"][idx] * max(0.01, item.get("score", 0.01))
                    for item in items
                ) / total
            )
        return merged

    @staticmethod
    def _area(box):
        return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])

    @staticmethod
    def _point_in_box(point, box):
        x, y = point
        return box[0] <= x <= box[2] and box[1] <= y <= box[3]

    @staticmethod
    def _iou(a, b):
        x1 = max(a[0], b[0])
        y1 = max(a[1], b[1])
        x2 = min(a[2], b[2])
        y2 = min(a[3], b[3])
        inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        if inter <= 0:
            return 0.0
        union = BoardManager._area(a) + BoardManager._area(b) - inter
        return inter / union if union > 0 else 0.0
