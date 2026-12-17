"""Cài đặt người dùng, lưu trong data/config.json."""
import copy
import json
import re

from . import DATA
from .bot import FAST

PATH = DATA / "config.json"
# nhãn: (hệ số các khoảng chờ thường, hệ số khoảng chờ ngay sau cú chạm)
SPEEDS = {"Chậm": (1, 1), "Thường": (FAST, 1), "Nhanh": (0.2, 0.7), "Rất nhanh": (0.1, 0.45)}
THEMES = ("Tự động", "Norma", "EVA")  # tự động: EVA khi chạy mục trong plan.EVA, còn lại là Norma
# Các mục bật sẵn ở bản cũ. Bản này mặc định tắt hết, nhưng cài đặt đã lưu từ trước thì vẫn phải chạy như cũ.
OLD_ON = """
    tro_ly tin_chi_1 shop_tinh_hach shop_doi_khang shop_thu can_quet_thuong can_quet_kho tiep_te xuong_hoi boc_que
    chieu_mo vong_bx ruong_hon_khi dien_tap odin giai_dau uy_thac song_gio tranh_ba doi_khang gia_cong kh_nguyen_to
    hu_canh_boss hu_canh_treo_may hu_canh_nang_cap kiem_vuc doi_khang_hoi ngay_tu_do roll_da_triet_gia li_xi_hoi
    cay_anh_dao nhat_ky_trang_vien thu qua_hu_canh qua_mien_phi the_vip phuc_loi da_tap_luyen da_the_luc tin_chi
""".split()
DEFAULTS = {
    "format": 2,              # 2: mọi mục mặc định tắt; cài đặt không có khóa này là của bản cũ
    "instance": "0",          # số máy ảo MuMu
    "allow_spend": False,     # cho phép quy trình có thể tốn Kim Cương
    "speed": "Thường",        # tốc độ thao tác, một trong SPEEDS
    "schedule_on": False,     # lịch hằng ngày
    "schedule_time": "05:10",   # giờ tự chạy thứ nhất
    "schedule_time2": "20:00",  # giờ tự chạy thứ hai
    "schedules": {            # lịch riêng, "days" là thứ trong tuần (0 là thứ 2)
        "tham_hiem": {"on": False, "days": [0, 1, 2, 3, 4, 5, 6], "time": "22:30"},
    },
    "catch_up": False,        # giờ hẹn trôi qua lúc máy tắt thì chạy bù
    "catch_up_delay": 5,      # số phút đợi trước khi chạy bù, tính từ lúc ứng dụng mở lại
    "background": False,      # bấm X thì ẩn xuống khay hệ thống, lịch vẫn chạy
    "auto_update": False,     # tự tải và cài bản mới
    "hide_player": False,     # không hiện avatar, tên, lực chiến của người chơi
    "hide_ip": False,         # che địa chỉ máy ảo trong nhật ký
    "close_manager": False,   # mở được máy ảo thì đóng cửa sổ quản lý MuMuPlayer
    "close_device": False,    # xong việc thì tắt máy ảo do ứng dụng mở
    "shutdown_pc": False,     # xong việc mà không còn cửa sổ nào khác thì tắt máy tính
    "theme": "Tự động",       # một trong THEMES
    "enabled": {},            # {id quy trình: bật/tắt}
    "options": {},            # {id quy trình: {khóa tùy chọn: nhãn đã chọn}}
}


def _upgrade(saved):
    """Cài đặt của bản cũ: ghi rõ những gì bản đó mặc định bật."""
    if saved and "format" not in saved and isinstance(saved.get("enabled", {}), dict):
        saved["enabled"] = {**dict.fromkeys(OLD_ON, True), **saved.get("enabled", {})}
        saved.setdefault("background", True)


def load():
    try:
        saved = json.loads(PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    _upgrade(saved)
    if "speed" not in saved and saved.get("fast") is False:  # cài đặt bản cũ: Thao tác nhanh đang tắt
        saved["speed"] = "Chậm"
    if saved.get("speed") not in SPEEDS:
        saved.pop("speed", None)
    if saved.get("theme") not in THEMES:
        saved.pop("theme", None)
    if "schedules" in saved:  # bỏ lịch không còn dùng, thêm lịch còn thiếu
        saved["schedules"] = {k: {**copy.deepcopy(v), **saved["schedules"].get(k, {})} for k, v in DEFAULTS["schedules"].items()}
    return {**copy.deepcopy(DEFAULTS), **{k: v for k, v in saved.items() if k in DEFAULTS}}


def pace(cfg):
    """Tham số tốc độ để tạo Bot."""
    speed, after_tap = SPEEDS[cfg["speed"]]
    return {"speed": speed, "after_tap": after_tap}


def save(cfg):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")


def is_enabled(cfg, flow):
    if flow.get("pending"):
        return False
    return cfg["enabled"].get(flow["id"], flow.get("default", False))


# ---- cấu hình đã lưu theo tên, xuất và nhập -----------------------------------
MARK = "cassell_assistant"      # đánh dấu tệp do ứng dụng này xuất
# Thuộc về máy này, không đi theo cấu hình. Trùng số máy ảo thì hai bản bấm chồng lên nhau.
OWN = ("instance", "background", "auto_update", "close_manager", "close_device", "shutdown_pc")
BACKUP = "Trước lần đổi gần nhất"


class ConfigError(Exception):
    pass


def folder():
    return PATH.parent / "cau_hinh"


def clean_name(name):
    """Tên dùng được làm tên tệp trên Windows, rỗng nếu không còn gì."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip(" .")[:40].strip(" .")
    return "" if re.fullmatch(r"(?i)con|prn|aux|nul|(com|lpt)\d", name.split(".")[0].strip()) else name


def saved_names():
    return sorted((p.stem for p in folder().glob("*.json")), key=lambda n: (n == BACKUP, n.lower()))


def saved_path(name):
    return folder() / f"{name}.json"


def write(cfg, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {MARK: 1, **{k: v for k, v in cfg.items() if k not in OWN}}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def read(path, current):
    """Cấu hình trong tệp, giữ số máy ảo của current. Tệp sai thì ConfigError, không nhận nửa vời."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise ConfigError(f"Không mở được tệp: {e.strerror}") from e
    except ValueError as e:
        raise ConfigError("Tệp không phải là cấu hình hợp lệ.") from e
    if not isinstance(data, dict) or MARK not in data:
        raise ConfigError("Tệp này không phải do Cassell Assistant xuất ra.")
    _upgrade(data)
    cfg = {**copy.deepcopy(DEFAULTS), **{k: v for k, v in data.items() if k in DEFAULTS}, **{k: current[k] for k in OWN if k in current}}
    _check(cfg)
    return cfg


def _check(cfg):
    from .schedule import MAX_DELAY, valid_time

    def need(ok, what):
        if not ok:
            raise ConfigError(f"Cấu hình trong tệp bị sai ở phần {what}.")

    for key, default in DEFAULTS.items():
        need(type(cfg[key]) is type(default), key)
    need(cfg["speed"] in SPEEDS, "tốc độ")
    need(cfg["theme"] in THEMES, "giao diện")
    need(valid_time(cfg["schedule_time"]) and valid_time(cfg["schedule_time2"]), "giờ chạy")
    need(0 <= cfg["catch_up_delay"] <= MAX_DELAY, "số phút chờ chạy bù")
    need(all(type(v) is bool for v in cfg["enabled"].values()), "các mục đang bật")
    need(all(type(o) is dict and all(type(v) is str or type(v) is list and all(type(x) is str for x in v) for v in o.values())
             for o in cfg["options"].values()), "tùy chọn")
    plans = {}
    for key, default in DEFAULTS["schedules"].items():
        s = cfg["schedules"].get(key, {})
        need(type(s) is dict, "lịch hẹn")
        s = plans[key] = {**copy.deepcopy(default), **{k: v for k, v in s.items() if k in default}}
        need(type(s["on"]) is bool and type(s["time"]) is str and valid_time(s["time"]) and type(s["days"]) is list
             and all(type(d) is int and 0 <= d <= 6 for d in s["days"]), "lịch hẹn")
    cfg["schedules"] = plans
