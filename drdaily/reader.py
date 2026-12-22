"""Đọc số trên màn hình game. Không chắc thì trả về None, không bao giờ đoán."""
import re

import cv2
import numpy as np

from . import ROOT
from .vision import read_image

GLYPHS = ROOT / "assets" / "digits"
NAMES = {"slash": "/", "v": "v", "a": "a", "n": "n"}  # tên tệp -> ký tự; chữ số thì tên tệp là chính nó, "5_shop" là kiểu vẽ thứ hai của số 5
BRIGHT = 200      # chữ trắng; bị popup phủ mờ thì tối hơn mức này nên không đọc
MIN_SCORE = 0.80  # độ giống tối thiểu của từng ký tự
WIDE = 14         # rộng hơn một ký tự thì có thể là hai số dính nhau
MAX_GLUED = 4     # tối đa chừng này ký tự dính liền, vd. "443" trong 18443
MIN_GAP = 0.04    # phải giống hơn hẳn ký tự đứng thứ hai

# Thanh tài nguyên ở sảnh, [x1, y1, x2, y2]. Mép dưới nằm trên đường gạch chân.
HOME_REGIONS = {
    "kim_cuong": [548, 18, 624, 38],
    "vang": [682, 18, 758, 38],
    "the_luc": [816, 18, 892, 38],
}


def whiteness(img):
    """Kênh màu tối nhất: chữ trắng vẫn sáng, nền có màu thì tối đi."""
    return img.min(axis=2)


def split(gray):
    """Ảnh riêng của từng ký tự, từ trái sang phải.

    Tách theo mảng sáng liền nhau chứ không theo cột: dấu "/" nghiêng nằm chồng cột với số bên cạnh.
    """
    count, labels, stats, _ = cv2.connectedComponentsWithStats((gray >= BRIGHT).astype(np.uint8), connectivity=8)
    parts = sorted(([int(x), int(x + w), int(h), [i]] for i, (x, _, w, h, _) in enumerate(stats[1:], 1)), key=lambda p: p[0])
    chars = []
    for part in parts:
        dot = next((c for c in chars if min(part[2], c[2]) <= 4 and min(part[1], c[1]) - max(part[0], c[0]) >= 1), None)
        if dot:  # dấu nặng của "ạ" thuộc về chữ phía trên
            dot[:] = [min(dot[0], part[0]), max(dot[1], part[1]), max(dot[2], part[2]), dot[3] + part[3]]
        else:
            chars.append(part)
    cells = []
    for a, b, _, ids in chars:
        mask = cv2.dilate(np.isin(labels, ids).astype(np.uint8), np.ones((3, 3), np.uint8))
        others = (labels > 0) & ~np.isin(labels, ids)
        cells.append(np.where((mask > 0) & ~others, gray, 0).astype(np.uint8)[:, max(0, a - 1):b + 1])
    return cells


def normal(shape):
    """Đưa một ký tự về cùng chiều cao, giữ tỉ lệ ngang, để so được giữa các cỡ chữ."""
    h, w = 48, min(60, max(1, round(shape.shape[1] * 48 / shape.shape[0])))
    out = np.zeros((h, 60), np.uint8)
    x = (60 - w) // 2
    out[:, x:x + w] = cv2.resize(shape.astype(np.uint8), (w, h), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(out, (5, 5), 0)


def enlarge(gray):
    return cv2.resize(gray, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)


class Reader:
    def __init__(self, folder=GLYPHS):
        self.glyphs = [(NAMES.get(p.stem, p.stem.split("_")[0]), read_image(p)[:, :, 0]) for p in sorted(folder.glob("*.png"))]
        self.widths = {char: glyph.shape[1] for char, glyph in self.glyphs}
        self.shapes = {}
        for char, glyph in self.glyphs:
            if char.isdigit() and char not in self.shapes:
                big = enlarge(glyph)
                ys, xs = np.where(big >= 128)
                self.shapes[char] = normal(big[ys.min():ys.max() + 1, xs.min():xs.max() + 1])

    def _char(self, patch):
        scores = {}
        for char, glyph in self.glyphs:
            if abs(glyph.shape[1] - patch.shape[1]) > 2:
                continue
            # Viền thêm để mẫu trượt được 1-2 điểm ảnh: chữ canh giữa nên vị trí lẻ thay đổi.
            padded = cv2.copyMakeBorder(patch, 1, 1, 2, 2, cv2.BORDER_CONSTANT)
            if padded.shape[0] < glyph.shape[0] or padded.shape[1] < glyph.shape[1]:
                continue
            score = float(cv2.matchTemplate(padded, glyph, cv2.TM_CCOEFF_NORMED).max())
            scores[char] = max(score, scores.get(char, -1))
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        if not ranked or ranked[0][1] < MIN_SCORE:
            return None, 0
        if len(ranked) > 1 and ranked[0][1] - ranked[1][1] < MIN_GAP:
            return None, 0
        return ranked[0]

    def _chars(self, patch):
        """Đọc một mảng sáng. Nhiều số dính nhau (vd. "43", "443") thì thử các chỗ cắt, chỉ nhận khi mọi phần đều đọc chắc."""
        char, _ = self._char(patch)
        if char or patch.shape[1] < WIDE:
            return char
        return max(self._glued(patch, MAX_GLUED), default=(0, None))[1]

    def _glued(self, patch, most):
        """[(điểm của phần kém nhất, chuỗi)] của mọi cách cắt mảng thành 2 tới 'most' ký tự mà không bỏ sót ký tự nào."""
        width, parts = patch.shape[1], {}

        def part(a, b):
            if (a, b) not in parts:
                parts[a, b] = self._char(patch[:, a:b])
            return parts[a, b]

        def cuts(start, left):
            if width - start <= WIDE:
                char, score = part(start, width)
                if char:
                    yield score, char
            if left > 1:
                for cut in range(start + 6, min(start + WIDE, width - 5)):
                    char, score = part(start, cut)
                    if char:
                        for rest, text in cuts(cut, left - 1):
                            yield min(score, rest), char + text

        # Mẫu có viền 1 điểm ảnh mỗi bên. Mảng rộng hơn hẳn các chữ đọc được là đang nuốt mất một chữ, vd. "174" thành "14".
        return [(score, text) for score, text in cuts(0, most)
                if len(text) > 1 and width <= sum(self.widths[c] - 2 for c in text) + 4]

    def text(self, screen, region):
        x1, y1, x2, y2 = region
        gray = whiteness(screen[y1:y2, x1:x2])
        chars = [self._chars(c) for c in split(gray)]
        return "".join(chars) if chars and None not in chars else None

    def _shape(self, blob):
        """(điểm, chữ số) của hình giống nhất; không chắc chắn thì chữ số là None."""
        # Cắt đôi có thể để lại vụn của chữ bên cạnh: chỉ giữ mảng lớn nhất.
        _, labels, stats, _ = cv2.connectedComponentsWithStats((blob >= 128).astype(np.uint8))
        if len(stats) < 2:
            return 0.0, None
        i = 1 + int(stats[1:, 4].argmax())
        x, y, w, h = map(int, stats[i][:4])
        shape = normal(np.where(labels == i, blob, 0)[y:y + h, x:x + w])
        ranked = sorted(((float(cv2.matchTemplate(shape, s, cv2.TM_CCOEFF_NORMED)[0, 0]), c)
                         for c, s in self.shapes.items()), reverse=True)
        sure = ranked[0][0] >= 0.82 and ranked[0][0] - ranked[1][0] >= 0.06
        return ranked[0][0], ranked[0][1] if sure else None

    def _dark_chars(self, screen, region):
        """[(ký tự hoặc None, chiều cao)] của chữ tối trên nền sáng, từ trái sang phải."""
        x1, y1, x2, y2 = region
        gray = screen[y1:y2, x1:x2].max(axis=2).astype(float)
        low, high = gray.min(), np.percentile(gray, 90)
        if high - low < 60:
            return []
        big = enlarge(np.clip((high - gray) / (high - low) * 255, 0, 255).astype(np.uint8))
        _, labels, stats, _ = cv2.connectedComponentsWithStats((big >= 128).astype(np.uint8))
        out = []
        for x, y, w, h, area, i in sorted((*map(int, s), i) for i, s in enumerate(stats) if i):
            if area < 40:
                continue
            blob = np.where(labels == i, big, 0)[y:y + h, x:x + w]
            found = [self._shape(blob)]
            if w > 1.7 * h:  # từ ba chữ số dính nhau (vd. "445"): tách dần từ trái, không chắc số nào thì bỏ cả mảng
                text = self._digits(blob, h)
                found = [(0, c) for c in text or [None]]
            elif w > 1.1 * h:  # hai chữ số dính nhau (vd. "40"): thử các chỗ cắt, lấy chỗ cả hai nửa cùng khớp nhất
                found = max(([self._shape(blob[:, :c]), self._shape(blob[:, c:])] for c in range(int(w * .35), int(w * .65))),
                            key=lambda pair: min(score for score, _ in pair))
            out += [(c, h) for _, c in found]
        return out

    def dark_number(self, screen, region):
        """Số màu tối trên nền sáng, cỡ chữ bất kỳ (vd. "Còn 30" trong hộp mua). Vùng chỉ được chứa số."""
        chars = [c for c, _ in self._dark_chars(screen, region)]
        return int("".join(chars)) if chars and None not in chars else None

    def power(self, screen, region):
        """Lực chiến trong dòng "Tổng LC65786 vạn", tính bằng vạn."""
        chars = self._dark_chars(screen, region)
        tall = max((h for _, h in chars), default=0)
        # Chữ thường (o, n, v, a) thấp hơn số. Còn lại phải đúng là T, g, L, C rồi toàn chữ số:
        # thiếu một chữ số thì bỏ, vì "6578" sẽ bị hiểu là yếu hơn "65786" mười lần.
        chars = [c for c, h in chars if h > 0.85 * tall]
        head, digits = chars[:4], chars[4:]
        if len(digits) < 3 or None in digits or any(head):
            return None
        return int("".join(digits))

    def _digits(self, blob, height):
        """Chữ số trong một mảng có thể dính nhiều số liền nhau (vd. "443"). Không chắc số nào thì trả về None."""
        count = max(1, round(blob.shape[1] / (0.68 * height)))
        if count == 1:
            return self._shape(blob)[1]
        best = (0, None, 0)
        for cut in range(int(0.4 * height), min(blob.shape[1] - int(0.3 * height), int(0.9 * height))):
            score, char = self._shape(blob[:, :cut])
            if char:
                best = max(best, (score, char, cut))
        rest = self._digits(blob[:, best[2]:], height) if best[1] else None
        return best[1] + rest if rest else None

    def light_power(self, screen, region, middle=None, left=None, flat=False):
        """Lực chiến chữ sáng dạng "19407 vạn", tính bằng vạn.

        Phải thấy đủ: các chữ số cao bằng nhau rồi tới đúng 3 chữ thấp v, a, n. Thiếu chữ số đầu thì "19407" thành
        "9407" trông như người yếu, nên còn xét vị trí: 'middle' là giữa dòng chữ, 'left' là mép trái của số.
        flat=True dùng khi có vệt sáng rộng nằm sau chữ.
        """
        x1, y1, x2, y2 = region
        gray = screen[y1:y2, x1:x2].min(axis=2)
        if flat:  # trừ nền: chỉ giữ nét chữ mảnh, bỏ vệt sáng rộng phía sau. Lấy rộng hơn vùng đọc để mép không bị sai.
            top, side = max(0, y1 - 20), max(0, x1 - 20)
            wide = cv2.morphologyEx(screen[top:y2 + 20, side:x2 + 20].min(axis=2), cv2.MORPH_TOPHAT, np.ones((15, 15), np.uint8))
            gray = wide[y1 - top:y2 - top, x1 - side:x2 - side]
        gray = gray.astype(float)
        low, high = np.percentile(gray, 10), gray.max()
        if high - low < 60:
            return None
        big = enlarge(np.clip((gray - low) / (high - low) * 255, 0, 255).astype(np.uint8))
        _, labels, stats, _ = cv2.connectedComponentsWithStats((big >= 128).astype(np.uint8))
        blobs = sorted((*map(int, s[:4]), i) for i, s in enumerate(stats) if i and s[4] >= 40)
        tall = max((h for *_, h, _ in blobs), default=0)
        first = next((k for k, b in enumerate(blobs) if b[3] > 0.85 * tall), None)
        if first is None:
            return None
        blobs = [b for b in blobs[first:] if b[3] > 0.55 * tall]
        count = next((k for k, b in enumerate(blobs) if b[3] <= 0.85 * tall), len(blobs))
        digits, word = blobs[:count], blobs[count:]
        if len(word) != 3 or any(b[3] > 0.85 * tall for b in word):
            return None
        start, end = x1 + digits[0][0] / 4, x1 + (word[-1][0] + word[-1][2]) / 4
        if middle is not None and abs((start + end) / 2 - middle) > 3 or left is not None and abs(start - left) > 4:
            return None
        text = [self._digits(np.where(labels == i, big, 0)[y:y + h, x:x + w], h) for x, y, w, h, i in digits]
        return int("".join(text)) if None not in text else None

    def home(self, screen):
        """{"kim_cuong": 22931, "vang": 67100000, "the_luc": [498, 360]}; mục không đọc chắc thì là None."""
        return {key: parse(key, self.text(screen, region)) for key, region in HOME_REGIONS.items()}


def parse(key, text):
    if text is None:
        return None
    if key == "the_luc":
        m = re.fullmatch(r"(\d+)/(\d+)", text)
        return [int(m[1]), int(m[2])] if m else None
    m = re.fullmatch(r"(\d+)(van)?", text)
    return int(m[1]) * (10000 if m[2] else 1) if m else None
