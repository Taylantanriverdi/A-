# -*- coding: utf-8 -*-
"""Görsel-uzamsal soru üreteci (zorluk 2-5). generate(rng) -> sözlük listesi.
Tüm cevaplar kodla hesaplanır; çeldiriciler kodla doğrulanır."""
import random
from collections import deque, Counter

CAT = "gorsel_algi"
DIRS8 = ["⬆️", "↗️", "➡️", "↘️", "⬇️", "↙️", "⬅️", "↖️"]
DIRS4 = ["⬆️", "➡️", "⬇️", "⬅️"]
VEC4 = {"⬆️": (-1, 0), "➡️": (0, 1), "⬇️": (1, 0), "⬅️": (0, -1)}   # (satır, sütun)
VEC8 = {"⬆️": (-1, 0), "↗️": (-1, 1), "➡️": (0, 1), "↘️": (1, 1),
        "⬇️": (1, 0), "↙️": (1, -1), "⬅️": (0, -1), "↖️": (-1, -1)}
DIRTR = {"⬆️": "yukarı", "➡️": "sağa", "⬇️": "aşağı", "⬅️": "sola"}
POOL = ["🐱", "🐶", "🐰", "🐸", "🐼", "🦁", "🐵", "🐧", "🍎", "🍌", "🍇", "🍓", "🍊", "🍉", "🍒",
        "🍍", "🚗", "🚌", "🚲", "🚂", "🚀", "⛵", "🚁", "⚽", "🎈", "🎁", "📚", "🔑", "🎨", "🎸",
        "🧸", "🌙", "⭐", "🌍", "🚜", "🐢"]
COLORS = ["🟥", "🟦", "🟩", "🟨", "🟪", "🟧"]
LET = "ABCD"


class Retry(Exception):
    pass


def g2s(g, sep=""):
    return "\n".join(sep.join(r) for r in g)


def rand_grid(rng, h, w, syms, weights=None):
    return [[rng.choices(syms, weights)[0] if weights else rng.choice(syms) for _ in range(w)] for _ in range(h)]


def num_opts(rng, ans, lo=0, spread=3):
    c = [ans + d for d in range(-spread, spread + 1) if d != 0 and ans + d >= lo]
    rng.shuffle(c)
    o = [ans] + c[:3]
    if len(o) < 4:
        raise Retry
    return [str(x) for x in o], str(ans)


def pos_opts(rng, ans, n, lo=1):
    c = [x for x in range(lo, n + 1) if x != ans and abs(x - ans) <= 3]
    if len(c) < 3:
        c = [x for x in range(lo, n + 1) if x != ans]
    if len(c) < 3:
        raise Retry
    rng.shuffle(c)
    return [str(ans)] + [str(x) for x in c[:3]], str(ans)


def Q(sub, d, text, options, correct, expl, visual=None):
    options = list(options)
    assert correct in options and len(set(options)) == len(options), (text, options, correct)
    return {"category": CAT, "subskill": sub, "difficulty": d, "text": text, "options": options,
            "correct": correct, "explanation": expl, "qtype": "mcq", "visual": visual, "media": {}}


def shuf(rng, opts):
    o = list(opts)
    rng.shuffle(o)
    return o


def lettered(rng, title, grids_dict_correct, wrongs):
    """Şekil seçeneklerini harfli göster. Döner: (blok_metni, harf_listesi, doğru_harf)"""
    allg = [grids_dict_correct] + list(wrongs)
    strs = [g2s(g) for g in allg]
    if len(set(strs)) != len(strs):
        raise Retry
    order = list(range(len(allg)))
    rng.shuffle(order)
    txt = []
    corr = None
    for pos, idx in enumerate(order):
        txt.append("%s)\n%s" % (LET[pos], strs[idx]))
        if idx == 0:
            corr = LET[pos]
    return "\n\n".join(txt), list(LET[:len(allg)]), corr


# ---------------------------------------------------------------- FARKLI OLANI BUL
SIMILAR = [("🔵", "🟣"), ("🟥", "🟧"), ("🟩", "🟦"), ("🔴", "🟠"), ("🟨", "🟧"), ("🟦", "🟪"), ("🔶", "🔸"), ("⬛", "◼️")]


def odd_row(rng, d):
    base, odd = rng.choice(SIMILAR[:6] if d < 4 else SIMILAR)
    n = rng.randint(7, 9)
    pos = rng.randint(1, n)
    row = [base] * n
    row[pos - 1] = odd
    side = rng.choice(["soldan", "sağdan"])
    ans = pos if side == "soldan" else n - pos + 1
    o, c = pos_opts(rng, ans, n)
    return Q("farkli_olani_bul", d, "Sırada yalnızca bir simge diğerlerinden farklı. %s sayınca farklı olan kaçıncı sıradadır?" % side.capitalize(),
             [x + ". sıra" for x in o], c + ". sıra",
             "Simgelerin hepsi %s, yalnızca biri %s. %s birer birer sayınca farklı olanı %d. sırada buluruz." % (base, odd, side.capitalize(), ans),
             " ".join(row))


def odd_grid(rng, d):
    base, odd = rng.choice(SIMILAR[:6] if d < 5 else SIMILAR)
    h, w = {3: (4, 4), 4: (5, 5), 5: (6, 6)}[d]
    r, c = rng.randrange(h), rng.randrange(w)
    g = [[base] * w for _ in range(h)]
    g[r][c] = odd
    mode = rng.choice(["ust_sol", "alt_sag"]) if d >= 4 else "ust_sol"
    if mode == "ust_sol":
        ar, ac = r + 1, c + 1
        t = "Üstten kaçıncı satırda, soldan kaçıncı sütunda?"
        ex = "Üstten %d. satır, soldan %d. sütun." % (ar, ac)
    else:
        ar, ac = h - r, w - c
        t = "Alttan kaçıncı satırda, sağdan kaçıncı sütunda?"
        ex = "Alttan sayınca %d. satır, sağdan sayınca %d. sütun." % (ar, ac)
    cand = {(ar, ac)}
    for dr, dc in [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1)]:
        if 1 <= ar + dr <= h and 1 <= ac + dc <= w:
            cand.add((ar + dr, ac + dc))
    if ar != ac and ar <= w and ac <= h:
        cand.add((ac, ar))
    cand.discard((ar, ac))
    cand = sorted(cand)
    rng.shuffle(cand)
    ops = [(ar, ac)] + cand[:3]
    if len(ops) < 4:
        raise Retry
    fmt = lambda p: "%d. satır, %d. sütun" % p
    return Q("farkli_olani_bul", d, "Izgarada farklı olan tek simge %s, diğerleri %s. Farklı olan simge %s" % (odd, base, t[0].lower() + t[1:]),
             shuf(rng, [fmt(p) for p in ops]), fmt((ar, ac)),
             "Farklı simgeyi bulduk. " + ex + " Satır ve sütunu karıştırmamaya dikkat: satır yatay, sütun dikeydir.", g2s(g))


def odd_unique(rng, d):
    syms = ["🔴", "🔵", "🟥", "🟦"] if d <= 4 else ["🔴", "🟠", "🔵", "🟣", "🟥"]
    h, w = (3, 4) if d <= 4 else (4, 5)
    n = h * w
    k = len(syms)
    mode = rng.choice(["tek", "cok", "az"]) if d >= 4 else rng.choice(["tek", "cok"])
    # sayıları belirle
    for _ in range(100):
        cnt = [rng.randint(2, 6) for _ in range(k)]
        if mode == "tek":
            cnt[0] = 1
        if sum(cnt) == n and len(set(cnt)) == k:
            break
    else:
        raise Retry
    cells = [s for s, c in zip(syms, cnt) for _ in range(c)]
    rng.shuffle(cells)
    g = [cells[i * w:(i + 1) * w] for i in range(h)]
    cc = Counter(cells)
    if mode == "tek":
        ans = [s for s in syms if cc[s] == 1][0]
        t, ex = "Izgarada yalnızca bir kez geçen simge hangisidir?", "Her simgeyi tek tek sayarız. %s yalnızca 1 kez geçiyor." % ans
    elif mode == "cok":
        ans = max(syms, key=lambda s: cc[s])
        t, ex = "Izgarada en çok kez geçen simge hangisidir?", "Sayımlar: " + ", ".join("%s=%d" % (s, cc[s]) for s in syms) + ". En çok %s var." % ans
    else:
        ans = min(syms, key=lambda s: cc[s])
        t, ex = "Izgarada en az kez geçen simge hangisidir?", "Sayımlar: " + ", ".join("%s=%d" % (s, cc[s]) for s in syms) + ". En az %s var." % ans
    return Q("farkli_olani_bul", d, t, shuf(rng, syms[:4] if ans in syms[:4] else syms[:3] + [ans]), ans, ex, g2s(g))


def odd_two_attr(rng, d):
    """Satırdaki simgeler (renk, şekil); biri hem rengiyle hem şekliyle farklı."""
    circ = {"k": "🔴", "m": "🔵", "y": "🟢", "s": "🟡"}
    sq = {"k": "🟥", "m": "🟦", "y": "🟩", "s": "🟨"}
    cols = rng.sample(list(circ), 2)
    n = rng.randint(6, 8)
    shape_main = rng.choice([circ, sq])
    shape_other = sq if shape_main is circ else circ
    c_main, c_odd = cols
    row = [shape_main[c_main]] * n
    pos = rng.randrange(n)
    row[pos] = shape_other[c_odd]
    # ikinci grup: sadece renk farklı çeldirici (aynı şekil)
    pos2 = rng.choice([p for p in range(n) if p != pos])
    row[pos2] = shape_main[c_odd]
    if d >= 5:
        pos3 = rng.choice([p for p in range(n) if p not in (pos, pos2)])
        row[pos3] = shape_other[c_main]
    names = {"k": "kırmızı", "m": "mavi", "y": "yeşil", "s": "sarı"}
    shape_name = lambda t: "yuvarlak" if t is circ else "kare"
    ans = pos + 1
    o, c = pos_opts(rng, ans, n)
    return Q("farkli_olani_bul", d,
             "Çoğu simge %s %s. Hem rengi hem şekli ana gruptan farklı olan simge soldan kaçıncı sıradadır?" % (names[c_main], shape_name(shape_main)),
             [x + ". sıra" for x in o], c + ". sıra",
             "Ana grup %s %s. Yalnızca rengi farklı olanlar ve yalnızca şekli farklı olanlar var; ikisi birden farklı olan %s, soldan %d. sırada."
             % (names[c_main], shape_name(shape_main), shape_other[c_odd], ans), " ".join(row))


# ---------------------------------------------------------------- DİKKATLİ SAYMA
CNT_SETS = [["🍎", "🍌", "🍇", "🍓"], ["🐱", "🐶", "🐰", "🐸"], ["🔴", "🔵", "🟡", "🟢"], ["⭐", "🌙", "☀️", "☁️"],
            ["🚗", "🚌", "🚲", "🚂"], ["⚽", "🎈", "🎁", "📚"]]


def count_single(rng, d):
    syms = rng.choice(CNT_SETS)
    k = {2: 2, 3: 3, 4: 4, 5: 4}[d]
    h, w = {2: (3, 5), 3: (4, 6), 4: (5, 7), 5: (6, 8)}[d]
    use = syms[:k]
    g = rand_grid(rng, h, w, use)
    t = rng.choice(use)
    n = sum(r.count(t) for r in g)
    if n < 3 or n > 14:
        raise Retry
    o, c = num_opts(rng, n, 0, 3)
    per = [r.count(t) for r in g]
    return Q("dikkatli_sayma", d, "Izgarada kaç tane %s simgesi var?" % t, o, c,
             "Satır satır sayalım: " + ", ".join(str(x) for x in per) + ". Toplam = " + " + ".join(str(x) for x in per) + " = %d." % n, g2s(g, " "))


def count_sum(rng, d):
    syms = rng.choice(CNT_SETS)
    k = 4
    h, w = {3: (4, 6), 4: (5, 6), 5: (6, 7)}[d]
    g = rand_grid(rng, h, w, syms[:k])
    t1, t2 = rng.sample(syms[:k], 2)
    n1 = sum(r.count(t1) for r in g)
    n2 = sum(r.count(t2) for r in g)
    if min(n1, n2) < 2:
        raise Retry
    mode = rng.choice(["topla", "fark"]) if d >= 4 else "topla"
    if mode == "topla":
        ans = n1 + n2
        t, ex = "Izgarada %s ve %s simgeleri toplam kaç tanedir?" % (t1, t2), "%s sayısı %d, %s sayısı %d. Toplam %d + %d = %d." % (t1, n1, t2, n2, n1, n2, ans)
    else:
        if n1 == n2:
            raise Retry
        a, b = (t1, t2) if n1 > n2 else (t2, t1)
        ans = abs(n1 - n2)
        t = "Izgarada %s simgesi, %s simgesinden kaç tane fazladır?" % (a, b)
        ex = "%s sayısı %d, %s sayısı %d. Fark %d − %d = %d." % (a, max(n1, n2), b, min(n1, n2), max(n1, n2), min(n1, n2), ans)
    o, c = num_opts(rng, ans, 0, 3)
    return Q("dikkatli_sayma", d, t, o, c, ex, g2s(g, " "))


def count_row_col(rng, d):
    syms = rng.choice(CNT_SETS)[:3]
    h, w = {3: (5, 6), 4: (6, 6), 5: (7, 7)}[d]
    g = rand_grid(rng, h, w, syms)
    t = rng.choice(syms)
    kind = rng.choice(["satir", "sutun", "satir_say"]) if d >= 4 else rng.choice(["satir", "sutun"])
    if kind == "satir":
        r = rng.randint(1, h)
        ans = g[r - 1].count(t)
        txt = "Yukarıdan %d. satırda kaç tane %s var?" % (r, t)
        ex = "Yukarıdan %d. satırı seçeriz ve yalnızca o satırdaki %s simgelerini sayarız: %d tane." % (r, t, ans)
    elif kind == "sutun":
        c_ = rng.randint(1, w)
        ans = sum(1 for r in g if r[c_ - 1] == t)
        txt = "Soldan %d. sütunda kaç tane %s var?" % (c_, t)
        ex = "Soldan %d. sütunu yukarıdan aşağıya tararız; %s simgesi %d kez görünür." % (c_, t, ans)
    else:
        ans = sum(1 for r in g if t in r)
        txt = "Kaç satırda en az bir tane %s var?" % t
        ex = "Her satıra bakarız; %s içeren satır sayısı %d. (Bir satırda birden çok olsa da o satır bir kez sayılır.)" % (t, ans)
    o, c = num_opts(rng, ans, 0, 3)
    return Q("dikkatli_sayma", d, txt, o, c, ex, g2s(g, " "))


def count_pairs(rng, d):
    """Yan yana (yatay) iki hedef çifti sayma ve 'her ikisi de'."""
    syms = rng.choice(CNT_SETS)[:3] if d == 4 else rng.choice(CNT_SETS)[:2]
    h, w = (5, 6) if d == 4 else (6, 7)
    g = rand_grid(rng, h, w, syms)
    t = rng.choice(syms)
    kind = rng.choice(["yatay", "ikili"]) if d == 5 else "yatay"
    if kind == "yatay":
        ans = sum(1 for r in g for i in range(w - 1) if r[i] == t and r[i + 1] == t)
        txt = "Izgarada yan yana (aynı satırda) duran %s %s çiftleri kaç tane? (Üç tane yan yana olursa 2 çift sayılır.)" % (t, t)
        ex = "Her satırda yan yana iki komşu kareye bakarız; ikisi de %s olan %d çift buluruz." % (t, ans)
    else:
        a, b = syms[0], syms[1]
        ans = sum(1 for i in range(h - 1) for j in range(w) if {g[i][j], g[i + 1][j]} == {a, b})
        txt = "Alt alta (aynı sütunda) komşu olan bir %s ile bir %s kaç farklı çift oluşturur?" % (a, b)
        ex = "Her sütunda alt alta komşu iki kareye bakarız; biri %s diğeri %s olan çiftler %d tane." % (a, b, ans)
    if ans < 1 or ans > 12:
        raise Retry
    o, c = num_opts(rng, ans, 0, 3)
    return Q("dikkatli_sayma", d, txt, o, c, ex, g2s(g, " "))


def count_both(rng, d):
    """Her ikisi de: renk ve şekil içeren simgeler."""
    circ = ["🔴", "🔵", "🟢"]
    sq = ["🟥", "🟦", "🟩"]
    h, w = {3: (4, 5), 4: (5, 5), 5: (5, 6)}[d]
    g = rand_grid(rng, h, w, circ + sq)
    col = rng.randrange(3)
    shape = rng.choice(["yuvarlak", "kare"])
    names = ["kırmızı", "mavi", "yeşil"]
    mode = rng.choice(["ve", "veya"])
    isc = lambda s: s in circ
    colof = lambda s: (circ + sq).index(s) % 3
    if mode == "ve":
        ans = sum(1 for r in g for s in r if colof(s) == col and isc(s) == (shape == "yuvarlak"))
        t = "Izgarada hem %s hem %s olan simge kaç tanedir?" % (names[col], shape)
        ex = "İki şartı birlikte sağlamalı: %s ve %s. Yalnızca %s simgesini sayarız: %d tane." % (names[col], shape, (circ if shape == "yuvarlak" else sq)[col], ans)
    else:
        ans = sum(1 for r in g for s in r if colof(s) == col or isc(s) == (shape == "yuvarlak"))
        t = "Izgarada %s olan ya da %s olan (en az birini sağlayan) simge kaç tanedir?" % (names[col], shape)
        ex = "Şartlardan en az birini sağlayanları sayarız. Hem %s hem %s olanı iki kez saymamaya dikkat ederiz. Toplam %d." % (names[col], shape, ans)
    if ans < 2:
        raise Retry
    o, c = num_opts(rng, ans, 0, 4)
    return Q("dikkatli_sayma", d, t, o, c, ex, g2s(g, " "))


# ---------------------------------------------------------------- UZAMSAL DÜŞÜNME
def pos_neighbor(rng, d):
    h, w = {3: (3, 4), 4: (4, 4), 5: (5, 5)}[d]
    items = rng.sample(POOL, h * w)
    g = [items[i * w:(i + 1) * w] for i in range(h)]
    steps = {3: 1, 4: 2, 5: 3}[d]
    for _ in range(100):
        r, c = rng.randrange(h), rng.randrange(w)
        cmds = []
        rr, cc = r, c
        ok = True
        for _s in range(steps):
            dr = rng.choice(DIRS4)
            k = rng.randint(1, 2)
            vr, vc = VEC4[dr]
            nr, nc = rr + vr * k, cc + vc * k
            if not (0 <= nr < h and 0 <= nc < w):
                ok = False
                break
            cmds.append((dr, k))
            rr, cc = nr, nc
        if ok and (rr, cc) != (r, c):
            break
    else:
        raise Retry
    ans = g[rr][cc]
    trace = []
    tr_, tc_ = r, c
    for dr, k in cmds:
        tr_ += VEC4[dr][0] * k
        tc_ += VEC4[dr][1] * k
        trace.append("%d kare %s → %s" % (k, DIRTR[dr], g[tr_][tc_]))
    others = [x for x in items if x != ans and x != g[r][c]]
    rng.shuffle(others)
    txt = "%s simgesinden başla. %s. Hangi simgeye ulaşırsın?" % (g[r][c], ", ".join("%d kare %s" % (k, DIRTR[dr]) for dr, k in cmds))
    return Q("uzamsal_dusunme", d, txt, shuf(rng, [ans] + others[:3]), ans,
             "Başlangıç %s. Adımları sırayla uygularız: %s. Sonunda %s simgesindeyiz." % (g[r][c], "; ".join(trace), ans), g2s(g, " "))


def pos_coord(rng, d):
    h, w = {2: (3, 3), 3: (4, 4), 4: (5, 5), 5: (6, 6)}[d]
    items = rng.sample(POOL, h * w)
    g = [items[i * w:(i + 1) * w] for i in range(h)]
    t = rng.choice(items)
    r, c = [(i, j) for i in range(h) for j in range(w) if g[i][j] == t][0]
    if d == 2:
        ar, ac = r + 1, c + 1
        txt, ex = "%s simgesi yukarıdan kaçıncı satırda, soldan kaçıncı sütundadır?" % t, "Yukarıdan %d. satır, soldan %d. sütun." % (ar, ac)
    elif d == 3 or rng.random() < 0.4:
        ar, ac = h - r, w - c
        txt, ex = "%s simgesi aşağıdan kaçıncı satırda, sağdan kaçıncı sütundadır?" % t, "Aşağıdan sayınca %d. satır, sağdan sayınca %d. sütun." % (ar, ac)
    else:
        ar, ac = r + 1, w - c
        txt, ex = "%s simgesi yukarıdan kaçıncı satırda, sağdan kaçıncı sütundadır?" % t, "Yukarıdan %d. satır, sağdan %d. sütun." % (ar, ac)
    cand = set()
    for dr, dc in [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1)]:
        if 1 <= ar + dr <= h and 1 <= ac + dc <= w:
            cand.add((ar + dr, ac + dc))
    if ar != ac:
        cand.add((ac, ar))
    cand.discard((ar, ac))
    cand = sorted(cand)
    rng.shuffle(cand)
    ops = [(ar, ac)] + cand[:3]
    if len(ops) < 4:
        raise Retry
    f = lambda p: "%d. satır, %d. sütun" % p
    return Q("uzamsal_dusunme", d, txt, shuf(rng, [f(p) for p in ops]), f((ar, ac)), ex + " Satır yataydır, sütun dikeydir.", g2s(g, " "))


def move_net(rng, d):
    """Ok dizisi: başlangıçtan son kareye göre konum."""
    n = {3: 5, 4: 7, 5: 9}[d]
    use8 = d == 5 and rng.random() < 0.5
    dirs = DIRS8 if use8 else DIRS4
    vec = VEC8 if use8 else VEC4
    seq = [rng.choice(dirs) for _ in range(n)]
    r = sum(vec[x][0] for x in seq)
    c = sum(vec[x][1] for x in seq)
    if (r, c) == (0, 0):
        raise Retry

    def fmt(r, c):
        parts = []
        if c:
            parts.append("%d %s" % (abs(c), "sağ" if c > 0 else "sol"))
        if r:
            parts.append("%d %s" % (abs(r), "aşağı" if r > 0 else "yukarı"))
        return ", ".join(parts)
    ans = fmt(r, c)
    cand = {fmt(-r, c), fmt(r, -c), fmt(c, r), fmt(r + 1, c), fmt(r, c + 1), fmt(r - 1, c), fmt(r, c - 1)}
    cand.discard(ans)
    cand.discard("")
    cand = sorted(cand)
    rng.shuffle(cand)
    ex = "Her ok bir kare ilerletir. " + ("Çapraz ok hem satırı hem sütunu bir değiştirir. " if use8 else "") + \
         "Sağ-sol toplamı: %d, yukarı-aşağı toplamı: %d. Yani %s." % (c, r, ans)
    return Q("uzamsal_dusunme", d, "Bir kare üzerinde başlıyorsun ve oklar boyunca birer kare ilerliyorsun: %s. Başladığın kareye göre nerede olursun?" % "".join(seq),
             shuf(rng, [ans] + cand[:3]), ans, ex, None)


def turtle(rng, d):
    """Dönüşler ve adımlar: yön / konum."""
    face = rng.choice(DIRS4)
    n = {3: 3, 4: 4, 5: 5}[d]
    cmds = []
    f = DIRS4.index(face)
    x = y = 0  # x: sağ, y: aşağı
    text_parts = []
    for i in range(n):
        turn = rng.choice(["sağa dön", "sola dön", "arkana dön"]) if i else rng.choice(["sağa dön", "sola dön"])
        f = (f + {"sağa dön": 1, "sola dön": 3, "arkana dön": 2}[turn]) % 4
        k = rng.randint(1, 3)
        vr, vc = VEC4[DIRS4[f]]
        y += vr * k
        x += vc * k
        text_parts.append("%s, %d adım git" % (turn, k))
    final = DIRS4[f]
    mode = rng.choice(["yon", "konum"]) if d >= 4 else "yon"
    start = "Bir tavşan %s yönüne (ekranda %s) bakıyor. Sağa dön ve sola dön, tavşanın kendi sağı ve solu demektir. " % (DIRTR[face], face)
    if mode == "yon":
        txt = start + "Sırayla: " + "; ".join(text_parts) + ". Tavşan şimdi hangi yöne bakıyor?"
        ans = final
        opts = DIRS4[:]
        ex = "Her dönüşü sırayla uygularız (sağa dön = saat yönünde çeyrek tur). Adım sayısı yönü değiştirmez. Sonunda %s." % final
        return Q("uzamsal_dusunme", d, txt, shuf(rng, opts), ans, ex, None)
    if (x, y) == (0, 0):
        raise Retry

    def fmt(x, y):
        p = []
        if x:
            p.append("%d %s" % (abs(x), "sağ" if x > 0 else "sol"))
        if y:
            p.append("%d %s" % (abs(y), "aşağı" if y > 0 else "yukarı"))
        return ", ".join(p)
    ans = fmt(x, y)
    cand = {fmt(-x, y), fmt(x, -y), fmt(y, x), fmt(-x, -y), fmt(x + 1, y)}
    cand.discard(ans)
    cand.discard("")
    cand = sorted(cand)
    rng.shuffle(cand)
    txt = start + "Sırayla: " + "; ".join(text_parts) + ". Tavşan başladığı yere göre nerededir? (Ekrandaki yönler: yukarı, aşağı, sağ, sol.)"
    ex = "Dönüşleri ve adımları sırayla izleriz; sağa giden adımları ve sola giden adımları toplayıp çıkarırız, aşağı-yukarı için de aynısını yaparız: %s." % ans
    return Q("uzamsal_dusunme", d, txt, shuf(rng, [ans] + cand[:3]), ans, ex, None)


def map_path(rng, d):
    h, w = {3: (4, 5), 4: (5, 6), 5: (6, 7)}[d]
    for _ in range(300):
        dens = {3: 0.2, 4: 0.28, 5: 0.34}[d]
        g = [["⬜" if rng.random() > dens else "⬛" for _ in range(w)] for _ in range(h)]
        s = (rng.randrange(h), 0)
        e = (rng.randrange(h), w - 1)
        if s == e:
            continue
        g[s[0]][s[1]] = "🐱"
        g[e[0]][e[1]] = "🏠"
        dist = {s: 0}
        dq = deque([s])
        while dq:
            cur = dq.popleft()
            for v in VEC4.values():
                nx = (cur[0] + v[0], cur[1] + v[1])
                if 0 <= nx[0] < h and 0 <= nx[1] < w and g[nx[0]][nx[1]] != "⬛" and nx not in dist:
                    dist[nx] = dist[cur] + 1
                    dq.append(nx)
        manh = abs(s[0] - e[0]) + (w - 1)
        if e in dist and dist[e] >= manh + {3: 0, 4: 2, 5: 4}[d]:
            n = dist[e]
            o, c = num_opts(rng, n, 1, 3)
            return Q("uzamsal_dusunme", d,
                     "🐱 kedi 🏠 eve gitmek istiyor. ⬛ engeldir, geçilemez. Kedi yalnızca yukarı, aşağı, sağa, sola birer kare gidebilir. En az kaç adımda eve varır?",
                     o, c, "Kediden başlayıp kare kare ilerleriz; ⬛ engellerin etrafından dolaşırız. Düz yol engellerle kapalıysa yol uzar. En kısa yol %d adımdır." % n, g2s(g))
    raise Retry


def facing_concept(rng, d):
    """Sağ-sol karışıklığı: karşındaki kişi, el, harita yönleri."""
    k = rng.randint(0, 3)
    if k == 0:
        who = rng.choice(["Karşındaki çocuk", "Karşındaki öğretmen", "Karşındaki kız", "Karşındaki ağabey"])
        side = rng.choice(["sağ", "sol"])
        ans = "sol" if side == "sağ" else "sağ"
        txt = "%s sana doğru, yüzüne bakarak duruyor ve kendi %s elini kaldırıyor. Bu el senin gözünden hangi tarafta görünür?" % (who, side)
        ex = "Karşılıklı durunca sağ ve sol yer değiştirir. Onun %s eli, senin gözünden %s tarafta görünür." % (side, ans)
        return Q("uzamsal_dusunme", d, txt, shuf(rng, ["sağ", "sol", "yukarı", "aşağı"]), ans, ex, None)
    if k == 1:
        a, b, c = rng.sample(POOL[:24], 3)
        order = [a, b, c]
        rng.shuffle(order)
        # sıra soldan sağa: order. Sorular: "sağdan ilk" vs.
        q = rng.choice([0, 1, 2])
        side = rng.choice(["soldan", "sağdan"])
        ans = order[q] if side == "soldan" else order[2 - q]
        txt = "Sıra, ekranda soldan sağa şöyle: %s. %s sayınca %d. simge hangisidir?" % (" ".join(order), side.capitalize(), q + 1)
        ex = "%s saymaya başlarız. Sıra: %s. %d. simge %s." % (side.capitalize(), " ".join(order if side == "soldan" else order[::-1]), q + 1, ans)
        o = shuf(rng, order + [x for x in POOL if x not in order][:1])
        return Q("uzamsal_dusunme", d, txt, o, ans, ex, None)
    if k == 2:
        face = rng.choice(DIRS4)
        f = DIRS4.index(face)
        t = rng.choice(["sağına", "soluna"])
        ans = DIRS4[(f + (1 if t == "sağına" else 3)) % 4]
        ex = "Kuş %s bakıyor. Sağı, saat yönünde çeyrek tur ilerisidir; solu ise saat yönünün tersindedir. Cevap %s." % (face, ans)
        return Q("uzamsal_dusunme", d, "Bir kuş %s yönüne (ekranda %s) bakıyor. Kuşun kendi %s ekranda hangi yönde kalır?" % (DIRTR[face], face, "sağ yanı" if t == "sağına" else "sol yanı"),
                 shuf(rng, DIRS4), ans, ex, None)
    # k==3 : iki yön
    a = rng.choice(DIRS4)
    f = DIRS4.index(a)
    turns = [rng.choice([1, 3]) for _ in range(2)]
    nf = (f + sum(turns)) % 4
    nm = {1: "sağa", 3: "sola"}
    ans = DIRS4[nf]
    ex = "Önce %s dön, sonra %s dön; yönler sırayla değişir. Sonuç: %s." % (nm[turns[0]], nm[turns[1]], ans)
    return Q("uzamsal_dusunme", d, "Robot %s yönüne bakıyor. Önce %s, sonra %s dönüyor (her biri çeyrek tur). Robot şimdi hangi yöne bakıyor?" % (DIRTR[a], nm[turns[0]], nm[turns[1]]),
             shuf(rng, DIRS4), ans, ex, a)


# ---------------------------------------------------------------- PARÇA - BÜTÜN
def components(rng, d):
    h, w = {3: (4, 4), 4: (5, 5), 5: (6, 6)}[d]
    p = {3: 0.4, 4: 0.42, 5: 0.45}[d]
    g = [["🟦" if rng.random() < p else "⬜" for _ in range(w)] for _ in range(h)]
    seen = set()
    n = 0
    for i in range(h):
        for j in range(w):
            if g[i][j] == "🟦" and (i, j) not in seen:
                n += 1
                st = [(i, j)]
                seen.add((i, j))
                while st:
                    a, b = st.pop()
                    for v in VEC4.values():
                        x, y = a + v[0], b + v[1]
                        if 0 <= x < h and 0 <= y < w and g[x][y] == "🟦" and (x, y) not in seen:
                            seen.add((x, y))
                            st.append((x, y))
    if n < 2 or n > 8:
        raise Retry
    o, c = num_opts(rng, n, 1, 3)
    return Q("parca_butun", d, "Mavi kareler yan yana ya da alt alta değerse aynı parçayı oluşturur (köşe teması sayılmaz). Şekil kaç ayrı parçadan oluşur?",
             o, c, "Her mavi grubu kenarlarından birbirine bağlı kareleri tek parça sayarak buluruz. Köşegen komşuluk bağlamaz. Toplam %d parça var." % n, g2s(g))


def cubes(rng, d):
    h, w = {3: (2, 3), 4: (3, 3), 5: (3, 4)}[d]
    mx = {3: 3, 4: 4, 5: 4}[d]
    g = [[rng.randint(0, mx) for _ in range(w)] for _ in range(h)]
    hs = "\n".join(" ".join(str(x) for x in r) for r in g)
    flat = [x for r in g for x in r]
    kind = rng.choice(["toplam", "gorunen", "esitle"]) if d == 5 else rng.choice(["toplam", "gorunen"]) if d == 4 else "toplam"
    if kind == "toplam":
        ans = sum(flat)
        t = "Küpler üst üste yığılmış. Her sayı, o yığındaki küp sayısını gösterir (0 = küp yok). Toplam kaç küp var?"
        ex = "Sayıları toplarız: " + " + ".join(str(x) for x in flat if x) + " = %d." % ans
    elif kind == "gorunen":
        ans = max(max(r) for r in g) if False else sum(max(g[i][j] for i in range(h)) for j in range(w))
        t = "Küp yığınlarına önden bakıyoruz (şeklin alt kenarından). Önden bakınca her sütunda yalnızca en yüksek yığın görünür. Önden bakınca toplam kaç küp karesi görünür? (0 = o yerde küp yok.)"
        ex = "Her sütundaki en büyük sayıyı alırız: " + ", ".join(str(max(g[i][j] for i in range(h))) for j in range(w)) + ". Toplam %d." % ans
    else:
        m = max(flat)
        ans = sum(m - x for x in flat)
        t = "Bütün yığınları en yüksek yığınla aynı yüksekliğe getirmek için kaç küp daha gerekir? (Sayılar yığınlardaki küp sayısıdır.)"
        ex = "En yüksek yığın %d küp. Her yığın için eksik küp: %s. Toplam %d." % (m, ", ".join(str(m - x) for x in flat), ans)
    if ans < 3:
        raise Retry
    o, c = num_opts(rng, ans, 1, 3)
    return Q("parca_butun", d, t, o, c, ex, "Üstten bakış:\n" + hs)


def paper_cuts(rng, d):
    k = rng.randint(0, 3)
    if k == 0:
        a, b = rng.randint(1, 3), rng.randint(1, 3)
        h = a + 1
        w = b + 1
        ans = h * w
        txt = "Bir dikdörtgen kâğıdı %d yatay çizgi ve %d dikey çizgi boyunca kesiyoruz (çizgiler kâğıdı baştan başa geçiyor). Kaç parça olur?" % (a, b)
        ex = "%d yatay kesik kâğıdı %d satıra, %d dikey kesik %d sütuna böler. %d × %d = %d parça." % (a, h, b, w, h, w, ans)
    elif k == 1:
        n = rng.randint(2, 4)
        ans = 2 ** n
        txt = "Bir kâğıdı ortadan ikiye kesiyoruz, parçaları üst üste koyup tekrar ortadan kesiyoruz. Bunu toplam %d kez yaparsak kaç parça elde ederiz?" % n
        ex = "Her kesimde parça sayısı iki katına çıkar: " + " → ".join(str(2 ** i) for i in range(0, n + 1)) + ". Son hâl %d parça." % ans
    elif k == 2:
        f = rng.randint(2, 3)
        holes = rng.randint(1, 2)
        ans = holes * 2 ** f
        txt = "Bir kâğıt ortadan %d kez katlanıyor (her katlamada üst üste ikiye). Katlı kâğıda %d delik açılıyor. Kâğıt açılınca kaç delik olur?" % (f, holes)
        ex = "%d katlama sonunda 2 üzeri %d = %d kat oluşur. Her kat delinir; %d × %d = %d delik." % (f, f, 2 ** f, holes, 2 ** f, ans)
    else:
        a = rng.randint(2, 4)
        ans = a + 1
        txt = "Bir şeridi %d yerinden kesiyoruz (kesikler şeridi baştan başa ayırıyor). Kaç parça olur?" % a
        ex = "Her kesik bir parça ekler: ilk parça + %d kesik = %d parça." % (a, ans)
    o, c = num_opts(rng, ans, 1, 3)
    return Q("parca_butun", d, txt, o, c, ex, None)


def count_squares(rng, d):
    n = rng.choice([2, 3]) if d == 4 else rng.choice([4, 5])
    g = [["🟦"] * n for _ in range(n)]
    ans = sum(i * i for i in range(1, n + 1))
    o, c = num_opts(rng, ans, 1, 4)
    return Q("parca_butun", d, "Şekilde %d × %d kare ızgara var. Büyük küçük bütün kareleri (1×1, 2×2, ... gibi) saysak toplam kaç kare görürüz?" % (n, n),
             o, c, "1×1 kareler: %d. " % (n * n) + " ".join("%d×%d kareler: %d." % (s, s, (n - s + 1) ** 2) for s in range(2, n + 1)) + " Toplam %d." % ans, g2s(g))


SHAPES = {"yatay": [(0, 0), (0, 1)], "dikey": [(0, 0), (1, 0)], "tek": [(0, 0)], "l": [(0, 0), (1, 0), (1, 1)],
          "yatay3": [(0, 0), (0, 1), (0, 2)], "dikey3": [(0, 0), (1, 0), (2, 0)], "kare": [(0, 0), (0, 1), (1, 0), (1, 1)]}
SHAPE_TR = {"yatay": "yan yana 2 kare", "dikey": "alt alta 2 kare", "tek": "1 kare", "l": "L şeklinde 3 kare",
            "yatay3": "yan yana 3 kare", "dikey3": "alt alta 3 kare", "kare": "2×2 kare (4 kare)"}


def missing_piece(rng, d):
    names = ["yatay", "dikey", "l", "yatay3", "dikey3", "kare"] if d >= 4 else ["yatay", "dikey", "l", "yatay3", "dikey3"]
    nm = rng.choice(names)
    cells = SHAPES[nm]
    h, w = (4, 4) if d <= 3 else (4, 5)
    r0 = rng.randint(0, h - 1 - max(a for a, b in cells))
    c0 = rng.randint(0, w - 1 - max(b for a, b in cells))
    g = [["🟦"] * w for _ in range(h)]
    for a, b in cells:
        g[r0 + a][c0 + b] = "❓"
    opts = {SHAPE_TR[nm]}
    pool = [SHAPE_TR[x] for x in names if x != nm]
    rng.shuffle(pool)
    opts = [SHAPE_TR[nm]] + pool[:3]
    if d >= 4:
        # çeldirici: aynı kare sayısı ama farklı şekil olabilir; kare sayısı eşit olanları öne al
        same = [SHAPE_TR[x] for x in names if x != nm and len(SHAPES[x]) == len(cells)]
        rest = [p for p in pool if p not in same]
        opts = [SHAPE_TR[nm]] + (same + rest)[:3]
    return Q("parca_butun", d, "Mavi şeklin ❓ ile gösterilen kısmı boş. Boşluğu tam dolduran parça hangisidir?", shuf(rng, opts), SHAPE_TR[nm],
             "Boş kareleri sayarız: %d kare. Boşluğun biçimine bakarız: %s. Parça bu biçimde olmalı." % (len(cells), SHAPE_TR[nm]), g2s(g))


def piece_combine(rng, d):
    """Parçalardan bütün: iki parçanın kare sayısı toplamı, fazlalık."""
    a = rng.randint(2, 6)
    b = rng.randint(2, 6)
    c_ = rng.randint(2, 5)
    ans = a + b + c_
    pa = "🟥" * a
    pb = "🟦" * b
    pc = "🟩" * c_
    o, c = num_opts(rng, ans, 3, 3)
    return Q("parca_butun", d, "Üç parça yan yana birleştirilirse bütün şekil kaç kareden oluşur?", o, c,
             "Parçaları ayrı ayrı sayarız: %d, %d ve %d kare. Toplam %d + %d + %d = %d." % (a, b, c_, a, b, c_, ans), "%s\n%s\n%s" % (pa, pb, pc))


# ---------------------------------------------------------------- SİMETRİ / AYNA
def fliplr(g):
    return [r[::-1] for r in g]


def flipud(g):
    return g[::-1]


def rot180(g):
    return [r[::-1] for r in g[::-1]]


def mirror_choice(rng, d):
    h, w = {3: (3, 3), 4: (4, 4), 5: (4, 5)}[d]
    cols = rng.sample(COLORS, 2 if d <= 4 else 3)
    g = [[rng.choice(["⬜", "⬜"] + cols) for _ in range(w)] for _ in range(h)]
    horiz = rng.random() < 0.5
    if horiz:
        correct = fliplr(g)
        t = "Dikey ayna şeklin sağ kenarına konuldu. Aynadaki görüntü (sağ-sol çevrilmiş hâli) hangisidir?"
        wr = [g, flipud(g), rot180(g)]
        ex = "Dikey aynada sağ ile sol yer değiştirir; her satır tersten okunur, satırların sırası değişmez."
    else:
        correct = flipud(g)
        t = "Yatay ayna şeklin alt kenarına konuldu. Aynadaki görüntü (alt-üst çevrilmiş hâli) hangisidir?"
        wr = [g, fliplr(g), rot180(g)]
        ex = "Yatay aynada alt ile üst yer değiştirir; satırların sırası tersine döner, her satır olduğu gibi kalır."
    # bir hücresi değişik çeldirici
    mod = [r[:] for r in correct]
    i, j = rng.randrange(h), rng.randrange(w)
    mod[i][j] = rng.choice([x for x in ["⬜"] + cols if x != mod[i][j]])
    wr.append(mod)
    uniq = []
    seen = {g2s(correct)}
    for x in wr:
        s = g2s(x)
        if s not in seen:
            seen.add(s)
            uniq.append(x)
    if len(uniq) < 3 or len({c for r in g for c in r}) < 3:
        raise Retry
    blk, ops, corr = lettered(rng, "", correct, uniq[:3])
    return Q("simetri_ayna", d, t, ops, corr, ex + " Doğru cevap %s." % corr, "ŞEKİL:\n" + g2s(g) + "\n\nSEÇENEKLER\n" + blk)


def sym_complete(rng, d):
    m = {3: 2, 4: 3, 5: 3}[d]
    h = {3: 3, 4: 4, 5: 4}[d]
    cols = rng.sample(COLORS, 3)
    pal = ["⬜", cols[0], cols[1], cols[2]] if d == 5 else ["⬜", cols[0], cols[1]]
    left = [[rng.choice(pal) for _ in range(m)] for _ in range(h)]
    right = [r[::-1] for r in left]
    full = [l + r for l, r in zip(left, right)]
    vertical = rng.random() < 0.6
    if not vertical:
        # yatay eksen
        top = [[rng.choice(pal) for _ in range(m + 1)] for _ in range(h // 2 + 1)]
        full = top + top[::-1]
        W = len(top[0])
    k = 1 if d <= 4 else 2
    cells = [(i, j) for i in range(len(full)) for j in range(len(full[0])) if (j >= len(full[0]) // 2 if vertical else i >= len(full) // 2)]
    chosen = rng.sample(cells, k)
    show = [r[:] for r in full]
    for i, j in chosen:
        show[i][j] = "❓"
    if k == 1:
        i, j = chosen[0]
        ans = full[i][j]
        t = "Şekil %s eksene göre simetrik. ❓ olan kare hangi renk olmalıdır? (⬜ boş demektir.)" % ("ortadaki dikey" if vertical else "ortadaki yatay")
        ex = "Simetri çizgisine aynı uzaklıktaki kare aynı renk olmalı. ❓'in karşı tarafındaki kare %s, bu yüzden cevap %s." % (ans, ans)
        opts = [x for x in ["⬜"] + cols if True][:4]
        if ans not in opts:
            opts[-1] = ans
        txt = t
    else:
        tgt = rng.choice(cols[:2])
        ans_n = sum(1 for i, j in chosen if full[i][j] == tgt)
        ans = str(ans_n)
        txt = "Şekil %s eksene göre simetrik. Şekildeki 2 ❓ karenin kaçı %s olmalıdır?" % ("ortadaki dikey" if vertical else "ortadaki yatay", tgt)
        ex = "Her ❓ karenin simetri çizgisindeki karşılığına bakarız: " + ", ".join(full[i][j] for i, j in chosen) + ". Bunlardan %d tanesi %s." % (ans_n, tgt)
        opts = ["0", "1", "2", "3"]
    if vertical:
        vis = g2s([r[:len(r) // 2] + ["┃"] + r[len(r) // 2:] for r in show])
    else:
        mid = len(show) // 2
        w = len(show[0])
        vis = g2s(show[:mid]) + "\n" + "➖" * w + "\n" + g2s(show[mid:])
    return Q("simetri_ayna", d, txt, opts, ans, ex, vis)


def sym_lines(rng, d):
    n = rng.choice([3, 4, 5]) if d >= 4 else rng.choice([3, 4])
    h = w = n
    cols = rng.sample(COLORS, 2)
    ops_all = [lambda r, c: (r, w - 1 - c), lambda r, c: (h - 1 - r, c), lambda r, c: (c, r), lambda r, c: (w - 1 - c, h - 1 - r)]
    sel = rng.sample(range(4), rng.choice([0, 1, 1, 2, 2, 3]) if d == 5 else rng.choice([1, 1, 2]))
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for r in range(h):
        for c in range(w):
            for s in sel:
                a, b = find((r, c)), find(ops_all[s](r, c))
                parent[a] = b
    color = {}
    g = [[None] * w for _ in range(h)]
    for r in range(h):
        for c in range(w):
            root = find((r, c))
            if root not in color:
                color[root] = rng.choice(["⬜", "⬜"] + cols)
            g[r][c] = color[root]

    def sym(op):
        return all(g[r][c] == g[op(r, c)[0]][op(r, c)[1]] for r in range(h) for c in range(w))
    cnt = sum(1 for op in ops_all[:4] if sym(op))
    if len({x for r in g for x in r}) < 2:
        raise Retry
    kinds = ["Yatay, dikey ve iki çapraz doğru"]
    pool_ = [x for x in range(0, 5) if x != cnt]
    rng.shuffle(pool_)
    o, c = [str(cnt)] + [str(x) for x in pool_[:3]], str(cnt)
    names = []
    if sym(ops_all[0]):
        names.append("dikey çizgi")
    if sym(ops_all[1]):
        names.append("yatay çizgi")
    if sym(ops_all[2]) :
        names.append("çapraz (↘ yönlü) çizgi")
    if sym(ops_all[3]):
        names.append("çapraz (↗ yönlü) çizgi")
    ex = "Şekli sırayla dikey, yatay ve iki çapraz çizgiden katlayıp deneriz. Üst üste oturan çizgiler: " + (", ".join(names) if names else "hiçbiri") + ". Toplam %d." % cnt
    return Q("simetri_ayna", d, "Bu karenin kaç tane simetri çizgisi (katlayınca iki yarının tam üst üste oturduğu çizgi) vardır? Yatay, dikey ve iki çapraz çizgiyi dene.",
             o, c, ex, g2s(g))


def mirror_cell(rng, d):
    h, w = {2: (3, 4), 3: (4, 5), 4: (5, 6), 5: (6, 7)}[d]
    g = [["⬜"] * w for _ in range(h)]
    item = rng.choice(["🐱", "🍎", "⭐", "🔴"])
    r, c = rng.randrange(h), rng.randrange(w)
    if w % 2 == 1 and c == w // 2:
        raise Retry
    g[r][c] = item
    vertical = rng.random() < 0.5
    if vertical:
        nr, nc = r, w - 1 - c
        txt = "Izgaranın sağ yanına dikey bir ayna konulmuş. Aynadaki ızgarada (yukarıdan ve soldan sayarak) %s nerede görünür?" % item
        # sağ tarafta ayna görüntüsü: sütun w-1-c soldan
        ans = (nr + 1, nc + 1)
        ex = "Dikey aynada sağ-sol yer değiştirir. %d. sütun, soldan sayılınca %d. sütuna gider; satır aynı kalır." % (c + 1, nc + 1)
    else:
        nr, nc = h - 1 - r, c
        txt = "Izgaranın altına yatay bir ayna konulmuş. Aynadaki ızgarada (yukarıdan ve soldan sayarak) %s nerede görünür?" % item
        ans = (nr + 1, nc + 1)
        ex = "Yatay aynada alt-üst yer değiştirir. %d. satır, yukarıdan sayılınca %d. satıra gider; sütun aynı kalır." % (r + 1, nr + 1)
    cand = {(r + 1, c + 1), (h - r, w - c), (h - r, c + 1), (r + 1, w - c)}
    cand.discard(ans)
    cand = sorted(cand)
    if len(cand) < 3:
        raise Retry
    rng.shuffle(cand)
    f = lambda p: "%d. satır, %d. sütun" % p
    return Q("simetri_ayna", d, txt, shuf(rng, [f(ans)] + [f(x) for x in cand[:3]]), f(ans), ex, g2s(g))


# ---------------------------------------------------------------- DÖNME ÖRÜNTÜSÜ
def arrow_rot(rng, d):
    use8 = d >= 3
    ring = DIRS8 if use8 else DIRS4
    n = len(ring)
    step_deg = 45 if use8 else 90
    i = rng.randrange(n)
    if d == 2:
        k, cw = rng.randint(1, 3), rng.choice([True, False])
        deg = 90 * k
        amount = [("90°", 1), ("180°", 2), ("270°", 3)][k - 1][0]
        j = (i + (k if cw else -k) * (1 if not use8 else 2)) % n
        ans = ring[j]
        txt = "%s oku %s döndürülürse hangi yönü gösterir?" % (ring[i], "saat yönünde %s" % amount if cw else "saat yönünün tersine %s" % amount)
        ex = "Her 90° bir çeyrek turdur. Saat yönü sırası: ⬆️ → ➡️ → ⬇️ → ⬅️ (tersine gidersek bu sıra geriye okunur). %d çeyrek tur %s ok %s olur." % (k, "ileri giderek" if cw else "geri giderek", ans)
        return Q("donme_oruntusu", d, txt, shuf(rng, DIRS4), ans, ex, ring[i])
    degs = [45, 90, 135, 180, 225, 270] if d == 3 else [45, 90, 135, 180, 225, 270, 315]
    deg = rng.choice(degs)
    cw = rng.choice([True, False])
    if d >= 5:
        deg2 = rng.choice([45, 90, 135, 180])
        cw2 = rng.choice([True, False])
        tot = (deg if cw else -deg) + (deg2 if cw2 else -deg2)
        j = (i + tot // 45) % 8
        if j == i:
            raise Retry
        ans = ring[j]
        txt = "%s oku önce %s, sonra %s döndürülüyor. Son hâlde hangi yönü gösterir?" % (
            ring[i], "saat yönünde %d°" % deg if cw else "saat yönünün tersine %d°" % deg,
            "saat yönünde %d°" % deg2 if cw2 else "saat yönünün tersine %d°" % deg2)
        ex = "Her 45° ok halkasında bir adımdır (⬆️ ↗️ ➡️ ↘️ ⬇️ ↙️ ⬅️ ↖️). İki dönüşün net sonucu: %s %d° yani %d adım %s. Sonuç %s." % ("saat yönünde" if tot > 0 else "saat yönünün tersine", abs(tot), abs(tot) // 45, "ileri" if tot > 0 else "geri", ans)
        return Q("donme_oruntusu", d, txt, shuf(rng, [ans] + [x for x in DIRS8 if x != ans and x != ring[i]][:3]) if False else shuf(rng, rng.sample([x for x in DIRS8 if x != ans], 3) + [ans]), ans, ex, ring[i])
    j = (i + (deg // 45 if cw else -deg // 45)) % 8
    ans = ring[j]
    txt = "%s oku %s döndürülürse hangi yönü gösterir?" % (ring[i], "saat yönünde %d°" % deg if cw else "saat yönünün tersine %d°" % deg)
    ex = "45° döndürmek ok halkasında 1 adım ilerlemektir. Halka: ⬆️ ↗️ ➡️ ↘️ ⬇️ ↙️ ⬅️ ↖️. %d° = %d adım %s. Sonuç %s." % (deg, deg // 45, "ileri" if cw else "geri", ans)
    wrong = [x for x in DIRS8 if x != ans]
    return Q("donme_oruntusu", d, txt, shuf(rng, rng.sample(wrong, 3) + [ans]), ans, ex, ring[i])


def rot_seq(rng, d):
    use8 = d >= 4 or rng.random() < 0.3
    ring = DIRS8 if use8 else DIRS4
    n = len(ring)
    sz = 45 if use8 else 90
    step = rng.choice([1, 2, 3, -1, -2, -3] if use8 else [1, -1, 2]) 
    start = rng.randrange(n)
    ln = 6 if d >= 4 else 5
    seq = [ring[(start + step * k) % n] for k in range(ln)]
    hid = ln - 1 if d <= 3 else rng.choice([ln - 1, ln - 2, 2])
    ans = seq[hid]
    show = seq[:]
    show[hid] = "❓"
    if len(set(seq)) < 3:
        raise Retry
    deg = abs(step) * (45 if use8 else 90)
    dirn = "saat yönünde" if step > 0 else "saat yönünün tersine"
    ex = "Her adımda ok %s %d° dönüyor. Birinci okla ikinci okun farkına bakarız ve aynı dönüşü ❓'e uygularız. ❓ yerinde %s olmalı." % (dirn, deg, ans)
    wrong = [x for x in ring if x != ans]
    return Q("donme_oruntusu", d, "Oklar belli bir kurala göre dönüyor. ❓ yerine hangi ok gelmelidir?", shuf(rng, rng.sample(wrong, 3) + [ans]), ans, ex, " ".join(show))


def rot_count(rng, d):
    kind = rng.choice(["gel", "bas"]) 
    sz = rng.choice([45, 90, 135, 180, 225, 270]) if d >= 4 else rng.choice([45, 90, 180])
    if d == 5:
        sz = rng.choice([45, 90, 135, 225, 270])
    ring = DIRS8
    i = rng.randrange(8)
    steps = sz // 45
    if kind == "bas":
        k = 0
        pos = i
        while True:
            pos = (pos + steps) % 8
            k += 1
            if pos == i:
                break
        txt = "%s oku her adımda saat yönünde %d° dönüyor. Ok en az kaç adım sonra yeniden %s yönünü gösterir?" % (ring[i], sz, ring[i])
        ex = "Bir tam tur 360°. Adım adım dönelim: her seferinde halkada %d yer ilerleyip ilk yöne yeniden ulaşmayı bekleriz. %d adım sonra ilk yöne döneriz." % (steps, k)
        ans = k
    else:
        tgt = rng.randrange(8)
        if tgt == i:
            raise Retry
        k = 0
        pos = i
        while pos != tgt and k < 20:
            pos = (pos + steps) % 8
            k += 1
        if pos != tgt:
            raise Retry
        txt = "%s oku her adımda saat yönünde %d° dönüyor. %s yönünü ilk kez kaçıncı adımda gösterir?" % (ring[i], sz, ring[tgt])
        ex = "Her adımda halkada %d yer ilerleriz: " % steps + " → ".join(ring[(i + steps * t) % 8] for t in range(k + 1)) + ". Hedefe %d. adımda ulaştık." % k
        ans = k
    o, c = num_opts(rng, ans, 1, 3)
    return Q("donme_oruntusu", d, txt, o, c, ex, None)


# ---------------------------------------------------------------- SINIFLAMA / ÖRÜNTÜ
CATS = {"meyve": ["🍎", "🍌", "🍇", "🍓", "🍊", "🍉", "🍒", "🍍"],
        "hayvan": ["🐱", "🐶", "🐰", "🐸", "🐼", "🦁", "🐵", "🐧"],
        "taşıt": ["🚗", "🚌", "🚲", "🚂", "🚀", "⛵", "🚁", "🚜"],
        "eşya": ["⚽", "🎈", "🎁", "📚", "🔑", "🎨", "🎸", "🧸"]}


def classify_odd(rng, d):
    a, b = rng.sample(list(CATS), 2)
    n = {2: 4, 3: 5, 4: 6}[d] if d <= 4 else 7
    main = rng.sample(CATS[a], n)
    odd = rng.choice(CATS[b])
    row = main + [odd]
    rng.shuffle(row)
    return Q("sekil_siniflama", d, "Bir simge diğerlerinden ayrı gruptadır. Hangisidir?", shuf(rng, rng.sample([x for x in row if x != odd], 3) + [odd]), odd,
             "Simgeleri gruplarına ayırırız: %d tanesi %s grubundan, yalnızca %s %s grubundan." % (n, a, odd, b), " ".join(row))


def classify_count(rng, d):
    a, b = rng.sample(list(CATS), 2)
    na, nb = rng.randint(2, 6), rng.randint(2, 6)
    row = rng.sample(CATS[a], 1) * 0 + [rng.choice(CATS[a]) for _ in range(na)] + [rng.choice(CATS[b]) for _ in range(nb)]
    rng.shuffle(row)
    if d == 3:
        q, ans = a, na
        t = "Kaç tanesi %s grubundandır? (Meyve, hayvan, taşıt, eşya gruplarına göre düşün.)" % a
        ex = "Her simgenin hangi gruptan olduğuna bakarız; %s grubundan %d tane var." % (a, na)
    elif d == 4:
        ans = abs(na - nb)
        if ans == 0:
            raise Retry
        t = "%s grubundaki simgeler, %s grubundakilerden kaç tane fazladır?" % tuple(x.capitalize() for x in ((a, b) if na > nb else (b, a))[:1]) + "" if False else "%s grubundaki simgeler, %s grubundakilerden kaç tane fazladır?" % ((a.capitalize(), b) if na > nb else (b.capitalize(), a))
        ex = "%s grubundan %d, %s grubundan %d simge var. Fark %d." % (a.capitalize(), na, b, nb, ans)
    else:
        ans = na + nb
        c = rng.choice([x for x in CATS if x not in (a, b)])
        row += [rng.choice(CATS[c]) for _ in range(rng.randint(2, 4))]
        rng.shuffle(row)
        ans = sum(1 for x in row if x in CATS[a] or x in CATS[b])
        t = "%s ve %s gruplarından olan simgeler toplam kaç tanedir? (Başka gruptakiler sayılmaz.)" % (a.capitalize(), b)
        ex = "Her simge için grubunu belirleriz ve yalnızca %s ile %s gruplarındakileri sayarız: %d." % (a, b, ans)
    o, c = num_opts(rng, ans, 0, 3)
    return Q("sekil_siniflama", d, t, o, c, ex, " ".join(row))


def shape_class(rng, d):
    circ = ["🔴", "🔵", "🟢", "🟡"]
    sq = ["🟥", "🟦", "🟩", "🟨"]
    n = rng.randint(7, 11)
    row = [rng.choice(circ + sq) for _ in range(n)]
    cn = sum(1 for x in row if x in circ)
    sn = n - cn
    red = sum(1 for x in row if x in ("🔴", "🟥"))
    kind = rng.choice(["yuv", "kare", "kirmizi", "yuvfark"])
    if kind == "yuv":
        ans, t = cn, "Kaç tane yuvarlak simge var?"
    elif kind == "kare":
        ans, t = sn, "Kaç tane kare simge var?"
    elif kind == "kirmizi":
        ans, t = red, "Kırmızı olan simgeler (yuvarlak ya da kare) toplam kaç tanedir?"
    else:
        ans, t = abs(cn - sn), "Yuvarlak ve kare sayıları arasındaki fark kaçtır?"
    if ans < 1:
        raise Retry
    o, c = num_opts(rng, ans, 0, 3)
    return Q("sekil_siniflama", d, t, o, c, "Önce simgeleri şekline (yuvarlak/kare) ve rengine göre ayırırız. Yuvarlak: %d, kare: %d, kırmızı: %d. Sorulan değer %d." % (cn, sn, red, ans), " ".join(row))


def matrix_latin(rng, d):
    syms = rng.sample(POOL, 3)
    base = [[syms[(i + j) % 3] for j in range(3)] for i in range(3)]
    perm = [0, 1, 2]
    rng.shuffle(perm)
    g = [base[p] for p in perm]
    r, c = rng.randrange(3), rng.randrange(3)
    ans = g[r][c]
    show = [x[:] for x in g]
    show[r][c] = "❓"
    others = [x for x in POOL if x not in syms]
    rng.shuffle(others)
    return Q("oruntu_tamamlama", d, "Her satırda ve her sütunda üç simge birer kez bulunur. ❓ yerine ne gelmelidir?", shuf(rng, syms + [others[0]]), ans,
             "Aynı satırdaki ve aynı sütundaki simgeleri çıkarırız; kalan tek simge %s." % ans, g2s(show, " "))


def matrix_shape_color(rng, d):
    rows = [["🔴", "🔵", "🟢"], ["🟥", "🟦", "🟩"], ["🔺", "🔷", "🔶"]] if False else [["🔴", "🔵", "🟢"], ["🟥", "🟦", "🟩"]]
    # 3x3: satır = şekil ailesi (yuvarlak/kare/yıldız-benzeri), sütun = renk
    fam = [["🔴", "🔵", "🟢"], ["🟥", "🟦", "🟩"], ["🔸", "🔹", "💚"]]
    fam[2] = ["❤️", "💙", "💚"]
    perm = rng.sample(range(3), 3)
    g = [[fam[i][perm[j]] for j in range(3)] for i in range(3)]
    r, c = rng.randrange(3), rng.randrange(3)
    ans = g[r][c]
    show = [x[:] for x in g]
    show[r][c] = "❓"
    wr = {g[r][(c + 1) % 3], g[(r + 1) % 3][c], g[(r + 1) % 3][(c + 1) % 3], g[(r + 2) % 3][c]}
    wr.discard(ans)
    wr = sorted(wr)
    rng.shuffle(wr)
    if len(wr) < 3:
        raise Retry
    return Q("oruntu_tamamlama", d, "Her satırda aynı türden simgeler (yuvarlak, kare, kalp), her sütunda aynı renkler var. ❓ yerine hangisi gelir?", shuf(rng, [ans] + wr[:3]), ans,
             "Satırdaki diğer simgelerin ailesine ve sütundaki diğer simgelerin sırasına bakarız: ikisine de uyan simge %s." % ans, g2s(show, " "))


def matrix_count(rng, d):
    sym = rng.choice(["🍎", "⭐", "🔵", "🐱", "🎈"])
    mode = rng.choice(["topla", "fark", "iki"]) if d >= 4 else "topla"
    rows = []
    for _ in range(3):
        if mode == "topla":
            a = rng.randint(1, 4)
            b = rng.randint(1, 3)
            rows.append((a, b, a + b))
        elif mode == "fark":
            a = rng.randint(3, 7)
            b = rng.randint(1, a - 1)
            rows.append((a, b, a - b))
        else:
            a = rng.randint(1, 3)
            rows.append((a, a * 2, a * 3 if d == 5 else a * 2 + a))
    r = 2
    ans = rows[r][2]
    if ans > 9 or ans < 1:
        raise Retry
    cell = lambda n: sym * n
    g = [[cell(a), cell(b), cell(c) if i != r else "❓"] for i, (a, b, c) in enumerate(rows)]
    rule = {"topla": "üçüncü sütun, ilk iki sütunun toplamı", "fark": "üçüncü sütun, ilk sütundan ikinci sütunun çıkarılması", "iki": "ikinci sütun birincinin 2 katı, üçüncü sütun birincinin 3 katı"}[mode]
    o, c = num_opts(rng, ans, 1, 3)
    return Q("oruntu_tamamlama", d, "Her satırda aynı kural var. ❓ yerine kaç tane %s gelmelidir?" % sym, o, c,
             "Satırları sayarak kuralı buluruz: %s. Son satırda %d, %d ve cevap %d olur." % (rule, rows[r][0], rows[r][1], ans), g2s(g, "  |  "))


def matrix_arrows(rng, d):
    a0 = rng.randrange(8)
    s1 = rng.choice([1, 2, 3, 5, 6, 7])
    s2 = rng.choice([1, 2, 3, 5, 6, 7])
    g = [[DIRS8[(a0 + s1 * r + s2 * c) % 8] for c in range(3)] for r in range(3)]
    r, c = 2, 2
    if d == 4 and rng.random() < 0.5:
        r, c = rng.choice([(2, 2), (1, 2), (2, 1)])
    ans = g[r][c]
    show = [x[:] for x in g]
    show[r][c] = "❓"
    if len({x for row in g for x in row}) < 5:
        raise Retry
    wr = [x for x in DIRS8 if x != ans]
    return Q("oruntu_tamamlama", d, "Oklar satırlarda ve sütunlarda belli bir açıyla dönüyor. ❓ yerine hangi ok gelir?", shuf(rng, rng.sample(wr, 3) + [ans]), ans,
             "Bir satırda soldan sağa ok her seferinde %d adım (45° adım) dönüyor; bir sütunda yukarıdan aşağıya %d adım dönüyor. Kuralı ❓'e uygularız: %s." % (s2, s1, ans), g2s(show, " "))


def pattern_row(rng, d):
    kind = rng.choice(["abb", "abc", "abab_c", "aabbb"]) if d >= 3 else rng.choice(["abb", "abc"])
    s = rng.sample(POOL, 3)
    unit = {"abb": [s[0], s[1], s[1]], "abc": [s[0], s[1], s[2]], "abab_c": [s[0], s[1], s[0], s[1], s[2]], "aabbb": [s[0], s[0], s[1], s[1], s[1]]}[kind]
    reps = 3
    seq = unit * reps
    cut = len(unit) * 2 + rng.randint(1, len(unit) - 1)
    ans = seq[cut]
    show = seq[:cut] + ["❓"]
    wrong = [x for x in s if x != ans] + [x for x in POOL if x not in s][:1]
    return Q("oruntu_tamamlama", d, "Örüntüde ❓ yerine hangi simge gelmelidir?", shuf(rng, [ans] + wrong[:3]), ans,
             "Tekrar eden grubu buluruz: %s. Grup tekrar ederek devam eder; ❓ sırası grupta %s." % (" ".join(unit), ans), " ".join(show))


def pattern_grow(rng, d):
    kind = rng.choice(["ucgen", "kare", "arti2", "arti3"]) if d >= 4 else rng.choice(["arti2", "arti3", "ucgen"])
    col = rng.choice(["🟦", "🟥", "🟩", "🟨"])
    if kind == "ucgen":
        a = lambda n: n * (n + 1) // 2
        step = 4
        shape = lambda n: "\n".join(col * k for k in range(1, n + 1))
        desc = "merdiven"
    elif kind == "kare":
        a = lambda n: n * n
        shape = lambda n: "\n".join(col * n for _ in range(n))
        step = 4
        desc = "kare"
    else:
        inc = 2 if kind == "arti2" else 3
        a = lambda n: 1 + inc * (n - 1)
        shape = lambda n: col * a(n)
        step = 5 if d >= 4 else 4
        desc = "sıra"
    parts = "\n\n".join("%d. şekil\n%s" % (n, shape(n)) for n in range(1, 4))
    n = rng.choice([5, 6]) if d >= 4 else 4
    ans = a(n)
    ex = "Şekillerdeki kare sayıları: " + ", ".join(str(a(i)) for i in range(1, 4)) + ". Kural: " + (
        "her adımda eklenen sayı bir artar" if kind == "ucgen" else "sayı kendisiyle çarpılır" if kind == "kare" else "her adımda %d kare eklenir" % (a(2) - a(1))) + \
        ". %d. şekil %d kare olur." % (n, ans)
    o, c = num_opts(rng, ans, 1, 4)
    return Q("oruntu_tamamlama", d, "Şekiller belli bir kurala göre büyüyor. %d. şekil kaç kareden oluşur?" % n, o, c, ex, parts)


# ---------------------------------------------------------------- GÖRSEL SIRALAMA
def order_query(rng, d):
    n = rng.randint(6, 9)
    items = rng.sample(POOL, n)
    kind = rng.choice(["cakisma", "kac_sag", "arasi", "toplam", "degis"]) if d >= 4 else rng.choice(["kac_sag", "cakisma", "arasi"])
    vis = " ".join(items)
    if kind == "cakisma":
        L = rng.randint(2, n - 1)
        R_ = n - L + 1
        ans = items[L - 1]
        txt = "Bir sırada bir simge soldan %d., sağdan %d. sıradadır. Sırada %d simge olduğuna göre bu simge hangisidir?" % (L, R_, n)
        ex = "Soldan %d. sırayı sayarız: %s. Sağdan sayınca da %d. sıra aynı simgedir; kontrol: %d + %d − 1 = %d." % (L, ans, R_, L, R_, n)
        wr = [x for x in items if x != ans]
        return Q("gorsel_siralama", d, txt, shuf(rng, rng.sample(wr, 3) + [ans]), ans, ex, vis)
    if kind == "kac_sag":
        t = rng.choice(items)
        L = items.index(t) + 1
        ans = n - L + 1
        o, c = pos_opts(rng, ans, n)
        return Q("gorsel_siralama", d, "%s simgesi soldan %d. sıradadır. Sağdan kaçıncı sıradadır?" % (t, L), [x + ". sıra" for x in o], c + ". sıra",
                 "Sırada %d simge var. Sağdan sıra = %d − %d + 1 = %d." % (n, n, L, ans), vis)
    if kind == "arasi":
        i, j = sorted(rng.sample(range(n), 2))
        if j - i < 2:
            raise Retry
        ans = j - i - 1
        o, c = num_opts(rng, ans, 0, 3)
        return Q("gorsel_siralama", d, "%s ile %s simgelerinin arasında kaç simge vardır?" % (items[i], items[j]), o, c,
                 "%s soldan %d., %s soldan %d. sıradadır. Aradaki simge sayısı %d − %d − 1 = %d." % (items[i], i + 1, items[j], j + 1, j + 1, i + 1, ans), vis)
    if kind == "toplam":
        L = rng.randint(2, n - 1)
        R_ = n - L + 1
        o, c = num_opts(rng, n, 4, 3)
        return Q("gorsel_siralama", d, "Bir sırada bir çocuk soldan %d., sağdan %d. sıradadır. Sırada toplam kaç çocuk vardır?" % (L, R_), o, c,
                 "Çocuk iki sayımda da sayıldığı için bir kez fazla toplanır: %d + %d − 1 = %d." % (L, R_, n), None)
    i, j = rng.sample(range(n), 2)
    k = rng.randint(1, n)
    ssw = items[:]
    ssw[i], ssw[j] = ssw[j], ssw[i]
    ans = ssw[k - 1]
    if ans == items[k - 1]:
        raise Retry
    wr = [x for x in items if x != ans]
    return Q("gorsel_siralama", d, "%s ile %s simgeleri yer değiştiriyor. Yer değiştirmeden sonra soldan %d. simge hangisidir?" % (items[i], items[j], k),
             shuf(rng, rng.sample(wr, 3) + [ans]), ans,
             "Önce yer değişimini yaparız: %s. Soldan %d. sıraya bakarız: %s." % (" ".join(ssw), k, ans), vis)


def order_rank(rng, d):
    """Boy / sayı sıralaması: sol-sağ, kaçıncı, en... """
    n = rng.randint(4, 6) if d <= 3 else rng.randint(5, 7)
    heights = rng.sample(range(1, 10), n)
    bars = "\n".join("%d: %s" % (i + 1, "🟦" * h) for i, h in enumerate(heights))
    srt = sorted(heights)
    kind = rng.choice(["kucuk", "buyuk", "sira"])
    if kind == "kucuk":
        k = rng.randint(2, 3)
        v = srt[k - 1]
        ans = heights.index(v) + 1
        t = "Sütunları küçükten büyüğe sıraladığında %d. sırada olan sütun, üstteki listede kaç numaralıdır?" % k
        ex = "Boyları küçükten büyüğe diz: %s. %d. sıradaki boy %d. Bu boy listede %d numaralı sütunda." % (", ".join(map(str, srt)), k, v, ans)
    elif kind == "buyuk":
        k = rng.randint(2, 3)
        v = srt[-k]
        ans = heights.index(v) + 1
        t = "Sütunları büyükten küçüğe sıraladığında %d. sırada olan sütun, listede kaç numaralıdır?" % k
        ex = "Boyları büyükten küçüğe diz: %s. %d. sıradaki boy %d. Bu boy %d numaralı sütunda." % (", ".join(map(str, srt[::-1])), k, v, ans)
    else:
        i = rng.randrange(n)
        ans = sorted(heights).index(heights[i]) + 1
        t = "%d numaralı sütun, küçükten büyüğe sıralamada kaçıncı olur?" % (i + 1)
        ex = "%d numaralı sütun %d kare boyunda. Ondan daha kısa %d sütun var; bu yüzden sıra %d." % (i + 1, heights[i], ans - 1, ans)
    o, c = num_opts(rng, ans, 1, 3)
    o = [x for x in o]
    if any(int(x) > n for x in o):
        # fazla numara yok: kalan seçenekleri sınırla
        pool = [x for x in range(1, n + 1) if x != ans]
        if len(pool) < 3:
            raise Retry
        rng.shuffle(pool)
        o = [str(ans)] + [str(x) for x in pool[:3]]
    return Q("gorsel_siralama", d, t, o, c, ex, bars)


# ---------------------------------------------------------------- PROGRAM
PLAN = [
    # (fonksiyon, {zorluk: adet})
    (odd_row, {2: 5, 3: 1}),
    (odd_grid, {3: 3, 4: 3, 5: 2}),
    (odd_unique, {3: 1, 4: 3, 5: 1}),
    (odd_two_attr, {4: 2, 5: 2}),
    (count_single, {2: 4, 3: 3, 4: 1, 5: 1}),
    (count_sum, {3: 2, 4: 4, 5: 1}),
    (count_row_col, {3: 2, 4: 2, 5: 1}),
    (count_pairs, {4: 2, 5: 2}),
    (count_both, {3: 1, 4: 2, 5: 2}),
    (pos_coord, {2: 4, 3: 2, 4: 2, 5: 1}),
    (pos_neighbor, {3: 2, 4: 3, 5: 2}),
    (move_net, {3: 2, 4: 2, 5: 2}),
    (turtle, {3: 2, 4: 4, 5: 2}),
    (map_path, {3: 2, 4: 3, 5: 2}),
    (facing_concept, {2: 3, 3: 2}),
    (components, {3: 2, 4: 3, 5: 2}),
    (cubes, {3: 2, 4: 3, 5: 2}),
    (paper_cuts, {3: 3, 4: 2, 5: 1}),
    (count_squares, {4: 1, 5: 1}),
    (missing_piece, {3: 2, 4: 2}),
    (piece_combine, {2: 2}),
    (mirror_choice, {3: 3, 4: 3, 5: 2}),
    (sym_complete, {3: 2, 4: 2, 5: 2}),
    (sym_lines, {4: 3, 5: 2}),
    (mirror_cell, {2: 3, 3: 2, 4: 1, 5: 1}),
    (arrow_rot, {2: 3, 3: 3, 4: 2, 5: 1}),
    (rot_seq, {3: 2, 4: 3, 5: 1}),
    (rot_count, {2: 2, 3: 1, 4: 2, 5: 2}),
    (classify_odd, {2: 3, 3: 2, 4: 1}),
    (classify_count, {3: 2, 4: 2, 5: 1}),
    (shape_class, {3: 2, 4: 1}),
    (matrix_latin, {3: 3}),
    (matrix_shape_color, {3: 1, 4: 2}),
    (matrix_count, {3: 2, 4: 2, 5: 1}),
    (matrix_arrows, {4: 2, 5: 1}),
    (pattern_row, {2: 2, 3: 2, 4: 2}),
    (pattern_grow, {3: 1, 4: 1, 5: 1}),
    (order_query, {3: 3, 4: 3, 5: 2}),
    (order_rank, {2: 2, 3: 1, 4: 1}),
]


def generate(rng):
    out = []
    seen = set()
    for fn, dd in PLAN:
        for diff, cnt in dd.items():
            made = 0
            tries = 0
            while made < cnt and tries < 400:
                tries += 1
                try:
                    q = fn(rng, diff)
                except Retry:
                    continue
                key = (q["text"], q["visual"])
                if key in seen:
                    continue
                seen.add(key)
                out.append(q)
                made += 1
            if made < cnt:
                raise RuntimeError("üretilemedi: %s d=%d" % (fn.__name__, diff))
    return out


if __name__ == "__main__":
    qs = generate(random.Random(12345))
    qs2 = generate(random.Random(12345))
    print("adet:", len(qs))
    print("zorluk:", dict(sorted(Counter(q["difficulty"] for q in qs).items())))
    print("alt beceri:", dict(Counter(q["subskill"] for q in qs)))
    bad = [q for q in qs if q["correct"] not in q["options"] or len(set(q["options"])) != len(q["options"]) or len(q["options"]) < 3]
    print("hatalı seçenek:", len(bad))
    keys = [(q["text"], q["visual"]) for q in qs]
    print("tekrar:", len(keys) - len(set(keys)))
    print("determinizm:", qs == qs2)
    print("4 seçenekli:", sum(1 for q in qs if len(q["options"]) == 4))
