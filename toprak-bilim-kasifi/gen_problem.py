# -*- coding: utf-8 -*-
"""Problem çözme - zorluk 2..5 üretken soru havuzu.

generate(rng) -> list[dict]; rng = random.Random (deterministik).
Cevaplar kodla hesaplanır; çeldiriciler tipik hatalardan üretilir.
"""
import itertools
import random

VOW = "aeıioöuü"
VOICELESS = "çfhkpsşt"

NAMES = ["Ali", "Ayşe", "Can", "Ece", "Deniz", "Efe", "Gül", "Han", "Mina", "Kaan",
         "Zeynep", "Mert", "Elif", "Arda", "Selin", "Yusuf", "Nehir", "Barış", "Defne",
         "Berk", "Ada", "Kerem", "Duru", "Ömer"]

# (yalın, "-ı/-i" iyelik 3. tekil biçimi)
OBJ = [("elma", "elması"), ("bilye", "bilyesi"), ("kalem", "kalemi"), ("kitap", "kitabı"),
       ("balon", "balonu"), ("şeker", "şekeri"), ("kurabiye", "kurabiyesi"),
       ("çıkartma", "çıkartması"), ("boncuk", "boncuğu"), ("kart", "kartı"),
       ("misket", "misketi"), ("pul", "pulu")]

ONES = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı",
        7: "yedi", 8: "sekiz", 9: "dokuz"}
TENS = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli", 6: "altmış",
        7: "yetmiş", 8: "seksen", 9: "doksan"}


def _spoken_last(n):
    if n % 10:
        return ONES[n % 10]
    if n % 100:
        return TENS[(n % 100) // 10]
    if n % 1000:
        return "yüz"
    return "bin"


def sfx(word, kind, spoken=None):
    """Kesme işaretli ek: kind = gen, acc, dat, abl, loc."""
    s = spoken or word
    lv = [c for c in s if c in VOW][-1]
    ev = s[-1] in VOW
    vl = s[-1] in VOICELESS
    h4 = "ı" if lv in "aı" else "i" if lv in "ei" else "u" if lv in "ou" else "ü"
    h2 = "a" if lv in "aıou" else "e"
    if kind == "gen":
        e = ("n" + h4 + "n") if ev else (h4 + "n")
    elif kind == "acc":
        e = ("y" + h4) if ev else h4
    elif kind == "dat":
        e = ("y" + h2) if ev else h2
    elif kind == "abl":
        e = ("t" if vl else "d") + h2 + "n"
    elif kind == "loc":
        e = ("t" if vl else "d") + h2
    else:
        raise ValueError(kind)
    return "%s'%s" % (word, e)


def num(n, kind):
    return sfx(str(n), kind, _spoken_last(n))


def fmt_time(mins):
    mins %= 720
    h = mins // 60
    if h == 0:
        h = 12
    return "%d:%02d" % (h, mins % 60)


def tmin(h, m):
    return (h % 12) * 60 + m


# --------------------------------------------------------------- yardımcılar
def mk(sub, diff, text, ans, cands, expl, fmt=str, visual=None):
    a = fmt(ans)
    opts = []
    for c in list(cands) + [ans + d for d in (1, -1, 2, -2, 3, 10, -10, 5, -5, 4, 7)]:
        if isinstance(c, int) and c < 0:
            continue
        f = fmt(c)
        if f != a and f not in opts:
            opts.append(f)
        if len(opts) == 3:
            break
    return dict(sub=sub, diff=diff, text=text, correct=a, options=opts + [a],
                expl=expl, visual=visual)


def mk_s(sub, diff, text, ans, wrongs, expl, visual=None):
    opts = []
    for w in wrongs:
        if w != ans and w not in opts:
            opts.append(w)
    opts = opts[:3]
    assert len(opts) == 3, (text, wrongs)
    return dict(sub=sub, diff=diff, text=text, correct=ans, options=opts + [ans],
                expl=expl, visual=visual)


def names(rng, k):
    return rng.sample(NAMES, k)


def tl(v):
    return "%d TL" % v


def cm(v):
    return "%d cm" % v


# =================================================================== SEVİYE 2
def t2_add(r):
    A, B = names(r, 2)
    o, p = r.choice(OBJ)
    n1, n2 = r.randint(23, 58), r.randint(14, 35)
    s = n1 + n2
    return mk("toplama_cikarma", 2,
              "%s %d %s var. %s ona %d %s daha verdi. %s şimdi kaç %s var?" % (
                  sfx(A, "gen"), n1, p, B, n2, o, sfx(A, "gen"), p),
              s, [n1 - n2, s + 10, s - 1, s + 1],
              "%d + %d = %d." % (n1, n2, s))


def t2_mult(r):
    k = r.choice([2, 3, 4, 5, 10])
    m = r.randint(2, 6)
    o, p = r.choice(OBJ)
    return mk("carpma_hazirlik", 2,
              "Bir kutuda %d %s var. %d kutuda toplam kaç %s olur?" % (k, o, m, o),
              k * m, [k + m, k * m + k, k * m - k],
              "%d kutu, her birinde %d tane: %d × %d = %d." % (m, k, m, k, k * m))


def t2_share(r):
    k = r.choice([2, 3, 4, 5])
    q = r.randint(3, 9)
    o, p = r.choice(OBJ)
    n = k * q
    return mk("paylasim", 2,
              "%d %s %d arkadaş arasında eşit paylaştırılırsa her birine kaç %s düşer?" % (n, o, k, o),
              q, [n - k, q + 1, q - 1, k],
              "%d ÷ %d = %d, çünkü %d × %d = %d." % (n, k, q, k, q, n))


def _time2(r):
    A = names(r, 1)[0]
    h = r.randint(1, 8)
    d = r.randint(2, 4)
    ans = fmt_time(tmin(h, 0) + d * 60)
    wr = [fmt_time(tmin(h, 0) + (d + 1) * 60), fmt_time(tmin(h, 0) + (d - 1) * 60),
          fmt_time(tmin(h, 0) + d * 30), fmt_time(tmin(h, 0) + d * 60 + 30)]
    return mk_s("zaman", 2,
                "Saat %d:00 iken %s yola çıktı. %d saat sonra saat kaç olur?" % (h, A, d),
                ans, wr, "%d saat sonra saat %s olur." % (d, ans))


def t2_money(r):
    A = names(r, 1)[0]
    m = r.randint(20, 50)
    p = r.randint(6, 18)
    ans = m - p
    return mk("para", 2,
              "%s %d TL'si var. %d TL'lik bir defter aldı. Kaç TL'si kaldı?" % (sfx(A, "gen"), m, p),
              ans, [m + p, ans + 10, ans - 1, ans + 1],
              "%d − %d = %d TL kaldı." % (m, p, ans), fmt=tl)


def t2_place(r):
    t, u = r.randint(1, 9), r.randint(1, 9)
    while t == u:
        u = r.randint(1, 9)
    n = 10 * t + u
    return mk("basamak_degeri", 2,
              "Onlar basamağı %d, birler basamağı %d olan sayı kaçtır?" % (t, u),
              n, [10 * u + t, t + u, n + 10, n - 10],
              "%d onluk ve %d birlik: %d." % (t, u, n))


def t2_unk(r):
    a = r.randint(12, 30)
    x = r.randint(10, 40)
    b = a + x
    if r.random() < 0.5:
        return mk("bilinmeyen", 2, "□ + %d = %d ise □ kaçtır?" % (a, b), x, [b + a, x + 1, x - 1, x + 10],
                  "%d − %d = %d." % (b, a, x), visual="□ + %d = %d" % (a, b))
    return mk("bilinmeyen", 2,
              "Bir sayıya %d eklenince %d oluyor. Bu sayı kaçtır?" % (a, b), x, [b + a, x + 1, x - 1, x + 10],
              "Sayı = %d − %d = %d." % (b, a, x))


def t2_meas(r):
    L = r.randint(4, 9) * 10
    c = r.randint(1, L // 10 - 1) * 5 + 5
    ans = L - c
    if r.random() < 0.5:
        return mk("olcme", 2,
                  "Bir ipin boyu %d cm. Ondan %d cm kesilirse kalan ip kaç cm olur?" % (L, c),
                  ans, [L + c, ans + 10, ans - 5, ans + 5], "%d − %d = %d cm." % (L, c, ans), fmt=cm)
    a = r.randint(2, 9)
    b = r.randint(2, 9)
    return mk("olcme", 2,
              "Bir torbada %d kg, diğer torbada %d kg patates var. Toplam kaç kg patates var?" % (a, b),
              a + b, [abs(a - b), a + b + 1, a + b - 1], "%d + %d = %d kg." % (a, b, a + b),
              fmt=lambda v: "%d kg" % v)


def t2_half(r):
    A = names(r, 1)[0]
    o, p = r.choice(OBJ)
    n = r.randint(3, 20) * 2
    return mk("kesir_hazirlik", 2,
              "%s %d %s var. Yarısını arkadaşına verdi. Arkadaşına kaç %s verdi?" % (sfx(A, "gen"), n, p, o),
              n // 2, [n, n // 2 + 1, n // 2 - 1, n - 2],
              "Yarısı, iki eşit parçadan biridir: %d ÷ 2 = %d." % (n, n // 2))


# =================================================================== SEVİYE 3
def t3_diff(r):
    A, B = names(r, 2)
    o, p = r.choice(OBJ)
    n2 = r.randint(18, 45)
    d = r.randint(7, 24)
    n1 = n2 + d
    return mk("toplama_cikarma", 3,
              "%s %d %s, %s %d %s var. %s, %s kaç tane daha fazla %s var?" % (
                  sfx(A, "gen"), n1, p, sfx(B, "gen"), n2, p, sfx(A, "gen"), sfx(B, "abl"), p),
              d, [n1 + n2, d + 1, d - 1, d + 10],
              "Fark bulmak için çıkarılır: %d − %d = %d." % (n1, n2, d))


def t3_mult2(r):
    A = names(r, 1)[0]
    k = r.choice([3, 4, 5])
    m = r.randint(3, 8)
    e = r.randint(2, 9)
    o, p = r.choice(OBJ)
    return mk("carpma_hazirlik", 3,
              "Her kutuda %d %s var. %s %d kutu aldı, sonra yerde %d %s daha buldu. %s toplam kaç %s oldu?" % (
                  k, o, A, m, e, o, sfx(A, "gen"), p),
              k * m + e, [k * m, k + m + e, k * (m + e), k * m - e],
              "%d × %d = %d, sonra + %d = %d." % (m, k, k * m, e, k * m + e))


def t3_rem(r):
    k = r.choice([3, 4, 5])
    q = r.randint(3, 9)
    rem = r.randint(1, k - 1)
    n = k * q + rem
    o, p = r.choice(OBJ)
    return mk("paylasim", 3,
              "%d %s %d çocuğa herkese eşit sayıda gelecek şekilde dağıtılıyor. Dağıtımdan sonra kaç %s artar?" % (n, o, k, o),
              rem, [q, k - rem, rem + 1, n - k],
              "%d ÷ %d: %d × %d = %d, %d − %d = %d tane artar." % (n, k, k, q, k * q, n, k * q, rem))


def t3_quarter(r):
    A = names(r, 1)[0]
    o, p = r.choice(OBJ)
    n = 4 * r.randint(2, 10)
    return mk("kesir_hazirlik", 3,
              "%s %d %s var. Bunların çeyreğini (dörtte birini) kardeşine verdi. Kardeşine kaç %s verdi?" % (sfx(A, "gen"), n, p, o),
              n // 4, [n // 2, n // 4 + 1, n - n // 4, n // 3 if n % 3 == 0 else n // 4 - 1],
              "Çeyrek = 4 eşit parçadan biri: %d ÷ 4 = %d." % (n, n // 4))


def t3_time(r):
    A = names(r, 1)[0]
    h = r.randint(1, 11)
    kind = r.choice([("yarım saat", 30), ("1 saat 30 dakika", 90), ("1 saat", 60), ("2 saat 30 dakika", 150)])
    ans = fmt_time(tmin(h, 0) + kind[1])
    wr = [fmt_time(tmin(h, 0) + kind[1] + 30), fmt_time(tmin(h, 0) + kind[1] - 30),
          fmt_time(tmin(h, 0) + kind[1] + 60), fmt_time(tmin(h, 0) + kind[1] - 60)]
    return mk_s("zaman", 3,
                "Saat %d:00 iken %s kitap okumaya başladı. %s sonra saat kaç olur?" % (h, A, kind[0]),
                ans, wr, "%d:00 + %s = %s." % (h, kind[0], ans))


def t3_money(r):
    A = names(r, 1)[0]
    p1 = r.randint(5, 15)
    p2 = r.randint(5, 15)
    pay = 50
    ans = pay - p1 - p2
    return mk("para", 3,
              "%s %d TL'lik bir defter ve %d TL'lik bir kalem aldı. Kasiyere %d TL verdi. Para üstü kaç TL olur?" % (A, p1, p2, pay),
              ans, [p1 + p2, pay - p1, pay - p2, ans + 10],
              "%d + %d = %d TL harcadı. %d − %d = %d TL para üstü." % (p1, p2, p1 + p2, pay, p1 + p2, ans), fmt=tl)


def t3_meas(r):
    v = r.randint(0, 2)
    if v == 0:
        c = r.randint(2, 9) * 5 + 5
        return mk("olcme", 3,
                  "1 metre 100 santimetredir. 1 metrelik bir kurdeleden %d cm kesilirse kaç cm kalır?" % c,
                  100 - c, [c, 100 + c, 100 - c + 10, 100 - c - 10], "100 − %d = %d cm." % (c, 100 - c), fmt=cm)
    if v == 1:
        a, b, c = r.randint(2, 6), r.randint(2, 6), r.randint(2, 6)
        return mk("olcme", 3,
                  "Üç çuvalda sırasıyla %d kg, %d kg ve %d kg un var. Toplam kaç kg un vardır?" % (a, b, c),
                  a + b + c, [a + b, a + b + c + 1, a + b + c - 1],
                  "%d + %d + %d = %d kg." % (a, b, c, a + b + c), fmt=lambda x: "%d kg" % x)
    k = r.choice([2, 3, 4, 5])
    m = r.randint(3, 8)
    return mk("olcme", 3,
              "Bir sürahide %d litre su var. %d sürahide toplam kaç litre su olur?" % (k, m),
              k * m, [k + m, k * m + k, k * m - k], "%d × %d = %d litre." % (m, k, k * m),
              fmt=lambda x: "%d litre" % x)


def t3_comb(r):
    v = r.randint(0, 2)
    t, p = r.randint(2, 4), r.randint(2, 4)
    if t == p:
        p = t + 1
    if v == 0:
        text = "%d farklı tişörtün ve %d farklı pantolonun var. Bir tişört ve bir pantolonla kaç farklı kombin yapabilirsin?" % (t, p)
    elif v == 1:
        text = "Bir dondurmacıda %d çeşit dondurma ve %d çeşit sos var. Bir dondurma ve bir sos seçerek kaç farklı seçim yapabilirsin?" % (t, p)
    else:
        text = "Evinle okulun arasında %d yol, okulla park arasında %d yol var. Evden parka okul üzerinden kaç farklı yolla gidilir?" % (t, p)
    return mk("kombinasyon", 3, text, t * p, [t + p, t * p + t, t * p - 1, t * p + 1],
              "Her birine karşı diğerini eşleştiririz: %d × %d = %d." % (t, p, t * p))


def t3_unk(r):
    v = r.randint(0, 2)
    if v == 0:
        a = r.randint(8, 30)
        b = r.randint(10, 35)
        return mk("bilinmeyen", 3, "□ − %d = %d ise □ kaçtır?" % (a, b), a + b, [b - a if b > a else a - b, a + b + 1, a + b - 1, a + b + 10],
                  "Çıkarma geri alınır: %d + %d = %d." % (b, a, a + b), visual="□ − %d = %d" % (a, b))
    if v == 1:
        x = r.randint(3, 20)
        return mk("bilinmeyen", 3, "□ + □ = %d ise □ kaçtır?" % (2 * x), x, [2 * x, x + 1, x - 1, 2 * x + 2],
                  "İki aynı sayı toplamı %d ise sayı yarısıdır: %d." % (2 * x, x), visual="□ + □ = %d" % (2 * x))
    x = r.randint(3, 12)
    return mk("bilinmeyen", 3, "□ + □ + □ = %d ise □ kaçtır?" % (3 * x), x, [3 * x, x + 1, x - 1, x * 2],
              "%d ÷ 3 = %d." % (3 * x, x), visual="□ + □ + □ = %d" % (3 * x))


def t3_bal(r):
    big, small = r.choice([("karpuz", "elma"), ("elma", "kiraz"), ("kutu", "bilye"), ("ekmek", "kurabiye"), ("top", "misket")])
    k = r.randint(2, 6)
    m = r.randint(2, 5)
    return mk("denge", 3,
              "Terazide 1 %s, %d %s ile dengede. %d %s kaç %s ile dengelenir?" % (big, k, small, m, big, small),
              k * m, [k + m, k * m + k, k * m - 1, k * (m - 1)],
              "Her %s %d %s eder: %d × %d = %d." % (big, k, small, m, k, k * m))


def t3_place(r):
    a, b = r.sample(range(1, 10), 2)
    big = 10 * max(a, b) + min(a, b)
    small = 10 * min(a, b) + max(a, b)
    if r.random() < 0.5:
        return mk("basamak_degeri", 3,
                  "%d ve %d rakamlarını birer kez kullanarak yazılabilecek en büyük iki basamaklı sayı kaçtır?" % (a, b),
                  big, [small, a + b, big + 10, big - 10], "Büyük rakam onlar basamağına yazılır: %d." % big)
    return mk("basamak_degeri", 3,
              "%d ve %d rakamlarını birer kez kullanarak yazılabilecek en küçük iki basamaklı sayı kaçtır?" % (a, b),
              small, [big, a + b, small + 10, small - 9 if small > 9 else small + 9], "Küçük rakam onlar basamağına yazılır: %d." % small)


def exprs_for(S, r, n, avoid_op=None):
    """S sonucunu veren n farklı ifade."""
    out = []
    tries = 0
    while len(out) < n and tries < 200:
        tries += 1
        t = r.choice(["+", "-", "*"])
        if t == "+":
            a = r.randint(1, S - 1)
            e = "%d + %d" % (a, S - a)
        elif t == "-":
            b = r.randint(2, 20)
            e = "%d − %d" % (S + b, b)
        else:
            fs = [k for k in (2, 3, 4, 5, 10) if S % k == 0 and S // k <= 10]
            if not fs:
                continue
            k = r.choice(fs)
            e = "%d × %d" % (k, S // k)
        if e not in out:
            out.append(e)
    return out


def t3_ways(r):
    S = r.randint(12, 30)
    E = exprs_for(S, r, 3)
    wrong_val = S + r.choice([-3, -2, 2, 3])
    W = exprs_for(wrong_val, r, 1)
    if len(E) < 3 or not W:
        return t3_ways(r)
    return mk_s("farkli_yollar", 3, "Aşağıdaki işlemlerden hangisinin sonucu diğerlerinden farklıdır?",
                W[0], E, "%s hepsi %d eder; %s = %d olduğu için farklıdır." % (", ".join(E), S, W[0], wrong_val))


ITEM_SETS = [("kedi", "köpek", "kuş", "balık"), ("elma", "armut", "muz", "çilek"),
             ("kırmızı", "mavi", "yeşil", "sarı"), ("futbol", "basketbol", "yüzme", "tenis")]
ITEM_NOUN = [("hayvanı", "hayvan"), ("meyvesi", "meyve"), ("kalemi", "kalem"), ("sporu", "spor")]


def logic(r, nkids, diff, sub="mantik_bulmacasi"):
    kids = names(r, nkids)
    si = r.randrange(len(ITEM_SETS))
    items = list(ITEM_SETS[si][:nkids])
    poss, noun = ITEM_NOUN[si]
    perm = items[:]
    r.shuffle(perm)
    sol = dict(zip(kids, perm))
    allp = [dict(zip(kids, p)) for p in itertools.permutations(items)]
    clues = []   # (kid, item, positive)
    cur = allp
    guard = 0
    while len(cur) > 1 and guard < 50:
        guard += 1
        kd = r.choice(kids)
        if r.random() < 0.25 and len(clues) >= 1:
            it, pos = sol[kd], True
        else:
            it = r.choice([x for x in items if x != sol[kd]])
            pos = False
        nxt = [p for p in cur if (p[kd] == it) == pos]
        if len(nxt) < len(cur):
            clues.append((kd, it, pos))
            cur = nxt
    if len(cur) != 1:
        return logic(r, nkids, diff, sub)
    limit = 3 if nkids == 3 else 5
    posk = [c[0] for c in clues if c[2]]
    cand = [k for k in kids if k not in posk]
    if len(clues) > limit or not cand:
        return logic(r, nkids, diff, sub)
    r.shuffle(clues)
    cl = []
    for kd, it, pos in clues:
        if pos:
            cl.append("%s %s %s." % (sfx(kd, "gen"), poss, it))
        else:
            cl.append("%s %s %s değil." % (sfx(kd, "gen"), poss, it))
    q = r.choice(cand)
    text = "%s çocuk var: %s. Her birinin farklı bir %s var: %s. İpuçları: %s %s %s hangisidir?" % (
        {3: "Üç", 4: "Dört"}[nkids], ", ".join(kids), poss, ", ".join(items), " ".join(cl), sfx(q, "gen"), poss)
    expl = "Eleme yöntemiyle: " + ", ".join("%s → %s" % (k, sol[k]) for k in kids) + "."
    wr = [x for x in items if x != sol[q]]
    if nkids == 3:
        wr = wr + ["Bilinemez"]
    return mk_s(sub, diff, text, sol[q], wr, expl)


def t3_logic(r):
    return logic(r, 3, 3)


def t3_multi(r):
    A, B = names(r, 2)
    o, p = r.choice(OBJ)
    S = r.randint(20, 40)
    g = r.randint(4, 12)
    a = r.randint(3, 10)
    ans = S - g + a
    return mk("coklu_adim", 3,
              "%s %d %s vardı. Arkadaşına %d tane verdi, sonra %d tane daha aldı. %s şimdi kaç %s var?" % (
                  sfx(A, "gen"), S, p, g, a, sfx(A, "gen"), p),
              ans, [S - g - a, S + g + a, S - g, ans + 1], "%d − %d = %d, sonra + %d = %d." % (S, g, S - g, a, ans))


# =================================================================== SEVİYE 4
def t4_multi(r):
    A, B, C = names(r, 3)
    o, p = r.choice(OBJ)
    S = r.randint(40, 70)
    g = r.randint(5, 15)
    a = r.randint(5, 15)
    h = r.randint(4, 12)
    ans = S - g + a - h
    return mk("coklu_adim", 4,
              "%s %d %s vardı. %s %d tane verdi. Annesi ona %d tane daha aldı. Sonra %d tanesini de %s hediye etti. %s şimdi kaç %s var?" % (
                  sfx(A, "gen"), S, p, sfx(B, "dat"), g, a, h, sfx(C, "dat"), sfx(A, "gen"), p),
              ans, [S - g - a - h, S + g + a - h, S - g + a + h, ans + 1, ans - 1],
              "%d − %d = %d, + %d = %d, − %d = %d." % (S, g, S - g, a, S - g + a, h, ans))


def t4_mult(r):
    m = r.randint(3, 9)
    k = r.choice([4, 5, 10])
    x = r.randint(2, 9)
    o, p = r.choice(OBJ)
    A = names(r, 1)[0]
    ans = m * k - x
    return mk("carpma_hazirlik", 4,
              "Bir rafta %d sıra var ve her sırada %d %s duruyor. %s raftan %d tane aldı. Rafta kaç %s kaldı?" % (m, k, o, A, x, o),
              ans, [m * k, m * k + x, m + k - x, ans + k],
              "%d × %d = %d, sonra %d − %d = %d." % (m, k, m * k, m * k, x, ans))


def t4_share(r):
    k = r.choice([3, 4, 5])
    q = r.randint(3, 9)
    rem = r.randint(1, k - 1)
    n = k * q + rem
    o, p = r.choice(OBJ)
    return mk("paylasim", 4,
              "%d %s torbalara koyulacak. Her torbaya en fazla %d %s sığıyor. Hepsini koymak için en az kaç torba gerekir?" % (n, o, k, o),
              q + 1, [q, q + 2, n - k, rem],
              "%d ÷ %d = %d, %d tane artar; artanlar için de bir torba lazım: %d torba." % (n, k, q, rem, q + 1))


def t4_frac(r):
    A = names(r, 1)[0]
    o, p = r.choice(OBJ)
    n = 4 * r.randint(2, 12)
    return mk("kesir_hazirlik", 4,
              "%s %d %s var. Yarısını yedi, kalanın yarısını da arkadaşına verdi. %s geriye kaç %s kaldı?" % (sfx(A, "gen"), n, p, A, o),
              n // 4, [n // 2, n // 4 + 1, n // 4 - 1, 3 * n // 4],
              "%d'in yarısı %d; kalan %d'in yarısı %d verilir; geriye %d kalır." % (n, n // 2, n // 2, n // 4, n // 4))


def t4_time(r):
    A = names(r, 1)[0]
    h = r.randint(1, 11)
    m = r.choice([0, 15, 30])
    d = r.choice([45, 45, 75, 50])
    start = tmin(h, m)
    ans = fmt_time(start + d)
    wr = [fmt_time(start + 30), fmt_time(start + d + 15), fmt_time(start + d - 15),
          fmt_time(start + 60), fmt_time(start + d + 30)]
    return mk_s("zaman", 4,
                "Saat %s iken %s ödevine başladı ve %d dakika çalıştı. Ödevini bitirdiğinde saat kaçtır?" % (fmt_time(start), A, d),
                ans, wr, "%s + %d dakika = %s." % (fmt_time(start), d, ans))


def t4_money(r):
    A = names(r, 1)[0]
    p1 = r.choice([2, 3, 4, 5])
    k = r.randint(2, 4)
    p2 = r.randint(5, 20)
    pay = 50
    spent = p1 * k + p2
    ans = pay - spent
    return mk("para", 4,
              "%s %d TL'lik %d silgi ve %d TL'lik bir defter aldı. %d TL verdi. Kaç TL para üstü alır?" % (A, p1, k, p2, pay),
              ans, [spent, pay - p1 - p2, pay - p2, ans + p1],
              "%d × %d = %d, %d + %d = %d; %d − %d = %d TL." % (k, p1, p1 * k, p1 * k, p2, spent, pay, spent, ans), fmt=tl)


def t4_meas(r):
    v = r.randint(0, 2)
    if v == 0:
        a = r.randint(2, 6) * 5
        b = r.randint(2, 6) * 5
        return mk("olcme", 4,
                  "Bir metrelik şeritten önce %d cm, sonra %d cm kesildi. Geriye kaç cm kaldı? (1 m = 100 cm)" % (a, b),
                  100 - a - b, [a + b, 100 - a, 100 - b, 100 + a + b], "%d + %d = %d, 100 − %d = %d cm." % (a, b, a + b, a + b, 100 - a - b), fmt=cm)
    if v == 1:
        q = r.randint(3, 9)
        k = r.choice([2, 5])
        L = q * k
        return mk("olcme", 4,
                  "Bir bidonda %d litre su var. Her gün %d litre kullanılırsa su kaç gün yeter?" % (L, k),
                  q, [L - k, q + 1, q - 1, L + k], "%d ÷ %d = %d gün." % (L, k, q))
    k = r.randint(2, 5)
    m = r.randint(3, 6)
    x = r.randint(1, 5)
    return mk("olcme", 4,
              "%d torbanın her birinde %d kg elma var. Bunlardan %d kg elma satıldı. Kaç kg elma kaldı?" % (m, k, x),
              m * k - x, [m * k, m * k + x, m + k - x, m * k - x + 1],
              "%d × %d = %d, %d − %d = %d kg." % (m, k, m * k, m * k, x, m * k - x), fmt=lambda v: "%d kg" % v)


def t4_age(r):
    A, B, C = names(r, 3)
    x, y, z = r.randint(2, 6), r.randint(2, 5), r.randint(3, 9)
    ans = z + x + y
    return mk("coklu_adim", 4,
              "%s, %s %d yaş büyüktür. %s, %s %d yaş büyüktür. %s %d yaşındadır. %s kaç yaşındadır?" % (
                  A, sfx(B, "abl"), x, B, sfx(C, "abl"), y, C, z, A),
              ans, [z + x, z + y, z + x - y, ans + 1, ans - 1],
              "%s: %d + %d = %d. %s: %d + %d = %d." % (B, z, y, z + y, A, z + y, x, ans))


def t4_comb(r):
    t, p, s = r.randint(2, 3), r.randint(2, 3), 2
    v = r.randint(0, 1)
    if v == 0:
        text = "%d tişörtün, %d pantolonun ve %d ayakkabın var. Her birinden birini seçerek kaç farklı kıyafet yapabilirsin?" % (t, p, s)
    else:
        text = "Bir dondurmada %d çeşit dondurma, %d çeşit sos ve %d çeşit külah var. Her birinden birer tane seçersen kaç farklı dondurma yapılır?" % (t, p, s)
    n = t * p * s
    return mk("kombinasyon", 4, text, n, [t * p, t + p + s, n + t, n - 1],
              "%d × %d × %d = %d." % (t, p, s, n))


def t4_unk(r):
    v = r.randint(0, 2)
    if v == 0:
        a = r.choice([2, 3, 4, 5])
        b = r.randint(2, 9)
        s = r.randint(2, 12)
        c = s + b
        return mk("bilinmeyen", 4,
                  "Bir sayıyı %s böldüm, sonra %d ekledim ve %d buldum. Bu sayı kaçtır?" % (num(a, "dat"), b, c),
                  s * a, [s, c * a, c - b, (c + b) * a, s * a + a],
                  "Tersten gidelim: %d − %d = %d; %d × %d = %d." % (c, b, s, s, a, s * a))
    if v == 1:
        k = r.choice([2, 3, 4, 5])
        s = r.randint(3, 15)
        b = r.randint(2, 12)
        c = k * s + b
        return mk("bilinmeyen", 4,
                  "Bir sayıyı %d ile çarpıp %d ekleyince %d oluyor. Bu sayı kaçtır?" % (k, b, c),
                  s, [c - b, c, s + 1, s - 1, k * s],
                  "%d − %d = %d, %d ÷ %d = %d." % (c, b, k * s, k * s, k, s))
    k = r.randint(3, 10)
    s = r.randint(5, 20)
    b = r.randint(2, 9)
    c = s + b
    return mk("bilinmeyen", 4,
              "Bir sayıdan %d çıkarınca %d kalıyor. Aynı sayıya %d eklersek kaç olur?" % (b, s, k),
              s + b + k, [s + k, s - b + k, s + b, s + b + k + 1],
              "Sayı: %d + %d = %d. Sonra %d + %d = %d." % (s, b, c, c, k, c + k))


def t4_bal(r):
    big, mid, small = r.choice([("karpuz", "elma", "kayısı"), ("sepet", "top", "bilye"), ("torba", "portakal", "erik")])
    a, b = r.randint(2, 4), r.randint(2, 4)
    m = r.randint(2, 3)
    return mk("denge", 4,
              "Terazide 1 %s = %d %s ve 1 %s = %d %s ağırlığındadır. %d %s kaç %s ağırlığındadır?" % (big, a, mid, mid, b, small, m, big, small),
              m * a * b, [a * b, m * a + b, m + a + b, m * a * b + b],
              "1 %s = %d × %d = %d %s; %d %s = %d." % (big, a, b, a * b, small, m, big, m * a * b))


def t4_place(r):
    v = r.randint(0, 2)
    t, u = r.sample(range(1, 10), 2)
    n = 10 * t + u
    if v == 0:
        return mk("basamak_degeri", 4,
                  "Onlar basamağı %d, birler basamağı %d olan sayının 10 fazlası kaçtır?" % (t, u),
                  n + 10, [n + 1, n - 10, n + 100, 10 * u + t + 10], "Sayı %d; 10 fazlası %d." % (n, n + 10))
    if v == 1:
        return mk("basamak_degeri", 4,
                  "%d sayısının onlar basamağındaki rakam ile birler basamağındaki rakamın toplamı kaçtır?" % n,
                  t + u, [n, t * u, abs(t - u), t + u + 1],
                  "%d sayısı %d onluk ve %d birliktir; %d + %d = %d." % (n, t, u, t, u, t + u))
    big = 10 * max(t, u) + min(t, u)
    sm = 10 * min(t, u) + max(t, u)
    return mk("basamak_degeri", 4,
              "%d ve %d rakamlarıyla (her rakamı bir kez kullanarak) yazılabilen en büyük ve en küçük iki basamaklı sayının farkı kaçtır?" % (t, u),
              big - sm, [big + sm, abs(t - u), big - sm + 9, big - sm - 9],
              "%d − %d = %d." % (big, sm, big - sm))


def t4_logic(r):
    return logic(r, 3, 4)


def t4_equal(r):
    A, B = names(r, 2)
    o, p = r.choice(OBJ)
    a = r.randint(8, 30)
    d = 2 * r.randint(2, 9)
    b = a + d
    return mk("coklu_adim", 4,
              "%s %d %s, %s %d %s var. %s, %s kaç %s verirse ikisinin %s sayısı eşit olur?" % (
                  sfx(A, "gen"), b, p, sfx(B, "gen"), a, p, A, sfx(B, "dat"), o, o),
              d // 2, [d, d // 2 + 1, d // 2 - 1, (a + b) // 2],
              "Fark %d; eşitlemek için farkın yarısı verilir: %d." % (d, d // 2))


def t4_ways(r):
    S = r.randint(12, 36)
    E = exprs_for(S, r, 1)
    if not E:
        return t4_ways(r)
    W = []
    for dv in r.sample([-3, -2, -1, 1, 2, 3, 10], 6):
        W += exprs_for(S + dv, r, 1)
    return mk_s("farkli_yollar", 4, "Sonucu %d olan işlem hangisidir?" % S, E[0],
                [w for w in W if w != E[0]], "%s = %d." % (E[0], S))


def t4_est(r):
    T = r.choice([20, 30, 40, 50, 60, 70, 80])
    dists = r.sample([1, 2, 3, 4, 6, 8, 9, 11], 4)
    cs = []
    sign = [r.choice([-1, 1]) for _ in dists]
    for d, s in zip(dists, sign):
        cs.append(T + s * d)
    best = T + sign[0] * dists[0]
    best = min(cs, key=lambda c: abs(c - T))
    if sorted(abs(c - T) for c in cs)[0] == sorted(abs(c - T) for c in cs)[1]:
        return t4_est(r)
    return mk("basamak_degeri", 4, "Aşağıdaki sayılardan hangisi %s en yakındır?" % num(T, "dat"), best,
              [c for c in cs], "%d ile arasındaki fark en az olan sayı: %d." % (T, best))


# =================================================================== SEVİYE 5
def t5_multi(r):
    A = names(r, 1)[0]
    o, p = r.choice(OBJ)
    while True:
        k = r.choice([4, 5, 10])
        m = r.randint(3, 8)
        y = r.choice([2, 3, 4, 5])
        total = k * m
        xs = [x for x in range(2, total // 2) if (total - x) % y == 0]
        if xs:
            x = r.choice(xs)
            break
    ans = (total - x) // y
    return mk("coklu_adim", 5,
              "Her kutuda %d %s olan %d kutu var. Bunlardan %d tanesi bozuldu, geri kalanlar %d arkadaşa eşit paylaştırıldı. Her arkadaşa kaç %s düştü?" % (k, o, m, x, y, o),
              ans, [total // y, total - x, ans + 1, ans - 1, total // y - x],
              "%d × %d = %d; %d − %d = %d; %d ÷ %d = %d." % (m, k, total, total, x, total - x, total - x, y, ans))


def t5_share(r):
    k = r.choice([3, 4, 5])
    q = r.randint(4, 15)
    rem = r.randint(1, k - 1)
    n = k * q + rem
    o, p = r.choice(OBJ)
    return mk("paylasim", 5,
              "%d öğrenci %d kişilik takımlara ayrılıyor. Kaç tam takım kurulur ve kaç öğrenci takımsız kalır? Bu iki sayının toplamı kaçtır?" % (n, k),
              q + rem, [q, rem, n - k, q + rem + 1, q * k],
              "%d ÷ %d: %d takım, %d öğrenci artar. %d + %d = %d." % (n, k, q, rem, q, rem, q + rem))


def t5_frac(r):
    A = names(r, 1)[0]
    o, p = r.choice(OBJ)
    n = 4 * r.randint(2, 12)
    return mk("kesir_hazirlik", 5,
              "%s %d %s var. Yarısını sepete, kalanın yarısını çantaya koydu; geri kalanları evde bıraktı. Sepet ve çantadaki toplam kaç %s olur?" % (sfx(A, "gen"), n, p, o),
              3 * n // 4, [n // 4, n // 2, n, 3 * n // 4 + 1],
              "Kırmızı %d, mavi %d, toplam %d." % (n // 2, n // 4, 3 * n // 4))


def t5_time(r):
    A = names(r, 1)[0]
    h = r.randint(1, 11)
    m = r.choice([0, 15, 30])
    parts = r.choice([(40, 10, 40), (45, 15, 30), (35, 10, 35), (30, 15, 45), (40, 15, 40)])
    tot = sum(parts)
    start = tmin(h, m)
    ans = fmt_time(start + tot)
    wr = [fmt_time(start + tot + 15), fmt_time(start + tot - 15), fmt_time(start + parts[0] + parts[2]),
          fmt_time(start + tot + 30), fmt_time(start + parts[0])]
    return mk_s("zaman", 5,
                "Saat %s iken %s etkinliğe başladı: %d dakika ders, %d dakika ara, sonra %d dakika oyun. Etkinlik bittiğinde saat kaç olur?" % (
                    fmt_time(start), A, parts[0], parts[1], parts[2]),
                ans, wr, "%d + %d + %d = %d dakika. %s + %d dakika = %s." % (parts[0], parts[1], parts[2], tot, fmt_time(start), tot, ans))


def t5_money(r):
    A = names(r, 1)[0]
    if r.random() < 0.5:
        p = r.choice([3, 4, 5, 6])
        k = r.randint(3, 7)
        rem = r.randint(3, 15)
        s = p * k + rem
        return mk("para", 5,
                  "%s her biri %d TL olan %d oyuncak aldı ve cebinde %d TL kaldı. Başlangıçta cebinde kaç TL vardı?" % (A, p, k, rem),
                  s, [p * k, p + k + rem, s - 5, s + p, rem + p],
                  "%d × %d = %d TL harcadı; %d + %d = %d TL vardı." % (k, p, p * k, p * k, rem, s), fmt=tl)
    p = r.choice([3, 4, 5, 6, 7])
    q = r.randint(3, 7)
    m = p * q + r.randint(1, p - 1)
    rem = m % p
    return mk("para", 5,
              "Bir kalem %d TL. %s %d TL ile en çok kaç kalem alabilir ve kaç TL'si artar? Kalem sayısı ile artan paranın toplamı kaçtır?" % (p, A, m),
              q + rem, [q, rem, m - p, q + rem + 1, m // p + p],
              "%d ÷ %d: %d kalem, %d TL artar; %d + %d = %d." % (m, p, q, rem, q, rem, q + rem))


def t5_meas(r):
    v = r.randint(0, 1)
    if v == 0:
        p = r.choice([15, 20, 30, 40])
        q = 100 // p
        rem = 100 - p * q
        if rem == 0:
            return t5_meas(r)
        return mk("olcme", 5,
                  "1 metrelik ipten her biri %d cm olan parçalar kesiliyor. En çok kaç parça kesilir ve kaç cm ip artar? Parça sayısı ile artan uzunluğu (cm) topla." % p,
                  q + rem, [q, rem, 100 - p, q + rem + 5, q * p],
                  "100 ÷ %d: %d parça, %d cm artar; %d + %d = %d." % (p, q, rem, q, rem, q + rem))
    return _meas5b(r)


def _meas5b(r):
    a, b, c = r.randint(2, 5), r.randint(2, 6), r.randint(1, 4)
    e = r.randint(2, 6)
    tot = a * b + c + e
    return mk("olcme", 5,
              "Bir bidonda %d litre su var. Önce her biri %d litre alan %d sürahi dolduruldu, sonra %d litre daha su kullanıldı. Bidonda kaç litre su kaldı?" % (tot, a, b, c),
              e, [a * b, a * b + c, tot - a * b, e + c, e + 1],
              "%d × %d = %d litre; %d − %d = %d; %d − %d = %d litre." % (b, a, a * b, tot, a * b, tot - a * b, tot - a * b, c, e),
              fmt=lambda x: "%d litre" % x)


def t5_age(r):
    A, B = names(r, 2)
    x = r.randint(2, 6)
    bb = r.randint(4, 12)
    T = 2 * bb + x
    if r.random() < 0.5:
        return mk("coklu_adim", 5,
                  "%s, %s %d yaş büyüktür. İkisinin yaşları toplamı %d. %s kaç yaşındadır?" % (A, sfx(B, "abl"), x, T, B),
                  bb, [T - x, bb + x, T // 2 if T % 2 == 0 else bb + 1, bb + 1, bb - 1],
                  "Eşit yaparsak %d − %d = %d; yarısı %d, %s %d yaşındadır." % (T, x, T - x, bb, B, bb))
    y = r.randint(2, 6)
    return mk("coklu_adim", 5,
              "%s ile %s kardeştir. İkisinin yaşları toplamı %d. %d yıl sonra ikisinin yaşları toplamı kaç olur?" % (A, B, T, y),
              T + 2 * y, [T + y, T + 2 * y + 1, T + 2 * y - 2, 2 * y],
              "Her biri %d yaş büyür: %d + %d + %d = %d." % (y, T, y, y, T + 2 * y))


def t5_comb(r):
    if r.random() < 0.5:
        n = r.randint(3, 6)
        ans = n * (n - 1) // 2
        return mk("kombinasyon", 5,
                  "%d arkadaş toplantıda birbiriyle birer kez el sıkışıyor. Toplam kaç el sıkışma olur?" % n,
                  ans, [n * (n - 1), n * n, n + n - 1, ans + 1, ans - 1],
                  "Her kişi diğer %d kişiyle sıkışır ama her sıkışma iki kez sayılır: %d × %d ÷ 2 = %d." % (n - 1, n, n - 1, ans))
    n = r.randint(3, 5)
    ans = n * (n - 1) // 2
    return mk("kombinasyon", 5,
              "Bir dondurmacıda %d çeşit dondurma var. Aynı çeşitten iki top almadan, sırası önemsiz olarak 2 farklı çeşit seçilecek. Kaç farklı seçim yapılabilir?" % n,
              ans, [n * (n - 1), n + (n - 1), n * 2, ans + 1],
              "%d çeşitten 2 farklı seçim: %d × %d ÷ 2 = %d." % (n, n, n - 1, ans))


def t5_unk(r):
    v = r.randint(0, 2)
    if v == 0:
        k = r.randint(2, 5)
        b = r.randint(2, 9)
        s = r.randint(3, 12)
        c = k * s - b
        return mk("bilinmeyen", 5,
                  "Bir sayıyı %d ile çarpıp %d çıkardığımda %d buldum. Bu sayı kaçtır?" % (k, b, c),
                  s, [c + b, c, s + 1, s - 1, k * s + b],
                  "%d + %d = %d, %d ÷ %d = %d." % (c, b, k * s, k * s, k, s))
    if v == 1:
        T = r.randint(10, 40)
        F = r.randint(1, T - 1)
        while (T + F) % 2 or F >= T:
            F = r.randint(1, T - 1)
        big = (T + F) // 2
        return mk("bilinmeyen", 5,
                  "İki sayının toplamı %d, farkı %d. Büyük sayı kaçtır?" % (T, F),
                  big, [T - F, big + 1, big - 1, T // 2, (T - F) // 2],
                  "Büyük sayı: (%d + %d) ÷ 2 = %d. Küçük sayı %d; toplam %d." % (T, F, big, T - big, T))
    a = r.choice([2, 3, 4, 5])
    s = r.randint(2, 9)
    b = r.randint(2, 9)
    c = s + b
    return mk("bilinmeyen", 5,
              "(□ ÷ %d) + %d = %d ise □ kaçtır?" % (a, b, c),
              s * a, [s, c * a, c - b, (c + b) * a, s * a + a],
              "%d − %d = %d; %d × %d = %d." % (c, b, s, s, a, s * a), visual="(□ ÷ %d) + %d = %d" % (a, b, c))


SYM = [("🍎", "🍌"), ("🐱", "🐶"), ("⭐", "🌙"), ("🍓", "🍇")]


def t5_bal(r):
    s1, s2 = r.choice(SYM)
    a, b = r.sample(range(2, 9), 2)
    e1 = 2 * a + b
    e2 = a + b
    v = r.randint(0, 1)
    vis = "%s + %s + %s = %d\n%s + %s = %d" % (s1, s1, s2, e1, s1, s2, e2)
    if v == 0:
        return mk("denge", 5, "İki eşitliğe göre %s kaçtır?" % s2, b, [a, e2, e1 - e2 + 1, b + 1, b - 1],
                  "İki eşitliğin farkı: %d − %d = %d = %s. Sonra %d − %d = %d = %s." % (e1, e2, a, s1, e2, a, b, s2), visual=vis)
    return mk("denge", 5, "İki eşitliğe göre %s + %s kaç eder?" % (s2, s2), 2 * b, [b, a + b, e1, 2 * a, 2 * b + 1],
              "%s = %d, %s = %d; %d + %d = %d." % (s1, a, s2, b, b, b, 2 * b), visual=vis)


def t5_place(r):
    v = r.randint(0, 1)
    if v == 0:
        k = r.choice([2, 3])
        u = r.randint(1, 4 if k == 2 else 2)
        t = k * u
        n = 10 * t + u
        s = t + u
        return mk("basamak_degeri", 5,
                  "İki basamaklı bir sayının rakamları toplamı %d. Onlar basamağındaki rakam, birler basamağındakinin %s katıdır. Bu sayı kaçtır?" % (s, {2: "iki", 3: "üç"}[k]),
                  n, [10 * u + t, s, n + 10, n - 10, 10 * t + (s - t) + 1],
                  "Birler u ise onlar %d×u; toplam %d: u = %d, onlar = %d. Sayı %d." % (k, s, u, t, n))
    t = r.randint(4, 9)
    u = r.randint(1, t - 1)
    n = 10 * t + u
    sw = 10 * u + t
    return mk("basamak_degeri", 5,
              "%d sayısının onlar ve birler basamağındaki rakamların yerini değiştirince yeni sayı oluşuyor. İki sayı arasındaki fark kaçtır?" % n,
              n - sw, [n + sw, t - u, n - sw + 9, n - sw - 9],
              "%d − %d = %d." % (n, sw, n - sw))


def t5_logic(r):
    return logic(r, 4, 5)


def t5_equal(r):
    A, B, C = names(r, 3)
    o, p = r.choice(OBJ)
    avg = r.randint(8, 25)
    d1 = r.randint(1, 6)
    d2 = r.randint(1, 6)
    a, b, c = avg - d1, avg + d1 + d2, avg - d2
    return mk("coklu_adim", 5,
              "%s, %s ve %s sırasıyla %d, %d ve %d %s var. Hepsini bir araya getirip üçü eşit paylaşırlarsa her birinin kaç %s olur?" % (
                  A, B, sfx(C, "gen"), a, b, c, o, p),
              avg, [a + b + c, b, avg + 1, avg - 1, (a + b) // 2],
              "%d + %d + %d = %d; %d ÷ 3 = %d." % (a, b, c, a + b + c, a + b + c, avg))


def t5_est(r):
    x = r.randint(2, 5)
    y = r.randint(2, 10)
    while x == y:
        y = r.randint(2, 10)
    S, P = x + y, x * y
    return mk("farkli_yollar", 5,
              "Toplamları %d, çarpımları %d olan iki sayıdan büyük olanı kaçtır?" % (S, P),
              max(x, y), [min(x, y), S, P, max(x, y) + 1, max(x, y) - 1],
              "Deneyerek eleriz: %d + %d = %d ve %d × %d = %d." % (x, y, S, x, y, P))


def t5_expr(r):
    while True:
        es = []
        vals = []
        for _ in range(4):
            a, b, c = r.randint(2, 9), r.randint(2, 9), r.randint(2, 5)
            f = r.choice([0, 1, 2])
            if f == 0:
                s = "%d × %d + %d" % (a, c, b)
            elif f == 1:
                s = "%d + %d × %d" % (a, b, c)
            else:
                s = "(%d + %d) × %d" % (a, b, c)
            if s in es:
                continue
            es.append(s)
            vals.append(eval(s.replace("×", "*")))
        if len(es) == 4 and len(set(vals)) == 4:
            break
    i = vals.index(max(vals))
    return mk_s("farkli_yollar", 5, "Hangi işlemin sonucu en büyüktür? (Önce parantez, sonra çarpma yapılır.)", es[i],
                [e for j, e in enumerate(es) if j != i],
                "Sonuçlar: " + ", ".join("%s = %d" % (e, v) for e, v in zip(es, vals)) + ".")


T2 = [t2_add, t2_mult, t2_share, _time2, t2_money, t2_place, t2_unk, t2_meas, t2_half]
T3 = [t3_diff, t3_mult2, t3_rem, t3_quarter, t3_time, t3_money, t3_meas, t3_comb, t3_unk, t3_bal,
      t3_place, t3_ways, t3_logic, t3_multi]
T4 = [t4_multi, t4_mult, t4_share, t4_frac, t4_time, t4_money, t4_meas, t4_age, t4_comb, t4_unk,
      t4_bal, t4_place, t4_logic, t4_equal, t4_ways, t4_est]
T5 = [t5_multi, t5_share, t5_frac, t5_time, t5_money, t5_meas, t5_age, t5_comb, t5_unk, t5_bal,
      t5_place, t5_logic, t5_equal, t5_est, t5_expr]


def parent_tasks(r):
    S = r.randint(8, 12)
    N = r.choice([12, 18, 20, 24])
    G = r.choice([24, 30, 36])
    a, b = r.randint(12, 19), r.randint(13, 18)
    R = r.randint(6, 14)
    P = []

    def pt(sub, diff, text, note):
        P.append(dict(sub=sub, diff=diff, text=text, correct="", options=[],
                      expl="Ebeveyn için not: " + note, visual=None))

    pt("yaraticilik", 2, "Eski bir çorapla yapabileceğin en az 3 farklı şeyi söyle.",
       "Doğru cevap yoktur. En az 3 farklı ve mantıklı kullanım (kukla, eldiven, çiçek saksısı kılıfı...) söylerse başarılıdır; özgünlüğü ve nedenini açıklamasını takdir edin.")
    pt("farkli_yollar", 2, "Sonucu %d olan en az 3 farklı toplama işlemi söyle." % S,
       "Örneğin %d + 0, %d + %d gibi doğru ve birbirinden farklı en az 3 işlem varsa başarılıdır; işlemleri sesli kontrol etmesini isteyin." % (S, S - 1, 1))
    pt("farkli_yollar", 3, "%d kalemi eşit gruplara ayırmanın en az iki farklı yolunu bul ve her birini anlat." % N,
       "Doğru ayırmalar (ör. 2'şerli, 3'erli, 4'erli...) ve her grupta kaç tane olduğunu doğru söylemesi ölçüttür; en az iki doğru yol yeterlidir.")
    pt("yaraticilik", 3, "Teneffüste iki arkadaş aynı topu istiyor. Kavga etmeden çözmek için en az 3 farklı adil yol öner.",
       "Doğru cevap yoktur. Sırayla oynama, zar atma, birlikte oynama gibi en az 3 uygulanabilir ve adil çözüm önermesi başarıdır; gerekçesini sorun.")
    pt("yaraticilik", 3, "Bir kutunun içine kaç farklı şey sığdırabileceğini tahmin et ve tahminini nasıl kontrol edeceğini anlat.",
       "Tahmin yürütmesi ve kontrol için bir yöntem (tek tek yerleştirip saymak gibi) düşünmesi ölçüttür. Sonucun tutması şart değildir.")
    pt("farkli_yollar", 4, "Çarpma ve toplama/çıkarmayı birlikte kullanarak %d sayısına ulaşan en az 3 farklı işlem yaz." % G,
       "Örneğin 6 × 4 = 24; 5 × 5 − 1 gibi. Her işlemi doğru hesaplayan ve en az 3 farklı yol bulan çocuk başarılıdır; işlemleri tek tek kontrol edin.")
    pt("para", 4, "Pazarda elma 5 TL, ekmek 4 TL, süt 8 TL, peynir 9 TL. 20 TL ile en az iki farklı alışveriş listesi oluştur; toplam 20 TL'yi geçmesin.",
       "Her listenin toplamını doğru hesaplaması ve 20 TL'yi aşmamasıdır ölçüt. İkinci liste ilkinden farklı ürünler içermelidir.")
    pt("yaraticilik", 4, "Kendi sayı bilmeceni yaz: 'Ben iki basamaklı bir sayıyım; onlar basamağım ..., birler basamağım ...' gibi en az iki ipucu olsun. Ailenden birine sor.",
       "Yazdığı ipuçları yalnızca tek bir sayıyı gösteriyorsa başarılıdır. İpuçlarının tutarlı olup olmadığını birlikte kontrol edin.")
    pt("yaraticilik", 4, "Bir zar ve 20 kare ile oynanacak yeni bir oyun tasarla. Kuralları anlat.",
       "Kuralların açık, uygulanabilir ve adil olması ölçüttür. Oyunu birlikte oynayıp aksak yönleri çocuğun düzeltmesini sağlayın.")
    pt("farkli_yollar", 5, "Bahçede %d kırmızı ve %d sarı çiçek var. Toplam kaç çiçek olduğunu en az iki farklı yolla hesapla (ör. 10'a tamamlayarak, basamaklara ayırarak)." % (a, b),
       "Sonuç %d olmalıdır. İki yöntemin de mantığını anlatabilmesi ve ikisinde de aynı sonuca ulaşması ölçüttür." % (a + b))
    pt("yaraticilik", 5, "Sonucu %d olan, hem çarpma hem çıkarma içeren kısa bir problem uydur ve çözümünü yaz." % R,
       "Problem metninin mantıklı olması ve çözümünde çarpma ile çıkarmanın doğru kullanılıp sonucun %d çıkması ölçüttür." % R)
    pt("zaman", 5, "Saat 14:00 ile 17:00 arasındaki 3 saatlik boş vaktin için en az 3 etkinlik planla ve her birinin süresini yaz. Toplam süre 3 saati geçmesin.",
       "Her etkinlik için süre yazması ve toplamın 180 dakikayı aşmaması ölçüttür. Toplamı birlikte hesaplamasını isteyin.")
    return P


TARGET = {2: 31, 3: 63, 4: 73, 5: 41}


def generate(rng):
    out = []
    seen = set()
    for diff, temps in ((2, T2), (3, T3), (4, T4), (5, T5)):
        got = 0
        i = 0
        fails = 0
        while got < TARGET[diff] and fails < 500:
            tpl = temps[i % len(temps)]
            i += 1
            q = tpl(rng)
            assert q["diff"] == diff, (tpl.__name__, q["diff"])
            if q["text"] in seen:
                fails += 1
                continue
            seen.add(q["text"])
            opts = list(q["options"])
            rng.shuffle(opts)
            q["options"] = opts
            q["qtype"] = "mcq"
            out.append(q)
            got += 1
    for q in parent_tasks(rng):
        q["qtype"] = "parent_task"
        out.append(q)
    res = []
    for q in out:
        res.append(dict(category="problem_cozme", subskill=q["sub"], difficulty=q["diff"],
                        text=q["text"], options=q["options"], correct=q["correct"],
                        explanation=q["expl"], qtype=q["qtype"], visual=q["visual"], media={}))
    return res


if __name__ == "__main__":
    from collections import Counter
    qs = generate(random.Random(12345))
    qs2 = generate(random.Random(12345))
    print("adet:", len(qs), "| determinizm:", qs == qs2)
    print("zorluk:", dict(sorted(Counter(q["difficulty"] for q in qs).items())))
    print("alt beceri:", dict(Counter(q["subskill"] for q in qs)))
    print("qtype:", dict(Counter(q["qtype"] for q in qs)))
    texts = [q["text"] for q in qs]
    print("tekrar eden metin:", len(texts) - len(set(texts)))
    bad = 0
    for q in qs:
        if q["qtype"] == "mcq":
            ok = (len(q["options"]) == 4 and q["correct"] in q["options"]
                  and len(set(q["options"])) == 4 and q["options"].count(q["correct"]) == 1)
            bad += (not ok)
            if not ok:
                print("HATA:", q)
        else:
            assert q["options"] == [] and q["correct"] == "" and q["explanation"].startswith("Ebeveyn için not:")
    print("hatalı mcq:", bad)
    for q in qs:
        assert any(k in q["text"] for k in ("", )) and all(isinstance(q[k], (str, int, list, dict, type(None))) for k in q)
    ex = random.Random(7)
    for q in ex.sample(qs, 12):
        print("-", q["difficulty"], q["subskill"], "|", q["text"], q["options"], "->", q["correct"])
