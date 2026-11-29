"""
3D baskı tasarımından (robot_kol.scad) simülasyon modelini üretir.

    python 3d_parcalar/model_olustur.py

Çıktı: robot_arm_sim/model/robot_kol.urdf ve robot_arm_sim/model/meshes/*.stl
Gereksinim: OpenSCAD (komut satırında "openscad" olarak çalışmalı).

Ölçüler robot_kol.scad içindeki AYARLAR'dan okunur; tasarım değişince bu
betiği tekrar çalıştırmak simülasyonu da günceller.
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
OUT = os.path.join(HERE, "..", "robot_arm_sim", "model")
MESH_DIR = os.path.join(OUT, "meshes")

# bağlantı adı, kütle (kg; plastik parça + üzerindeki servo, yaklaşık), üzerinde servo var mı
LINKS = [
    ("taban", 0.60, True),
    ("tabla", 0.21, True),
    ("ust_kol", 0.15, True),
    ("on_kol", 0.13, True),
    ("bilek_dondurme", 0.09, True),
    ("bilek", 0.08, True),
    ("uc_flans", 0.01, False),
]
SERVO_LIMIT = math.pi / 2  # servolar 180° döner: ortadan ±90°


def read_params() -> dict:
    """robot_kol.scad içindeki basit sayısal atamaları okur."""
    params = {}
    text = open(SCAD, encoding="utf-8").read()
    text = text[: text.index("TÜRETİLENLER")]          # sadece AYARLAR bölümü
    for name, value in re.findall(r"\b(\w+)\s*=\s*([-\d.]+)\s*;", text):
        params[name] = float(value)
    p = params
    p["hx0"] = -p["W"] / 2 + (p["horn_face"] - p["ts"]) - p["horn_t"]
    p["hx1"] = p["W"] / 2 - 1
    p["hc"] = (p["hx0"] + p["hx1"]) / 2
    p["hub_bot"] = p["horn_face"] - p["horn_t"]
    p["disc_bot"] = p["hub_bot"] + p["b6008_w"] + 1
    return p


def export_stl(part: str, dst: str) -> None:
    """OpenSCAD ile ASCII STL üretir, ikili STL'e çevirir."""
    with tempfile.TemporaryDirectory() as tmp:
        ascii_path = os.path.join(tmp, "x.stl")
        result = subprocess.run(
            ["openscad", "-q", "-D", f'part="{part}"', "-o", ascii_path, SCAD],
            capture_output=True, text=True,
        )
        if result.returncode != 0 or not os.path.exists(ascii_path):
            raise RuntimeError(f"{part}: {result.stderr}")
        text = open(ascii_path).read()
    num = r"(\S+)\s+(\S+)\s+(\S+)"
    facets = re.findall(
        rf"facet normal\s+{num}\s+outer loop\s+vertex\s+{num}\s+vertex\s+{num}\s+vertex\s+{num}", text)
    with open(dst, "wb") as f:
        f.write(b"robot_kol".ljust(80, b" "))
        f.write(struct.pack("<I", len(facets)))
        for facet in facets:
            f.write(struct.pack("<12fH", *map(float, facet), 0))


def fmt(*values) -> str:
    return " ".join(f"{v:.5f}".rstrip("0").rstrip(".") if v else "0" for v in values)


def link_xml(name: str, mass: float, has_servo: bool) -> str:
    def mesh(fname, rgba, material):
        return f"""    <visual>
      <geometry><mesh filename="meshes/{fname}" scale="0.001 0.001 0.001"/></geometry>
      <material name="{material}"><color rgba="{rgba}"/></material>
    </visual>
"""
    visuals = mesh(f"{name}.stl", "0.95 0.55 0.10 1", "plastik")
    if has_servo:
        visuals += mesh(f"{name}_servo.stl", "0.25 0.25 0.27 1", "servo")
    i = mass * 1e-3  # küçük, kararlı bir eylemsizlik (fizik doğruluğu bu fazda önemli değil)
    return f"""  <link name="{name}">
{visuals}    <collision>
      <geometry><mesh filename="meshes/{name}.stl" scale="0.001 0.001 0.001"/></geometry>
    </collision>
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

    jobs = []
    for name, _, has_servo in LINKS:
        jobs.append((f"model_{name}", os.path.join(MESH_DIR, f"{name}.stl")))
        if has_servo:
            jobs.append((f"model_{name}_servo", os.path.join(MESH_DIR, f"{name}_servo.stl")))
    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda j: export_stl(*j), jobs))
    for _, path in jobs:
        print("  üretildi:", os.path.relpath(path, HERE))

    half_pi = math.pi / 2
    hc = p["hc"]
    horn_seat = p["horn_face"] - p["horn_t"]      # servo plakasından horn yuvası dibine
    joints = [
        # ad, ebeveyn, çocuk, konum (mm), rpy, eksen
        ("J1_taban", "taban", "tabla", (0, 0, p["skirt_h"] + p["disc_bot"]), (0, 0, 0), (0, 0, 1)),
        ("J2_omuz", "tabla", "ust_kol", (-hc, 0, p["tt_axis"]), (half_pi, 0, 0), (1, 0, 0)),
        ("J3_dirsek", "ust_kol", "on_kol", (0, p["L1"], 0), (0, 0, 0), (1, 0, 0)),
        ("J4_bilek_dondurme", "on_kol", "bilek_dondurme", (hc, p["L2"] - 5 + horn_seat, 0), (-half_pi, 0, 0), (0, 0, 1)),
        ("J5_bilek", "bilek_dondurme", "bilek", (-hc, 0, 40), (half_pi, 0, 0), (1, 0, 0)),
        ("J6_uc", "bilek", "uc_flans", (hc, p["L3"] - 5 + horn_seat, 0), (-half_pi, 0, 0), (0, 0, 1)),
    ]

    xml = ['<?xml version="1.0"?>',
           "<!-- Bu dosya 3d_parcalar/model_olustur.py ile üretildi. Elle düzenleme; betiği çalıştır. -->",
           '<robot name="robot_kol">']
    for name, mass, has_servo in LINKS:
        xml.append(link_xml(name, mass, has_servo))
    for j in joints:
        xml.append(joint_xml(*j))
    xml.append("</robot>\n")

    urdf = os.path.join(OUT, "robot_kol.urdf")
    with open(urdf, "w", encoding="utf-8") as f:
        f.write("\n".join(xml))
    print("  üretildi:", os.path.relpath(urdf, HERE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
