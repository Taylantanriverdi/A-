"""İşe başlamadan otomatik kontroller (pencere yok): engelleyici (BLOCK) varsa iş başlamaz."""
from __future__ import annotations

OK, WARN, BLOCK = "ok", "warn", "block"
ICON = {OK: ("✔", "#2ecc71"), WARN: ("⚠", "#f5a623"), BLOCK: ("✖", "#ff4d4f")}


def preflight_items(ctl, report, start_line: int = 1) -> list[tuple[str, str]]:
    """(seviye, metin) listesi. BLOCK varsa iş başlatılamaz."""
    items: list[tuple[str, str]] = []
    st = ctl.status.state
    if not ctl.is_connected:
        items.append((BLOCK, "Kart bağlı değil"))
    elif st.startswith("Alarm"):
        items.append((BLOCK, "Makine ALARM durumunda: Üretim › RESET, gerekirse HOME"))
    elif st != "Idle":
        items.append((WARN, f"Makine durumu '{st}' (Hazır değil)"))
    else:
        items.append((OK, "Makine hazır"))

    if ctl.homed:
        items.append((OK, "HOME yapıldı"))
    else:
        # PrimerMill 2 gibi: HOME olmadan konum bilinmez; is (ozellikle kaldigi yerden devam) baslatilmaz
        items.append((BLOCK, "HOME yapılmadı: konum bilinmiyor. Üretim › HOME yapın"))

    if report is None:
        items.append((BLOCK, "Dosya analiz edilmedi"))
        return items
    if report.ok:
        items.append((OK, "Analiz: UYGUN (limit, G-code, takım akışı)"))
    else:
        n = len(report.errors) + len(report.limit_violations) + len(report.unsupported)
        items.append((WARN, f"Analizde {n} sorun var (rapora bakın)"))

    if ctl.state.tc_pending:
        items.append((BLOCK, f"Takım değişimi yarım kaldı ({ctl.state.tc_pending}): mildeki takımı kontrol edip "
                             "Takımlar › Magazin › 'Mildeki takımı elle ayarla' ile kaydedin"))
    sr = getattr(ctl, "job_stock", None)
    if sr is not None and sr.crash_lines:
        items.append((WARN, "ÇARPIŞMA RİSKİ: G0 ile diskte kalan malzemeye dalış, satır "
                            + ", ".join(str(x) for x in sr.crash_lines[:6])))
    tool = ctl.state.tool
    if start_line <= 1:
        if tool == 0:
            items.append((OK, "Milde takım yok (T0), program boş milde başlar"))
        else:
            items.append((BLOCK, f"Milde T{tool} var: program boş milde başlamalı "
                                 "(Takımlar → Pens aç / T0 yap veya T0 M6)"))

    needed = sorted({b for _, _, b in report.tool_changes if b > 0})
    auto = not ctl.cfg.manual_tool_change
    for n in needed:
        info = ctl.state.tool_info(n)
        name = f" ({info['name']})" if info["name"] else ""
        if auto and not info["present"]:
            items.append((BLOCK, f"T{n}{name} magazinde değil (Takımlar → Magazin tablosu)"))
            continue
        need_min = report.tool_cut_s.get(n, 0.0) / 60.0
        left = ctl.state.tool_left_min(n)
        if left <= 0:
            items.append((WARN, f"T{n}{name}: frez ömrü dolmuş (kalan {left:.0f} dk)"))
        elif need_min * 1.1 > left:
            items.append((WARN, f"T{n}{name}: bu iş ~{need_min:.0f} dk, kalan ömür {left:.0f} dk"))
        else:
            items.append((OK, f"T{n}{name}: kalan ömür {left:.0f} dk (bu iş ~{need_min:.0f} dk)"))
    if not auto and needed:
        items.append((OK, f"Manuel değişim: {', '.join(f'T{n}' for n in needed)} elle takılacak"))
    return items
