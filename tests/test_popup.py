from pathlib import Path

from drdaily import bot as B
from drdaily.vision import Templates, read_image


def test_pack_offer_is_closed_by_its_own_x():
    screen = read_image(Path(__file__).parent / "popup" / "goi_nap.png")
    bot = B.Bot(None, log=lambda *_: None, templates=Templates())
    taps = []
    bot.tap, bot.sleep = (lambda *at: taps.append(at)), (lambda s: None)
    assert bot.dismiss_popup(screen)
    assert taps == [B.AD_CLOSE]


def test_mumu_ad_is_closed_by_the_x_beside_remove_ads():
    screen = read_image(Path(__file__).parent / "popup" / "quang_cao_mumu.png")
    bot = B.Bot(None, log=lambda *_: None, templates=Templates())
    taps = []
    bot.tap, bot.sleep = (lambda *at: taps.append(at)), (lambda s: None)
    assert bot.dismiss_popup(screen)
    assert taps == [(1104, 93)]  # không bao giờ là "Remove Ads" (1034, 93) hay "Download now"
