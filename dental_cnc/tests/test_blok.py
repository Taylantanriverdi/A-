"""Yeni blok kazıma: PrimerMill 2'nin altın (golden) çıktılarıyla birebir karşılaştırma."""
from pathlib import Path

import pytest

from dentalcnc import blok

G = Path(__file__).resolve().parent / "golden_blok"


def _norm(t: str) -> list[str]:
    return [l.rstrip() for l in t.replace("\r\n", "\n").strip().split("\n")]


@pytest.mark.parametrize("ad,args", [
    ("123_T18_t3_y3_saat12", ("123", 18, 3, 3.0, "12")),
    ("AB-7_T20_t2_y2.5_saat6_d0.3_cizgisiz", ("AB-7", 20, 2, 2.5, "6", 0.3, False)),
    ("PM.4-2_T16_t1_y4_saat3", ("PM.4/2", 16, 1, 4.0, "3")),
    ("XYZ09_T25.5_t6_y5_saat9_d0.15", ("XYZ09", 25.5, 6, 5.0, "9", 0.15, True)),
])
def test_kazima_matches_primermill(ad, args):
    beklenen = (G / "Blok-Kazima-NC" / f"{ad}.nc").read_text(encoding="utf-8-sig")
    assert _norm("\n".join(blok.kazima_nc(*args))) == _norm(beklenen)


@pytest.mark.parametrize("ad,girdi,metin,kalinlik,kw", [
    ("ZY2_kisa_17_saat12", "ZY2_45_kisa.nc", "17", 18.0, dict(takim=3, yukseklik=3.0, konum="12")),
    ("ZY2_kisa_K-5_saat6_cizgisiz_d0.25", "ZY2_45_kisa.nc", "K-5", 20.0,
     dict(takim=2, yukseklik=2.5, konum="6", ref_cizgi=False, derin=0.25)),
    ("kucuk_is_kontrolsuz_A1_saat9", "kucuk_is.nc", "A1", 16.0, dict(takim=1, yukseklik=3.5, konum="9")),
])
def test_birlesik_matches_primermill(ad, girdi, metin, kalinlik, kw, tmp_path):
    beklenen = _norm((G / "Blok-Birlesik-Uret" / f"{ad}.nc").read_text(encoding="utf-8-sig"))
    hedef = blok.birlesik_uret(G / girdi, metin, kalinlik, tmp_path, **kw)
    assert beklenen[0] == f"(@@ dosya {hedef.name})"
    assert _norm(hedef.read_text(encoding="latin-1")) == beklenen[1:]


def test_blok_programi_cevrilir_ve_simule_edilir(tmp_path):
    from dentalcnc.config import MachineConfig
    from dentalcnc.simulator import Simulator
    from dentalcnc.translator import Translator
    from conftest import TEST_CONFIG
    cfg = MachineConfig.load(TEST_CONFIG)
    cfg.vars[4030] = 0.0
    r = Simulator(cfg).run(Translator(cfg).translate(blok.sadece_isim_nc("17", 18.0)))
    assert r.ok, (r.errors, r.limit_violations, r.unsupported)
    assert [(a, b) for _, a, b in r.tool_changes] == [(0, 2), (2, 0)]


def test_metin_temizle_ve_numara(tmp_path):
    assert blok.metni_temizle("çağ-5 ışık!") == "CAG-5 ISIK"
    k = tmp_path / "bloklar.csv"
    assert blok.sonraki_no(k) == 1
    blok.kaydet(k, "17", "is.nc", 18)
    assert blok.sonraki_no(k) == 18
