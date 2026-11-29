// =====================================================================
//  Robot kol elektroniği — simülasyonda gerçek görünümlü devre şeması
//
//  Kontrplak plaka üzerinde: ESP32 DevKit (breadboard üstünde), PCA9685
//  servo sürücü, 6V 10A güç kaynağı, 10A sigorta, açma-kapama anahtarı,
//  1000µF kondansatör ve tüm kablolar. Robot kolun tabanı plakanın
//  (0,0) noktasına oturur; servo kabloları tabanın kablo deliğine girer.
//
//  layer="hepsi" ise renkli görünür; simülasyon her rengi ayrı yükler.
//  Ölçüler mm, plaka üst yüzü z = Z0.
// =====================================================================

layer = "hepsi";
$fn = 24;
Z0 = 6;                       // plaka kalınlığı (plaka üst yüzü)

module E(name, col) {
    if (layer == "hepsi") color(col) children();
    else if (layer == name) children();
}
C = [
    ["kontrplak",     [0.80, 0.66, 0.46]],
    ["yazi",          [0.12, 0.10, 0.08]],
    ["pcb_mavi",      [0.05, 0.28, 0.70]],
    ["pcb_siyah",     [0.06, 0.06, 0.07]],
    ["metal",         [0.78, 0.78, 0.80]],
    ["plastik_siyah", [0.10, 0.10, 0.10]],
    ["altin",         [0.85, 0.68, 0.20]],
    ["beyaz",         [0.96, 0.96, 0.94]],
    ["klemens",       [0.10, 0.55, 0.30]],
    ["kablo_kirmizi", [0.85, 0.08, 0.06]],
    ["kablo_siyah",   [0.05, 0.05, 0.05]],
    ["kablo_mavi",    [0.10, 0.30, 0.90]],
    ["kablo_sari",    [0.95, 0.85, 0.10]],
    ["kablo_kahve",   [0.40, 0.22, 0.08]],
    ["kablo_turuncu", [1.00, 0.55, 0.00]],
    ["kablo_gri",     [0.55, 0.55, 0.58]],
    ["kond",          [0.12, 0.18, 0.55]],
    ["kablo_yesil",   [0.20, 0.65, 0.20]],
];
function col(n) = C[search([n], C)[0]][1];
module K(n) { E(n, col(n)) children(); }

FONT = "DejaVu Sans:style=Bold";
module label(t, p, size=6, rot=0) {
    K("yazi") translate([p[0], p[1], Z0-0.01]) rotate([0,0,rot])
        linear_extrude(0.6) text(t, size=size, font=FONT, halign="left", valign="center");
}

// Kablo: noktalar arasında yumuşak geçişli tel
module wire(pts, d=1.6, n="kablo_kirmizi") {
    K(n) for (i=[0:len(pts)-2]) hull() {
        translate(pts[i]) sphere(d=d, $fn=10);
        translate(pts[i+1]) sphere(d=d, $fn=10);
    }
}
module dupont(p) {          // dişi/erkek jumper ucu (siyah gövde)
    K("plastik_siyah") translate([p[0]-1.25, p[1]-1.25, p[2]]) cube([2.5, 2.5, 12]);
}

// ----------------------------- Plaka ---------------------------------
module plaka() {
    K("kontrplak") translate([-110, -200, 0]) cube([500, 350, Z0]);
}

// ---------------------------- PCA9685 --------------------------------
PCA = [175, 60];             // merkez; uzun kenar Y boyunca
PCA_L = 62.2; PCA_W = 25.4;
pca_z = Z0 + 5;              // PCB alt yüzü (5 mm ayaklar)
function pca_ch(k) = [PCA[0]-PCA_W/2+1.6, PCA[1]-23 + k*2.54 + floor(k/4)*3.3];   // GND sırası
function pca_ctrl(j) = [PCA[0]-6.35 + j*2.54, PCA[1]-PCA_L/2+2.6];                 // GND OE SCL SDA VCC V+

module pca9685() {
    translate([PCA[0]-PCA_W/2, PCA[1]-PCA_L/2, pca_z]) {
        K("pcb_mavi") cube([PCA_W, PCA_L, 1.6]);
        K("beyaz") translate([PCA_W-3, 8, 1.6]) rotate([0,0,90]) linear_extrude(0.1)
            text("PCA9685  16-Ch Servo", size=2.6, font=FONT);
    }
    for (sx=[0,1], sy=[0,1])
        K("metal") translate([PCA[0]-PCA_W/2+2.5+sx*(PCA_W-5), PCA[1]-PCA_L/2+2.5+sy*(PCA_L-5), Z0]) cylinder(d=4.5, h=5, $fn=6);
    K("plastik_siyah") translate([PCA[0]+1, PCA[1]-2.2, pca_z+1.6]) cube([4.4, 7.8, 1.2]);   // yonga
    // 16 servo çıkışı: 3 sıra (GND, V+, PWM) x 16
    for (k=[0:15]) for (r=[0:2]) {
        p = pca_ch(k) + [r*2.54, 0];
        K("plastik_siyah") translate([p[0]-1.27, p[1]-1.27, pca_z+1.6]) cube([2.54, 2.54, 2.5]);
        K("altin") translate([p[0]-0.32, p[1]-0.32, pca_z+1.6]) cube([0.64, 0.64, 8.5]);
    }
    // kontrol pinleri (iki kısa uçta)
    for (j=[0:5]) for (m=[0,1]) {
        p = m==0 ? pca_ctrl(j) : [pca_ctrl(j)[0], 2*PCA[1]-pca_ctrl(j)[1]];
        K("plastik_siyah") translate([p[0]-1.27, p[1]-1.27, pca_z+1.6]) cube([2.54, 2.54, 2.5]);
        K("altin") translate([p[0]-0.32, p[1]-0.32, pca_z+1.6]) cube([0.64, 0.64, 8.5]);
    }
    // güç klemensi (V+ / GND)
    translate([PCA[0]+PCA_W/2-8, PCA[1]-5, pca_z+1.6]) {
        K("klemens") cube([7.6, 10, 9]);
        for (i=[0,1]) K("metal") translate([3.8, 2.5+i*5, 9]) cylinder(d=3, h=0.4);
    }
}

// -------------------- ESP32 DevKit + breadboard ----------------------
ESP = [175, -60];
ESP_L = 51.5; ESP_W = 28.5;
bb_z = Z0 + 8.5;             // breadboard üst yüzü
esp_z = bb_z + 2.5;          // ESP32 PCB alt yüzü
function esp_pin(i) = [ESP[0] + ESP_L/2 - 6.5 - (i-1)*2.54, ESP[1] + 11.43];   // üst sıra, USB tarafından
function bb_hole(i) = esp_pin(i) + [0, 2*2.54];

module breadboard() {
    translate([ESP[0]-41, ESP[1]-27.5, Z0]) {
        K("beyaz") cube([82, 55, 8.5]);
        for (yy=[2.2, 52.8]) K("kablo_kirmizi") translate([3, yy, 8.5]) cube([76, 0.6, 0.05]);
        for (yy=[3.6, 51.4]) K("kablo_mavi")    translate([3, yy, 8.5]) cube([76, 0.6, 0.05]);
        for (c=[0:29], r=[0:4], half=[0,1])
            K("plastik_siyah") translate([4.3+c*2.54, 10+half*20.3+r*2.54, 8.5]) cube([1, 1, 0.08]);
    }
}
module esp32() {
    breadboard();
    // pin başlıkları (breadboard'a takılı)
    for (s=[-1,1]) K("plastik_siyah") translate([ESP[0]-19.3, ESP[1]+s*11.43-1.27, bb_z]) cube([38.6, 2.54, 2.5]);
    translate([ESP[0]-ESP_L/2, ESP[1]-ESP_W/2, esp_z]) {
        K("pcb_siyah") cube([ESP_L, ESP_W, 1.6]);
        K("metal") translate([7, 5.2, 1.6]) cube([18, 18, 3]);                 // ESP32-WROOM kalkanı
        K("pcb_siyah") translate([-0.01, 5.2, 1.6]) cube([7, 18, 0.8]);        // anten
        K("altin") for (i=[0:4]) translate([1+i*1.2, 7, 2.41]) cube([0.4, 14, 0.05]);
        K("beyaz") translate([10, 4.5, 4.61]) linear_extrude(0.1) text("ESP32", size=3, font=FONT);
        K("metal") translate([ESP_L-4.5, ESP_W/2-3.8, 1.6]) cube([5.6, 7.6, 2.8]);     // micro USB
        for (yy=[4, ESP_W-7]) {                                               // EN / BOOT
            K("metal") translate([ESP_L-11, yy, 1.6]) cube([4, 3, 1]);
            K("plastik_siyah") translate([ESP_L-9.7, yy+0.8, 2.6]) cube([1.4, 1.4, 0.8]);
        }
        K("kablo_kirmizi") translate([ESP_L-15, ESP_W/2+4, 1.6]) cube([1.2, 0.8, 0.6]);  // LED
        K("beyaz") for (i=[1:15]) translate([ESP_L-6.5-(i-1)*2.54-0.5, ESP_W-1.6, 1.6]) cube([1, 0.4, 0.05]);
    }
    K("altin") for (i=[1:15], s=[-1,1]) translate([esp_pin(i)[0]-0.5, ESP[1]+s*11.43-0.5, esp_z+1.6]) cylinder(d=1.4, h=0.3);
}

// ------------------------ Güç kaynağı (6V 10A) -----------------------
PSU = [270, -180];           // sol-alt köşe; 110 x 78 x 36
module psu() {
    translate([PSU[0], PSU[1], Z0]) {
        K("metal") cube([110, 78, 36]);
        K("plastik_siyah") for (i=[0:11]) translate([12+i*7.5, 10, 36]) cube([3, 58, 0.1]);   // havalandırma
        K("kablo_sari") translate([20, 20, 36]) cube([60, 38, 0.15]);
        K("yazi") translate([50, 39, 36.1]) linear_extrude(0.2)
            text("6V 10A", size=8, font=FONT, halign="center", valign="center");
        // klemens bloğu (-X yüzünde): L N ⏚ V- V- V+ V+
        K("plastik_siyah") translate([-12, 8, 0]) cube([12, 62, 16]);
        for (i=[0:6]) K("metal") translate([-6, 12+i*8.5, 16]) cylinder(d=4.5, h=0.6);
        for (i=[0:6]) K("beyaz") translate([-11.5, 10.2+i*8.5, 10]) rotate([90,0,-90]) mirror([1,0,0])
            linear_extrude(0.1) text(["L","N","E","V-","V-","V+","V+"][i], size=3, font=FONT);
    }
}
function psu_term(i) = [PSU[0]-6, PSU[1]+12+i*8.5, Z0+16.6];

// ---------------------- Sigorta, anahtar, kondansatör -----------------
FUSE = [245, -95];           // y boyunca uzanır (45 mm)
SW   = [245, -20];
CAP  = [204, 74];
module sigorta() {
    translate([FUSE[0], FUSE[1], Z0+6]) rotate([-90,0,0]) {
        K("plastik_siyah") cylinder(d=11, h=45);
        K("metal") for (z=[0,45]) translate([0,0,z-1]) cylinder(d=4, h=2);
    }
}
module anahtar() {
    translate([SW[0]-7.5, SW[1]-10.5, Z0]) {
        K("plastik_siyah") cube([15, 21, 14]);
        K("kablo_kirmizi") translate([1.5, 2, 14]) rotate([8,0,0]) cube([12, 17, 3]);
        K("beyaz") translate([7.5, 15, 17.4]) rotate([8,0,0]) linear_extrude(0.1) text("I", size=4, font=FONT, halign="center");
    }
}
module kondansator() {
    translate([CAP[0], CAP[1], Z0]) {
        K("kond") cylinder(d=10, h=16);
        K("metal") translate([0,0,16]) cylinder(d=9, h=0.3);
        K("beyaz") rotate([0,0,-30]) translate([4.9, -1.2, 2]) cube([0.3, 2.4, 12]);   // eksi bacak şeridi
    }
}

// ------------------------------ Kablolar -----------------------------
module kablolar() {
    top = pca_z + 1.6 + 8.5;                 // PCA pin uçları
    // ESP32 -> PCA9685 (jumper, breadboard deliklerinden)
    jumpers = [[1, 4, "kablo_kirmizi"],      // 3V3 -> VCC
               [2, 0, "kablo_siyah"],        // GND -> GND
               [11, 3, "kablo_mavi"],        // D21 -> SDA
               [14, 2, "kablo_sari"]];       // D22 -> SCL
    for (j=jumpers) {
        a = bb_hole(j[0]); b = pca_ctrl(j[1]);
        dupont([a[0], a[1], bb_z]);
        dupont([b[0], b[1], top-6]);
        wire([[a[0], a[1], bb_z+12], [a[0], a[1], bb_z+22], [a[0], a[1]+20, bb_z+34],
              [b[0], b[1]-20, top+24], [b[0], b[1], top+14], [b[0], b[1], top+6]], 1.6, j[2]);
    }
    // Güç: PSU V+ -> sigorta -> anahtar -> PCA V+ ; PSU V- -> PCA GND
    t_vp = psu_term(5); t_vm = psu_term(3);
    term = [PCA[0]+PCA_W/2-4.2, PCA[1]];
    wire([t_vp, [t_vp[0]-6, t_vp[1], Z0+12], [FUSE[0], t_vp[1], Z0+6], [FUSE[0], FUSE[1]-1, Z0+6]], 2.6, "kablo_kirmizi");
    wire([[FUSE[0], FUSE[1]+46, Z0+6], [FUSE[0], SW[1]-14, Z0+4], [SW[0], SW[1]-10.5, Z0+8]], 2.6, "kablo_kirmizi");
    wire([[SW[0], SW[1]+10.5, Z0+8], [SW[0], SW[1]+16, Z0+4], [SW[0], term[1]+2.5, Z0+4],
          [term[0]+12, term[1]+2.5, pca_z+8], [term[0], term[1]+2.5, pca_z+11]], 2.6, "kablo_kirmizi");
    wire([t_vm, [t_vm[0]-6, t_vm[1], Z0+12], [235, t_vm[1], Z0+3], [235, term[1]-2.5, Z0+3],
          [term[0]+12, term[1]-2.5, pca_z+8], [term[0], term[1]-2.5, pca_z+11]], 2.6, "kablo_siyah");
    // kondansatör bacakları klemense
    wire([[CAP[0]-2, CAP[1], Z0+1], [term[0]+4, term[1]+2.5, pca_z+3]], 0.8, "metal");
    wire([[CAP[0]+2, CAP[1], Z0+1], [term[0]+4, term[1]-2.5, pca_z+3]], 0.8, "metal");
    // Servo kabloları: kanal 0-5 -> robot tabanının kablo deliği
    for (k=[0:5]) {
        c = pca_ch(k);
        dupont([c[0]+2.54, c[1], top-6]);
        K("plastik_siyah") translate([c[0]-1.27, c[1]-1.27, top-6]) cube([7.62, 2.54, 12]);
        for (r=[0:2]) {
            w = 3*k + r;
            yb = -8.5 + w*1.0;
            wire([[c[0]+r*2.54, c[1], top+6], [c[0]+r*2.54-6, c[1], top+12],
                  [120, yb*1.6, Z0+14], [72, yb, Z0+12], [45, yb, Z0+12]], 1.2,
                 ["kablo_kahve", "kablo_kirmizi", "kablo_turuncu"][r]);
        }
    }
    // USB kablosu: ESP32 -> bilgisayar
    usb = [ESP[0]+ESP_L/2+2, ESP[1], esp_z+3];
    wire([usb, [usb[0]+12, usb[1], Z0+4], [225, ESP[1], Z0+2.5], [225, -190, Z0+2.5], [225, -230, Z0+2.5]], 4, "kablo_gri");
    K("metal") translate([usb[0], usb[1]-3, usb[2]-1.5]) cube([8, 6, 3]);
    // 220V şebeke kablosu
    wire([psu_term(0), [psu_term(0)[0]-8, psu_term(0)[1], Z0+3], [255, -195, Z0+3], [255, -240, Z0+3]], 4.5, "kablo_gri");
    wire([psu_term(1), [psu_term(1)[0]-8, psu_term(1)[1], Z0+3], [257, -170, Z0+3]], 3, "kablo_gri");
    // koruma topraklaması (sarı-yeşil): metal kasalı güç kaynağında ŞART
    wire([psu_term(2), [psu_term(2)[0]-10, psu_term(2)[1], Z0+3], [247, -170, Z0+3], [247, -240, Z0+3]], 1.8, "kablo_yesil");
}

// ------------------------------ Etiketler -----------------------------
module etiketler() {
    label("ESP32 DevKit", [140, -96], 6);
    label("PCA9685 servo sürücü (16 kanal)", [128, 108], 6);
    label("6V 10A güç kaynağı", [272, -190], 5, 0);
    label("Sigorta 10A", [256, -90], 5, 90);
    label("Anahtar", [256, -28], 5, 0);
    label("1000µF", [212, 82], 4.5);
    label("USB → Bilgisayar", [230, -150], 5, 90);
    label("220V + toprak →", [170, -196], 4.5);
    label("Servo kabloları (0-5)", [75, 24], 4, 0);
    label("3V3→VCC  GND→GND", [140, -107], 4);
    label("D21→SDA  D22→SCL", [140, -115], 4);
    label("Kumanda (PS4) bilgisayara bağlı; bilgisayar USB ile ESP32'ye komut gönderir", [-100, -185], 5);
}

module elektronik() {
    plaka(); pca9685(); esp32(); psu(); sigorta(); anahtar(); kondansator(); kablolar(); etiketler();
}
elektronik();
