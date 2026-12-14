"""Ba cách ngắt một lượt chạy: dừng ngay, dừng sau trận, bỏ qua mục đang làm."""
import threading


class Control(threading.Event):
    """Chính nó là cờ "dừng ngay" mà Bot vẫn dùng; 'after' là cờ "dừng ở cuối trận"."""

    def __init__(self):
        super().__init__()
        self.after = threading.Event()
        self.dropped = set()  # id các mục người dùng bảo bỏ qua trong lượt này
        self._skip = False
        self._guard = threading.Lock()

    def reset(self):
        with self._guard:
            self._skip = False
            self.after.clear()
            self.clear()

    def stop(self):
        """Dừng hẳn luôn thắng: yêu cầu bỏ qua đang chờ bị hủy, kẻo lượt chạy lại tự đi tiếp."""
        with self._guard:
            self._skip = False
            self.set()

    def finish(self):
        """Đánh nốt trận đang dở (hoặc làm nốt mục đang dở) rồi dừng."""
        with self._guard:
            self._skip = False
            self.after.set()

    def skip(self, gentle):
        """Sang mục kế. gentle: đánh nốt trận đang dở trước đã."""
        with self._guard:
            if not self.is_set() and not self.after.is_set():
                self._skip = True
                (self.after if gentle else self).set()

    def take_skip(self):
        """True nếu lần ngắt vừa rồi là bỏ qua; xóa yêu cầu đó để chạy mục kế."""
        with self._guard:
            if not self._skip:
                return False
            self._skip = False
            self.after.clear()
            self.clear()
            return True
