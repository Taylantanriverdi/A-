// =====================================================================
//  6 eksenli 3D baskı robot kol — tüm parçalar (OpenSCAD)
//
//  Servolar : J1-J3 DS3218 (taban, omuz, dirsek), J4-J6 MG996R (bilek)
//  Rulmanlar: 1x 6008 (taban), 3x 608ZZ (omuz, dirsek, bilek)
//
//  Tek parça üretmek için:
//    openscad -D 'part="ust_kol"' -o ust_kol.stl robot_kol.scad
//  part = "montaj" ise tüm kol servolarla birlikte gösterilir.
//
//  ÖLÇÜLER ÖNEMLİ: Aşağıdaki "AYARLAR" bölümü elindeki parçalara göre
//  değiştirilebilir. Önce 00_uyum_testi parçasını basıp kontrol et.
// =====================================================================

part = "montaj";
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
horn_t    = 3.2;      // horn disk kalınlığı (yuvanın derinliği)
horn_pcd  = 16.0;     // horn vida deliklerinin bulunduğu dairenin çapı  <-- ÖLÇ!

// Vidalar ve rulmanlar
m3      = 3.4;   m3_head = 6.6;  insert_d = 4.2;
m4      = 4.5;
m8      = 8.5;   m8_hex  = 13.4; m8_nut_t = 6.8;
b608_d  = 22.15; b608_w  = 7;
b6008_od = 68.15; b6008_id = 39.9; b6008_w = 15;

// Kol geometrisi
ts  = 6;     // servo duvarı kalınlığı
tb  = 11;    // rulman/cıvata duvarı kalınlığı
W   = 40;    // eklem çatalının iç genişliği
R   = 20;    // göbek yarıçapı / duvar uç yarıçapı
L1  = 120;   // omuz -> dirsek
L2  = 110;   // dirsek -> bilek döndürme servosu plakası
L3  = 68;    // bilek -> uç servosu plakası
tt_axis    = 45;   // döner tabla alt yüzünden omuz eksenine yükseklik
base_t     = 5;    // taban üst plaka kalınlığı
skirt_h    = 40;   // taban gövdesi yüksekliği

// --------------------------- TÜRETİLENLER ----------------------------
hx0 = -W/2 + (horn_face - ts) - horn_t;   // göbek: horn tarafı yüzü
hx1 =  W/2 - 1;                           // göbek: rulman tarafı yüzü
hc  = (hx0 + hx1) / 2;                    // göbek orta düzlemi
hub_bot   = horn_face - horn_t;           // taban göbeğinin alt yüzü (taban plaka altından)
brg_top   = hub_bot + b6008_w;            // 6008 üst yüzü
disc_bot  = brg_top + 1;                  // döner tabla alt yüzü

// Servo yön matrisleri (servo çerçevesi: mil +Z, gövde +X yönünde uzanır)
M_down = [[0,0,1,0],[0,1,0,0],[-1,0,0,0],[0,0,0,1]];   // gövde -Z, mil +X
M_back = [[0,0,1,0],[-1,0,0,0],[0,-1,0,0],[0,0,0,1]];  // gövde -Y, mil +X
M_end  = [[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]];   // gövde +X, mil +Y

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

// Görsel servo (montaj görünümü için)
module servo_dummy() {
    color("DimGray") {
        translate([-srv_off, -srv_W/2, -srv_below]) cube([srv_L, srv_W, srv_below+srv_top]);
        translate([-srv_off-6.75, -srv_W/2, -2.5]) cube([srv_L+13.5, srv_W, 2.5]);
    }
    color("Silver") {
        cylinder(d=6, h=horn_face-horn_t);
        translate([0,0,horn_face-horn_t]) cylinder(d=horn_d-0.4, h=horn_t);
    }
}

// Horn yuvası (horn dış yüzü z=0, malzeme +z tarafında)
// screw_len: kullanılacak M3 vida boyu; başı yuvaya göre otomatik gömülür
module horn_cut(screw_len=16) {
    translate([0,0,-1]) cylinder(d=horn_d, h=horn_t+1);
    translate([0,0,-1]) cylinder(d=m8, h=200, center=true);
    cb_z = horn_t + screw_len - 3;
    for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,0]) {
        cylinder(d=m3, h=200, center=true, $fn=20);
        translate([0,0,cb_z]) cylinder(d=m3_head, h=200, $fn=24);
    }
}

// --- Eklem göbeği (eklem çerçevesi: eksen X, eklem merkezi x=0) ---
module hub_solid() {
    translate([hx0,0,0]) rotate([0,90,0]) cylinder(r=R, h=hx1-hx0);
}
module hub_cuts() {
    translate([hx0,0,0]) rotate([0,90,0]) horn_cut(16);                       // horn tarafı
    translate([hx1-b608_w,0,0]) rotate([0,90,0]) cylinder(d=b608_d, h=b608_w+1); // 608 yuvası
}

// --- Eklem çatalı (iki duvar: servo duvarı -X, cıvata duvarı +X) ---
module wall_profile(dir, E) {
    hull() {
        circle(r=R);
        if (dir=="down") translate([-R,-E]) square([2*R, E]);
        if (dir=="back") translate([-E,-R]) square([E, 2*R]);
    }
}
module yz_wall(x0, t) { translate([x0,0,0]) rotate([90,0,90]) linear_extrude(t) children(); }

module clevis_walls(dir, E) {
    yz_wall(-W/2-ts, ts) wall_profile(dir, E);
    yz_wall( W/2,    tb) wall_profile(dir, E);
}
module clevis_cuts(dir) {
    translate([-W/2-ts,0,0]) multmatrix(dir=="down" ? M_down : M_back) servo_cut();
    rotate([0,90,0]) cylinder(d=m8, h=200, center=true);                         // M8 cıvata
    translate([W/2-0.01,0,0]) rotate([0,90,0]) rotate([0,0,30])
        cylinder(d=m8_hex/cos(30), h=m8_nut_t, $fn=6);                            // somun yuvası
}
module clevis_servo(dir) {
    translate([-W/2-ts,0,0]) multmatrix(dir=="down" ? M_down : M_back) servo_dummy();
}

// =============================== PARÇALAR =============================

// 00 — Uyum testi: servo cebi, 608 yuvası, horn yuvası, M8 somun yuvası, insert deliği
module uyum_testi() {
    difference() {
        union() {
            cube([130, 52, ts]);
            translate([112, 15, 0]) cylinder(d=30, h=b608_w+2);
            translate([112, 40, 0]) cylinder(d=20, h=tb);
            translate([80, 46, 0]) cylinder(d=10, h=8);
        }
        translate([5+srv_off+6.75, 26, ts]) mirror([0,0,1]) servo_cut();
        translate([112, 15, 2]) cylinder(d=b608_d, h=20);
        translate([112, 15, -1]) cylinder(d=12, h=20);
        translate([80, 26, 0]) horn_cut(8);
        translate([112, 40, -1]) cylinder(d=m8, h=20);
        translate([112, 40, tb-m8_nut_t]) rotate([0,0,30]) cylinder(d=m8_hex/cos(30), h=20, $fn=6);
        translate([80, 46, 0.6]) cylinder(d=insert_d, h=20, $fn=24);
    }
}

// 01a — Taban üst plakası (J1 servosu altından asılır, 6008 rulman yuvası üstte)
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

// 01b — Taban gövdesi (masaya M4 ile vidalanır)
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
        translate([-70, -12, 5]) cube([30, 24, 15]);   // kablo çıkışı
    }
}

module gusset(xf, dx, y) {
    hull() {
        translate([xf - (dx<0 ? 0.01 : 0), y-2, 6]) cube([0.01, 4, 24]);
        translate([xf + dx*16 - (dx<0 ? 0.01 : 0), y-2, 6]) cube([0.01, 4, 0.01]);
    }
}

// 02a — Döner tabla + omuz çatalı (J2 servosu)
module doner_tabla() {
    difference() {
        union() {
            cylinder(d=110, h=6);
            translate([-hc, 0, tt_axis]) clevis_walls("down", tt_axis);
            // destek kanatları
            for (sy=[-16,16]) {
                gusset(-hc-W/2-ts, -1, sy);
                gusset(-hc+W/2+tb,  1, sy);
            }
        }
        translate([-hc, 0, tt_axis]) clevis_cuts("down");
        translate([0,0,-1]) cylinder(d=m8, h=20);
        // taban göbeğine giden horn vidaları (M3x20, başı üstte)
        for (a=[45:90:315]) rotate([0,0,a]) translate([horn_pcd/2,0,0]) {
            translate([0,0,-1]) cylinder(d=m3, h=20, $fn=20);
            translate([0,0,6 - (6 + b6008_w + 1 - horn_t - 17)]) cylinder(d=m3_head, h=20, $fn=24);
        }
    }
}

// 02b — Taban göbeği (6008 iç bileziğine geçer, J1 hornuna vidalanır)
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

// 03 — Üst kol (omuz göbeği + dirsek çatalı, J3 servosu)
module ust_kol() {
    difference() {
        union() {
            hull() { hub_solid(); translate([hx0, 26, -R]) cube([hx1-hx0, 4, 2*R]); }
            for (w=[[-W/2-ts, ts], [W/2, tb]])
                yz_wall(w[0], w[1]) hull() {
                    translate([L1,0]) circle(r=R);
                    translate([24,-R]) square([L1-24, 2*R]);
                }
            translate([-W/2-ts, 24, -R]) cube([W+ts+tb, 6, 2*R]);
            translate([-W/2, 24, -R]) cube([W, L1-24-24, 5]);
        }
        hub_cuts();
        translate([0, L1, 0]) clevis_cuts("back");
    }
}

// 04 / 06 — Uçta döndürme servosu taşıyan kol (ön kol ve bilek)
module servo_end_link(L) {
    ax = hc;
    x0 = ax - 22; x1 = ax + 42.5;
    difference() {
        union() {
            hull() { hub_solid(); translate([hx0, 26, -R]) cube([hx1-hx0, 4, 2*R]); }
            translate([x0, 24, -R]) cube([x1-x0, 5, 2*R-6]);       // bağlantı plakası
            translate([x0, 24, -R]) cube([x1-x0, L-24, 5]);        // taban
            translate([x0, 24, -R]) cube([4, L-24, 2*R-6]);        // yan duvar
            translate([x1-4, 24, -R]) cube([4, L-24, 2*R-6]);      // yan duvar
            translate([x0, L-5, -R]) cube([x1-x0, 5, 2*R-4]);      // uç plaka
        }
        hub_cuts();
        translate([ax, L-5, 0]) multmatrix(M_end) servo_cut();
    }
}
module on_kol() { servo_end_link(L2); }
module bilek()  { servo_end_link(L3); }

// 05 — Bilek döndürme parçası (J4 hornuna oturur, J5 çatalı)
module bilek_dondurme() {
    z_ax = 40;
    difference() {
        union() {
            translate([-hc-W/2-ts, -R, 0]) cube([W+ts+tb, 2*R, 8]);
            translate([-hc, 0, z_ax]) clevis_walls("down", z_ax);
        }
        horn_cut(8);
        translate([-hc, 0, z_ax]) clevis_cuts("down");
    }
}

// 07 — Uç flanşı (J6 hornuna oturur; ileride tutucu buraya bağlanır)
module uc_flans() {
    difference() {
        cylinder(d=44, h=8);
        horn_cut(8);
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

// =============================== MONTAJ ===============================
// Başlangıç duruşu: kol dimdik yukarı.
module montaj(q2=20, q3=60, q5=40, only=[]) {
    function on(i) = len(only)==0 || len([for (k=only) if (k==i) 1]) > 0;
    if (on(0)) color("SteelBlue") taban_govde();
    translate([0,0,skirt_h]) {
        if (on(1)) color("LightSteelBlue") taban_ust();
        if (on(2)) servo_dummy();
        if (on(3)) translate([0,0,hub_bot]) color("Orange") taban_gobek();
        translate([0,0,disc_bot]) {
            if (on(4)) color("Orange") doner_tabla();
            translate([-hc, 0, tt_axis]) {
                if (on(5)) clevis_servo("down");
                rotate([90+q2,0,0]) {                      // omuz
                    if (on(6)) color("Gold") ust_kol();
                    translate([0, L1, 0]) {
                        if (on(7)) clevis_servo("back");
                        rotate([q3,0,0]) {                 // dirsek
                            if (on(8)) color("Orange") on_kol();
                            if (on(9)) translate([hc, L2-5, 0]) multmatrix(M_end) servo_dummy();
                            translate([hc, L2-5+horn_face-horn_t, 0]) rotate([-90,0,0]) {
                                if (on(10)) color("Gold") bilek_dondurme();
                                translate([-hc, 0, 40]) {
                                    if (on(11)) clevis_servo("down");
                                    rotate([90+q5,0,0]) {  // bilek
                                        if (on(12)) color("Orange") bilek();
                                        if (on(13)) translate([hc, L3-5, 0]) multmatrix(M_end) servo_dummy();
                                        if (on(14)) translate([hc, L3-5+horn_face-horn_t, 0]) rotate([-90,0,0])
                                            color("Gold") uc_flans();
                                    }
                                }
                            }
                        }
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
if (part=="bilek_dondurme") bilek_dondurme();
if (part=="bilek")          translate([0,0,R]) bilek();
if (part=="uc_flans")       translate([0,0,8]) rotate([180,0,0]) uc_flans();
if (part=="ara_pul")        ara_pul();
if (part=="montaj")         montaj();

// Simülasyon modeli: her bağlantı kendi eklem çerçevesinde (baskı yönünde değil)
if (part=="model_taban")          { taban_govde(); translate([0,0,skirt_h]) taban_ust(); }
if (part=="model_taban_servo")    translate([0,0,skirt_h]) servo_dummy();
if (part=="model_tabla")          { doner_tabla(); translate([0,0,hub_bot-disc_bot]) taban_gobek(); }
if (part=="model_tabla_servo")    translate([-hc,0,tt_axis]) clevis_servo("down");
if (part=="model_ust_kol")        ust_kol();
if (part=="model_ust_kol_servo")  translate([0,L1,0]) clevis_servo("back");
if (part=="model_on_kol")         on_kol();
if (part=="model_on_kol_servo")   translate([hc,L2-5,0]) multmatrix(M_end) servo_dummy();
if (part=="model_bilek_dondurme")       bilek_dondurme();
if (part=="model_bilek_dondurme_servo") translate([-hc,0,40]) clevis_servo("down");
if (part=="model_bilek")          bilek();
if (part=="model_bilek_servo")    translate([hc,L3-5,0]) multmatrix(M_end) servo_dummy();
if (part=="model_uc_flans")       uc_flans();
if (part=="montaj_dik")     montaj(0, 0, 0);
