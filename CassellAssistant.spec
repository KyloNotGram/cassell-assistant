# Dùng qua xuat_exe.bat
from PyInstaller.utils.hooks import collect_data_files

a = Analysis(["khoi_dong.py"], datas=[("assets", "assets"), ("flows", "flows"), *collect_data_files("customtkinter")],
             excludes=["pytest", "_pytest"])
a.binaries = [b for b in a.binaries if "opencv_videoio_ffmpeg" not in b[0]]  # 28 MB chỉ để đọc video
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="CassellAssistant", icon="assets/art/app.ico", console=False, upx=False)
