"""Quảng cáo tải game CloverTales hiện giữa màn chờ: nhận ra đúng và không nhận nhầm màn khác."""
import numpy as np

from drdaily.vision import Templates


def test_clovertales_download_ad_is_recognised():
    t = Templates()
    tpl = t.get("ad_clovertales_download")
    screen = np.full((720, 1280, 3), 0, np.uint8)
    h, w = tpl.shape[:2]
    screen[566:566 + h, 552:552 + w] = tpl
    m = t.find(screen, "ad_clovertales_download")
    assert m and m.center == (641, 590)


def test_clovertales_download_ad_not_matched_on_empty_screen():
    t = Templates()
    screen = np.full((720, 1280, 3), 0, np.uint8)
    assert not t.find(screen, "ad_clovertales_download")
