"""Avatar, tên và lực chiến của người chơi, cắt từ góc trái dưới của sảnh.

Tên là chữ tự do (có dấu, ký hiệu, chữ Hán) nên không đọc thành văn bản mà giữ nguyên nét chữ của game,
nền trong suốt; giao diện tô lại bằng màu của theme. Lưu trong data/player.
"""
import cv2
import numpy as np

from . import DATA
from .vision import read_image, write_image

FOLDER = DATA / "player"
FACE, RADIUS = (50, 667), 32
NAME = (100, 644, 330, 677)
POWER = (100, 677, 330, 701)
GAP = 34                # khoảng trống rộng hơn mức này là hết chữ, sau đó là huy hiệu
LABEL_GAP = 14          # khoảng trống giữa chữ "LC" và con số
DARK, LIGHT = 50, 84    # chữ gần đen; sáng hơn LIGHT là nền
SCALE = 3


def _ink(screen, box):
    """Độ đậm của chữ trong vùng (0-255), đã cắt sát hai bên. None nếu không ra hình chữ."""
    x1, y1, x2, y2 = box
    part = screen[y1:y2, x1:x2]
    part = cv2.resize(part, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC).max(axis=2).astype(float)
    ink = np.clip((LIGHT - part) / (LIGHT - DARK), 0, 1)
    columns = np.flatnonzero((ink > 0.6).sum(axis=0) >= 2)
    if not len(columns):
        return None
    end = next((i for i in range(1, len(columns)) if columns[i] - columns[i - 1] > GAP * SCALE), len(columns))
    left, right = max(0, columns[0] - 2), columns[end - 1] + 3
    ink = ink[:, left:right]
    # Nền tối lẫn vào thì mực quá nhiều, hoặc dính mép trên dưới thành mảng.
    if ink.shape[1] < 12 * SCALE or not 0.02 < ink.mean() < 0.4 or max(ink[0].mean(), ink[-1].mean()) > 0.05:
        return None
    return (ink ** 0.6 * 255).astype(np.uint8)  # nét mảnh thu nhỏ lại sẽ mờ, nên làm đậm lên


def _drop_label(ink):
    """Bỏ chữ "LC" đứng trước con số."""
    columns = np.flatnonzero(ink.max(axis=0) > 150)
    for a, b in zip(columns, columns[1:]):
        if b - a > LABEL_GAP * SCALE:
            return ink[:, b - 2:]
    return ink


def extract(screen):
    """{"avatar": ảnh màu vuông, "name": độ đậm, "power": độ đậm} từ ảnh sảnh, None nếu chữ không rõ."""
    name, power = _ink(screen, NAME), _ink(screen, POWER)
    if name is None or power is None:
        return None
    x, y = FACE
    return {"avatar": screen[y - RADIUS:y + RADIUS, x - RADIUS:x + RADIUS].copy(), "name": name, "power": _drop_label(power)}


def update(screen):
    """Đọc và lưu. Trả về False, giữ ảnh cũ, nếu lần này không rõ."""
    found = extract(screen)
    if not found:
        return False
    try:
        for key, image in found.items():
            write_image(FOLDER / f"{key}.png", image)
    except OSError:  # chỉ để hiện cho đẹp, không được làm hỏng lượt chạy
        return False
    return True


def stamp():
    """Thay đổi mỗi khi có ảnh mới, 0 nếu chưa đọc lần nào."""
    try:
        return (FOLDER / "power.png").stat().st_mtime_ns
    except OSError:
        return 0


def load():
    try:
        return {key: read_image(FOLDER / f"{key}.png") for key in ("avatar", "name", "power")}
    except (OSError, cv2.error):
        return None
