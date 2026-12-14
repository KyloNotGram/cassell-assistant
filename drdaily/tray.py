"""Biểu tượng ở khay hệ thống (cạnh đồng hồ) và việc chỉ cho mở một bản trên mỗi thư mục."""
import ctypes
import threading
import time
from ctypes import wintypes as W

from . import HOME

# Bản riêng của các DLL: đặt argtypes trên ctypes.windll sẽ ảnh hưởng tới tkinter và customtkinter.
user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
CLASS, TITLE = "CassellAssistantTray", str(HOME).lower()
ICON_EVENT, SHOW, STOP, NOTIFY = 0x8001, 0x8002, 0x8003, 0x8004  # WM_APP + n
WM_DESTROY, WM_LBUTTONUP, WM_RBUTTONUP, WM_TIMER = 0x0002, 0x0202, 0x0205, 0x0113
BALLOON_CLICK = 0x0405


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", W.HINSTANCE), ("hIcon", W.HICON), ("hCursor", W.HANDLE), ("hbrBackground", W.HBRUSH),
                ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]


class ICONDATA(ctypes.Structure):
    _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT), ("uCallbackMessage", W.UINT),
                ("hIcon", W.HICON), ("szTip", W.WCHAR * 128), ("dwState", W.DWORD), ("dwStateMask", W.DWORD),
                ("szInfo", W.WCHAR * 256), ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", W.HICON)]


def _sig(fn, result, *args):
    fn.restype, fn.argtypes = result, args


_sig(user32.DefWindowProcW, LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
_sig(user32.RegisterClassW, W.ATOM, ctypes.POINTER(WNDCLASS))
_sig(user32.CreateWindowExW, W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID)
_sig(user32.DestroyWindow, W.BOOL, W.HWND)
_sig(user32.FindWindowW, W.HWND, W.LPCWSTR, W.LPCWSTR)
_sig(user32.PostMessageW, W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
_sig(user32.GetMessageW, ctypes.c_int, ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
_sig(user32.DispatchMessageW, LRESULT, ctypes.POINTER(W.MSG))
_sig(user32.SetTimer, ctypes.c_size_t, W.HWND, ctypes.c_size_t, W.UINT, W.LPVOID)
_sig(user32.KillTimer, W.BOOL, W.HWND, ctypes.c_size_t)
_sig(user32.LoadImageW, W.HANDLE, W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT)
_sig(user32.CreatePopupMenu, W.HMENU)
_sig(user32.AppendMenuW, W.BOOL, W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR)
_sig(user32.TrackPopupMenu, ctypes.c_int, W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.LPVOID)
_sig(user32.DestroyMenu, W.BOOL, W.HMENU)
_sig(user32.SetForegroundWindow, W.BOOL, W.HWND)
_sig(user32.GetWindowThreadProcessId, W.DWORD, W.HWND, ctypes.POINTER(W.DWORD))
_sig(shell32.Shell_NotifyIconW, W.BOOL, W.DWORD, ctypes.POINTER(ICONDATA))
_sig(kernel32.GetModuleHandleW, W.HMODULE, W.LPCWSTR)
_sig(kernel32.CreateMutexW, W.HANDLE, W.LPVOID, W.BOOL, W.LPCWSTR)
_sig(kernel32.CloseHandle, W.BOOL, W.HANDLE)

_lock = None


def claim(wait=0):
    """True nếu đây là bản duy nhất đang mở từ thư mục này, đợi bản cũ tắt tối đa "wait" giây. Hai bản cùng chạy lịch sẽ bấm chồng lên nhau."""
    global _lock
    end = time.monotonic() + wait
    handle = kernel32.CreateMutexW(None, False, "CassellAssistant:" + TITLE.replace("\\", "/"))
    while handle and ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        if time.monotonic() >= end:
            return False
        time.sleep(0.3)
        handle = kernel32.CreateMutexW(None, False, "CassellAssistant:" + TITLE.replace("\\", "/"))
    _lock = handle  # giữ tới khi tiến trình tắt
    return True


def show_other(wait=15):
    """Gọi cửa sổ của bản đang mở lên. Bản đó có thể còn đang khởi động nên phải đợi."""
    end = time.monotonic() + wait
    while time.monotonic() < end:
        hwnd = user32.FindWindowW(CLASS, TITLE)
        if hwnd:
            pid = W.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            user32.AllowSetForegroundWindow(pid)
            return bool(user32.PostMessageW(hwnd, SHOW, 0, 0))
        time.sleep(0.3)
    return False


class Tray:
    """Chạy trong luồng riêng. on_show và on_quit được gọi từ luồng đó, đừng chạm vào tkinter trong chúng."""

    def __init__(self, name, icon, on_show, on_quit):
        self.name, self.icon, self.on_show, self.on_quit = name, str(icon), on_show, on_quit
        self.hwnd, self.shown, self.message = None, False, ""
        ready = threading.Event()
        self.thread = threading.Thread(target=self._loop, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(5)

    def notify(self, text):
        self.message = text
        user32.PostMessageW(self.hwnd, NOTIFY, 0, 0)

    def close(self):
        if self.hwnd:
            user32.PostMessageW(self.hwnd, STOP, 0, 0)
            self.thread.join(2)

    # ---- trong luồng của khay -----------------------------------------------
    def _loop(self, ready):
        try:
            self.proc = WNDPROC(self._on_message)  # phải giữ tham chiếu, không thì bị thu hồi
            self.restarted = user32.RegisterWindowMessageW("TaskbarCreated")
            module = kernel32.GetModuleHandleW(None)
            user32.RegisterClassW(ctypes.byref(WNDCLASS(lpfnWndProc=self.proc, hInstance=module, lpszClassName=CLASS)))
            # Cửa sổ thường (không hiện): loại chỉ nhận tin nhắn sẽ không biết lúc Explorer khởi động lại.
            hwnd = user32.CreateWindowExW(0, CLASS, TITLE, 0, 0, 0, 0, 0, None, None, module, None)
            if not hwnd:
                return
            self.handle = user32.LoadImageW(None, self.icon, 1, user32.GetSystemMetrics(49), user32.GetSystemMetrics(50), 0x10)
            self.hwnd = hwnd
            self._add()
        finally:
            ready.set()
        msg = W.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.DispatchMessageW(ctypes.byref(msg))
        user32.UnregisterClassW(CLASS, None)

    def _data(self, flags, **more):
        return ICONDATA(cbSize=ctypes.sizeof(ICONDATA), hWnd=self.hwnd, uID=1, uFlags=flags, uCallbackMessage=ICON_EVENT,
                        hIcon=self.handle, szTip=self.name, **more)

    def _add(self):
        self.shown = bool(shell32.Shell_NotifyIconW(0, ctypes.byref(self._data(1 | 2 | 4))))
        if self.shown:
            user32.KillTimer(self.hwnd, 1)
        else:  # vừa đăng nhập Windows, thanh tác vụ chưa sẵn sàng
            user32.SetTimer(self.hwnd, 1, 2000, None)

    def _menu(self):
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, 0, 1, f"Mở {self.name}")
        user32.AppendMenuW(menu, 0x800, 0, None)
        user32.AppendMenuW(menu, 0, 2, "Thoát hẳn")
        at = W.POINT()
        user32.GetCursorPos(ctypes.byref(at))
        user32.SetForegroundWindow(self.hwnd)  # không có dòng này thì bấm ra ngoài menu không đóng
        chosen = user32.TrackPopupMenu(menu, 0x100 | 0x2, at.x, at.y, 0, self.hwnd, None)
        user32.DestroyMenu(menu)
        if chosen == 1:
            self.on_show()
        elif chosen == 2:
            self.on_quit()

    def _on_message(self, hwnd, msg, wparam, lparam):
        if msg == ICON_EVENT:
            if lparam in (WM_LBUTTONUP, BALLOON_CLICK):
                self.on_show()
            elif lparam == WM_RBUTTONUP:
                self._menu()
        elif msg == SHOW:
            self.on_show()
        elif msg == NOTIFY:
            shell32.Shell_NotifyIconW(1, ctypes.byref(self._data(0x10, szInfo=self.message, szInfoTitle=self.name, dwInfoFlags=1)))
        elif msg == WM_TIMER or msg == self.restarted:
            self._add()
        elif msg == STOP:
            user32.DestroyWindow(hwnd)
        elif msg == WM_DESTROY:
            shell32.Shell_NotifyIconW(2, ctypes.byref(self._data(0)))
            user32.PostQuitMessage(0)
        else:
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
        return 0
