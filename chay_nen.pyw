"""Windows gọi tệp này lúc đăng nhập (Cài Đặt, Khởi động cùng Windows): mở ứng dụng ẩn ở khay hệ thống."""
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from drdaily.__main__ import main  # noqa: E402

sys.exit(main(["nen"]))
