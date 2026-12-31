"""Native Windows notification icon, without optional Python dependencies."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import os
import struct
import tempfile
import threading

ICON_PATH = Path(__file__).resolve().parent / "phonebox" / "glucobox" / "icon.png"
WM_CLOSE, WM_DESTROY, WM_NULL = 0x10, 0x02, 0
WM_TRAY = 0x8001
WM_LBUTTONUP, WM_RBUTTONUP = 0x202, 0x205
OPEN, QUIT = 1, 2


def ico_bytes(png):
    """Wrap the original PNG in a Vista+ ICO container, without altering artwork."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid icon")
    width, height = struct.unpack_from(">II", png, 16)
    if not (1 <= width <= 256 and 1 <= height <= 256):
        raise ValueError("Unsupported icon size")
    return (struct.pack("<HHH", 0, 1, 1) +
            struct.pack("<BBBBHHII", width % 256, height % 256, 0, 0, 1, 32, len(png), 22) + png)


class Tray:
    def __init__(self, emit):
        self.emit = emit
        self.closing = threading.Event()
        self.thread = None
        self.hwnd = None
        self.post = None

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name="GlucoBoxTray")
        self.thread.start()

    def _run(self):
        try:
            self._windows_loop()
        except Exception:
            pass
        finally:
            self.hwnd = None
            if not self.closing.is_set():
                self.emit("tray_error", "")

    def stop(self):
        self.closing.set()
        if self.hwnd and self.post:
            self.post(self.hwnd, WM_CLOSE, 0, 0)
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=1)

    def _windows_loop(self):
        user = C.WinDLL("user32", use_last_error=True)
        shell = C.WinDLL("shell32", use_last_error=True)
        kernel = C.WinDLL("kernel32", use_last_error=True)
        LRESULT = C.c_ssize_t
        WPARAM, LPARAM = C.c_size_t, C.c_ssize_t
        WNDPROC = C.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, WPARAM, LPARAM)

        class WNDCLASS(C.Structure):
            _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC),
                        ("cbClsExtra", C.c_int), ("cbWndExtra", C.c_int),
                        ("hInstance", W.HINSTANCE), ("hIcon", W.HANDLE),
                        ("hCursor", W.HANDLE), ("hbrBackground", W.HANDLE),
                        ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]

        class GUID(C.Structure):
            _fields_ = [("Data1", W.DWORD), ("Data2", W.WORD), ("Data3", W.WORD), ("Data4", C.c_ubyte * 8)]

        class NOTIFYICONDATA(C.Structure):
            _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT),
                        ("uFlags", W.UINT), ("uCallbackMessage", W.UINT), ("hIcon", W.HANDLE),
                        ("szTip", W.WCHAR * 128), ("dwState", W.DWORD), ("dwStateMask", W.DWORD),
                        ("szInfo", W.WCHAR * 256), ("uTimeoutOrVersion", W.UINT),
                        ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD),
                        ("guidItem", GUID), ("hBalloonIcon", W.HANDLE)]

        def bind(dll, name, result, *args):
            fn = getattr(dll, name)
            fn.restype = result
            fn.argtypes = args
            return fn

        module = bind(kernel, "GetModuleHandleW", W.HINSTANCE, W.LPCWSTR)(None)
        register = bind(user, "RegisterClassW", W.ATOM, C.POINTER(WNDCLASS))
        unregister = bind(user, "UnregisterClassW", W.BOOL, W.LPCWSTR, W.HINSTANCE)
        create = bind(user, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD,
                      C.c_int, C.c_int, C.c_int, C.c_int, W.HWND, W.HANDLE, W.HINSTANCE, C.c_void_p)
        default = bind(user, "DefWindowProcW", LRESULT, W.HWND, W.UINT, WPARAM, LPARAM)
        destroy = bind(user, "DestroyWindow", W.BOOL, W.HWND)
        post_quit = bind(user, "PostQuitMessage", None, C.c_int)
        self.post = bind(user, "PostMessageW", W.BOOL, W.HWND, W.UINT, WPARAM, LPARAM)
        registered_message = bind(user, "RegisterWindowMessageW", W.UINT, W.LPCWSTR)("TaskbarCreated")
        load_image = bind(user, "LoadImageW", W.HANDLE, W.HINSTANCE, W.LPCWSTR, W.UINT, C.c_int, C.c_int, W.UINT)
        destroy_icon = bind(user, "DestroyIcon", W.BOOL, W.HANDLE)
        notify = bind(shell, "Shell_NotifyIconW", W.BOOL, W.DWORD, C.POINTER(NOTIFYICONDATA))
        create_menu = bind(user, "CreatePopupMenu", W.HANDLE)
        append_menu = bind(user, "AppendMenuW", W.BOOL, W.HANDLE, W.UINT, C.c_size_t, W.LPCWSTR)
        destroy_menu = bind(user, "DestroyMenu", W.BOOL, W.HANDLE)
        foreground = bind(user, "SetForegroundWindow", W.BOOL, W.HWND)
        cursor = bind(user, "GetCursorPos", W.BOOL, C.POINTER(W.POINT))
        popup = bind(user, "TrackPopupMenu", W.UINT, W.HANDLE, W.UINT, C.c_int, C.c_int, C.c_int, W.HWND, C.c_void_p)
        get_message = bind(user, "GetMessageW", C.c_int, C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
        translate = bind(user, "TranslateMessage", W.BOOL, C.POINTER(W.MSG))
        dispatch = bind(user, "DispatchMessageW", LRESULT, C.POINTER(W.MSG))
        data = NOTIFYICONDATA()
        data.cbSize = C.sizeof(data)
        name = f"GlucoBoxTray_{os.getpid()}"
        hicon = None

        def add_icon():
            if notify(0, C.byref(data)):
                self.emit("tray_ready", "")
            else:
                self.emit("tray_error", "")

        def menu(hwnd):
            handle = create_menu()
            if not handle:
                return
            try:
                append_menu(handle, 0, OPEN, "Ouvrir GlucoBox")
                append_menu(handle, 0, QUIT, "Quitter")
                point = W.POINT()
                if not cursor(C.byref(point)):
                    return
                foreground(hwnd)
                choice = popup(handle, 0x102, point.x, point.y, 0, hwnd, None)
                self.post(hwnd, WM_NULL, 0, 0)
                if choice == OPEN:
                    self.emit("tray_open", "")
                elif choice == QUIT:
                    self.emit("tray_quit", "")
            finally:
                destroy_menu(handle)

        @WNDPROC
        def proc(hwnd, msg, wparam, lparam):
            if msg == WM_TRAY:
                if lparam == WM_LBUTTONUP:
                    self.emit("tray_open", "")
                elif lparam == WM_RBUTTONUP:
                    menu(hwnd)
                return 0
            if registered_message and msg == registered_message:
                if not self.closing.is_set():
                    add_icon()
                return 0
            if msg == WM_CLOSE:
                destroy(hwnd)
                return 0
            if msg == WM_DESTROY:
                if data.hWnd:
                    notify(2, C.byref(data))
                post_quit(0)
                return 0
            return default(hwnd, msg, wparam, lparam)

        # Load the unchanged GDH artwork as a native HICON.
        with tempfile.TemporaryDirectory(prefix="GlucoBoxIcon-") as temp:
            path = Path(temp) / "glucobox.ico"
            path.write_bytes(ico_bytes(ICON_PATH.read_bytes()))
            hicon = load_image(None, str(path), 1, 0, 0, 0x50)
        if not hicon:
            raise C.WinError(C.get_last_error())
        wc = WNDCLASS()
        wc.lpfnWndProc, wc.hInstance, wc.lpszClassName = proc, module, name
        atom = register(C.byref(wc))
        try:
            if not atom:
                raise C.WinError(C.get_last_error())
            self.hwnd = create(0, name, name, 0, 0, 0, 0, 0, None, None, module, None)
            if not self.hwnd:
                raise C.WinError(C.get_last_error())
            data.hWnd, data.uID, data.uFlags = self.hwnd, 1, 7
            data.uCallbackMessage, data.hIcon, data.szTip = WM_TRAY, hicon, "GlucoBox"
            if self.closing.is_set():
                destroy(self.hwnd)
                return
            add_icon()
            msg = W.MSG()
            while True:
                result = get_message(C.byref(msg), None, 0, 0)
                if result == -1:
                    raise C.WinError(C.get_last_error())
                if result == 0:
                    break
                translate(C.byref(msg))
                dispatch(C.byref(msg))
        finally:
            if self.hwnd:
                notify(2, C.byref(data))
                destroy(self.hwnd)
            if atom:
                unregister(name, module)
            destroy_icon(hicon)
