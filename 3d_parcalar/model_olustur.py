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
}
ARM_LAYERS = ["plastik", "servo_govde", "servo_etiket", "metal",
              "kablo_kahve", "kablo_kirmizi", "kablo_turuncu"]
ELK_LAYERS = ["kontrplak", "yazi", "pcb_mavi", "pcb_siyah", "metal", "plastik_siyah",
              "altin", "beyaz", "klemens", "kablo_kirmizi", "kablo_siyah", "kablo_mavi",
              "kablo_sari", "kablo_kahve", "kablo_turuncu", "kablo_gri", "kond"]

# bağlantı adı, kütle (kg; plastik + üzerindeki servo ve rulmanlar, yaklaşık)
LINKS = [
    ("taban", 0.70),
    ("tabla", 0.25),
    ("ust_kol", 0.20),
    ("on_kol", 0.17),
    ("bilek_dondurme", 0.11),
    ("bilek", 0.10),
    ("uc_flans", 0.01),
]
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


def fmt(*values) -> str:
    return " ".join(f"{v:.5f}".rstrip("0").rstrip(".") if v else "0" for v in values)


def visual(fname: str, layer: str) -> str:
    return f"""    <visual>
      <geometry><mesh filename="meshes/{fname}" scale="0.001 0.001 0.001"/></geometry>
      <material name="{layer}"><color rgba="{COLORS[layer]}"/></material>
    </visual>
"""


def link_xml(name: str, mass: float, layers: list, collision: str) -> str:
    visuals = "".join(visual(f"{name}__{l}.stl", l) for l in layers)
    i = mass * 1e-3
    return f"""  <link name="{name}">
{visuals}    <collision>
{collision}    </collision>
    <inertial>
      <mass value="{mass}"/>
      <inertia ixx="{i}" iyy="{i}" izz="{i}" ixy="0" ixz="0" iyz="0"/>
    </inertial>
  </link>
"""


def joint_xml(name, parent, child, xyz_mm, rpy, axis) -> str:
    xyz = [v / 1000 for v in xyz_mm]
    return f"""  <joint name="{name}" type="revolute">
    <parent link="{parent}"/>
    <child link="{child}"/>
    <origin xyz="{fmt(*xyz)}" rpy="{fmt(*rpy)}"/>
    <axis xyz="{fmt(*axis)}"/>
    <limit lower="{-SERVO_LIMIT:.4f}" upper="{SERVO_LIMIT:.4f}" effort="2.0" velocity="5.0"/>
  </joint>
"""


def main() -> int:
    p = read_params()
    os.makedirs(MESH_DIR, exist_ok=True)
    for old in os.listdir(MESH_DIR):           # eski meshleri temizle
        if old.endswith(".stl"):
            os.remove(os.path.join(MESH_DIR, old))

    jobs = [(SCAD, f"model_{name}", layer, f"{name}__{layer}.stl")
            for name, _ in LINKS for layer in ARM_LAYERS]
    jobs += [(ELK_SCAD, None, layer, f"elektronik__{layer}.stl") for layer in ELK_LAYERS]
    print(f"{len(jobs)} parça/renk katmanı üretiliyor (birkaç dakika sürebilir)...")
    with ThreadPoolExecutor() as pool:
        ok = list(pool.map(lambda j: export_stl(j[0], j[1], j[2], os.path.join(MESH_DIR, j[3])), jobs))
    made = {j[3] for j, good in zip(jobs, ok) if good}
    print(f"  {len(made)} mesh üretildi")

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
    for name, mass in LINKS:
        layers = [l for l in ARM_LAYERS if f"{name}__{l}.stl" in made]
        coll = f'      <geometry><mesh filename="meshes/{name}__plastik.stl" scale="0.001 0.001 0.001"/></geometry>\n'
        xml.append(link_xml(name, mass, layers, coll))
    xml += [joint_xml(*j) for j in joints]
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
