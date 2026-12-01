"""DentalMill arayuzu icin ekransiz (offscreen) duman testleri."""
import os
import shutil
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QSettings  # noqa: E402

from dentalcnc.config import DEFAULT_CONFIG, MachineConfig  # noqa: E402
from test_translator import SAMPLE  # noqa: E402
from conftest import TEST_CONFIG  # noqa: E402

A1 = Path("/tmp/claude-0/-home-user-A-/3c7e98c9-798c-5762-ac3a-05429c0922b6/scratchpad/up1/tttt/"
          "A1 14 ST20250507_2038.nc")


@pytest.fixture(scope="session")
def app():
    from dentalcnc.gui.theme import QSS
    a = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    a.setStyleSheet(QSS)
    return a


def wait_until(app, cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    app.processEvents()
    return cond()


@pytest.fixture
def win(app, tmp_path):
    from dentalcnc.gui.main_window import MainWindow
    cfg_path = tmp_path / "machine.json"
    shutil.copy(TEST_CONFIG, cfg_path)
    ui = QSettings(str(tmp_path / "ui.ini"), QSettings.IniFormat)
    ui.setValue("conn/demo_speed", 0.0)          # testlerde sahte kart aninda calissin
    ui.setValue("sim/live_auto_open", "false")   # testlerde tarayici acilmasin
    ui.setValue("conn/auto", "false")            # testlerde otomatik baglanma / HOME yok
    ui.setValue("start/home", "false")
    w = MainWindow(MachineConfig.load(cfg_path), state_path=tmp_path / "state.json",
                   settings=ui)
    w.quiet = True
    w.job.quiet = True
    yes = lambda *a: True  # noqa: E731
    for widget in (w.machine, w.spindle, w.tools, w.calib, w.settings_tab, w.maint, w.production, w.slots):
        widget.confirm = yes
    w.calib.confirm_danger = lambda *a: True
    w.ctl.pause_handler = lambda text, code: True
    w.show()
    yield w
    w.close()
    app.processEvents()


def connect(app, w, homed=True):
    w.ctl.connect_board("fake")
    assert wait_until(app, lambda: w.ctl.is_connected and w.dro.last_state == "Idle")
    w.ctl.homed = homed          # testlerde makine HOME yapilmis sayilir (HOME yoksa is baslamaz)
    return w.ctl.transport


def idle(app, w, timeout=15):
    return wait_until(app, lambda: not w.ctl.worker.busy and w.ctl.worker.queued == 0, timeout)


def test_window_constructs(win):
    assert win.windowTitle() == "TMOT · 5 Eksen Dental Freze"
    assert win.tabs.count() == 6  # İş, Takımlar, Kalibrasyon, Ayarlar, Bakım, Konsol
    assert not win.jog.buttons[("X", 1)].isEnabled()  # bagli degilken jog kapali


def test_connect_and_jog_updates_dro(app, win):
    fake = connect(app, win)
    assert win.jog.buttons[("X", 1)].isEnabled()
    x0 = fake.m["X"]
    win.ctl.jog("X", -5.0, 1000)
    assert wait_until(app, lambda: abs(fake.m["X"] - (x0 - 5)) < 1e-6)
    assert wait_until(app, lambda: win.dro.mach["X"].text().strip() == f"{x0 - 5:.3f}")


def test_jog_outside_travel_is_rejected(app, win):
    connect(app, win)
    win.ctl.jog("Z", 50.0, 1000)  # Z max +2.9
    assert wait_until(app, lambda: hasattr(win, "last_error"))
    assert "error:15" in win.last_error[1]


def test_full_job_through_gui(app, win, tmp_path):
    fake = connect(app, win)
    nc = tmp_path / "iş.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    pauses = []
    win.ctl.pause_handler = lambda text, code: pauses.append(code) or True
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    assert win.job.report.ok
    assert "UYGUN" in win.job.report_view.toPlainText()
    assert win.job.start_btn.isEnabled()
    win.job.start(confirm=False)
    assert not win.jog.buttons[("X", 1)].isEnabled()   # is sirasinda jog kapali
    assert not win.console.mdi.isEnabled()
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 30)
    ok, msg = win.job.finished_message
    assert ok, msg
    assert pauses == [1001, 2001, 4001, 1000, 2000]
    assert win.ctl.state.tool == 0
    assert win.job.progress.value() == win.job.progress.maximum()
    assert not fake.overflow
    assert idle(app, win)
    assert win.jog.buttons[("X", 1)].isEnabled()


def test_job_cancel_at_pause(app, win, tmp_path):
    connect(app, win)
    nc = tmp_path / "iş.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.ctl.pause_handler = lambda text, code: False
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    win.job.start(confirm=False)
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 30)
    ok, msg = win.job.finished_message
    assert not ok and "durduruldu" in msg


def test_tool_change_and_t0_from_tools_tab(app, win):
    fake = connect(app, win)
    win.tools.tool_spin.setValue(3)
    win.tools.change_btn.click()
    assert wait_until(app, lambda: win.ctl.state.tool == 3, 15)
    assert idle(app, win)
    assert "3" in win.ctl.state.ref_touch
    assert win.tools.cur_lbl.text() == "T3"
    win.tools.check_btn.click()  # M100: ayni boy, hata yok
    assert idle(app, win)
    assert not hasattr(win, "last_error")
    win.tools.t0_btn.click()
    assert wait_until(app, lambda: win.ctl.state.tool == 0, 10)
    assert fake.cfg.io["out_clamp_open"] in fake.outputs


def test_mode_toggle_saves_var(app, win):
    win.tools.auto.setChecked(True)
    assert MachineConfig.load(win.cfg.path).var(4030) == 0.0
    assert win.tools.tool_spin.maximum() == 6
    win.tools.manual.setChecked(True)
    assert MachineConfig.load(win.cfg.path).var(4030) == 1.0


def test_calibration_writes_temp_config_only(app, win):
    real_before = Path(DEFAULT_CONFIG).read_bytes()
    fake = connect(app, win)
    win.ctl.commands(["G53 G0 X-120 Y-70 Z-30 A23 B5"], "test hareketi")
    assert idle(app, win)
    assert wait_until(app, lambda: abs(win.ctl.status.mpos.get("Y", 0) + 70) < 1e-6)
    win.calib.save_slot(2)
    win.calib.save_sensor()
    cfg = MachineConfig.load(win.cfg.path)
    assert cfg.var(4010) == pytest.approx(-120)
    assert cfg.var(4012) == pytest.approx(-70)
    assert cfg.var(4017) == pytest.approx(23)
    assert cfg.var(4018) == pytest.approx(5)
    assert cfg.var(4020) == pytest.approx(-120) and cfg.var(4021) == pytest.approx(-70)
    assert "_aciklama" in Path(win.cfg.path).read_text()  # aciklamalar korundu
    assert Path(DEFAULT_CONFIG).read_bytes() == real_before
    # G54 sifirlama: karttan okunup config'e yazilir
    win.calib.zero_axis("X")
    assert wait_until(app, lambda: MachineConfig.load(win.cfg.path).positions["g54"]["X"]
                      == pytest.approx(-120), 10)
    assert fake.g54["X"] == pytest.approx(-120)


def test_settings_upload_and_read(app, win):
    fake = connect(app, win)
    win.settings_tab.table.item(0, 0).setText("800")  # X adim/mm
    win.settings_tab.upload()
    assert idle(app, win)
    assert fake.settings[100] == "800.0000"
    assert MachineConfig.load(win.cfg.path).axes["X"]["steps_per_unit"] == 800
    win.settings_tab.read_btn.click()
    assert wait_until(app, lambda: "$100=800.0000" in win.settings_tab.out.toPlainText())


def test_mdi_and_console(app, win):
    fake = connect(app, win)
    win.console.mdi.setText("M3 S15000")
    win.console.send()
    assert idle(app, win)
    assert fake.spindle_on and fake.spindle_speed == 15000
    assert wait_until(app, lambda: win.dro.speed.text().startswith("S 15000"))
    assert "M3 S15000" in win.console.view.toPlainText()


def test_pause_dialog_text():
    from dentalcnc.gui.widgets.dialogs import describe
    assert describe(1002)[2] == 2 and "TUTUN" in describe(1002)[0]
    assert "TAKIN" in describe(2003)[0]
    assert "ÖLÇÜLDÜ" in describe(4001)[0]


@pytest.mark.skipif(not A1.exists(), reason="gerçek hyperDENT dosyası yok")
def test_real_file_preview_loads_fast(app, win):
    t0 = time.time()
    win.job.load_file(A1)
    assert wait_until(app, lambda: win.job.report is not None, 30)
    assert win.job.report.ok
    assert time.time() - t0 < 10


def test_open_3d_simulation(app, win, tmp_path):
    nc = tmp_path / "iş.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    assert win.job.sim_btn.isEnabled()
    win.job.open_simulation()
    assert wait_until(app, lambda: win.job.last_sim_page is not None, 30)
    page = Path(win.job.last_sim_page)
    assert page == tmp_path / "simulasyon" / "index.html"
    for name in ("data.js", "three.min.js", "OrbitControls.js"):
        assert (page.parent / name).exists()
    assert "window.SIMDATA=" in (page.parent / "data.js").read_text()
    assert win.job.sim_btn.isEnabled()


def test_demo_speed_selector(app, win):
    win.tabs.setCurrentIndex(3)                  # Ayarlar sayfasi (baglanti burada)
    win.conn.mode.setCurrentIndex(win.conn.mode.findData("fake"))
    assert win.conn.speed.isVisible()
    win.conn.speed.setCurrentIndex(win.conn.speed.findData(5.0))
    assert win.ctl.demo_speed == 5.0


def test_live_sim_follows_machine(app, win):
    """Canli 3B: yerel sunucu makinenin anlik durumunu verir (konum, pens, spindle, takim)."""
    import json
    import urllib.request
    url = win.live_server.url
    page = urllib.request.urlopen(url, timeout=3).read().decode()
    assert "SIMLIVE" in page
    assert "window.SIMLIVE=" in urllib.request.urlopen(url + "data.js", timeout=3).read().decode()
    st = lambda: json.loads(urllib.request.urlopen(url + "state", timeout=3).read())  # noqa: E731
    assert st()["conn"] == ""
    connect(app, win)
    assert wait_until(app, lambda: st()["conn"] != "", 5)
    win.ctl.grbl.command("G4 P0")
    win.ctl.grbl.command("M64 P0")
    win.ctl.grbl.command("S22000 M3")
    win.ctl.grbl.command("G53 G0 X-20")
    assert wait_until(app, lambda: abs(st()["m"][0] + 20) < 1e-3, 5)
    s = st()
    assert s["clamp"] == 1 and s["rpm"] == 22000
    win.ctl.grbl.command("M65 P0")
    win.ctl.grbl.command("M5")
    assert wait_until(app, lambda: st()["clamp"] == 0 and st()["rpm"] == 0, 5)


def test_export_stl(app, win, tmp_path):
    nc = tmp_path / "iş.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    out = tmp_path / "iş.stl"
    win.job.export_stl(out)
    assert wait_until(app, lambda: win.job.last_stl is not None, 60)
    r = win.job.last_stl
    assert "error" not in r, r
    data = out.read_bytes()
    n = int.from_bytes(data[80:84], "little")
    assert n == r["triangles"] > 100 and len(data) == 84 + 50 * n


def test_ctrl_arrows_in_text_field_do_not_jog(app, win):
    fake = connect(app, win)
    before = dict(fake.m)
    win.tabs.setCurrentWidget(win.console)
    win.console.mdi.setFocus()
    app.processEvents()
    win._key_jog("X", 1, "Ctrl+Right")
    app.processEvents()
    time.sleep(0.3)
    assert fake.m == before
    win.console.mdi.clearFocus()
    win.tabs.setFocus()
    app.processEvents()
    win._key_jog("X", -1, "Ctrl+Left")      # X=0.9: +yon yazilim limitine takilir
    assert wait_until(app, lambda: fake.m["X"] != before["X"], 5)


def test_commands_do_not_drop_connection(app, win):
    """Regresyon: her gorev bitisinde 'baglanti koptu' sinyali gidiyordu."""
    connect(app, win)
    drops = []
    win.ctl.connected_changed.connect(lambda ok, d: drops.append(ok))
    win.ctl.command("G4 P0")
    win.ctl.command("M5")
    assert idle(app, win)
    app.processEvents()
    assert drops == [] and win.conn.connected and win.dro.last_state != "Bağlantı yok"


def test_preflight_blocks_missing_tool_and_logs_history(app, win, tmp_path):
    from dentalcnc.gui.widgets.preflight import BLOCK
    win.ctl.cfg.vars[4030] = 0.0                         # otomatik magazin
    connect(app, win)
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    win.ctl.state.tool_info(1)["present"] = False
    win.job.start(confirm=False)
    assert not win.job.running
    assert any(l == BLOCK and "T1" in t for l, t in win.job.last_preflight)
    win.ctl.state.tool_info(1)["present"] = True
    win.job.start(confirm=False)
    assert win.job.running
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 30)
    assert win.job.finished_message[0], win.job.finished_message
    hist = win.ctl.history_path().read_text(encoding="utf-8-sig")
    assert "is.nc" in hist and "TAMAM" in hist and "T1" in hist
    win.maint.load_history()
    assert win.maint.hist.rowCount() >= 1 and win.maint.hist.item(0, 5).text() == "TAMAM"


def test_backup_restore_and_offset(app, win, tmp_path):
    import zipfile
    win.maint.quiet = True
    win.settings_tab.off_spins["X"].setValue(1.25)
    assert win.settings_tab.save()
    assert MachineConfig.load(win.cfg.path).machine_offset["X"] == 1.25
    z = win.maint.backup(tmp_path / "yedek.zip")
    assert "machine.json" in zipfile.ZipFile(z).namelist()
    win.ctl.cfg.machine_offset["X"] = 9.0
    win.ctl.cfg.save()
    assert win.maint.restore(z)
    assert MachineConfig.load(win.cfg.path).machine_offset["X"] == 1.25
    assert (win.cfg.path.parent / "machine.json.onceki").exists()


def test_spindle_warmup_runs(app, win):
    from dentalcnc.gui.widgets.maintenance_tab import warmup_ops
    fake = connect(app, win)
    win.ctl.run_ops("isitma", lambda: warmup_ops(win.ctl, "short"))
    assert idle(app, win, 20)
    assert "S30000 M3" in fake.log and fake.log[-1] == "M5"


def test_estop_latches_and_blocks_motion(app, win):
    fake = connect(app, win)
    win.emergency_stop()
    assert win.ctl.estop and win.bottom.release.isVisible()
    assert str(win.settings.value("estop")) == "true"
    n = len(fake.log)
    win.ctl.command("G53 G0 X-10")
    win.ctl.home()
    win.job.start(confirm=False)
    app.processEvents()
    time.sleep(0.3)
    assert not any("X-10" in l or l == "$H" for l in fake.log[n:])
    assert wait_until(app, lambda: win.top.state_key == "estop", 3)
    win.release_estop()
    assert not win.ctl.estop and str(win.settings.value("estop")) == "false"


def test_feed_override_and_slots(app, win):
    fake = connect(app, win)
    win.production.override(-10)
    assert wait_until(app, lambda: win.ctl.status.feed_ov == 90, 3)
    win.production.override(0)
    assert wait_until(app, lambda: win.ctl.status.feed_ov == 100, 3)
    # YAKLAS: once YUVAYA GIT sart, milde frez varken kapali
    assert "YUVAYA GİT" in win.ctl.approach_slot("1")
    assert win.ctl.go_slot("1")
    assert idle(app, win)
    assert win.ctl.last_slot == "1"
    assert win.ctl.approach_slot("1") == ""
    assert idle(app, win)
    assert abs(fake.m["Z"] - win.ctl.cfg.mach("Z", win.ctl.cfg.var(4001))) < 1e-6
    win.ctl.state.tool = 2
    assert "frez var" in win.ctl.approach_slot("1")


def test_clean_then_park(app, win):
    fake = connect(app, win)
    assert win.ctl.clean_or_park() == "temizlik"
    assert idle(app, win)
    g54 = win.ctl.cfg.positions["g54"]
    assert abs(fake.m["A"] - g54["A"]) < 1e-6 and abs(fake.m["B"] - g54["B"]) < 1e-6
    assert win.ctl.clean_or_park() == "park"
    assert idle(app, win)
    g30 = win.ctl.cfg.positions["g30"]
    assert abs(fake.m["X"] - g30["X"]) < 1e-6


def test_devam_record_persists(app, win, tmp_path):
    connect(app, win)
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.ctl.pause_handler = lambda text, code: False      # operator vazgecer -> is yarim kalir
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    win.job.start(confirm=False)
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 30)
    assert not win.job.finished_message[0]
    from dentalcnc.sender import MachineState
    d = MachineState.load(win.ctl.state.path).devam
    assert d and Path(d["file"]) == nc and d["line"] > 1


def test_calibration_write_takes_backup_and_shows_old_new(app, win):
    connect(app, win)
    seen = []
    win.calib.confirm_danger = lambda title, text, rows, backup: seen.append((title, rows, backup)) or True
    win.calib.save_sensor()
    assert seen, "tehlikeli onay gosterilmedi"
    title, rows, backup = seen[0]
    assert "YAZILACAK" in title and backup.startswith("yedekler")
    assert (win.cfg.path.parent / backup).exists()
    assert rows[0][0].startswith("#4020")


def test_escape_anywhere_is_estop(app, win):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    connect(app, win)
    win.tabs.setCurrentWidget(win.console)
    win.console.mdi.setFocus()
    from PySide6.QtTest import QTest
    win.activateWindow()
    QTest.keyClick(win.console.mdi, Qt.Key_Escape)
    assert wait_until(app, lambda: win.ctl.estop, 3)
    win.release_estop()


def test_escape_in_modal_dialog_is_estop(app, win):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog, QLineEdit, QVBoxLayout
    connect(app, win)
    d = QDialog(win)
    QVBoxLayout(d).addWidget(QLineEdit())
    hit = []

    def press():
        win._arm_modal_esc()
        QTest.keyClick(d.focusWidget() or d, Qt.Key_Escape)
        hit.append(getattr(win, "_esc_filter_on", False))
        QTimer.singleShot(100, d.accept)
    QTimer.singleShot(300, press)
    d.exec()
    assert wait_until(app, lambda: win.ctl.estop, 3), hit
    win._arm_modal_esc()
    assert not win._esc_filter_on                    # diyalog kapandi: filtre kaldirildi
    win.release_estop()


def test_new_block_program_runs(app, win, tmp_path):
    from dentalcnc import blok
    win.ctl.cfg.vars[4030] = 0.0                         # otomatik magazin (T2 ile kazima)
    fake = connect(app, win)
    nc = tmp_path / "PM_blok_17.nc"
    nc.write_text("\n".join(blok.sadece_isim_nc("17", 18.0)) + "\n", encoding="latin-1")
    win.job.autostart = True                             # 'SADECE ISMI KAZI' gibi: analizden sonra baslar
    win.job.load_file(nc)
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 40)
    assert win.job.finished_message[0], win.job.finished_message
    assert "M61 Q2" in fake.log and win.ctl.state.tool == 0


def test_stop_during_motion_keeps_position_and_no_alarm(app, win, tmp_path):
    fake = connect(app, win)
    win.ctl.homed = True
    fake.time_scale = 20.0                       # gercek zamanli demo (x20)
    nc = tmp_path / "uzun.nc"
    nc.write_text("G90 G54 G1 F600\n" + "\n".join(f"X{-5 - i % 2 * 5} Y{-5 - i % 3}" for i in range(400)) + "\nM30\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    win.job.start(confirm=False)
    assert wait_until(app, lambda: fake._anim is not None, 5)
    win.job.stop()
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 10)
    ok, msg = win.job.finished_message
    assert not ok and "durdur" in msg.lower(), msg
    assert wait_until(app, lambda: win.ctl.status.state == "Idle", 5)
    assert fake.alarm is None                    # feed hold + reset: ALARM:3 yok
    assert win.ctl.homed                         # konum kaybolmadi, HOME gerekmez


def test_stop_after_last_line_sent_is_not_completed(tmp_path):
    import threading
    from conftest import TEST_CONFIG
    from dentalcnc.config import MachineConfig
    from dentalcnc.fakegrbl import FakeGrbl
    from dentalcnc.grbl import GrblClient
    from dentalcnc.sender import JobAborted, JobRunner, MachineState
    from dentalcnc.translator import Translator
    c = MachineConfig.load(TEST_CONFIG)
    fake = FakeGrbl(c, time_scale=50.0)
    g = GrblClient(fake)
    assert g.wait_welcome(2)
    r = JobRunner(g, c, MachineState.load(tmp_path / "s.json"))
    lines = ["G90 G54 G1 F600", "X-20", "X-5", "X-20", "X-5"]   # hepsi tampona sigar
    t = threading.Timer(0.15, lambda: (r.abort(), g.reset()))
    t.start()
    with pytest.raises(JobAborted):
        r.run(Translator(c).translate(lines))
    g.close()


def test_home_is_timed_and_sequential(app, win):
    fake = connect(app, win)
    win.ctl.command("G53 G0 X-60 Y-50 Z-30 A10")
    assert idle(app, win)
    fake.time_scale = 2.0
    win.ctl.home()
    assert wait_until(app, lambda: win.ctl.status.state == "Home", 3)
    assert wait_until(app, lambda: win.ctl.homed and win.ctl.status.state == "Idle", 15)
    assert all(abs(fake.m[a] - win.ctl.cfg.mach(a, 0.0)) < 1e-9 for a in "XYZAB")


def test_no_part_visual_on_load_and_part_stl_on_demand(app, win, tmp_path):
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    seen = []
    win.job.stock_progress.connect(seen.append)
    p = win.production
    win.job.load_file(nc)
    assert p.busy_job and p.busy_job[0] == "Analiz"                 # İŞ kartında yüzde göstergesi
    p.refresh()
    assert "Analiz %" in p.status.text()
    assert wait_until(app, lambda: win.job.report is not None, 30)
    app.processEvents()
    assert p.busy_job is None
    assert win.job.stock is None and not win.job.stock_busy and not [x for x in seen if x is not None]  # otomatik parça hesabı yok
    out = tmp_path / "parca.stl"
    win.job.export_stl(out)                                         # PARÇA STL: önce parça hesaplanır
    assert wait_until(app, lambda: out.exists(), 30)
    assert 100 in seen and seen[-1] is None and p.busy_job is None
    data = out.read_bytes()
    assert int.from_bytes(data[80:84], "little") == win.job.last_stl["triangles"] > 1000
    assert win.ctl.live.stock is win.job.stock
    import json
    import urllib.request
    p = json.loads(urllib.request.urlopen(win.live_server.url + "stock.json", timeout=5).read())
    assert p["n"] > 100 and "top" in p


def test_live_page_follows_this_instance(app, win):
    import json
    import urllib.request
    from dentalcnc.gui.live import LiveSimServer
    other = LiveSimServer(win.ctl.live.__class__(win.ctl.cfg))      # ikinci program
    try:
        assert other.url != win.live_server.url                     # ayni portu paylasamaz
        s1 = json.loads(urllib.request.urlopen(win.live_server.url + "state", timeout=5).read())
        s2 = json.loads(urllib.request.urlopen(other.url + "state", timeout=5).read())
        assert s1["inst"] != s2["inst"]                             # sayfa yeniden baglanirsa yenilenir
        assert win.live_server.has_viewer() and not other.has_viewer(within=-1)
    finally:
        other.stop()


def test_start_opens_live_page_when_nobody_watches(app, win, monkeypatch):
    opened = []
    monkeypatch.setattr(win, "open_live_sim", lambda: opened.append(1))
    win.job.live_auto.setChecked(True)
    win.ctl.live.last_poll = 0
    win._live_on_job(True)
    assert opened == [1]
    win.ctl.live.last_poll = __import__("time").time()             # sayfa zaten izliyor
    win._live_on_job(True)
    win._live_on_job(False)
    assert opened == [1]


def test_primer_buttons_reset_stop_park_tool(app, win):
    """PrimerMill 2 düğmeleri: RESET alarmı temizler, İŞLEMİ DURDUR HOME'u keser, PARK ayrı,
    TAKIM seçimi takım değiştirir, pasif düğmeye dokununca neden alt şeritte."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    fake = connect(app, win)
    p = win.production
    # RESET: alarmı temizler, konumu korur
    fake.alarm = "1"
    assert wait_until(app, lambda: win.ctl.status.state.startswith("Alarm"), 3)
    p.refresh()
    assert "ALARM" in p.s_alarm.text()
    p.reset()
    assert wait_until(app, lambda: win.ctl.status.state == "Idle", 5)
    # HOME sırasında İŞLEMİ DURDUR
    win.ctl.command("G53 G0 X-60 Y-50 Z-30")
    assert idle(app, win)
    fake.time_scale = 2.0
    win.ctl.home()
    assert wait_until(app, lambda: win.ctl.status.state == "Home", 3)
    p.refresh()
    assert p.b_stop.isEnabled() and "İŞLEMİ" in p.b_stop.base_text
    p.stop()
    assert wait_until(app, lambda: not win.ctl.status.state.startswith("Home") and idle(app, win, 1), 5)
    assert not win.ctl.homed
    fake.time_scale = 0.0
    p.reset()
    assert wait_until(app, lambda: win.ctl.status.state == "Idle", 5)
    # PARK ayrı düğme
    n0 = len(fake.log)
    p.park()
    assert idle(app, win)
    assert abs(fake.m["X"] - win.ctl.cfg.positions["g30"]["X"]) < 1e-6, (fake.log[n0:], win.ctl.status.state,
                                                                           win.ctl.worker.gate.is_set(), fake.alarm)
    # TAKIM: T1 al
    p.change_tool(1)
    assert idle(app, win, 30)
    assert win.ctl.state.tool == 1
    # ilerleme oranı %30–%150 sınırı ve %100'e dönüş
    for _ in range(9):
        p.override(-10)
    assert wait_until(app, lambda: win.ctl.status.feed_ov == 30, 3)
    p.override(0)
    assert wait_until(app, lambda: win.ctl.status.feed_ov == 100, 3)
    # pasif düğmeye dokunma: neden alt şeritte
    p.refresh()
    assert not p.b_pause.isEnabled()
    QTest.mouseClick(p.b_pause, Qt.LeftButton)
    assert "DURAKLAT" in win.bottom.last[1] and "iş yok" in win.bottom.last[1]
    # ACİL STOP'ta RESET düğmesi KİLİDİ KALDIR olur
    win.ctl.emergency_stop()
    p.refresh()
    assert p.s_alarm.text() == "KİLİDİ KALDIR" and p.s_alarm.isEnabled()
    win.release_estop()


def test_connection_loss_stops_job_and_disconnects(app, win, tmp_path):
    fake = connect(app, win)
    win.ctl.homed = True
    fake.time_scale = 20.0
    nc = tmp_path / "uzun.nc"
    nc.write_text("G90 G54 G1 F600\n" + "\n".join(f"X{-5 - i % 2 * 5} Y{-5 - i % 3}" for i in range(400)) + "\nM30\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    win.job.start(confirm=False)
    assert wait_until(app, lambda: win.job.cur_line > 20, 10)
    fake.frozen = True                                  # ağ kablosu koptu: kart susar
    assert wait_until(app, lambda: not win.ctl.is_connected, 8)
    assert wait_until(app, lambda: not win.job.running, 8)
    ok, msg = win.job.finished_message
    assert not ok and "bağlantı" in msg
    assert win.ctl.state.devam and win.ctl.state.devam["line"] >= 1, (win.ctl.last_job_line, win.job.cur_line)
    assert not win.ctl.homed


def test_reset_clears_spindle_in_live_state(app, win):
    fake = connect(app, win)
    win.ctl.command("M3 S12000")
    assert wait_until(app, lambda: win.ctl.live.snapshot()["rpm"] > 0, 3)
    win.ctl.reset_machine()
    assert wait_until(app, lambda: win.ctl.live.snapshot()["rpm"] == 0, 5)


def test_estop_during_home_is_not_homed(app, win):
    fake = connect(app, win)
    win.ctl.command("G53 G0 X-60 Y-50 Z-30")
    assert idle(app, win)
    fake.time_scale = 2.0
    win.ctl.home()
    assert wait_until(app, lambda: win.ctl.status.state == "Home", 3)
    win.ctl.emergency_stop()
    assert idle(app, win, 10)
    assert not win.ctl.homed
    win.ctl.release_estop()


def test_second_file_during_analysis_wins(app, win, tmp_path):
    big = tmp_path / "buyuk.nc"
    big.write_text("G90 G54 G1 F600\n" + "\n".join(f"X{-5 - i % 2 * 5} Y{-5 - i % 3}" for i in range(60000)) + "\nM30\n")
    small = tmp_path / "kucuk.nc"
    small.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(big)
    win.job.load_file(small)
    assert wait_until(app, lambda: win.job.report is not None, 30)
    app.processEvents()
    import time as _t
    t = _t.time()
    while _t.time() - t < 6:                 # buyuk dosyanin analizi de bitsin
        app.processEvents()
    assert win.job.path == small and win.job.total_lines < 1000


def test_job_blocked_without_home(app, win, tmp_path):
    from dentalcnc.gui.widgets.preflight import BLOCK, preflight_items
    connect(app, win, homed=False)
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    items = preflight_items(win.ctl, win.job.report, 1)
    assert any(l == BLOCK and "HOME" in t for l, t in items)
    win.job.start(confirm=False)
    assert not win.job.running


def test_hardware_estop_button_shown(app, win):
    fake = connect(app, win)
    fake.alarm = "10"
    fake._emit("ALARM:10")
    assert wait_until(app, lambda: win.ctl.hw_estop, 3)
    win._update_pill()
    win.production.refresh()
    assert win.top.state_key == "estop"
    assert not win.production.s_alarm.isEnabled() and "BUTONU" in win.production.s_alarm.reason
    fake.alarm = None


def test_reset_unloads_job_and_homes(app, win, tmp_path):
    fake = connect(app, win, homed=False)
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)
    win.ctl.command("G53 G0 X-60 Y-50")
    assert idle(app, win)
    win.production.reset()
    assert win.job.path is None and win.job.report is None
    assert wait_until(app, lambda: win.ctl.homed and idle(app, win, 1), 15)
    assert all(abs(fake.m[a] - win.ctl.cfg.mach(a, 0.0)) < 1e-6 for a in "XY")
    win.production.refresh()
    assert "iş seçin" in win.production.file.text() and win.production.t_left.text() == "—"


def test_analysis_error_is_shown(app, win, tmp_path):
    connect(app, win)
    nc = tmp_path / "bozuk.nc"
    nc.write_text("G0 X1\nG92 X0\nM30\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: getattr(win.job, "analyze_error", None), 20)
    win.production.refresh()
    assert "Analiz yapılamadı" in win.production.status.text()
    assert "analiz hatası" in win.production.b_start.reason
    assert win.production.s_report.isEnabled()


def test_recent_job_on_top_of_picker(app, win, tmp_path):
    import os
    from dentalcnc.gui.widgets.primer_dialogs import JobPickDialog
    old, new = tmp_path / "eski.nc", tmp_path / "yeni.nc"
    for f in (old, new):
        f.write_text("\n".join(SAMPLE) + "\n")
    os.utime(old, (1, 1))                       # eski dosya
    win.job.load_file(old)                      # en son acilan
    d = JobPickDialog([tmp_path], win, recent=win.job.recent_jobs())
    assert [f.name for f in d.files][:2] == ["eski.nc", "yeni.nc"]
    assert "son açılan" in d.list.item(0).text()


def test_startup_reset_and_home(app, win, tmp_path):
    """Her ilk açılışta (ilk bağlantıda) RESET + HOME: yüklü iş boşalır, makine HOME'a gider."""
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    win.settings.setValue("start/home", "true")
    win.settings.setValue("start/home_sec", 0)
    fake = connect(app, win, homed=False)
    win._auto_home()
    assert win.job.path is None
    assert wait_until(app, lambda: win.ctl.homed and idle(app, win, 1), 15)
    win.ctl.homed = False
    win._auto_home()                    # yalniz ilk acilista
    assert not win.ctl.homed and not win.ctl.worker.busy


@pytest.mark.parametrize("choice", ["drop", "open"])
def test_tool_left_in_spindle_offers_drop_or_open(app, win, tmp_path, monkeypatch, choice):
    """Milde frez kaldıysa BAŞLAT engellenmez: bırak / pensi aç seçilir, ardından iş başlar."""
    from PySide6.QtWidgets import QMessageBox
    from dentalcnc.gui.widgets import primer_dialogs
    fake = connect(app, win)
    win.ctl.cfg.vars[4030] = 0.0                       # otomatik magazin
    win.ctl.command("M61 Q2")
    assert idle(app, win)
    win.ctl.set_tool_state(2)
    nc = tmp_path / "is.nc"
    nc.write_text("\n".join(SAMPLE) + "\n")
    win.job.load_file(nc)
    assert wait_until(app, lambda: win.job.report is not None, 20)

    def fake_exec(self):
        self.choice = choice
        return primer_dialogs.ToolLeftDialog.Accepted
    monkeypatch.setattr(primer_dialogs.ToolLeftDialog, "exec", fake_exec)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: QMessageBox.Ok))
    win.job.start(confirm=True)
    assert wait_until(app, lambda: win.job.running or hasattr(win.job, "finished_message"), 30)
    assert wait_until(app, lambda: hasattr(win.job, "finished_message"), 60)
    assert win.job.finished_message[0], win.job.finished_message
    assert win.ctl.state.tool == 0 and win.ctl.state.tc_pending is None


def test_autocal_probe_five_points_and_apply(app, win):
    fake = connect(app, win)
    fake.tool_in_spindle = True                             # dokunmatik pin takili
    cal = win.calib
    st = win.ctl.status
    wco_z = st.wco["Z"]
    z_start = fake.probe_touch_z - wco_z + 3.0             # pin yuzeyin 3 mm ustunde
    assert win.ctl.calib_check(0.0, 0.0, 50.0, z_start)     # sinir asilamaz
    assert win.ctl.calib_check(0.0, 0.0, 35.0, z_start) == ""
    got, logs = [], []
    win.ctl.calib_points.connect(got.append)
    win.ctl.log.connect(lambda l, t: logs.append(t))
    win.ctl.calibrate_probe(0.0, 0.0, 35.0, z_start)
    assert wait_until(app, lambda: got, 30), logs[-5:]
    pts = got[0]["points"]
    assert len(pts) == 5 and max(pts.values()) - min(pts.values()) < 1e-3
    app.processEvents()
    assert cal.cal_last and abs(cal.cal_last["dA"]) < 1e-6 and abs(cal.cal_last["dB"]) < 1e-6
    a0, z0 = win.ctl.cfg.positions["g54"]["A"], win.ctl.cfg.var(4002)
    cal.cal_apply_values()
    assert abs(win.ctl.cfg.var(4002) - (z0 - cal.cal_last["h"])) < 1e-3
    cal.cal_undo_values()
    assert win.ctl.cfg.var(4002) == z0 and win.ctl.cfg.positions["g54"]["A"] == a0


def test_keyboard_jog_in_calibration(app, win):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    fake = connect(app, win)
    win.tabs.setCurrentWidget(win.calib)
    cal = win.calib
    x0 = fake.m["X"]
    QTest.keyClick(cal, Qt.Key_Right)                       # kapaliyken hareket yok
    assert idle(app, win) and fake.m["X"] == x0
    cal.kb_btn.setChecked(True)
    cal.kb_steps[3].setChecked(True)                        # 5 mm
    QTest.keyClick(cal, Qt.Key_Left)
    assert idle(app, win) and abs(fake.m["X"] - (x0 - 5)) < 1e-6
    QTest.keyClick(cal, Qt.Key_1)                           # adim 0.01
    QTest.keyClick(cal, Qt.Key_PageUp)
    assert cal.kb_step() == 0.01
    win.tabs.setCurrentWidget(win.production)               # sayfadan cikinca kapanir
    assert not cal.kb_btn.isChecked()


def test_screw_comp_wizard(app, win):
    fake = connect(app, win)
    cal = win.calib
    cal.sc_axis.setCurrentText("X")
    cal.sc_start.setValue(-100.0)
    cal.sc_end.setValue(-70.0)
    cal.sc_step.setValue(10.0)
    cal.sc_begin()
    assert idle(app, win) and abs(fake.m["X"] - (-100.0)) < 1e-6
    for dev in (0, 4, 9, 12):                               # µm
        cal.sc_dev.setValue(dev)
        cal.sc_record()
        assert idle(app, win)
    assert cal.sc_idx == -1 and [p[0] for p in cal.sc_tables["X"]] == [-100.0, -90.0, -80.0, -70.0]
    cal.sc_enabled.setChecked(True)
    cal.sc_store()
    sc = win.ctl.cfg.screw_comp
    assert sc["enabled"] and sc["X"][-1] == [-70.0, 0.012]


def test_rotation_center_wizard_on_fake_disc(app, win):
    """Demo kartta gizli dönme merkezli disk: sihirbaz merkezi bulur ve uygular."""
    fake = connect(app, win)
    fake.tool_in_spindle = True
    P = (0.6, -0.9, -0.4)
    fake.disc = {"pivot": P, "h": 9.0, "T": 18.0}
    cal = win.calib
    cal.rot_r.setValue(1.0)                                 # duz pim r=1 (sahte kart sivri uc: egim Z'si sapar)
    cal.cal_center_pos = (0.0, 0.0, 9.0 + 3.0)               # pin ust yuzun 3 mm ustunde
    win.ctl.rotcal_probe(0.0, 0.0, 12.0, 20.0, 10.0, thickness=18.0)
    assert wait_until(app, lambda: cal.rot_last is not None, 60)
    c = cal.rot_last["center"]
    assert abs(c["X"] - P[0]) < 2e-3 and abs(c["Y"] - P[1]) < 2e-3 and abs(c["Z"] - P[2]) < 5e-3, c
    assert cal.rot_last["z_method"] == "B180 çevirme"
    assert any("uç tipi" in w for w in cal.rot_last["warn"])   # egim Z'si uc duzeltmesiyle sapti: uyarir
    gx, z0 = win.ctl.cfg.positions["g54"]["X"], win.ctl.cfg.var(4002)
    cal.rot_tip.setCurrentIndex(0)
    cal.rot_apply_values()
    assert abs(win.ctl.cfg.positions["g54"]["X"] - (gx + c["X"])) < 1e-3
    cal.rot_undo_values()
    assert win.ctl.cfg.positions["g54"]["X"] == gx and win.ctl.cfg.var(4002) == z0


def test_startup_warmup_then_reset_home(app, win):
    """Açılış: tam ısıtma (eksenler hareket etmez) -> dokunulmazsa RESET + HOME -> beklemede."""
    from dentalcnc.gui.widgets import maintenance_tab
    win.settings.setValue("start/home", "true")
    win.settings.setValue("start/warmup", "true")
    win.settings.setValue("start/home_sec", 0)
    old = maintenance_tab.WARMUPS["full"]
    maintenance_tab.WARMUPS["full"] = ("Tam", [(8000, 0.2), (15000, 0.2)])    # testte kisa
    try:
        fake = connect(app, win, homed=False)
        win._auto_home()
        assert wait_until(app, lambda: win.ctl.homed and idle(app, win, 1), 20)
        log = fake.log
        i_sp, i_h = log.index("S8000 M3"), log.index("$H")
        assert i_sp < i_h and "M5" in log[i_sp:i_h]                  # once isitma, sonra HOME
        assert not any(l.startswith(("G53", "G0", "G1")) for l in log[:i_h])   # isitmada eksen hareketi yok
        assert not fake.spindle_on and not win.production.warm_stop.isVisible()
    finally:
        maintenance_tab.WARMUPS["full"] = old


def test_startup_warmup_stop_button(app, win):
    from dentalcnc.gui.widgets import maintenance_tab
    win.settings.setValue("start/home", "true")
    win.settings.setValue("start/warmup", "true")
    win.settings.setValue("start/home_sec", 0)
    old = maintenance_tab.WARMUPS["full"]
    maintenance_tab.WARMUPS["full"] = ("Tam", [(8000, 30)])
    try:
        fake = connect(app, win, homed=False)
        fake.time_scale = 1.0                                     # bekleme gercek surede
        win._auto_home()
        assert wait_until(app, lambda: win.production.warm_stop.isVisible(), 5)
        assert wait_until(app, lambda: fake.spindle_on, 5)
        win.production.warm_stop.click()
        assert wait_until(app, lambda: not fake.spindle_on and idle(app, win, 1), 10)
        app.processEvents()
        assert not win.ctl.homed                                 # durdurulunca otomatik HOME yok
        assert not win.production.warm_stop.isVisible()
    finally:
        maintenance_tab.WARMUPS["full"] = old
