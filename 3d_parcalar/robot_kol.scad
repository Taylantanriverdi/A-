// =====================================================================
//  6 eksenli 3D baskı robot kol — tüm parçalar (OpenSCAD)
//
//  Servolar : J1 DS3218 (taban), J2 DS3235 (omuz, 35 kg·cm), J3 DS3218 (dirsek),
//             J4-J6 MG996R (bilek). DS3235 ile DS3218 aynı ölçüdedir.
//  Rulmanlar: 1x 6008 (taban), 5x 6807 (her eklemin servo tarafı),
//             3x 608ZZ (omuz, dirsek, bilek: karşı taraf)
//
//  ÇİFT TARAFLI YATAKLAMA: Her eklemde kol iki rulman arasında döner.
//  Servo tarafında servo milini çevreleyen büyük, ince bir 6807 rulman,
//  karşı tarafta M8 cıvata üzerinde 608 rulman vardır. Böylece kolun
//  ağırlığını rulmanlar taşır; servo sadece döndürür.
//
//  Tek parça üretmek için:
//    openscad -D 'part="ust_kol"' -o ust_kol.stl robot_kol.scad
//  part = "montaj" ise tüm kol servolar, rulmanlar ve cıvatalarla gösterilir.
//
//  ÖLÇÜLER ÖNEMLİ: Aşağıdaki "AYARLAR" bölümü elindeki parçalara göre
//  değiştirilebilir. Önce 00_uyum_testi parçasını basıp kontrol et.
// =====================================================================

part  = "montaj";
layer = "hepsi";      // simülasyon için renk katmanı (aşağıya bak)
$fn = 72;

// ----------------------------- AYARLAR -------------------------------

// Servo gövdesi (DS3218 ve MG996R neredeyse aynı ölçüde)
srv_L       = 40.8;   // gövde uzunluğu
srv_W       = 20.1;   // gövde genişliği
srv_off     = 10.2;   // mil merkezinin yakın uca uzaklığı
srv_hole_sp = 49.0;   // kulak delikleri arası (uzunlamasına); delikler ±0.6 oval
srv_hole_w  = 10.0;   // kulak delikleri arası (enine)
srv_top     = 8.0;    // kulak üst yüzeyinden gövde üstüne
srv_below   = 29.0;   // kulak üst yüzeyinden gövde altına
clr         = 0.3;    // servo cebi boşluğu (her yandan)
pilot       = 2.5;    // servo vidası (sac vida) kılavuz deliği

// Servo kolu (25T metal yuvarlak disk horn)
horn_face = 19.0;     // kulak üst yüzeyinden horn dış yüzüne (fazla olursa ara pul ile kapat)
horn_d    = 25.4;     // horn disk çapı
horn_t    = 3.2;      // horn disk kalınlığı
horn_pcd  = 16.0;     // horn vida deliklerinin bulunduğu dairenin çapı  <-- ÖLÇ!

// Vidalar ve rulmanlar
m3      = 3.4;   m3_head = 6.6;  insert_d = 4.2;
m4      = 4.5;
m8      = 8.5;   m8_hex  = 13.4; m8_nut_t = 6.8;
b608_d  = 22.15; b608_w  = 7;
b6008_od = 68.15; b6008_id = 39.9; b6008_w = 15;
b6807_od = 47.15; b6807_id = 34.9; b6807_w = 7;   // servo tarafı rulmanı (35x47x7)

// Kol geometrisi
ts  = 6;     // servo duvarı kalınlığı
tb  = 11;    // rulman/cıvata duvarı kalınlığı
te  = 5;     // uçtaki döndürme servosu plakası kalınlığı
W   = 40;    // eklem çatalının iç genişliği
R   = 28;    // göbek yarıçapı / duvar uç yarıçapı
L1  = 110;   // omuz -> dirsek
L2  = 100;   // dirsek -> bilek döndürme servosu plakası
L3  = 70;    // bilek -> uç servosu plakası
tt_axis = 45;   // döner tabla alt yüzünden omuz eksenine yükseklik
z_ax5   = 40;   // bilek döndürme parçası tabanından bilek eksenine
adapt_t = 4;    // bilek göbeği disk kalınlığı
base_t  = 5;    // taban üst plaka kalınlığı
skirt_h = 40;   // taban gövdesi yüksekliği

// --------------------------- TÜRETİLENLER ----------------------------
ring_d   = 55;                          // 6807 yuva halkası dış çapı
seat_z   = srv_top + 1;                 // 6807 alt yüzü (kulak yüzeyinden)
ring_top = seat_z + b6807_w;            // yuva halkası üst yüzü (=16)
roll_off = horn_face - 2;               // uç göbeğinin disk alt yüzü (kulak yüzeyinden, =17)
x_so = -W/2 - ts;                       // servo duvarı dış yüzü (eklem çerçevesi)
x_hf = x_so + horn_face;                // horn dış yüzü
hx0  = x_hf - 2;                        // göbek ana gövdesi: servo tarafı yüzü
hx1  =  W/2 - 1;                        // göbek: rulman tarafı yüzü
hc   = (hx0 + hx1) / 2;                 // göbek orta düzlemi
boss_x0 = x_so + seat_z;                // göbek çıkıntısının ucu
y0   = R + 3;                           // kolun geniş kısmının başladığı yer
hub_bot  = horn_face - horn_t;          // taban göbeğinin alt yüzü (taban plaka altından)
brg_top  = hub_bot + b6008_w;           // 6008 üst yüzü
disc_bot = brg_top + 1;                 // döner tabla alt yüzü

// Servo yön matrisleri (servo çerçevesi: mil +Z, gövde +X yönünde uzanır)
M_down = [[0,0,1,0],[0,1,0,0],[-1,0,0,0],[0,0,0,1]];   // gövde -Z, mil +X
M_back = [[0,0,1,0],[-1,0,0,0],[0,-1,0,0],[0,0,0,1]];  // gövde -Y, mil +X
M_end  = [[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]];   // gövde +X, mil +Y

// ============================ RENK KATMANLARI =========================
// layer="hepsi" ise her şey renkli çizilir; aksi halde sadece o katman
// (simülasyon her katmanı ayrı renkte yükler).
module L(name, col) {
    if (layer == "hepsi") color(col) children();
    else if (layer == name) children();
}
C_PLASTIK = [0.95, 0.55, 0.10];
C_SERVO   = [0.08, 0.08, 0.09];
C_ETIKET  = [0.10, 0.35, 0.80];
C_METAL   = [0.78, 0.78, 0.80];
C_KAHVE   = [0.40, 0.22, 0.08];
C_KIRMIZI = [0.85, 0.08, 0.06];
C_TURUNCU = [1.00, 0.55, 0.00];

// ======================== ORTAK PARÇA MODÜLLERİ =======================

// Servo cebi + vida delikleri (servo çerçevesinde; z=0 kulakların dayandığı yüzey)
module servo_cut() {
    translate([-srv_off-clr, -srv_W/2-clr, -srv_below-5])
        cube([srv_L+2*clr, srv_W+2*clr, srv_below+5+srv_top+1]);
    for (sx=[-1,1], sy=[-1,1])
        hull() for (d=[-0.6,0.6])
            translate([srv_L/2-srv_off + sx*srv_hole_sp/2 + d, sy*srv_hole_w/2, -20])
                cylinder(d=pilot, h=40, $fn=16);
}

// 6807 yuva halkası (servo çerçevesinde; plaka z=0..tp)
module ring_solid(tp) { translate([0,0,tp-0.01]) cylinder(d=ring_d, h=ring_top-tp+0.01); }
module ring_cut(tp) {
    translate([0,0,seat_z]) cylinder(d=b6807_od, h=20);            // rulman yuvası
    translate([0,0,tp-1])   cylinder(d=41, h=seat_z-tp+1.01);      // omuz (iç bileziğe değmez)
}

// Gerçekçi servo (servo çerçevesinde)
module servo_real(lbl="DS3218") {
    L("servo_govde", C_SERVO) {
        translate([-srv_off, -srv_W/2, -srv_below]) cube([srv_L, srv_W, srv_below+srv_top-1.5]);
        translate([-srv_off+1, -srv_W/2+0.8, srv_top-1.6]) cube([srv_L-2, srv_W-1.6, 1.6]);
        cylinder(d=14, h=srv_top+1.8);
        translate([8,0,0]) cylinder(d=9, h=srv_top+1);
        difference() {
            translate([-srv_off-6.75, -srv_W/2, -2.5]) cube([srv_L+13.5, srv_W, 2.5]);
            for (sx=[-1,1], sy=[-1,1])
                translate([srv_L/2-srv_off + sx*srv_hole_sp/2, sy*srv_hole_w/2, -5]) cylinder(d=4.4, h=10, $fn=16);
        }
        translate([srv_L/2-srv_off, srv_W/2+0.3, -srv_below/2-1]) rotate([90,0,180])
            linear_extrude(0.35) text(lbl, size=4.2, halign="center", valign="center", font="DejaVu Sans:style=Bold");
    }
    L("servo_etiket", C_ETIKET)
        translate([-srv_off+2.5, srv_W/2-0.01, -srv_below+3]) cube([srv_L-5, 0.32, srv_below-6]);
    L("metal", C_METAL) {
        translate([0,0,srv_top+1.8]) cylinder(d=5.8, h=horn_face-horn_t-srv_top-1.8, $fn=24);
        translate([0,0,horn_face-horn_t-3]) cylinder(d=10, h=3, $fn=32);
        translate([0,0,horn_face-horn_t]) difference() {
            cylinder(d=horn_d-0.6, h=horn_t);
            for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,-1]) cylinder(d=3, h=9, $fn=12);
            translate([0,0,-1]) cylinder(d=3.2, h=9, $fn=12);
        }
    }
    // kablo: kahverengi (GND), kırmızı (+), turuncu (sinyal)
    for (w=[[-1.3, "kablo_kahve", C_KAHVE], [0, "kablo_kirmizi", C_KIRMIZI], [1.3, "kablo_turuncu", C_TURUNCU]])
        L(w[1], w[2]) translate([srv_L-srv_off-1, w[0], -srv_below+4]) rotate([0,90,0]) cylinder(d=1.25, h=28, $fn=10);
}

module bearing_vis(od, id, w) {
    L("metal", C_METAL) difference() {
        cylinder(d=od-0.2, h=w);
        translate([0,0,-1]) cylinder(d=id+0.2, h=w+2);
    }
    L("servo_govde", C_SERVO) translate([0,0,-0.05]) difference() {   // conta görünümü
        cylinder(d=od-0.25*(od-id), h=w+0.1);
        translate([0,0,-1]) cylinder(d=id+0.25*(od-id), h=w+2);
    }
}
module m8_bolt(len=25) {          // baş z=0..5.3, gövde -z yönünde
    L("metal", C_METAL) {
        cylinder(d=m8_hex/cos(30)-0.6, h=5.3, $fn=6);
        translate([0,0,-len]) cylinder(d=7.8, h=len, $fn=24);
    }
}
module m8_nut() { L("metal", C_METAL) difference() { cylinder(d=m8_hex/cos(30)-0.6, h=6.5, $fn=6); translate([0,0,-1]) cylinder(d=8, h=9, $fn=24); } }

// Horn yuvası: z=0 hornun dış yüzünün dayandığı yüzey, malzeme +z tarafında,
// horn yuvası "back" kadar -z yönünde uzanır. screw_len: M3 vida boyu.
module horn_seat(back, screw_len=16) {
    translate([0,0,-back]) cylinder(d=horn_d, h=back+0.01);
    cylinder(d=m8, h=400, center=true);
    for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,0]) {
        cylinder(d=m3, h=400, center=true, $fn=20);
        translate([0,0,screw_len-3]) cylinder(d=m3_head, h=200, $fn=24);
    }
}

// --- Eklem göbeği (eklem çerçevesi: eksen X, eklem merkezi x=0) ---
module hub_solid(with_boss=true) {
    translate([hx0,0,0]) rotate([0,90,0]) cylinder(r=R, h=hx1-hx0);
    if (with_boss) translate([boss_x0,0,0]) rotate([0,90,0]) cylinder(d=b6807_id, h=hx0-boss_x0+0.01);
}
module hub_cuts() {
    translate([x_hf,0,0]) rotate([0,90,0]) horn_seat(x_hf-boss_x0+1, 16);
    // hafifletme: göbeğin servo tarafı yüzünde halka şeklinde oyuk
    translate([hx0-0.01,0,0]) rotate([0,90,0]) difference() { cylinder(r=R-3.5, h=12); translate([0,0,-1]) cylinder(r=19.5, h=14); }
    translate([hx1-b608_w,0,0]) rotate([0,90,0]) cylinder(d=b608_d, h=b608_w+1);
}
module hub_hw() { translate([hx1-b608_w,0,0]) rotate([0,90,0]) bearing_vis(22, 8, b608_w); }

// --- Eklem çatalı (iki duvar: servo duvarı -X, cıvata duvarı +X) ---
module wall_profile(dir, E) {
    hull() {
        circle(r=R);
        if (dir=="down") translate([-R,-E]) square([2*R, E]);
        if (dir=="back") translate([-E,-R]) square([E, 2*R]);
    }
}
module yz_wall(x0, t) { translate([x0,0,0]) rotate([90,0,90]) linear_extrude(t) children(); }
function Mdir(dir) = dir=="down" ? M_down : M_back;

module clevis_walls(dir, E) {
    yz_wall(x_so, ts) wall_profile(dir, E);
    yz_wall(W/2,  tb) wall_profile(dir, E);
    translate([x_so,0,0]) multmatrix(Mdir(dir)) ring_solid(ts);
}
module clevis_cuts(dir) {
    translate([x_so,0,0]) multmatrix(Mdir(dir)) { servo_cut(); ring_cut(ts); }
    rotate([0,90,0]) cylinder(d=m8, h=200, center=true);                         // M8 cıvata
    translate([W/2-0.01,0,0]) rotate([0,90,0]) rotate([0,0,30])
        cylinder(d=m8_hex/cos(30), h=m8_nut_t, $fn=6);                            // somun yuvası
}
module clevis_hw(dir, lbl) {
    translate([x_so,0,0]) multmatrix(Mdir(dir)) {
        servo_real(lbl);
        translate([0,0,seat_z]) bearing_vis(47, 35, b6807_w);
    }
    translate([W/2+tb,0,0]) rotate([0,90,0]) m8_bolt(25);
    translate([W/2,0,0]) rotate([0,90,0]) m8_nut();
}

// Uçta döndürme servosu (servo çerçevesi uç plakada)
module end_hw(lbl) {
    servo_real(lbl);
    translate([0,0,seat_z]) bearing_vis(47, 35, b6807_w);
}

// =============================== PARÇALAR =============================

// 00 — Uyum testi
module uyum_testi() {
    difference() {
        union() {
            cube([213, 60, ts]);
            translate([105, 12, 0]) cylinder(d=30, h=b608_w+2);
            translate([105, 46, 0]) cylinder(d=20, h=tb);
            translate([78, 52, 0]) cylinder(d=10, h=8);
            translate([150, 30, 0]) cylinder(d=ring_d, h=b6807_w+2);
            translate([195, 30, 0]) cylinder(d=b6807_id, h=b6807_w+3);
        }
        translate([5+srv_off+6.75, 30, ts]) mirror([0,0,1]) servo_cut();
        translate([105, 12, 2]) cylinder(d=b608_d, h=20);
        translate([105, 12, -1]) cylinder(d=12, h=20);
        translate([78, 30, horn_t]) horn_seat(horn_t+1, 6);
        translate([105, 46, -1]) cylinder(d=m8, h=20);
        translate([105, 46, tb-m8_nut_t]) rotate([0,0,30]) cylinder(d=m8_hex/cos(30), h=20, $fn=6);
        translate([78, 52, 0.6]) cylinder(d=insert_d, h=20, $fn=24);
        translate([150, 30, 2]) cylinder(d=b6807_od, h=20);
        translate([150, 30, -1]) cylinder(d=41, h=20);
        translate([195, 30, -1]) cylinder(d=horn_d, h=20);
    }
}

// 01a — Taban üst plakası
module taban_ust() {
    difference() {
        union() {
            cylinder(d=120, h=base_t);
            cylinder(d=80, h=brg_top);
        }
        translate([0,0,base_t]) cylinder(d=60, h=hub_bot-base_t+0.01);
        translate([0,0,hub_bot]) cylinder(d=b6008_od, h=50);
        servo_cut();
        for (a=[45:90:315]) rotate([0,0,a]) translate([52,0,0]) {
            translate([0,0,-1]) cylinder(d=m3, h=20, $fn=20);
            translate([0,0,base_t-1.7]) cylinder(d1=m3, d2=m3+3.6, h=1.71, $fn=20);
        }
    }
}

// 01b — Taban gövdesi (masaya M4 ile vidalanır; kablo çıkışı elektronik tarafında, +X)
module taban_govde() {
    difference() {
        union() {
            difference() { cylinder(d=120, h=skirt_h); translate([0,0,-1]) cylinder(d=112, h=skirt_h+2); }
            cylinder(d=150, h=5);
            for (a=[45:90:315]) rotate([0,0,a]) translate([52,0,0]) cylinder(d=10, h=skirt_h);
        }
        translate([0,0,-1]) cylinder(d=96, h=7);
        for (a=[45:90:315]) rotate([0,0,a]) translate([52,0,skirt_h-10]) cylinder(d=insert_d, h=11, $fn=24);
        for (a=[0:90:270]) rotate([0,0,a]) translate([68,0,-1]) cylinder(d=m4, h=10, $fn=20);
        translate([40, -12, 5]) cube([30, 24, 15]);   // kablo çıkışı
    }
}

// 02a — Döner tabla + omuz çatalı (J2)
module gusset(xf, dx, y) {
    hull() {
        translate([xf - (dx<0 ? 0.01 : 0), y-2, 6]) cube([0.01, 4, 24]);
        translate([xf + dx*16 - (dx<0 ? 0.01 : 0), y-2, 6]) cube([0.01, 4, 0.01]);
    }
}
module doner_tabla() {
    difference() {
        union() {
            cylinder(d=110, h=6);
            translate([-hc, 0, tt_axis]) clevis_walls("down", tt_axis);
            for (sy=[-24,24]) {
                gusset(-hc+x_so, -1, sy);
                gusset(-hc+W/2+tb, 1, sy);
            }
        }
        translate([-hc, 0, tt_axis]) clevis_cuts("down");
        translate([0,0,-1]) cylinder(d=m8, h=20);
        for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,0]) {   // M3x20, başı üstte
            translate([0,0,-1]) cylinder(d=m3, h=20, $fn=20);
            translate([0,0,6 - (6 + b6008_w + 1 - horn_t - 17)]) cylinder(d=m3_head, h=20, $fn=24);
        }
    }
}

// 02b — Taban göbeği
module taban_gobek() {
    difference() {
        union() {
            cylinder(d=b6008_id, h=b6008_w);
            translate([0,0,b6008_w]) cylinder(d=45, h=1);
        }
        translate([0,0,-1]) cylinder(d=horn_d, h=horn_t+1);
        translate([0,0,-1]) cylinder(d=m8, h=50);
        for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,-1]) cylinder(d=m3, h=50, $fn=20);
    }
}

// Hafifletme: boyun içinden geçen delik (göbeğin hemen arkası)
module neck_hole() { translate([hx0-1, R-4, 0]) rotate([0,90,0]) cylinder(d=12, h=hx1-hx0+2); }
// Yan duvarlarda yuvarlak uçlu pencere (YZ düzleminde)
module wall_window(x0, t, ya, yb, zc, r) {
    translate([x0-1, 0, 0]) rotate([90,0,90]) linear_extrude(t+2)
        hull() { translate([ya, zc]) circle(r=r); translate([yb, zc]) circle(r=r); }
}

// 03 — Üst kol (omuz göbeği + dirsek çatalı, J3)
module ust_kol() {
    difference() {
        union() {
            hub_solid();
            hull() { hub_solid(false); translate([hx0, y0, -R]) cube([hx1-hx0, 4, 2*R]); }
            for (w=[[x_so, ts], [W/2, tb]])
                yz_wall(w[0], w[1]) hull() {
                    translate([L1,0]) circle(r=R);
                    translate([y0,-R]) square([L1-y0, 2*R]);
                }
            translate([0, L1, 0]) translate([x_so,0,0]) multmatrix(M_back) ring_solid(ts);
            translate([x_so, y0, -R]) cube([W+ts+tb, 6, 2*R]);
            translate([-W/2, y0, -R]) cube([W, L1-2*y0, 5]);
        }
        hub_cuts();
        translate([0, L1, 0]) clevis_cuts("back");
        // hafifletme (servo vida deliklerinden ve halkadan uzak)
        neck_hole();
        for (w=[[x_so, ts], [W/2, tb]]) wall_window(w[0], w[1], y0+17, L1-50, 0, 11);
        translate([-12, y0+12, -R-1]) cube([24, L1-2*y0-24, 7]);
    }
}

// 04 / 06 — Uçta döndürme servosu taşıyan kol (ön kol ve bilek)
module servo_end_link(L) {
    ax = hc;
    x0 = ax - 22; x1 = ax + 42.5;
    difference() {
        union() {
            hub_solid();
            hull() { hub_solid(false); translate([hx0, y0, -R]) cube([hx1-hx0, 4, 2*R]); }
            translate([x0, y0, -R]) cube([x1-x0, 5, R+14]);          // bağlantı plakası
            translate([x0, y0, -R]) cube([x1-x0, L-y0, 5]);          // taban
            translate([x0, y0, -R]) cube([4, L-y0, R+14]);           // yan duvar
            translate([x1-4, y0, -R]) cube([4, L-y0, R+14]);         // yan duvar
            translate([x0, L-te, -R]) cube([x1-x0, te, 2*R]);        // uç plaka
            translate([ax, L-te, 0]) multmatrix(M_end) ring_solid(te);
        }
        hub_cuts();
        translate([ax, L-te, 0]) multmatrix(M_end) { servo_cut(); ring_cut(te); }
        // hafifletme
        neck_hole();
        if (L-te-16 > y0+16) for (xw=[x0, x1-4]) wall_window(xw, 4, y0+16, L-te-16, -4.5, 8);
        translate([ax-10, y0+12, -R-1]) cube([40, L-te-10-(y0+12), 7]);
    }
}
module on_kol() { servo_end_link(L2); }
module bilek()  { servo_end_link(L3); }

// 05a — Bilek göbeği (J4 hornuna ve 6807 rulmana oturur)
module bilek_gobek() {
    difference() {
        union() {
            translate([0,0,-(roll_off-seat_z)]) cylinder(d=b6807_id, h=roll_off-seat_z+0.01);
            cylinder(d=50, h=adapt_t);
        }
        translate([0,0,2]) horn_seat(roll_off-seat_z+3, 100);
    }
}

// 05b — Bilek döndürme parçası (J5 çatalı); 05a'nın üstüne 4x M3x16 ile bağlanır
module bilek_dondurme() {
    difference() {
        union() {
            translate([-hc+x_so, -R, 0]) cube([W+ts+tb, 2*R, 8]);
            translate([-hc, 0, z_ax5]) clevis_walls("down", z_ax5);
        }
        cylinder(d=m8, h=20, center=true);
        for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,0]) cylinder(d=m3, h=50, center=true, $fn=20);
        translate([-hc, 0, z_ax5]) clevis_cuts("down");
        // hafifletme: cıvata duvarında pencere
        translate([-hc+W/2-1, 0, 0]) rotate([90,0,90]) linear_extrude(tb+2)
            hull() for (yy=[-12,12]) translate([yy, 18]) circle(r=7);
    }
}

// 07 — Uç flanşı (J6 hornuna ve 6807 rulmana oturur; ileride tutucu buraya bağlanır)
module uc_flans() {
    difference() {
        union() {
            translate([0,0,-(roll_off-seat_z)]) cylinder(d=b6807_id, h=roll_off-seat_z+0.01);
            cylinder(d=44, h=8);
        }
        translate([0,0,2]) horn_seat(roll_off-seat_z+3, 10);
        for (a=[0:90:270]) rotate([0,0,a]) translate([17,0,2]) cylinder(d=insert_d, h=10, $fn=24);
    }
}

// 08 — Ara pullar (horn ile göbek arasında boşluk kalırsa)
module ara_pul() {
    for (i=[0:2]) translate([i*30, 0, 0]) difference() {
        cylinder(d=horn_d-0.4, h=i+1);
        translate([0,0,-1]) cylinder(d=m8, h=10);
        for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,-1]) cylinder(d=m3, h=10, $fn=20);
    }
}

// ====================== BAĞLANTILAR (simülasyon) =====================
// Her bağlantı kendi eklem çerçevesinde: plastik parçalar + üzerindeki
// servolar, rulmanlar ve cıvatalar.
module P() { L("plastik", C_PLASTIK) children(); }

module link_taban() {
    P() { taban_govde(); translate([0,0,skirt_h]) taban_ust(); }
    translate([0,0,skirt_h]) {
        servo_real("DS3218");
        translate([0,0,hub_bot]) bearing_vis(68, 40, b6008_w);
    }
}
module link_tabla() {
    P() { doner_tabla(); translate([0,0,hub_bot-disc_bot]) taban_gobek(); }
    translate([-hc,0,tt_axis]) clevis_hw("down", "DS3235");
}
module link_ust_kol() {
    P() ust_kol();
    hub_hw();
    translate([0,L1,0]) clevis_hw("back", "DS3218");
}
module link_on_kol() {
    P() on_kol();
    hub_hw();
    translate([hc, L2-te, 0]) multmatrix(M_end) end_hw("MG996R");
}
module link_bilek_dondurme() {
    P() { bilek_gobek(); translate([0,0,adapt_t]) bilek_dondurme(); }
    translate([-hc,0,adapt_t+z_ax5]) clevis_hw("down", "MG996R");
}
module link_bilek() {
    P() bilek();
    hub_hw();
    translate([hc, L3-te, 0]) multmatrix(M_end) end_hw("MG996R");
}
module link_uc_flans() { P() uc_flans(); }

// =============================== MONTAJ ===============================
// Eklem açıları derece; hepsi 0 iken kol dimdik yukarı bakar.
module montaj(q1=0, q2=20, q3=60, q4=0, q5=40, q6=0, only=[]) {
    function on(i) = len(only)==0 || len([for (k=only) if (k==i) 1]) > 0;
    if (on(0)) link_taban();
    translate([0,0,skirt_h+disc_bot]) rotate([0,0,q1]) {
        if (on(1)) link_tabla();
        translate([-hc,0,tt_axis]) rotate([90+q2,0,0]) {
            if (on(2)) link_ust_kol();
            translate([0,L1,0]) rotate([q3,0,0]) {
                if (on(3)) link_on_kol();
                translate([hc, L2-te+roll_off, 0]) rotate([-90,0,0]) rotate([0,0,q4]) {
                    if (on(4)) link_bilek_dondurme();
                    translate([-hc,0,adapt_t+z_ax5]) rotate([90+q5,0,0]) {
                        if (on(5)) link_bilek();
                        translate([hc, L3-te+roll_off, 0]) rotate([-90,0,0]) rotate([0,0,q6])
                            if (on(6)) link_uc_flans();
                    }
                }
            }
        }
    }
}

// ============================ SEÇİCİ ==================================
// Baskı yönüne çevrilmiş halleri (düz yüz tablada):
if (part=="uyum_testi")     uyum_testi();
if (part=="taban_ust")      taban_ust();
if (part=="taban_govde")    taban_govde();
if (part=="doner_tabla")    doner_tabla();
if (part=="taban_gobek")    translate([0,0,b6008_w+1]) rotate([180,0,0]) taban_gobek();
if (part=="ust_kol")        translate([0,0,R]) ust_kol();
if (part=="on_kol")         translate([0,0,R]) on_kol();
if (part=="bilek_gobek")    translate([0,0,adapt_t]) rotate([180,0,0]) bilek_gobek();
if (part=="bilek_dondurme") bilek_dondurme();
if (part=="bilek")          translate([0,0,R]) bilek();
if (part=="uc_flans")       translate([0,0,8]) rotate([180,0,0]) uc_flans();
if (part=="ara_pul")        ara_pul();
if (part=="montaj")         montaj();
if (part=="montaj_dik")     montaj(0,0,0,0,0,0);

// Simülasyon modeli (layer ile birlikte kullanılır)
if (part=="model_taban")          link_taban();
if (part=="model_tabla")          link_tabla();
if (part=="model_ust_kol")        link_ust_kol();
if (part=="model_on_kol")         link_on_kol();
if (part=="model_bilek_dondurme") link_bilek_dondurme();
if (part=="model_bilek")          link_bilek();
if (part=="model_uc_flans")       link_uc_flans();
