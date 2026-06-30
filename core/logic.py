from PyQt5.QtCore import QPoint


class CatChessLogic:
    def __init__(self):
        self.label_map = {
            'white_pawn': 'P', 'white_knight': 'N', 'white_bishop': 'B',
            'white_rook': 'R', 'white_queen': 'Q', 'white_king': 'K',
            'black_pawn': 'p', 'black_knight': 'n', 'black_bishop': 'b',
            'black_rook': 'r', 'black_queen': 'q', 'black_king': 'k'
        }
        self._white_labels = {k for k in self.label_map if k.startswith('white')}
        self._black_labels = {k for k in self.label_map if k.startswith('black')}

    def detect_turn(self, detections):
        """
        Đoán lượt dựa trên số quân còn lại.
        - Nếu YOLO miss quân → tổng có thể < 32 dù chưa ai bị ăn.
        - Dùng riêng số quân trắng/đen để bù sai số:
          trắng bắt đầu 16, đen bắt đầu 16.
          Nếu trắng bị ăn nhiều hơn đen → lượt trắng (đen vừa đi xong).
          Tổng quân bị ăn chẵn → lượt trắng, lẻ → lượt đen.
        """
        white = sum(1 for d in detections if d["label"] in self._white_labels)
        black = sum(1 for d in detections if d["label"] in self._black_labels)

        # Số quân bị ăn (clip về 0 nếu YOLO detect thừa)
        white_captured = max(0, 16 - white)
        black_captured = max(0, 16 - black)
        total_captured = white_captured + black_captured

        return "w" if (total_captured % 2 == 0) else "b"

    # ── Pixel ↔ Square ────────────────────────────────────────────────────────

    def _pixel_to_square(self, px_col, px_row, is_flipped):
        """
        Pixel (0-7) → tên ô cờ.

        is_flipped=False (trắng ở dưới):
            px_col 0 = cột a .. px_col 7 = cột h
            px_row 0 = rank 8 .. px_row 7 = rank 1

        is_flipped=True (đen ở dưới, bàn lật):
            px_col 0 = cột h .. px_col 7 = cột a
            px_row 0 = rank 1 .. px_row 7 = rank 8
        """
        if not is_flipped:
            file_idx = px_col
            rank_idx = 7 - px_row
        else:
            file_idx = 7 - px_col
            rank_idx = px_row

        return chr(ord('a') + file_idx) + str(rank_idx + 1)

    def _square_to_pixel(self, square, is_flipped):
        """Nghịch đảo chính xác của _pixel_to_square."""
        file_idx = ord(square[0]) - ord('a')
        rank_idx = int(square[1]) - 1

        if not is_flipped:
            px_col = file_idx
            px_row = 7 - rank_idx
        else:
            px_col = 7 - file_idx
            px_row = rank_idx

        return px_col, px_row

    # ── FEN builder ───────────────────────────────────────────────────────────

    def get_occupied_squares(self, detections, board_box=None, is_flipped=False):
        if board_box is None:
            board_box = next(
                (d['box'] for d in detections if d['label'] == 'board'), None
            )
        if not board_box:
            return {}

        x1, y1, x2, y2 = board_box
        sq_w = (x2 - x1) / 8
        sq_h = (y2 - y1) / 8
        if sq_w <= 0 or sq_h <= 0:
            return {}

        occupied = {}
        for d in detections:
            label = d['label']
            if label not in self.label_map:
                continue

            box = d.get('box')
            if not box:
                continue

            cx = (box[0] + box[2]) / 2
            cy = (box[1] + box[3]) / 2
            if cx < x1 or cx >= x2 or cy < y1 or cy >= y2:
                continue

            px_col = max(0, min(7, int((cx - x1) / sq_w)))
            px_row = max(0, min(7, int((cy - y1) / sq_h)))
            square = self._pixel_to_square(px_col, px_row, is_flipped)
            score = float(d.get('score', 0.5))

            old = occupied.get(square)
            if old is None or score >= old['score']:
                occupied[square] = {
                    'piece': self.label_map[label],
                    'label': label,
                    'score': score,
                    'box': box,
                }

        return occupied

    def get_fen(self, detections, is_flipped=False, current_turn='w', board_box=None):
        """Chuyển detections → FEN chuẩn."""
        if board_box is None:
            board_box = next(
                (d['box'] for d in detections if d['label'] == 'board'), None
            )
        if not board_box:
            return None

        x1, y1, x2, y2 = board_box
        sq_w = (x2 - x1) / 8
        sq_h = (y2 - y1) / 8
        if sq_w <= 0 or sq_h <= 0:
            return None

        # Grid cờ chuẩn: [0]=rank8 .. [7]=rank1, cột a→h
        grid_chess = [[""] * 8 for _ in range(8)]

        for square, item in self.get_occupied_squares(
            detections,
            board_box=board_box,
            is_flipped=is_flipped,
        ).items():
            file_idx = ord(square[0]) - ord('a')
            rank_idx = int(square[1]) - 1
            chess_row = 7 - rank_idx

            grid_chess[chess_row][file_idx] = item['piece']

        # Build FEN string
        fen_rows = []
        for row in grid_chess:
            empty   = 0
            fen_row = ""
            for cell in row:
                if cell:
                    if empty:
                        fen_row += str(empty)
                        empty = 0
                    fen_row += cell
                else:
                    empty += 1
            if empty:
                fen_row += str(empty)
            fen_rows.append(fen_row or "8")

        return "/".join(fen_rows) + f" {current_turn} - - 0 1"

    def is_move_consistent_with_occupancy(self, uci, occupied_squares, side_char=None):
        if not occupied_squares:
            return True
        if not uci or len(uci) < 4:
            return False

        from_sq = uci[:2]
        to_sq = uci[2:4]
        mover = self._occupied_piece(occupied_squares, from_sq)
        if not mover:
            return False

        if side_char and self._piece_side(mover) != side_char:
            return False

        target = self._occupied_piece(occupied_squares, to_sq)
        if target and self._piece_side(target) == self._piece_side(mover):
            return False

        for square in self._path_between(from_sq, to_sq):
            if self._occupied_piece(occupied_squares, square):
                return False

        return True

    @staticmethod
    def _occupied_piece(occupied_squares, square):
        item = occupied_squares.get(square)
        if isinstance(item, dict):
            return item.get('piece')
        return item

    @staticmethod
    def _piece_side(piece):
        return 'w' if piece and piece.isupper() else 'b'

    @staticmethod
    def _path_between(from_sq, to_sq):
        try:
            f1 = ord(from_sq[0]) - ord('a')
            r1 = int(from_sq[1]) - 1
            f2 = ord(to_sq[0]) - ord('a')
            r2 = int(to_sq[1]) - 1
        except Exception:
            return []

        df = f2 - f1
        dr = r2 - r1
        if df == 0:
            step_f = 0
            step_r = 1 if dr > 0 else -1
        elif dr == 0:
            step_f = 1 if df > 0 else -1
            step_r = 0
        elif abs(df) == abs(dr):
            step_f = 1 if df > 0 else -1
            step_r = 1 if dr > 0 else -1
        else:
            return []

        squares = []
        f = f1 + step_f
        r = r1 + step_r
        while (f, r) != (f2, r2):
            squares.append(chr(ord('a') + f) + str(r + 1))
            f += step_f
            r += step_r
        return squares

    # ── UCI → màn hình ────────────────────────────────────────────────────────

    def uci_to_coords(self, uci, board_box, is_flipped):
        """UCI move → 2 QPoint pixel."""
        if not uci or len(uci) < 4:
            return None

        x1, y1, x2, y2 = board_box
        sq_w = (x2 - x1) / 8
        sq_h = (y2 - y1) / 8

        def to_qpoint(sq):
            try:
                px_col, px_row = self._square_to_pixel(sq, is_flipped)
                return QPoint(
                    int(x1 + (px_col + 0.5) * sq_w),
                    int(y1 + (px_row + 0.5) * sq_h)
                )
            except Exception:
                return None

        p1 = to_qpoint(uci[:2])
        p2 = to_qpoint(uci[2:4])

        return (p1, p2) if (p1 and p2) else None
