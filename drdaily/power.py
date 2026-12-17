"""Cửa sổ đang mở trên máy, đóng cửa sổ quản lý MuMu và tắt máy. Chỉ có tác dụng trên Windows."""
import os
import subprocess
from pathlib import Path

MANAGER = "mumunxmain.exe"  # cửa sổ quản lý các máy ảo; máy ảo là tiến trình riêng nên đóng nó không tắt máy ảo
SHELL = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd"}  # màn hình nền và thanh tác vụ
# Khung của ứng dụng Store: đã đóng thì Windows vẫn giữ cửa sổ, chỉ che đi (cloaked).
STORE = {"applicationframewindow", "windows.ui.core.corewindow"}
WM_CLOSE = 0x10
TOOL, APP, NOACTIVATE = 0x80, 0x40000, 0x08000000


def windows():
    """(hwnd, pid, tên tệp chạy) của các cửa sổ người dùng đang mở, kể cả đang thu nhỏ."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes as w
    user, kernel, dwm = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.WinDLL("dwmapi")
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = [callback, w.LPARAM]
    for f in (user.IsWindowVisible, user.GetWindowTextLengthW):
        f.argtypes = [w.HWND]
    user.GetWindow.argtypes, user.GetWindow.restype = [w.HWND, w.UINT], w.HWND
    user.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
    user.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    dwm.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    found = []

    def exe(pid):
        handle = kernel.OpenProcess(0x1000, False, pid)  # chỉ xin quyền đọc thông tin
        if not handle:
            return ""
        name, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        ok = kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
        kernel.CloseHandle(handle)
        return Path(name.value).name if ok else ""

    def each(hwnd, _):
        if not user.IsWindowVisible(hwnd) or not user.GetWindowTextLengthW(hwnd):
            return True
        style = user.GetWindowLongW(hwnd, -20)
        if not style & APP and (style & (TOOL | NOACTIVATE) or user.GetWindow(hwnd, 4)):  # 4: cửa sổ chủ
            return True
        cloaked = w.DWORD()  # khác 0 là đang bị che: ứng dụng đã đóng, hoặc cửa sổ ở màn hình ảo khác
        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        kind = ctypes.create_unicode_buffer(256)
        user.GetClassNameW(hwnd, kind, 256)
        # 2 (do Windows che) ở chương trình thường là đang nằm ở màn hình ảo khác: vẫn tính là đang mở.
        kind = kind.value.lower()
        if kind in SHELL or cloaked.value and (cloaked.value != 2 or kind in STORE):
            return True
        pid = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        found.append((hwnd, pid.value, exe(pid.value)))
        return True

    user.EnumWindows(callback(each), 0)
    return found


def others(ignore=()):
    """Tên các chương trình còn cửa sổ đang mở, không kể ứng dụng này, cửa sổ quản lý MuMu và các pid trong ignore."""
    skip = {os.getpid(), *ignore}
    return sorted({name or f"tiến trình {pid}" for _, pid, name in windows() if pid not in skip and name.lower() != MANAGER})


def close_manager():
    """Như bấm X trên cửa sổ quản lý MuMu. True nếu có cửa sổ để đóng."""
    mine = [hwnd for hwnd, _, name in windows() if name.lower() == MANAGER]
    if mine:
        import ctypes
        from ctypes import wintypes as w
        user = ctypes.WinDLL("user32")
        user.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        for hwnd in mine:
            user.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return bool(mine)


def shutdown():
    """Tắt máy, không ép đóng (/t lớn hơn 0 sẽ kèm /f): chương trình còn dữ liệu chưa lưu thì Windows giữ lại."""
    subprocess.run(["shutdown", "/s", "/t", "0"], check=True, capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
