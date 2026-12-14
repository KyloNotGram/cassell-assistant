"""Dragon Raja: Thức Tỉnh - tự động chạy daily trên MuMu."""
import os
import sys
from pathlib import Path

# Phải đặt trước khi nạp numpy: mặc định OpenBLAS giữ bộ nhớ riêng cho từng nhân CPU,
# đủ để ứng dụng không mở nổi khi MuMu đã chiếm gần hết bộ nhớ.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

VERSION = "1.0.1"                    # tăng số này trước mỗi lần phát hành
REPO = "KyloNotGram/cassell-assistant"  # kho GitHub phát hành bản mới

FROZEN = getattr(sys, "frozen", False)  # đang chạy từ tệp exe
ROOT = Path(__file__).resolve().parent.parent  # hình mẫu và quy trình; với bản exe là thư mục giải nén tạm
HOME = Path(sys.executable).resolve().parent if FROZEN else ROOT  # nơi đặt ứng dụng, dữ liệu nằm cạnh đó
TEMPLATES = ROOT / "assets" / "templates"
FLOWS = ROOT / "flows"
DATA = HOME / "data"
GAME_PACKAGE = "com.vnlz.gp"
SCREEN_W, SCREEN_H = 1280, 720
