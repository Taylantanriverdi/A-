"""
3D baskı tasarımından (robot_kol.scad + elektronik.scad) simülasyon modelini üretir.

    python 3d_parcalar/model_olustur.py

Çıktı (robot_arm_sim/model/):
  robot_kol.urdf     — kol: plastik parçalar, gerçek görünümlü servolar,
                       rulmanlar, cıvatalar, servo kabloları
  elektronik.urdf    — kontrplak plaka üzerinde devre: ESP32, PCA9685,
                       güç kaynağı, sigorta, anahtar, kondansatör, kablolar
  meshes/*.stl

Gereksinim: OpenSCAD ("openscad" komutu). Ölçüler robot_kol.scad'deki
AYARLAR'dan okunur; tasarım değişince bu betiği çalıştırmak yeter.
"""

import math
import os
import re
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCAD = os.path.join(HERE, "robot_kol.scad")
ELK_SCAD = os.path.join(HERE, "elektronik.scad")
OUT = os.path.join(HERE, "..", "robot_arm_sim", "model")
MESH_DIR = os.path.join(OUT, "meshes")

# Renkler (RGBA) — katman adları .scad dosyalarındakiyle aynı
COLORS = {
    "plastik":       "0.95 0.55 0.10 1",
    "servo_govde":   "0.08 0.08 0.09 1",
    "servo_etiket":  "0.10 0.35 0.80 1",
    "metal":         "0.78 0.78 0.80 1",
    "kablo_kahve":   "0.40 0.22 0.08 1",
    "kablo_kirmizi": "0.85 0.08 0.06 1",
    "kablo_turuncu": "1.00 0.55 0.00 1",
    "kontrplak":     "0.80 0.66 0.46 1",
    "yazi":          "0.12 0.10 0.08 1",
    "pcb_mavi":      "0.05 0.28 0.70 1",
    "pcb_siyah":     "0.06 0.06 0.07 1",
    "plastik_siyah": "0.10 0.10 0.10 1",
    "altin":         "0.85 0.68 0.20 1",
    "beyaz":         "0.96 0.96 0.94 1",
    "klemens":       "0.10 0.55 0.30 1",
    "kablo_siyah":   "0.05 0.05 0.05 1",
    "kablo_mavi":    "0.10 0.30 0.90 1",
    "kablo_sari":    "0.95 0.85 0.10 1",
    "kablo_gri":     "0.55 0.55 0.58 1",
    "kond":          "0.12 0.18 0.55 1",
    "kablo_yesil":   "0.20 0.65 0.20 1",
}
ARM_LAYERS = ["plastik", "servo_govde", "servo_etiket", "metal",
              "kablo_kahve", "kablo_kirmizi", "kablo_turuncu"]
ELK_LAYERS = ["kontrplak", "yazi", "pcb_mavi", "pcb_siyah", "metal", "plastik_siyah",
              "altin", "beyaz", "klemens", "kablo_kirmizi", "kablo_siyah", "kablo_mavi",
              "kablo_sari", "kablo_kahve", "kablo_turuncu", "kablo_gri", "kond", "kablo_yesil"]

LINKS = ["taban", "tabla", "ust_kol", "on_kol", "bilek_dondurme", "bilek", "uc_flans"]

# Kütle hesabı için katman yoğunlukları (g/mm³):
#   plastik : PETG 1.27 g/cm³ x ~0.55 (4 duvar + %25-40 doluluk ortalaması)
#   servo   : 60 g'lık servonun model hacmine bölünmesiyle
#   metal   : rulman/cıvata/horn karışımı (6008 ≈ 190 g, 6807 ≈ 25 g, 608 ≈ 12 g ile uyumlu)
DENSITY = {"plastik": 1.27e-3 * 0.55, "servo_govde": 1.9e-3, "metal": 5.5e-3,
           "kablo_kahve": 1.5e-3, "kablo_kirmizi": 1.5e-3, "kablo_turuncu": 1.5e-3}
# Az yük taşıyan bilek parçaları 3 duvar + %15 doluluk ile basılır (README'deki tablo)
LIGHT_PRINT = {"bilek_dondurme": 1.27e-3 * 0.38, "bilek": 1.27e-3 * 0.38, "uc_flans": 1.27e-3 * 0.38}
# Servo durma torku (N·m, 6 V) — robot_arm_sim/config.py ile aynı olmalı
JOINT_EFFORT = [1.9, 3.1, 1.9, 1.08, 1.08, 1.08]
SERVO_LIMIT = math.pi / 2  # servolar 180° döner: ortadan ±90°


def read_params() -> dict:
    """robot_kol.scad AYARLAR bölümündeki sayısal atamaları okur."""
    text = open(SCAD, encoding="utf-8").read()
    text = text[: text.index("TÜRETİLENLER")]
    p = {name: float(v) for name, v in re.findall(r"\b(\w+)\s*=\s*([-\d.]+)\s*;", text)}
    p["x_so"] = -p["W"] / 2 - p["ts"]
    p["hx0"] = p["x_so"] + p["horn_face"] - 2
    p["hx1"] = p["W"] / 2 - 1
    p["hc"] = (p["hx0"] + p["hx1"]) / 2
    p["roll_off"] = p["horn_face"] - 2
    p["hub_bot"] = p["horn_face"] - p["horn_t"]
    p["disc_bot"] = p["hub_bot"] + p["b6008_w"] + 1
    return p


def export_stl(scad: str, part, layer: str, dst: str) -> bool:
    """OpenSCAD ile STL üretir ve ikili STL'e çevirir. Katman boşsa False."""
    with tempfile.TemporaryDirectory() as tmp:
        ascii_path = os.path.join(tmp, "x.stl")
        args = ["openscad", "-q", "-D", f'layer="{layer}"']
        if part:
            args += ["-D", f'part="{part}"']
        args += ["-o", ascii_path, scad]
        result = subprocess.run(args, capture_output=True, text=True)
        if not os.path.exists(ascii_path) or os.path.getsize(ascii_path) == 0:
            if result.returncode == 0 or "empty" in result.stderr.lower() or not result.stderr.strip():
                return False
            raise RuntimeError(f"{part}/{layer}: {result.stderr}")
        text = open(ascii_path).read()
    num = r"(\S+)\s+(\S+)\s+(\S+)"
    facets = re.findall(
        rf"facet normal\s+{num}\s+outer loop\s+vertex\s+{num}\s+vertex\s+{num}\s+vertex\s+{num}", text)
    if not facets:
        return False
    with open(dst, "wb") as f:
        f.write(b"robot_kol".ljust(80, b" "))
        f.write(struct.pack("<I", len(facets)))
        for facet in facets:
            f.write(struct.pack("<12fH", *map(float, facet), 0))
    return True


def mesh_props(path: str):
    """İkili STL'den hacim (mm³), ağırlık merkezi ve sınır kutusu."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[80:84])[0]
    vol = cx = cy = cz = 0.0
    lo = [1e9] * 3; hi = [-1e9] * 3
    for i in range(n):
        v = struct.unpack("<12f", data[84 + i * 50: 84 + i * 50 + 48])
        a, b, c = v[3:6], v[6:9], v[9:12]
        d = (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
             + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        vol += d
        cx += d * (a[0] + b[0] + c[0]) / 4
        cy += d * (a[1] + b[1] + c[1]) / 4
        cz += d * (a[2] + b[2] + c[2]) / 4
        for pt in (a, b, c):
            for k in range(3):
                lo[k] = min(lo[k], pt[k]); hi[k] = max(hi[k], pt[k])
    if abs(vol) < 1e-9:
        return 0.0, (0, 0, 0), lo, hi
    return vol, (cx / vol, cy / vol, cz / vol), lo, hi


def link_inertial(name: str, layers: list):
    """Katman meshlerinden kütle (kg), ağırlık merkezi (m) ve yaklaşık eylemsizlik."""
    m_tot = 0.0; com = [0.0, 0.0, 0.0]; lo = [1e9] * 3; hi = [-1e9] * 3
    for layer in layers:
        vol, c, l, h = mesh_props(os.path.join(MESH_DIR, f"{name}__{layer}.stl"))
        rho = LIGHT_PRINT.get(name, DENSITY["plastik"]) if layer == "plastik" else DENSITY.get(layer, 0.0)
        m = vol * rho / 1000.0
        m_tot += m
        for k in range(3):
            com[k] += m * c[k]
            if layer == "plastik":
                lo[k] = min(lo[k], l[k]); hi[k] = max(hi[k], h[k])
    com = [c / m_tot / 1000 for c in com]
    d = [(hi[k] - lo[k]) / 1000 for k in range(3)]
    # içi dolu kutu formülünün yarısı: parçalar kafes/boşluklu olduğu için
    inertia = [m_tot / 24 * (d[1] ** 2 + d[2] ** 2), m_tot / 24 * (d[0] ** 2 + d[2] ** 2),
               m_tot / 24 * (d[0] ** 2 + d[1] ** 2)]
    return m_tot, com, inertia


def fmt(*values) -> str:
    return " ".join(f"{v:.5f}".rstrip("0").rstrip(".") if v else "0" for v in values)


def visual(fname: str, layer: str) -> str:
    return f"""    <visual>
      <geometry><mesh filename="meshes/{fname}" scale="0.001 0.001 0.001"/></geometry>
      <material name="{layer}"><color rgba="{COLORS[layer]}"/></material>
    </visual>
"""


def link_xml(name: str, mass: float, layers: list, collision: str,
             com=(0, 0, 0), inertia=None) -> str:
    visuals = "".join(visual(f"{name}__{l}.stl", l) for l in layers)
    ix, iy, iz = inertia or (mass * 1e-3,) * 3
    return f"""  <link name="{name}">
{visuals}    <collision>
{collision}    </collision>
    <inertial>
      <origin xyz="{fmt(*com)}"/>
      <mass value="{mass:.4f}"/>
      <inertia ixx="{ix:.3e}" iyy="{iy:.3e}" izz="{iz:.3e}" ixy="0" ixz="0" iyz="0"/>
    </inertial>
  </link>
"""


def joint_xml(name, parent, child, xyz_mm, rpy, axis, effort=2.0) -> str:
    xyz = [v / 1000 for v in xyz_mm]
    return f"""  <joint name="{name}" type="revolute">
    <parent link="{parent}"/>
    <child link="{child}"/>
    <origin xyz="{fmt(*xyz)}" rpy="{fmt(*rpy)}"/>
    <axis xyz="{fmt(*axis)}"/>
    <limit lower="{-SERVO_LIMIT:.4f}" upper="{SERVO_LIMIT:.4f}" effort="{effort}" velocity="5.0"/>
  </joint>
"""


def main() -> int:
    p = read_params()
    os.makedirs(MESH_DIR, exist_ok=True)
    jobs = [(SCAD, f"model_{name}", layer, f"{name}__{layer}.stl")
            for name in LINKS for layer in ARM_LAYERS]
    jobs += [(ELK_SCAD, None, layer, f"elektronik__{layer}.stl") for layer in ELK_LAYERS]

    if "--sadece-urdf" in sys.argv:            # meshleri yeniden üretmeden URDF'i güncelle
        made = {j[3] for j in jobs if os.path.exists(os.path.join(MESH_DIR, j[3]))}
    else:
        for old in os.listdir(MESH_DIR):       # eski meshleri temizle
            if old.endswith(".stl"):
                os.remove(os.path.join(MESH_DIR, old))
        print(f"{len(jobs)} parça/renk katmanı üretiliyor (birkaç dakika sürebilir)...")
        with ThreadPoolExecutor() as pool:
            ok = list(pool.map(lambda j: export_stl(j[0], j[1], j[2], os.path.join(MESH_DIR, j[3])), jobs))
        made = {j[3] for j, good in zip(jobs, ok) if good}
    print(f"  {len(made)} mesh")

    # ------------------------------ Kol ------------------------------
    half_pi = math.pi / 2
    hc = p["hc"]
    joints = [
        ("J1_taban", "taban", "tabla", (0, 0, p["skirt_h"] + p["disc_bot"]), (0, 0, 0), (0, 0, 1)),
        ("J2_omuz", "tabla", "ust_kol", (-hc, 0, p["tt_axis"]), (half_pi, 0, 0), (1, 0, 0)),
        ("J3_dirsek", "ust_kol", "on_kol", (0, p["L1"], 0), (0, 0, 0), (1, 0, 0)),
        ("J4_bilek_dondurme", "on_kol", "bilek_dondurme",
         (hc, p["L2"] - p["te"] + p["roll_off"], 0), (-half_pi, 0, 0), (0, 0, 1)),
        ("J5_bilek", "bilek_dondurme", "bilek", (-hc, 0, p["adapt_t"] + p["z_ax5"]), (half_pi, 0, 0), (1, 0, 0)),
        ("J6_uc", "bilek", "uc_flans", (hc, p["L3"] - p["te"] + p["roll_off"], 0), (-half_pi, 0, 0), (0, 0, 1)),
    ]
    xml = ['<?xml version="1.0"?>',
           "<!-- 3d_parcalar/model_olustur.py ile üretildi. Elle düzenleme; betiği çalıştır. -->",
           '<robot name="robot_kol">']
    print("  bağlantı kütleleri (plastik + servo + rulman + cıvata):")
    for name in LINKS:
        layers = [l for l in ARM_LAYERS if f"{name}__{l}.stl" in made]
        mass, com, inertia = link_inertial(name, layers)
        print(f"    {name:16s} {mass * 1000:6.0f} g")
        coll = f'      <geometry><mesh filename="meshes/{name}__plastik.stl" scale="0.001 0.001 0.001"/></geometry>\n'
        xml.append(link_xml(name, mass, layers, coll, com, inertia))
    xml += [joint_xml(*j, effort=e) for j, e in zip(joints, JOINT_EFFORT)]
    xml.append("</robot>\n")
    with open(os.path.join(OUT, "robot_kol.urdf"), "w", encoding="utf-8") as f:
        f.write("\n".join(xml))

    # --------------------------- Elektronik ---------------------------
    layers = [l for l in ELK_LAYERS if f"elektronik__{l}.stl" in made]
    coll = ('      <origin xyz="0.14 -0.025 0.003"/>\n'
            '      <geometry><box size="0.5 0.35 0.006"/></geometry>\n')
    xml = ['<?xml version="1.0"?>',
           "<!-- 3d_parcalar/model_olustur.py ile üretildi. Elle düzenleme; betiği çalıştır. -->",
           '<robot name="elektronik">',
           link_xml("elektronik", 2.0, layers, coll),
           "</robot>\n"]
    with open(os.path.join(OUT, "elektronik.urdf"), "w", encoding="utf-8") as f:
        f.write("\n".join(xml))
    print("  üretildi: robot_kol.urdf, elektronik.urdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
