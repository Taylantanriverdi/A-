# -*- coding: utf-8 -*-
"""Mantık ve Örüntü (zorluk 2-5) için parametrik soru üreteci.

generate(rng) -> ~250 soru sözlüğü. Tüm cevaplar kodla hesaplanır; rng dışında
rastgelelik kullanılmaz (deterministik). Yalnızca Unicode <= 11 emoji kullanılır.
"""
import math
from fractions import Fraction
from itertools import permutations, product, combinations

CAT = "mantik_oruntu"

# ------------------------------------------------------------------ Türkçe ekler
_VOW = "aıoueiöü"
NUMW_U = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz"}
NUMW_T = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli", 6: "altmış", 7: "yetmiş", 8: "seksen", 9: "doksan"}


def num_last(n):
    if n == 0:
        return "sıfır"
    if n % 10:
        return NUMW_U[n % 10]
    if n % 100:
        return NUMW_T[(n % 100) // 10]
    return "yüz"


def _norm(w):
    return w.replace("I", "ı").replace("İ", "i").lower()


def _lv(w):
    for ch in reversed(_norm(w)):
        if ch in _VOW:
            return ch
    return "e"


def _h4(v):
    return {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[v]


def _h2(v):
    return "a" if v in "aıou" else "e"


def _suffix(spoken, kind):
    s = _norm(spoken)
    v = _lv(s)
    vend = s[-1] in _VOW
    vl = s[-1] in "fstkçşhp"
    if kind == "abl":
        return ("t" if vl else "d") + _h2(v) + "n"
    if kind == "gen":
        return ("n" if vend else "") + _h4(v) + "n"
    if kind == "dat":
        return ("y" if vend else "") + _h2(v)
    if kind == "acc":
        return ("y" if vend else "") + _h4(v)
    if kind == "cop":
        return ("t" if vl else "d") + _h4(v) + "r"
    raise ValueError(kind)


def nm(name, kind):
    return name + "'" + _suffix(name, kind)


def nn(n, kind):
    return str(n) + "'" + _suffix(num_last(n), kind)


def cop_word(w):
    return w + _suffix(w, "cop")


def plural(w):
    return w + "l" + _h2(_lv(w)) + "r"


def dd(w):
    return "da" if _lv(w) in "aıou" else "de"


def qmi(w):
    h = _h4(_lv(w))
    return "m" + h + "d" + h + "r"


# ------------------------------------------------------------------ yardımcılar
EMO_POOL = ["🔴", "🔵", "🟢", "🟡", "🟣", "🟠", "⭐", "🌙", "🍎", "🍌", "🍇", "🐱", "🐶", "🐰", "🚗", "🌞", "❤️", "🔺", "🔷"]
SH = [["🔴", "🔵", "🟢", "🟡"], ["🟥", "🟦", "🟩", "🟨"], ["❤️", "💙", "💚", "💛"]]
SH_NAME = ["daire", "kare", "kalp"]
COL_NAME = ["kırmızı", "mavi", "yeşil", "sarı"]
FRUITS = ["🍎", "🍌", "🍇", "🍓", "🍊", "🍉"]
NAMES = ["Ali", "Ece", "Can", "Deniz", "Elif", "Mert", "Zeynep", "Arda", "Defne", "Kaan", "Selin", "Burak", "Ada", "Efe", "Mina", "Toprak"]


def fin(rng, sub, diff, text, correct, wrongs, expl, visual=None, nopt=None):
    correct = str(correct)
    w = []
    for x in wrongs:
        x = str(x)
        if x != correct and x not in w:
            w.append(x)
    if nopt is None:
        r = rng.random()
        nopt = 4 if r < 0.8 else (3 if r < 0.9 else 5)
        nopt = min(nopt, len(w) + 1)
    if len(w) < nopt - 1 or nopt < 2:
        return None
    chosen = rng.sample(w, nopt - 1)
    opts = [correct] + chosen
    rng.shuffle(opts)
    return dict(category=CAT, subskill=sub, difficulty=diff, text=text, options=opts, correct=correct,
                explanation=expl, qtype="mcq", visual=visual, media={})


def nd(ans, extra=()):
    c = list(extra) + [ans + 1, ans - 1, ans + 2, ans - 2, ans + 3, ans - 3, ans + 10, ans - 10]
    return [x for x in dict.fromkeys(c) if x != ans and x >= 0]


def seqline(terms, hole=None):
    out = []
    for i, t in enumerate(terms):
        out.append("?" if i == hole else str(t))
    return ", ".join(out)


# ------------------------------------------------------------------ kural ailesi (tek girdili)
def _mk_rules():
    R = []
    for k in range(1, 11):
        R.append(("n+%d" % k, (lambda k: lambda n: n + k)(k)))
    for k in range(1, 11):
        R.append(("n-%d" % k, (lambda k: lambda n: n - k if n - k >= 0 else None)(k)))
    for k in range(2, 7):
        R.append(("n*%d" % k, (lambda k: lambda n: n * k)(k)))
    for k in range(2, 4):
        R.append(("n/%d" % k, (lambda k: lambda n: n // k if n % k == 0 else None)(k)))
    R.append(("n*n", lambda n: n * n))
    for k in range(1, 4):
        R.append(("n*n+%d" % k, (lambda k: lambda n: n * n + k)(k)))
        R.append(("n*n-%d" % k, (lambda k: lambda n: n * n - k if n * n - k >= 0 else None)(k)))
    for a in (2, 3, 4, 5):
        for b in range(-3, 4):
            if b == 0:
                continue
            R.append(("%dn%+d" % (a, b), (lambda a, b: lambda n: a * n + b if a * n + b >= 0 else None)(a, b)))
    R.append(("n(n+1)", lambda n: n * (n + 1)))
    R.append(("digsum", lambda n: sum(int(c) for c in str(n))))
    R.append(("rev", lambda n: int(str(n)[::-1])))
    return R


RULES1 = _mk_rules()
RULE_MAP = dict(RULES1)


def rule_unique(fn, examples, query):
    """examples: girdiler; fn gizli kural. Tutarlı tüm kurallar aynı sonucu veriyor mu?"""
    pairs = [(x, fn(x)) for x in examples]
    ans = fn(query)
    if ans is None or any(y is None for _, y in pairs):
        return None
    for name, r in RULES1:
        ok = True
        for x, y in pairs:
            if r(x) != y:
                ok = False
                break
        if ok and r(query) != ans:
            return None
    return ans


# ====================================================================== SAYISAL ÖRÜNTÜ
SEQ_TXT = ["Örüntüde soru işareti yerine hangi sayı gelir?", "Sayı örüntüsünü bul. Soru işareti kaçtır?",
           "Sıradaki sayı kaçtır?", "Kurala dikkat et. Soru işaretinin yerine ne gelmeli?"]


def s_const(rng, d):
    step = rng.choice([2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] if d >= 3 else [2, 3, 4, 5, 6, 7, 8, 9, 10])
    neg = rng.random() < 0.35
    L = 7 if d >= 3 else 6
    if neg:
        start = rng.randint(step * L + 1, step * L + 30)
        terms = [start - step * i for i in range(L)]
    else:
        start = rng.randint(1, 40)
        terms = [start + step * i for i in range(L)]
    if d == 2 and rng.random() < 0.5:
        shown, ans = terms[:5], terms[5]
        vis, hole = seqline(shown + ["?"]), 5
    else:
        hole = rng.randint(2, L - 2)
        ans = terms[hole]
        vis = seqline(terms, hole)
    s = -step if neg else step
    w = nd(ans, [ans + step, ans - step, ans + 2 * step])
    exp = "Her sayı bir öncekinden %d %s. Boşluğa %d %s %d = %d gelir." % (
        step, "eksik" if neg else "fazla", terms[hole - 1], "−" if neg else "+", step, ans)
    return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, vis)


def s_skip(rng, d):
    step = rng.choice([6, 7, 8, 9, 11, 12, 15, 25]) if d >= 3 else rng.choice([2, 3, 4, 5, 10])
    L = 6
    start = step * rng.randint(0, 4) if rng.random() < 0.6 else rng.randint(1, 20)
    terms = [start + step * i for i in range(L)]
    if rng.random() < 0.4:
        terms = terms[::-1]
    hole = rng.randint(2, 3)
    ans = terms[hole]
    w = nd(ans, [ans + step, ans - step, ans + 1, ans - 1])
    exp = "Sayılar hep %d'şer %s gidiyor (sıçrayarak sayma). ? yerine %d gelir." % (step, "azalarak" if terms[0] > terms[1] else "artarak", ans)
    txt = rng.choice(["Sıçrayarak sayıyoruz. Ortadaki eksik sayı kaçtır?", "Ritmik sayıyoruz. Soru işareti yerine hangi sayı gelir?"])
    return fin(rng, "sayisal_oruntu", d, txt, ans, w, exp, seqline(terms, hole))


def s_altdiff(rng, d):
    if d == 3:
        a, b = rng.sample(range(1, 8), 2)
        sb = b
        start = rng.randint(1, 15)
    else:
        a = rng.randint(4, 12)
        b = rng.randint(1, a - 1)
        sb = -b
        start = rng.randint(6, 25)
    diffs = [a if i % 2 == 0 else sb for i in range(7)]
    terms = [start]
    for df in diffs:
        terms.append(terms[-1] + df)
    shown, ans = terms[:6], terms[6]
    if min(terms) < 0:
        return None
    w = nd(ans, [terms[5] + a, terms[5] + diffs[0] - diffs[1]])
    exp = "Sayılar sırayla %s, %s, %s, %s, %s diye gidiyor (iki farklı değişim sırayla tekrar ediyor). Sıradaki değişim %s. %d %s %d = %d." % (
        "%+d" % diffs[0], "%+d" % diffs[1], "%+d" % diffs[0], "%+d" % diffs[1], "%+d" % diffs[0], "%+d" % diffs[5],
        terms[5], "+" if diffs[5] > 0 else "−", abs(diffs[5]), ans)
    return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, seqline(shown + ["?"]))


def s_growing(rng, d):
    if d == 3:
        d0, k = rng.choice([1, 2, 3]), 1
        diffs = [d0 + k * i for i in range(7)]
        kind = "farklar 1'er artıyor"
    elif d == 4:
        if rng.random() < 0.5:
            d0, k = rng.choice([2, 3, 4]), rng.choice([2, 3])
            diffs = [d0 + k * i for i in range(7)]
            kind = "farklar %d'şer artıyor" % k
        else:
            k = rng.choice([1, 2])
            top = k * 7 + rng.randint(1, 3)
            diffs = [top - k * i for i in range(7)]
            kind = "farklar %d'şer azalıyor" % k
    else:
        d0 = rng.choice([1, 2, 3])
        diffs = [d0 + (i * (i + 1)) // 2 for i in range(7)]
        kind = "farklar da düzenli büyüyor"
    start = rng.randint(1, 12)
    terms = [start]
    for df in diffs:
        terms.append(terms[-1] + df)
    n_shown = 6
    shown, ans = terms[:n_shown], terms[n_shown]
    w = nd(ans, [terms[5] + diffs[4], terms[5] + diffs[5] + 1, terms[5] + diffs[3]])
    exp = "Önce sayılar arasındaki farklara bak: %s. Sıradaki fark %d. %d + %d = %d." % (
        ", ".join(str(x) for x in diffs[:5]), diffs[5], terms[5], diffs[5], ans)
    return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, seqline(shown + ["?"]))


def s_powers(rng, d):
    m = rng.choice([2, 3, 2, 3, 5] if d == 3 else [2, 3])
    start = rng.choice([1, 2, 3, 5]) if m == 2 else rng.choice([1, 2])
    L = 5 if m != 5 else 4
    terms = [start * m ** i for i in range(L + 1)]
    hole = rng.choice([L, L - 1]) if rng.random() < 0.5 else L
    ans = terms[hole]
    shown = terms[:L + 1] if hole != L else terms[:L]
    vis = seqline(terms[:L + 1], hole) if hole != L else seqline(terms[:L] + ["?"])
    w = nd(ans, [terms[hole - 1] + (terms[hole - 1] - terms[hole - 2]), terms[hole - 1] * (m + 1) if m < 5 else ans + m,
                 terms[hole - 1] + m])
    exp = "Her sayı bir öncekinin %d katı. %d × %d = %d." % (m, terms[hole - 1], m, ans)
    return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, vis)


def s_squares(rng, d):
    n0 = rng.randint(1, 6)
    if d == 3:
        terms = [(n0 + i) ** 2 for i in range(5)]
        ans = (n0 + 5) ** 2
        w = nd(ans, [terms[-1] + (terms[-1] - terms[-2]), terms[-1] + 2 * (n0 + 4), terms[-1] + 2 * (n0 + 5)])
        exp = "Bu sayılar kare sayılar: %s. Sıradaki (%d × %d) = %d." % (
            ", ".join("%d×%d" % (n0 + i, n0 + i) for i in range(2)) + " ...", n0 + 5, n0 + 5, ans)
        return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, seqline(terms + ["?"]))
    if d == 4:
        c = rng.choice([1, 2, 3, -1, -2])
        terms = [(n0 + i) ** 2 + c for i in range(5)]
        if min(terms) < 0:
            return None
        ans = (n0 + 5) ** 2 + c
        w = nd(ans, [ans - c, terms[-1] + (terms[-1] - terms[-2]), (n0 + 5) ** 2])
        exp = "Her sayı bir kare sayıdan %d %s: %s... Sıradaki: %d × %d %s %d = %d." % (
            abs(c), "fazla" if c > 0 else "eksik", ", ".join("%d×%d%+d" % (n0 + i, n0 + i, c) for i in range(2)),
            n0 + 5, n0 + 5, "+" if c > 0 else "−", abs(c), ans)
        return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, seqline(terms + ["?"]))
    kind = rng.choice(["oblong", "cube"])
    if kind == "oblong":
        terms = [(n0 + i) * (n0 + i + 1) for i in range(5)]
        ans = (n0 + 5) * (n0 + 6)
        w = nd(ans, [terms[-1] + (terms[-1] - terms[-2]), (n0 + 5) ** 2, ans + (n0 + 5)])
        exp = "Her sayı ardışık iki sayının çarpımı: %d×%d, %d×%d ... Sıradaki %d × %d = %d." % (
            n0, n0 + 1, n0 + 1, n0 + 2, n0 + 5, n0 + 6, ans)
    else:
        n0 = rng.randint(1, 3)
        terms = [(n0 + i) ** 3 for i in range(4)]
        ans = (n0 + 4) ** 3
        w = nd(ans, [terms[-1] + (terms[-1] - terms[-2]), (n0 + 4) ** 2, ans + 10])
        exp = "Bu sayılar küp sayılar: %s. Sıradaki %d × %d × %d = %d." % (", ".join("%d×%d×%d" % (n0 + i,) * 3 for i in range(1)), n0 + 4, n0 + 4, n0 + 4, ans) if False else \
            "Bu sayılar bir sayıyı üç kez çarpmaktan çıkıyor (küp sayılar). Sıradaki %d × %d × %d = %d." % (n0 + 4, n0 + 4, n0 + 4, ans)
    return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, seqline(terms + ["?"]))


def s_tri(rng, d):
    n0 = rng.randint(1, 4)
    T = lambda n: n * (n + 1) // 2
    off = rng.choice([0, 0, 1, 2, -1]) if d == 4 else rng.choice([2, 3, 5])
    mult = 1 if d == 4 else rng.choice([1, 2])
    terms = [mult * T(n0 + i) + off for i in range(5)]
    if min(terms) < 0:
        return None
    ans = mult * T(n0 + 5) + off
    last_diff = terms[-1] - terms[-2]
    w = nd(ans, [terms[-1] + last_diff, terms[-1] + last_diff + 2, terms[-1] + last_diff - 1])
    diffs = [terms[i + 1] - terms[i] for i in range(4)]
    exp = "Farklara bak: %s. Farklar her seferinde %d büyüyor. Sıradaki fark %d, cevap %d + %d = %d." % (
        ", ".join(str(x) for x in diffs), mult, diffs[-1] + mult, terms[-1], diffs[-1] + mult, ans)
    return fin(rng, "sayisal_oruntu", d, rng.choice(SEQ_TXT), ans, w, exp, seqline(terms + ["?"]))


def s_inter(rng, d):
    a0 = rng.randint(1, 10)
    sa = rng.randint(1, 5)
    if d == 4:
        b0 = rng.randint(20, 40)
        sb = -rng.randint(1, 4) if rng.random() < 0.5 else rng.randint(2, 6)
        Bf = lambda i: b0 + sb * i
        desc_b = "%d %s" % (abs(sb), "azalıyor" if sb < 0 else "artıyor")
    else:
        b0 = rng.choice([1, 2, 3])
        m = rng.choice([2, 3])
        Bf = lambda i: b0 * m ** i
        desc_b = "%d ile çarpılıyor" % m
        sb = None
    Af = lambda i: a0 + sa * i
    terms = []
    for i in range(8):
        terms.append(Af(i // 2) if i % 2 == 0 else Bf(i // 2))
    ask = rng.choice([6, 7]) if True else 7
    ans = terms[ask]
    shown = terms[:ask]
    other = Bf(ask // 2 - 1) if ask % 2 == 1 else Af(ask // 2 - 1)
    w = nd(ans, [terms[ask - 1] + sa, terms[ask - 2] + sa, terms[ask - 1] + 1])
    which = "ikinci" if ask % 2 == 1 else "birinci"
    exp = "İki örüntü iç içe. Tek sıradakiler (1., 3., 5. ...): her seferinde %d artıyor. Çift sıradakiler (2., 4., 6. ...): her seferinde %s. %d. sıradaki sayı %d." % (
        sa, desc_b, ask + 1, ans)
    txt = "İki örüntü iç içe girmiş. Soru işareti kaçtır?"
    return fin(rng, "sayisal_oruntu", d, txt, ans, w, exp, seqline(shown + ["?"]))


def s_fibo(rng, d):
    if d == 4:
        a, b = rng.randint(1, 5), rng.randint(1, 5)
        t = [a, b]
        for _ in range(6):
            t.append(t[-1] + t[-2])
        if rng.random() < 0.5:
            hole = rng.randint(4, 6)
            ans = t[hole]
            vis = seqline(t[:8], hole)
            exp = "Her sayı kendinden önceki iki sayının toplamı. ? yerine %d + %d = %d gelir." % (t[hole - 2], t[hole - 1], ans)
            w = nd(ans, [t[hole - 1] + 1, t[hole - 1] * 2, t[hole - 1] + t[hole - 3]])
        else:
            ans = t[6]
            vis = seqline(t[:6] + ["?"])
            exp = "Her sayı kendinden önceki iki sayının toplamı. %d + %d = %d." % (t[4], t[5], ans)
            w = nd(ans, [t[5] + t[3], t[5] * 2, t[5] + (t[5] - t[4])])
        txt = rng.choice(["Her sayı, önceki sayılarla ilişkili. Soru işareti kaçtır?", "Örüntüyü çöz. Soru işareti kaçtır?"])
        return fin(rng, "sayisal_oruntu", d, txt, ans, w, exp, vis)
    a, b, c = rng.randint(1, 3), rng.randint(1, 3), rng.randint(1, 4)
    t = [a, b, c]
    for _ in range(5):
        t.append(t[-1] + t[-2] + t[-3])
    ans = t[6]
    vis = seqline(t[:6] + ["?"])
    exp = "Her sayı kendinden önceki ÜÇ sayının toplamı. %d + %d + %d = %d." % (t[3], t[4], t[5], ans)
    w = nd(ans, [t[5] + t[4], t[5] + t[4] + 1, t[5] * 2])
    return fin(rng, "sayisal_oruntu", d, "Bu örüntüde her sayı, önceki sayılardan oluşuyor. Soru işareti kaçtır?", ans, w, exp, vis)


def s_muladd(rng, d):
    if d == 4:
        m, c = rng.choice([(2, 1), (2, -1), (2, 2), (3, -1), (3, 1), (2, 3)])
        start = rng.randint(1, 4) if m == 2 else 1
        n = 5
    else:
        m, c = rng.choice([(3, 2), (3, -2), (2, 5), (4, 1), (4, -1), (3, 1), (2, -3)])
        start = rng.randint(2, 4)
        n = 5
    t = [start]
    for _ in range(n):
        t.append(t[-1] * m + c)
    if min(t) < 0:
        return None
    ans = t[n]
    shown = t[:n]
    w = nd(ans, [t[n - 1] * m, t[n - 1] + (t[n - 1] - t[n - 2]), t[n - 1] * m + abs(c) * (1 if c < 0 else -1)])
    exp = "Her sayı, bir öncekinin %d katının %d %s. Örnek: %d × %d %s %d = %d. Sıradaki: %d × %d %s %d = %d." % (
        m, abs(c), "fazlası" if c > 0 else "eksiği", t[0], m, "+" if c > 0 else "−", abs(c), t[1],
        t[n - 1], m, "+" if c > 0 else "−", abs(c), ans)
    if d == 5:
        shown = t[:4]
        ans = t[4]
        w = nd(ans, [t[3] * m, t[3] + (t[3] - t[2]), t[3] * m + abs(c) * (1 if c < 0 else -1)])
        exp = "Her sayı, bir öncekinin %d katının %d %s. Örnek: %d × %d %s %d = %d. Sıradaki: %d × %d %s %d = %d." % (
            m, abs(c), "fazlası" if c > 0 else "eksiği", t[0], m, "+" if c > 0 else "−", abs(c), t[1],
            t[3], m, "+" if c > 0 else "−", abs(c), ans)
        return fin(rng, "sayisal_oruntu", d, "İki işlemli bir kural var. Soru işareti kaçtır?", ans, w, exp, seqline(shown + ["?"]))
    return fin(rng, "sayisal_oruntu", d, "Önce çarp, sonra ekle ya da çıkar... Soru işareti kaçtır?" if False else
               rng.choice(["Örüntüdeki kuralı bul. Soru işareti kaçtır?", "İki adımlı bir kural var. Soru işareti kaçtır?"]), ans, w, exp, seqline(shown + ["?"]))


def s_digit(rng, d):
    if d == 3:
        k = rng.choice([11, 101, 111, 22, 33])
        a = rng.randint(1, 5)
        terms = [k * (a + i) for i in range(5)]
        ans = k * (a + 5)
        w = nd(ans, [terms[-1] + 1, terms[-1] + 10, terms[-1] + k // 2 if k % 2 == 0 else ans + 1])
        exp = "Her sayı bir öncekinden %d fazla. %d + %d = %d." % (k, terms[-1], k, ans)
        return fin(rng, "sayisal_oruntu", d, "Sayılardaki basamaklara dikkat et. Soru işareti kaçtır?", ans, w, exp, seqline(terms + ["?"]))
    if d == 4:
        for _ in range(50):
            dt = rng.choice([1, 1, 2])
            du = rng.choice([-2, -1, 1, 2, 3])
            t0 = rng.randint(1, 3)
            u0 = rng.randint(0, 9)
            tens = [t0 + dt * i for i in range(5)]
            units = [u0 + du * i for i in range(5)]
            if max(tens) <= 9 and min(units) >= 0 and max(units) <= 9:
                break
        else:
            return None
        terms = [10 * a + b for a, b in zip(tens, units)]
        ans = terms[4]
        shown = terms[:4]
        diff = 10 * dt + du
        w = nd(ans, [terms[3] + 10, terms[3] + 11, 10 * tens[4] + units[3], 10 * tens[3] + units[4]])
        exp = "Onlar basamağı her seferinde %d %s, birler basamağı %d %s. Yani sayı her adımda %d artıyor. %d + %d = %d." % (
            dt, "artıyor", abs(du), "artıyor" if du > 0 else "azalıyor", diff, terms[3], diff, ans)
        return fin(rng, "sayisal_oruntu", d, "Önce onlar basamağına, sonra birler basamağına bak. Soru işareti kaçtır?", ans, w, exp,
                   seqline(shown + ["?"]))
    # d5: sayı ve tersi
    a = rng.randint(1, 5)
    b = rng.randint(2, 8)
    if b in range(a, a + 4):
        return None
    base = 10 * a + b
    seq = []
    for i in range(3):
        n = 10 * (a + i) + b + (i if False else 0)
        seq.append(n)
    terms = []
    for i in range(3):
        n = 10 * (a + i) + b
        terms.extend([n, int(str(n)[::-1])])
    n_next = 10 * (a + 3) + b
    if b >= 10 or a + 3 > 9:
        return None
    ans = n_next
    w = [int(str(n_next)[::-1]), n_next + 1, n_next - 10, terms[-1] + 10, 10 * (a + 3) + b + 10]
    exp = "Sayılar çiftler halinde: önce bir sayı, sonra o sayının TERSİ. Sayılar %s diye 10'ar artıyor, tersler arada. %d'den sonra %d (tersi %d) gelir; sıradaki %d." % (
        ", ".join(str(10 * (a + i) + b) for i in range(3)), terms[-2], n_next, int(str(n_next)[::-1]), ans) if False else \
        "Çiftlere dikkat: bir sayı, ardından onun tersi yazılıyor. Ana sayılar %s diye 10 artıyor. Sıradaki ana sayı %d." % (
            ", ".join(str(10 * (a + i) + b) for i in range(4)), ans)
    return fin(rng, "sayisal_oruntu", d, "Sayıların rakamlarını yan yana düşün. Soru işareti kaçtır?", ans, w, exp, seqline(terms + ["?"]))


def s_func(rng, d):
    if d == 3:
        if rng.random() < 0.5:
            k = rng.randint(2, 9)
            fn = lambda n, k=k: n + k
            desc = "Girenin %d fazlası çıkıyor" % k
        else:
            k = rng.choice([2, 3, 5])
            fn = lambda n, k=k: n * k
            desc = "Giren sayı %d ile çarpılıyor" % k
    elif d == 4:
        a, b = rng.choice([(2, 1), (2, 3), (3, 1), (3, 2), (2, -1), (3, -1), (4, 1), (5, -2), (4, 2)])
        fn = lambda n, a=a, b=b: a * n + b
        desc = "Giren sayı %d ile çarpılıyor, sonra %d %s" % (a, abs(b), "ekleniyor" if b > 0 else "çıkarılıyor")
    else:
        kind = rng.choice(["sq", "sq", "lin"])
        if kind == "sq":
            c = rng.choice([1, 2, -1, -2, 0])
            fn = lambda n, c=c: n * n + c
            desc = "Giren sayı kendisiyle çarpılıyor%s" % ("" if c == 0 else (", sonra %d %s" % (abs(c), "ekleniyor" if c > 0 else "çıkarılıyor")))
        else:
            a, b = rng.choice([(3, -2), (4, -1), (5, 2), (4, 3), (6, -3)])
            fn = lambda n, a=a, b=b: a * n + b
            desc = "Giren sayı %d ile çarpılıyor, sonra %d %s" % (a, abs(b), "ekleniyor" if b > 0 else "çıkarılıyor")
    for _ in range(100):
        ins = sorted(rng.sample(range(1, 10), 3))
        q = rng.randint(2, 12 if d < 5 else 9)
        if q in ins:
            continue
        ans = rule_unique(fn, ins, q)
        if ans is not None:
            break
    else:
        return None
    rows = "\n".join("%d → %d" % (x, fn(x)) for x in ins) + "\n%d → ?" % q
    w = nd(ans, [fn(q - 1), fn(q + 1), q + (fn(ins[-1]) - ins[-1]), q * 2])
    exp = "Sayı makinesinin kuralı: %s. Bu kuralı %d'e uygularsak %d çıkar." % (desc, q, ans)
    return fin(rng, "sayisal_oruntu", d, "Sayı makinesi her sayıya aynı işlemleri yapıyor. Soru işareti kaçtır?", ans, w, exp, rows)


# ====================================================================== ŞEKİL ÖRÜNTÜSÜ
def minimal_period(u):
    L = len(u)
    for p in range(1, L):
        if L % p == 0 and all(u[i] == u[i % p] for i in range(L)):
            return p
    return L


def cycle_ok(known, queries, span, truth):
    preds = None
    for p in range(1, span // 2 + 1):
        m = {}
        ok = True
        for i, v in known.items():
            if m.setdefault(i % p, v) != v:
                ok = False
                break
        if not ok:
            continue
        pr = tuple(m.get(q % p) for q in queries)
        if None in pr:
            return False
        if preds is None:
            preds = pr
        elif preds != pr:
            return False
    return preds is not None and preds == tuple(truth)


def s_cycle(rng, d):
    cfg = {2: (3, 3, 7, 1, "trail"), 3: (4, 3, 10, 1, "mid"), 4: (rng.choice([5, 6]), 4, None, 2, "adj"), 5: (7, 5, None, 2, "far")}
    L, k, N, nh, mode = cfg[d]
    if d == 2 and rng.random() < 0.5:
        k = 2
    if N is None:
        N = 2 * L + (2 if d == 4 else 0)
    for _ in range(200):
        pool = rng.sample(EMO_POOL, k)
        unit = [rng.choice(pool) for _ in range(L)]
        if len(set(unit)) != k or minimal_period(unit) != L:
            continue
        if d == 2 and k == 3 and len(set(unit)) != 3:
            continue
        seq = [unit[i % L] for i in range(N)]
        if mode == "trail":
            holes = [N]
            seq = seq + [None]
        elif mode == "mid":
            holes = [rng.randint(L + 1, N - 2)]
        elif mode == "adj":
            h = rng.randint(L + 1, N - 3)
            holes = [h, h + 1]
        else:
            h1 = rng.randint(L, N - 4)
            h2 = rng.randint(h1 + 2, N - 2)
            holes = [h1, h2]
        full = [unit[i % L] for i in range(len(seq))]
        known = {i: full[i] for i in range(len(seq)) if i not in holes}
        truth = [full[h] for h in holes]
        if not cycle_ok(known, holes, len(seq), truth):
            continue
        break
    else:
        return None
    vis = " ".join("❓" if i in holes else full[i] for i in range(len(seq)))
    ustr = " ".join(unit)
    if nh == 1:
        ans = truth[0]
        wrong = [x for x in unit if x != ans] + [x for x in EMO_POOL if x not in unit]
        txt = rng.choice(["Hangi simge ❓ yerine gelmelidir?", "Örüntü tekrar ediyor. ❓ yerine ne gelir?"])
        exp = "Tekrar eden grup %s (%d simge). ❓ yerinin sırası gruptaki %d. simgeye denk gelir: %s." % (ustr, L, holes[0] % L + 1, ans)
        return fin(rng, "sekil_oruntusu", d, txt, ans, wrong, exp, vis)
    a, b = truth
    cands = ["%s %s" % (b, a), "%s %s" % (a, a), "%s %s" % (b, b)]
    others = [x for x in unit if x != a] + [x for x in unit if x != b]
    for x in others:
        cands.append("%s %s" % (a, x))
        cands.append("%s %s" % (x, b))
    ans = "%s %s" % (a, b)
    if a == b:
        cands = [c for c in cands if c != ans]
    txt = "Örüntüde iki ❓ var. Sırayla (soldaki ❓ önce) hangi iki simge gelmelidir?"
    exp = "Tekrar eden grup %s (%d simge). İlk ❓ gruptaki %d., ikinci ❓ %d. simgeye denk gelir: %s ve %s." % (
        ustr, L, holes[0] % L + 1, holes[1] % L + 1, a, b)
    return fin(rng, "sekil_oruntusu", d, txt, ans, cands, exp, vis)


def s_grow(rng, d):
    e = rng.choice(["⭐", "🍎", "🔴", "🐱", "🔷", "🌙"])
    if d == 2:
        start, step = rng.randint(1, 4), rng.choice([2, 3])
        counts = [start + step * i for i in range(4)]
        shown, ans = counts[:3], counts[3]
        vis = "\n".join(e * c for c in shown) + "\n❓"
        w = ["%d %s" % (x, "simge") for x in nd(ans, [shown[-1] + 1, ans + 1])]
        exp = "Satırlardaki sayılar %s diye gidiyor: her satırda %d tane artıyor. Sıradaki satırda %d + %d = %d simge olur." % (
            ", ".join(str(c) for c in shown), step, shown[-1], step, ans)
        return fin(rng, "sekil_oruntusu", d, "❓ olan satırda kaç simge olmalı?", "%d simge" % ans, w, exp, vis)
    if d == 3 and rng.random() < 0.5:
        n0 = rng.choice([1, 1, 2])
        T = lambda n: n * (n + 1) // 2
        counts = [T(n0 + i) for i in range(5)]
        shown, ans = counts[:4], counts[4]
        vis = "\n".join(e * c for c in shown) + "\n❓"
        w = ["%d simge" % x for x in nd(ans, [shown[-1] + (shown[-1] - shown[-2]), shown[-1] + 4])]
        exp = "Satırlardaki simgeler %s: eklenen simge sayısı her seferinde 1 büyüyor. Sıradaki satıra %d ekleriz: %d + %d = %d." % (
            ", ".join(str(c) for c in shown), shown[-1] - shown[-2] + 1, shown[-1], shown[-1] - shown[-2] + 1, ans)
        return fin(rng, "sekil_oruntusu", d, "❓ olan satırda kaç simge olmalı?", "%d simge" % ans, w, exp, vis)
    if d in (3, 4) and rng.random() < 0.5:
        # karelere benzer: satır sayıları kare sayılar
        n0 = 1 if d == 3 else rng.choice([1, 2])
        counts = [(n0 + i) ** 2 for i in range(4)]
        shown, ans = counts[:3], counts[3]
        vis = "\n".join(e * c for c in shown) + "\n❓"
        w = ["%d simge" % x for x in nd(ans, [shown[-1] + (shown[-1] - shown[-2]), shown[-1] + 2 * (n0 + 2) + 1 + 2])]
        exp = "Satırlardaki simge sayıları %s: bunlar kare sayılar (%d×%d, %d×%d, ...). Sıradaki %d×%d = %d." % (
            ", ".join(str(c) for c in shown), n0, n0, n0 + 1, n0 + 1, n0 + 3, n0 + 3, ans)
        return fin(rng, "sekil_oruntusu", d, "❓ olan satırda kaç simge olmalı?", "%d simge" % ans, w, exp, vis)
    # büyüyen dizi: satır k = döngünün ilk (m*k) elemanı
    if d == 3:
        m, per, rows_shown = 2, 1, 4
    elif d == 4:
        m, per, rows_shown = 3, 1, 5
    else:
        m, per, rows_shown = 3, 2, 4
    for _ in range(100):
        unit = [rng.choice(EMO_POOL) for _ in range(m)]
        if len(set(unit)) == m:
            break
    cyc = lambda n: "".join(unit[i % m] for i in range(n))
    rows = [cyc(per * (i + 1)) for i in range(rows_shown + 1)]
    ans = rows[-1]
    shown = rows[:-1]
    vis = "\n".join(shown) + "\n❓"
    wrong = []
    a2 = list(ans)
    # ekran emoji birden çok kod noktası olabilir: yapıyı liste olarak tut
    seq_ans = [unit[i % m] for i in range(per * (rows_shown + 1))]
    for pos in (len(seq_ans) - 1, len(seq_ans) - 2, 0):
        alt = list(seq_ans)
        others = [x for x in unit if x != alt[pos]]
        alt[pos] = others[0]
        wrong.append("".join(alt))
    wrong.append("".join(seq_ans[:-1]))
    wrong.append("".join(seq_ans + [unit[len(seq_ans) % m]]))
    wrong.append("".join(seq_ans[:-1] + [unit[(len(seq_ans) + 1) % m]]))
    exp = "Her satırda %s grubunun sırası devam ediyor ve satır %s uzuyor. Son satır %d simgeli: %s." % (
        " ".join(unit), "1 simge" if per == 1 else "2 simge", len(seq_ans), " ".join(seq_ans))
    return fin(rng, "sekil_oruntusu", d, "❓ olan satırın tamamı hangisi olmalı?", ans, wrong, exp, vis)


DIRS = ["⬆️", "➡️", "⬇️", "⬅️"]
MOON = ["🌑", "🌒", "🌓", "🌔", "🌕", "🌖", "🌗", "🌘"]


def s_rotate(rng, d):
    if d == 2:
        step = rng.choice([1, 3])
        d0 = rng.randint(0, 3)
        seq = [DIRS[(d0 + step * i) % 4] for i in range(7)]
        ans = seq[6]
        vis = " ".join(seq[:6]) + " ❓"
        wrong = [x for x in DIRS if x != ans]
        exp = "Ok her adımda %s çeyrek tur dönüyor. Sıradaki ok %s." % ("saat yönünde" if step == 1 else "saat yönünün tersine", ans)
        return fin(rng, "sekil_oruntusu", d, "Dönen örüntüde ❓ yerine hangi ok gelir?", ans, wrong, exp, vis)
    if d == 3:
        step = rng.choice([1, 2, 3, 1])
        d0 = rng.randint(0, 7)
        seq = [MOON[(d0 + step * i) % 8] for i in range(7)]
        ans = seq[6]
        vis = " ".join(seq[:6]) + " ❓"
        wrong = [MOON[(MOON.index(ans) + t) % 8] for t in (1, -1, 2, -2, 3)]
        exp = "Ay her adımda sekiz şekilli döngüde %d adım ilerliyor (🌑🌒🌓🌔🌕🌖🌗🌘 sırası). Sıradaki %s." % (step, ans)
        return fin(rng, "sekil_oruntusu", d, "Ay'ın şekilleri bir kurala göre değişiyor. ❓ yerine hangisi gelir?", ans, wrong, exp, vis)
    d0 = rng.randint(0, 3)
    if d == 4:
        steps = [1, 2] * 4
        desc = "sırayla çeyrek tur, yarım tur, çeyrek tur, yarım tur ... (saat yönünde)"
    else:
        steps = [1, 2, 3, 4, 5, 6, 7]
        desc = "her seferinde bir çeyrek tur daha fazla (1, 2, 3, 4, ... çeyrek tur)"
    pos = [d0]
    for s in steps:
        pos.append((pos[-1] + s) % 4)
    n_show = 6 if d == 5 else 7
    seq = [DIRS[p] for p in pos]
    ans = seq[n_show]
    vis = " ".join(seq[:n_show]) + " ❓"
    wrong = [x for x in DIRS if x != ans]
    exp = "Ok her adımda saat yönünde dönüyor: %s. Bu kuralı sürdürürsek sıradaki ok %s olur." % (desc, ans)
    return fin(rng, "sekil_oruntusu", d, "Ok bir kurala göre dönüyor. ❓ yerine hangi ok gelir?", ans, wrong, exp, vis)


def s_matrix(rng, d):
    if d == 3:
        n = 3
        unit = rng.sample(EMO_POOL, 3)
        s = rng.choice([1, 2])
        grid = [[unit[(i * s + j) % 3] for j in range(3)] for i in range(3)]
        hr, hc = rng.randint(0, 2), rng.randint(0, 2)
        ans = grid[hr][hc]
        vis = "\n".join(" ".join("❓" if (i, j) == (hr, hc) else grid[i][j] for j in range(3)) for i in range(3))
        wrong = [x for x in unit if x != ans] + [x for x in EMO_POOL if x not in unit]
        exp = "Her satırda ve her sütunda 3 simgenin hepsi birer kez var. ❓'nın satırında %s zaten var; eksik olan simge %s." % (
            " ve ".join(x for x in grid[hr][:hc] + grid[hr][hc + 1:]), ans)
        return fin(rng, "sekil_oruntusu", d, "Tablodaki kuralı bul. ❓ yerine hangi simge gelmelidir?", ans, wrong, exp, vis)
    if d == 4 and rng.random() < 0.5:
        n = 4
        unit = rng.sample(EMO_POOL, 4)
        s = rng.choice([1, 3])
        grid = [[unit[(i * s + j) % 4] for j in range(4)] for i in range(4)]
        hr, hc = rng.randint(1, 3), rng.randint(0, 3)
        ans = grid[hr][hc]
        vis = "\n".join(" ".join("❓" if (i, j) == (hr, hc) else grid[i][j] for j in range(4)) for i in range(4))
        wrong = [x for x in unit if x != ans] + [x for x in EMO_POOL if x not in unit]
        exp = "Her satırda ve her sütunda 4 simgenin hepsi birer kez var. ❓'nın satırında olmayan simge %s." % ans
        return fin(rng, "sekil_oruntusu", d, "4×4 tabloda ❓ yerine hangi simge gelmelidir?", ans, wrong, exp, vis)
    if d == 4:
        # satır = renk, sütun = şekil
        rows_c = rng.sample(range(4), 3)
        cols_s = [0, 1, 2]
        rng.shuffle(cols_s)
        grid = [[SH[cols_s[j]][rows_c[i]] for j in range(3)] for i in range(3)]
        hr, hc = rng.randint(0, 2), rng.randint(0, 2)
        ans = grid[hr][hc]
        vis = "\n".join(" ".join("❓" if (i, j) == (hr, hc) else grid[i][j] for j in range(3)) for i in range(3))
        wrong = [SH[cols_s[hc]][c] for c in range(4) if c != rows_c[hr]] + [SH[s][rows_c[hr]] for s in range(3) if s != cols_s[hc]]
        wrong = sorted(set(wrong), key=wrong.index)
        exp = "Her SATIRDA renk hep aynı (%s). Her SÜTUNDA şekil hep aynı (%s). Demek ki ❓ yerine %s renkli %s gelir: %s." % (
            COL_NAME[rows_c[hr]], SH_NAME[cols_s[hc]], COL_NAME[rows_c[hr]], SH_NAME[cols_s[hc]], ans)
        return fin(rng, "sekil_oruntusu", d, "Tabloda iki kural var: renk ve şekil. ❓ yerine hangisi gelir?", ans, wrong, exp, vis)
    if d == 5 and rng.random() < 0.5:
        # iki ? : satır rengi, sütun şekli
        rows_c = rng.sample(range(4), 4)
        cols_s = [0, 1, 2]
        rng.shuffle(cols_s)
        grid = [[SH[cols_s[j]][rows_c[i]] for j in range(3)] for i in range(4)]
        r1, r2 = rng.sample(range(4), 2)
        c1, c2 = rng.sample(range(3), 2)
        holes = sorted([(r1, c1), (r2, c2)])
        vis = "\n".join(" ".join("❓" if (i, j) in holes else grid[i][j] for j in range(3)) for i in range(4))
        (ha, hb) = holes
        a, b = grid[ha[0]][ha[1]], grid[hb[0]][hb[1]]
        ans = "%s ve %s" % (a, b)
        wrong = ["%s ve %s" % (b, a)]
        wrong.append("%s ve %s" % (SH[cols_s[ha[1]]][rows_c[hb[0]]], b))
        wrong.append("%s ve %s" % (a, SH[cols_s[hb[1]]][rows_c[ha[0]]]))
        wrong.append("%s ve %s" % (SH[cols_s[hb[1]]][rows_c[ha[0]]], SH[cols_s[ha[1]]][rows_c[hb[0]]]))
        wrong.append("%s ve %s" % (SH[cols_s[ha[1]]][(rows_c[ha[0]] + 1) % 4], b))
        exp = "Her satırın rengi aynı, her sütunun şekli aynı. Birinci ❓: %s renkli %s = %s. İkinci ❓: %s renkli %s = %s." % (
            COL_NAME[rows_c[ha[0]]], SH_NAME[cols_s[ha[1]]], a, COL_NAME[rows_c[hb[0]]], SH_NAME[cols_s[hb[1]]], b)
        return fin(rng, "sekil_oruntusu", d, "Tabloda iki ❓ var. Önce üstteki, sonra alttaki ❓ olacak şekilde hangi ikili doğrudur?", ans, wrong, exp, vis)
    # sayı tablosu: üçüncü sütun kuralı
    RULE_T = [("a + b", lambda a, b: a + b), ("a × b", lambda a, b: a * b), ("a + b + 1", lambda a, b: a + b + 1),
              ("2a + b", lambda a, b: 2 * a + b), ("a × 2 + b × 2", lambda a, b: 2 * a + 2 * b), ("a × b − 1", lambda a, b: a * b - 1),
              ("a − b", lambda a, b: a - b), ("a + 2b", lambda a, b: a + 2 * b)]
    pool = RULE_T[:3] if d == 4 else RULE_T[3:]
    nm_, fn = rng.choice(pool)
    for _ in range(100):
        rows = []
        for _i in range(4):
            a, b = rng.randint(2, 9), rng.randint(1, 6)
            if nm_ == "a − b" and a <= b:
                a, b = b + 1, a
            rows.append((a, b, fn(a, b)))
        if len({(r[0], r[1]) for r in rows}) < 4:
            continue
        ok = True
        ans = rows[3][2]
        for n2, f2 in RULE_T:
            if all(f2(r[0], r[1]) == r[2] for r in rows[:3]) and f2(rows[3][0], rows[3][1]) != ans:
                ok = False
        if ok:
            break
    else:
        return None
    vis = "\n".join("%d  %d  %d" % r for r in rows[:3]) + "\n%d  %d  ❓" % (rows[3][0], rows[3][1])
    w = nd(ans, [rows[3][0] + rows[3][1], rows[3][0] * rows[3][1], rows[3][0] + rows[3][1] + 1])
    exp = "Her satırda üçüncü sayı, ilk iki sayıdan şu kuralla bulunuyor: %s. Son satır: %d, %d → %d." % (nm_, rows[3][0], rows[3][1], ans)
    return fin(rng, "sekil_oruntusu", d, "Tablodaki her satır aynı kurala uyuyor. ❓ kaçtır?", ans, w, exp, vis)


def s_dual(rng, d):
    shapes = rng.sample(range(3), 3)
    if d == 4:
        ps, pc = 2, 3
        cols = rng.sample(range(4), 3)
        shp = shapes[:2]
        n_show = 8
        item = lambda i: SH[shp[i % ps]][cols[i % pc]]
        desc = "şekil %d adımda bir değişiyor (%s, %s), renk %d renk sırayla dönüyor" % (
            1, SH_NAME[shp[0]], SH_NAME[shp[1]], pc)
    else:
        pc = 4
        cols = rng.sample(range(4), 4)
        shp = shapes
        n_show = 9
        item = lambda i: SH[shp[(i // pc) % 3]][cols[i % pc]]
        desc = "renk 4'lü sırayla dönüyor; şekil her tur bitince değişiyor"
    seq = [item(i) for i in range(n_show + 1)]
    ans = seq[n_show]
    vis = " ".join(seq[:n_show]) + " ❓"
    wrong = []
    for sidx in range(3):
        for c in range(4):
            e = SH[sidx][c]
            if e != ans:
                wrong.append((0 if (sidx == (shp[(n_show // pc) % 3] if d == 5 else shp[n_show % 2]) or c == (cols[n_show % pc])) else 1, len(wrong), e))
    wrong.sort()
    wrong = [e for _, _, e in wrong]
    if d == 4:
        exp = "İki özelliğe ayrı bak. Renkler %s diye 3'lü tekrar ediyor, şekiller %s-%s diye ikili tekrar ediyor. %d. simge: %s." % (
            " ".join(SH[shp[0]][c] if False else COL_NAME[c] for c in cols), SH_NAME[shp[0]], SH_NAME[shp[1]], n_show + 1, ans)
    else:
        exp = "İki özelliğe ayrı bak. Renkler %s diye 4'lü tekrar ediyor; şekil her 4 simgede bir değişiyor (%s → %s → %s). %d. simge: %s." % (
            " ".join(COL_NAME[c] for c in cols), SH_NAME[shp[0]], SH_NAME[shp[1]], SH_NAME[shp[2]], n_show + 1, ans)
    return fin(rng, "sekil_oruntusu", d, "Renk ve şekil birlikte değişiyor. ❓ yerine hangisi gelir?", ans, wrong, exp, vis)


# ====================================================================== MANTIKSAL SIRALAMA
def _fr_boy(hi):
    return (lambda y: nm(y, "abl") + (" uzun" if hi else " kısa"))


ATTRS = [
    dict(hi=lambda y: nm(y, "abl") + " uzun", lo=lambda y: nm(y, "abl") + " kısa", top="En uzun kim?", bot="En kısa kim?",
         kq=lambda k: "Uzundan kısaya sıralarsak %d. kim olur?" % k, cq=lambda x: "Kaç kişi %s uzun?" % nm(x, "abl")),
    dict(hi=lambda y: nm(y, "abl") + " hızlı", lo=lambda y: nm(y, "abl") + " yavaş", top="En hızlı kim?", bot="En yavaş kim?",
         kq=lambda k: "Hızlıdan yavaşa sıralarsak %d. kim olur?" % k, cq=lambda x: "Kaç kişi %s hızlı?" % nm(x, "abl")),
    dict(hi=lambda y: nm(y, "abl") + " ağır", lo=lambda y: nm(y, "abl") + " hafif", top="En ağır kim?", bot="En hafif kim?",
         kq=lambda k: "Ağırdan hafife sıralarsak %d. kim olur?" % k, cq=lambda x: "Kaç kişi %s ağır?" % nm(x, "abl")),
    dict(hi=lambda y: nm(y, "abl") + " önce bitirdi", lo=lambda y: nm(y, "abl") + " sonra bitirdi", top="Yarışı kim kazandı (ilk bitirdi)?",
         bot="Yarışı en son kim bitirdi?", kq=lambda k: "Yarışı %d. sırada bitiren kim?" % k,
         cq=lambda x: "Kaç kişi %s önce bitirdi?" % nm(x, "abl")),
    dict(hi=lambda y: nm(y, "gen") + " önünde", lo=lambda y: nm(y, "gen") + " arkasında", top="Sırada en önde kim var?",
         bot="Sırada en arkada kim var?", kq=lambda k: "Baştan %d. sırada kim var?" % k, cq=lambda x: "Kaç kişi %s önünde?" % nm(x, "gen")),
]


def _determined(names, cons, answer_fn):
    res = None
    for perm in permutations(names):
        rk = {p: i for i, p in enumerate(perm)}
        if all(rk[a] < rk[b] for a, b in cons):
            r = answer_fn(perm)
            if res is None:
                res = r
            elif res != r:
                return None
    return res


def l_order(rng, d):
    n = {2: 3, 3: 4, 4: 5, 5: 5}[d]
    at = rng.choice(ATTRS)
    for _ in range(200):
        names = rng.sample(NAMES, n)
        order = list(names)  # order[0] en üst
        rank = {p: i for i, p in enumerate(order)}
        # soru
        if d <= 3:
            qk = rng.choice(["top", "bot"])
        elif d == 4:
            qk = rng.choice(["top", "bot", "kth"])
        else:
            qk = rng.choice(["kth", "count", "kth"])
        if qk == "top":
            qtxt, afn, ans = at["top"], (lambda perm: perm[0]), order[0]
        elif qk == "bot":
            qtxt, afn, ans = at["bot"], (lambda perm: perm[-1]), order[-1]
        elif qk == "kth":
            k = rng.randint(2, n - 1) if d == 5 or rng.random() < 0.5 else 3
            qtxt, afn, ans = at["kq"](k), (lambda perm, k=k: perm[k - 1]), order[k - 1]
        else:
            x = rng.choice(order[1:-1])
            qtxt = at["cq"](x)
            afn = lambda perm, x=x: perm.index(x)
            ans = rank[x]
        # ifadeler
        pool = []
        for i in range(n - 1):
            a, b = order[i], order[i + 1]
            pool.append(("simple", a, b, [(a, b)]))
        if d >= 3:
            for i in range(1, n - 1):
                x, z, y = order[i], order[i - 1], order[i + 1]  # z üstte, y altta
                pool.append(("ama", x, (y, z), [(x, y), (z, x)]))
        if d >= 4:
            for i in range(n):
                for j in range(i + 2, n):
                    pool.append(("simple", order[i], order[j], [(order[i], order[j])]))
        rng.shuffle(pool)
        if d <= 3:
            chosen = [p for p in pool if p[0] == "simple" and rank[p[1]] + 1 == rank[p[2]]]
            if d == 3 and rng.random() < 0.5:
                ama = [p for p in pool if p[0] == "ama"]
                if ama:
                    a0 = ama[0]
                    cons = a0[3]
                    chosen = [a0] + [p for p in chosen if not (p[3][0] in cons)]
                    # tamamlayıcı komşu ifadeleri koru
                    covered = set(cons)
                    chosen = [a0] + [p for p in pool if p[0] == "simple" and rank[p[1]] + 1 == rank[p[2]] and p[3][0] not in covered]
        else:
            chosen = []
            for p in pool:
                chosen.append(p)
                allc = [c for q in chosen for c in q[3]]
                if _determined(names, allc, afn) is not None:
                    break
            else:
                continue
            # budama
            for p in list(chosen):
                rest = [q for q in chosen if q is not p]
                allc = [c for q in rest for c in q[3]]
                if rest and _determined(names, allc, afn) is not None:
                    chosen = rest
            if d == 4 and (len(chosen) < n - 1 or len(chosen) > n + 1):
                continue
            if d == 5 and not (any(q[0] == "ama" for q in chosen) and 3 <= len(chosen) <= n):
                continue
        allc = [c for q in chosen for c in q[3]]
        if _determined(names, allc, afn) != ans:
            continue
        break
    else:
        return None
    sents = []
    for kind, a, b, _c in chosen:
        if kind == "simple":
            if rng.random() < 0.5:
                sents.append("%s, %s." % (a, at["hi"](b)))
            else:
                sents.append("%s, %s." % (b, at["lo"](a)))
        else:
            y, z = b
            sents.append("%s, %s ama %s." % (a, at["hi"](y), at["lo"](z)))
    rng.shuffle(sents)
    text = " ".join(sents) + " " + qtxt
    if qk == "count":
        w = [x for x in range(n) if x != ans]
        corr = str(ans)
    else:
        w = [p for p in names if p != ans]
        corr = ans
    expl_order = " > ".join(order)
    exp = "Bilgileri birleştirince sıra (en üstten en alta): %s. " % expl_order
    if qk == "count":
        exp += "%s üstünde %d kişi var." % (nm(x, "gen"), ans)
    else:
        exp += "İstenen kişi: %s." % ans
    nopt = None
    return fin(rng, "mantiksal_siralama", d, text, corr, w, exp, None, nopt)


# ====================================================================== MANTIKSAL ÇIKARIM
CTX = [
    dict(obj="lamba", cond="yanarsa", aor="yanar", past="yandı", neg="yanmadı", part="yanmış"),
    dict(obj="bayrak", cond="kalkarsa", aor="kalkar", past="kalktı", neg="kalkmadı", part="kalkmış"),
    dict(obj="çiçek", cond="açarsa", aor="açar", past="açtı", neg="açmadı", part="açmış"),
    dict(obj="kapı", cond="açılırsa", aor="açılır", past="açıldı", neg="açılmadı", part="açılmış"),
]
COLS_W = ["kırmızı", "mavi", "sarı", "yeşil", "mor", "turuncu"]


def _entails(props, rules, facts, query):
    """True/False/None (bilinemez)."""
    vals = set()
    for assign in product([False, True], repeat=len(props)):
        a = dict(zip(props, assign))
        if all((not a[x]) or a[y] for x, y in rules) and all(a[p] == v for p, v in facts):
            vals.add(a[query])
    if len(vals) == 1:
        return vals.pop()
    return None


def c_cond(rng, d):
    ctx = rng.choice(CTX)
    typ = {2: ["fwd1", "unk1"], 3: ["fwd2", "contra1", "unk1"], 4: ["fwd3", "contra2", "unk2", "den2"],
           5: ["contra3", "branch", "merge", "fwd_distract"]}[d]
    t = typ[rng.randint(0, len(typ) - 1)]
    cols = rng.sample(COLS_W, 5)
    p = cols
    rules, facts, query, expect = [], [], None, None
    if t == "fwd1":
        rules = [(p[0], p[1])]; facts = [(p[0], True)]; query = p[1]; expect = True
    elif t == "unk1":
        rules = [(p[0], p[1])]; facts = [(p[1], True)]; query = p[0]; expect = None
    elif t == "fwd2":
        rules = [(p[0], p[1]), (p[1], p[2])]; facts = [(p[0], True)]; query = p[2]; expect = True
    elif t == "contra1":
        rules = [(p[0], p[1])]; facts = [(p[1], False)]; query = p[0]; expect = False
    elif t == "fwd3":
        rules = [(p[0], p[1]), (p[1], p[2]), (p[2], p[3])]; facts = [(p[0], True)]; query = p[3]; expect = True
    elif t == "contra2":
        rules = [(p[0], p[1]), (p[1], p[2])]; facts = [(p[2], False)]; query = p[0]; expect = False
    elif t == "unk2":
        rules = [(p[0], p[1]), (p[1], p[2])]; facts = [(p[2], True)]; query = p[0]; expect = None
    elif t == "den2":
        rules = [(p[0], p[1]), (p[1], p[2])]; facts = [(p[0], False)]; query = p[2]; expect = None
    elif t == "contra3":
        rules = [(p[0], p[1]), (p[1], p[2]), (p[2], p[3])]; facts = [(p[3], False)]; query = p[0]; expect = False
    elif t == "branch":
        rules = [(p[0], p[1]), (p[1], p[2]), (p[0], p[3])]; facts = [(p[2], False)]; query = p[3]; expect = None
    elif t == "merge":
        rules = [(p[0], p[2]), (p[1], p[2]), (p[2], p[3])]; facts = [(p[3], False)]; query = rng.choice([p[0], p[1]]); expect = False
    else:
        rules = [(p[0], p[1]), (p[1], p[2]), (p[3], p[2]), (p[3], p[4])]; facts = [(p[0], True)]; query = p[2]; expect = True
        if rng.random() < 0.5:
            facts = [(p[4], False)]
            query = p[3]
            expect = False
    used = []
    for r in rules:
        for x in r:
            if x not in used:
                used.append(x)
    for f in facts:
        if f[0] not in used:
            used.append(f[0])
    if query not in used:
        used.append(query)
    got = _entails(used, rules, facts, query)
    if got is not expect:
        return None
    rr = list(rules)
    rng.shuffle(rr)
    sents = ["%s %s %s, %s %s %s." % (x.capitalize(), ctx["obj"], ctx["cond"], y, ctx["obj"], ctx["aor"]) for x, y in rr]
    fs = []
    for pr, v in facts:
        fs.append("%s %s %s." % (pr.capitalize(), ctx["obj"], ctx["past"] if v else ctx["neg"]))
    text = " ".join(sents + fs) + " %s %s %s mıdır?" % (query.capitalize(), ctx["obj"], ctx["part"]) if False else \
        " ".join(sents + fs) + " %s %s %s?" % (query.capitalize(), ctx["obj"], ctx["part"] + " " + qmi(ctx["part"]))
    ans = {True: "Evet", False: "Hayır", None: "Bilinemez"}[expect]
    why = {
        "fwd1": "Kural doğrudan uygulanır.", "fwd2": "Kuralları sırayla uygula: ilki olunca ikincisi, ikincisi olunca üçüncüsü olur.",
        "fwd3": "Kuralları zincir gibi sırayla uygula.", "contra1": "Sonuç olmadıysa sebep de olmamıştır: sebep olsaydı sonuç da olurdu.",
        "contra2": "Zinciri tersten izle: sondaki olmadıysa ondan önceki de olmamıştır, onun öncesi de olmamıştır.",
        "contra3": "Zinciri tersten izle: her halka bir öncekini de olmamış yapar.",
        "unk1": "Sonucun olması, sebebin olduğunu göstermez; başka bir yoldan da olabilir.",
        "unk2": "Sondaki olmuş olabilir ama bu, baştakinin olduğunu göstermez.",
        "den2": "Baştaki olmadıysa kural işlemez; sondaki yine de başka bir nedenle olmuş olabilir.",
        "branch": "Ortadaki olmadığı için baştaki de olmamıştır; ama baştaki olmasa da diğeri başka bir yolla olabilir. Kesin söylenemez." if False else
        "Zinciri tersten izlersek baştaki olmamıştır. Baştaki olmayınca diğer kural işlemez; o yüzden sorulanın olup olmadığı belli değildir.",
        "merge": "Sondaki olmadıysa ondan önceki olmamıştır; onu yaptırabilecek iki kural da çalışmamıştır, demek ki soruların ikisi de olmamıştır.",
        "fwd_distract": "Doğru zinciri izle; ilgisiz kurallar sonucu değiştirmez." if facts[0][1] else
        "Sondaki olmadığında, onu gerektiren başlangıç da olmamıştır.",
    }[t]
    return fin(rng, "mantiksal_cikarim", d, text, ans, [x for x in ["Evet", "Hayır", "Bilinemez"] if x != ans], why, None, nopt=3)


ITEMS = {
    "renk": [("kırmızı", "kırmızıyı"), ("mavi", "maviyi"), ("yeşil", "yeşili"), ("sarı", "sarıyı"), ("mor", "moru"), ("turuncu", "turuncuyu")],
    "hayvan": [("kedi", "kediyi"), ("köpek", "köpeği"), ("kuş", "kuşu"), ("balık", "balığı"), ("tavşan", "tavşanı"), ("at", "atı")],
    "meyve": [("elma", "elmayı"), ("muz", "muzu"), ("üzüm", "üzümü"), ("armut", "armudu"), ("çilek", "çileği"), ("kiraz", "kirazı")],
}
ITEM_Q = {"renk": "hangi rengi", "hayvan": "hangi hayvanı", "meyve": "hangi meyveyi"}


def c_elim(rng, d):
    n = {3: 3, 4: 4, 5: 5}[d] if d != 2 else 3
    if d == 2:
        n = 3
    cat = rng.choice(list(ITEMS))
    items = rng.sample(ITEMS[cat], n)
    people = rng.sample(NAMES, n)
    for _ in range(100):
        perm = list(range(n))
        rng.shuffle(perm)  # people[i] sever items[perm[i]]
        clue_pool = []
        for i in range(n):
            for j in range(n):
                pos = perm[i] == j
                clue_pool.append((i, j, pos))
        rng.shuffle(clue_pool)
        negw = {2: 0.5, 3: 0.55, 4: 0.8, 5: 0.9}[d]

        def sols(clues):
            out = []
            for q in permutations(range(n)):
                if all((q[i] == j) == pos for i, j, pos in clues):
                    out.append(q)
            return out
        chosen = []
        for c in clue_pool:
            if (c[2] and rng.random() > (1 - negw)) :
                continue
            if not c[2] and rng.random() > negw + 0.1:
                continue
            chosen.append(c)
            if len(sols(chosen)) == 1:
                break
        else:
            continue
        for c in list(chosen):
            rest = [x for x in chosen if x is not c]
            if rest and len(sols(rest)) == 1:
                chosen = rest
        lim = {2: (2, 3), 3: (3, 4), 4: (4, 6), 5: (5, 7)}[d]
        if not (lim[0] <= len(chosen) <= lim[1]):
            continue
        if d >= 4 and sum(1 for c in chosen if c[2]) > 1:
            continue
        # sorulan kişi için doğrudan olumlu ipucu olmasın
        direct = {c[0] for c in chosen if c[2]}
        cand_q = [i for i in range(n) if i not in direct]
        if not cand_q:
            continue
        qi = rng.choice(cand_q)
        break
    else:
        return None
    sents = []
    for i, j, pos in chosen:
        sents.append("%s %s %s." % (people[i], items[j][1], "sever" if pos else "sevmez"))
    rng.shuffle(sents)
    cat_w = {"renk": "renk", "hayvan": "hayvan", "meyve": "meyve"}[cat]
    intro = "%s ve %s birbirinden farklı birer %s seviyor: %s." % (", ".join(people[:-1]), people[-1], cat_w, ", ".join(it[0] for it in items))
    if rng.random() < 0.6:
        text = intro + " " + " ".join(sents) + " %s %s sever?" % (people[qi], ITEM_Q[cat])
        ans = items[perm[qi]][0]
        w = [it[0] for it in items if it[0] != ans]
    else:
        j = perm[qi]
        text = intro + " " + " ".join(sents) + " %s kim sever?" % items[j][1].capitalize()
        ans = people[qi]
        w = [p for p in people if p != ans]
    exp = "İpuçlarını eleyerek yerleştirince: " + ", ".join("%s → %s" % (people[i], items[perm[i]][0]) for i in range(n)) + "."
    return fin(rng, "mantiksal_cikarim", d, text, ans, w, exp, None)


TAX = [
    (("kedi", "hayvan", "canlı"), ("gül", "bitki", "canlı")),
]
CH = [("kedi", "hayvan", "canlı"), ("gül", "bitki", "canlı"), ("elma", "meyve", "yiyecek"), ("kare", "dörtgen", "şekil"),
      ("serçe", "kuş", "hayvan"), ("papatya", "çiçek", "bitki"), ("otobüs", "taşıt", "araç"), ("armut", "meyve", "yiyecek"),
      ("köpek", "hayvan", "canlı"), ("lale", "çiçek", "bitki"), ("dikdörtgen", "dörtgen", "şekil"), ("kamyon", "taşıt", "araç")]
DJ = [("gül", "bitki", "hayvan"), ("kedi", "hayvan", "bitki"), ("serçe", "kuş", "balık"), ("çilek", "meyve", "sebze"),
      ("kare", "dörtgen", "üçgen"), ("papatya", "çiçek", "hayvan"), ("elma", "meyve", "sebze"), ("balık", "hayvan", "bitki"),
      ("havuç", "sebze", "meyve"), ("lale", "çiçek", "kuş")]
INST = ["Pamuk", "Minnoş", "Karaoğlan", "Boncuk", "Tarçın", "Duman", "Fındık", "Zeytin"]
PROPS = [("kırmızı", "kırmızı"), ("büyük", "büyük"), ("hafif", "hafif"), ("parlak", "parlak"), ("yuvarlak", "yuvarlak"), ("yumuşak", "yumuşak")]
OBJS = ["balon", "top", "kutu", "taş", "kalem", "yastık"]


def c_class(rng, d):
    sub = "mantiksal_cikarim"
    if d == 3:
        t = rng.choice(["chain", "inst", "adj3"])
    elif d == 4:
        t = rng.choice(["contra", "adj4", "adj_unk"])
    else:
        t = rng.choice(["disj", "adj5", "disj2"])
    if t in ("chain", "inst", "contra"):
        a, b, c = rng.choice(CH)
        if t == "chain":
            text = "Her %s %s. Her %s %s. Hangisi kesin doğrudur?" % (a, cop_word(b), b, cop_word(c))
            ans = "Her %s %s." % (a, cop_word(c))
            w = ["Her %s %s." % (c, cop_word(a)), "Her %s %s." % (c, cop_word(b)), "Hiçbir %s %s değildir." % (a, c),
                 "Hiçbir %s %s değildir." % (a, b)]
            exp = "%s → %s → %s zinciri var. Her %s %s ise ve her %s %s ise her %s da %s." % (a, b, c, a, b, b, c, a, c)
        elif t == "inst":
            nme = rng.choice(INST)
            text = "Her %s %s. %s bir %s. Hangisi kesin doğrudur?" % (a, cop_word(b), nme, cop_word(a))
            ans = "%s bir %s." % (nme, cop_word(b))
            w = ["%s bir %s değildir." % (nme, b), "%s bir %s değildir." % (nme, a), "Hiçbir %s %s değildir." % (a, b),
                 "%s bir %s." % (nme, cop_word(c)) if False else "Her %s %s." % (b, cop_word(a))]
            exp = "%s bir %s ve her %s %s; o halde %s da bir %s." % (nme, a, a, cop_word(b), nme, b)
        else:
            nme = rng.choice(INST)
            text = "Her %s %s. %s bir %s değildir. Hangisi kesin doğrudur?" % (a, cop_word(b), nme, b)
            ans = "%s bir %s değildir." % (nme, a)
            w = ["%s bir %s." % (nme, cop_word(a)), "%s bir %s değildir." % (nme, c), "%s bir %s." % (nme, cop_word(c)),
                 "Her %s %s." % (b, cop_word(a))]
            exp = "Her %s %s. %s bir %s olsaydı, bir %s da olurdu. Ama %s bir %s değil; demek ki bir %s de değil. (%s bir %s olup olmadığı bilinmez.)" % (
                a, cop_word(b), nme, a, b, nme, b, a, nme, c)
        return fin(rng, sub, d, text, ans, w, exp)
    if t in ("adj3", "adj4", "adj_unk", "adj5"):
        (P, _), (Q, _), (R, _) = rng.sample(PROPS, 3)
        o = rng.choice(OBJS)
        op = plural(o)
        if t == "adj3":
            text = "Bütün %s %s %s. Bu %s %s. Bu %s %s?" % (P, op, cop_word(Q), o, cop_word(P), o, Q + " " + qmi(Q))
            ans, why = "Evet", "Bütün %s %s %s ve bu %s %s; o halde %s." % (P, op, cop_word(Q), o, cop_word(P), cop_word(Q))
        elif t == "adj4":
            text = "Bütün %s %s %s. Bu %s %s değil. Bu %s %s?" % (P, op, cop_word(Q), o, Q, o, P + " " + qmi(P))
            ans, why = "Hayır", "%s olsaydı %s %s olurdu. %s değil; demek ki %s %s değil." % (P.capitalize(), Q, dd(Q), Q.capitalize(), P, dd(P))
        elif t == "adj_unk":
            text = "Bütün %s %s %s. Bu %s %s. Bu %s %s?" % (P, op, cop_word(Q), o, cop_word(Q), o, P + " " + qmi(P))
            ans, why = "Bilinemez", "Kural yalnızca %s olanların %s olduğunu söylüyor. %s olan başka %s da olabilir." % (P, Q, Q.capitalize(), op)
        else:
            text = "Hiçbir %s %s %s değildir. Bütün %s %s %s. Bu %s %s. Bu %s %s?" % (P, o, Q, R, op, cop_word(P), o, cop_word(R), o, Q + " " + qmi(Q))
            ans, why = "Hayır", "%s olan %s, %s olamaz. Bu %s %s olduğuna göre %s %s; yani %s değildir." % (P.capitalize(), o, Q, o, R, P, dd(P), Q)
        return fin(rng, sub, d, text, ans, [x for x in ["Evet", "Hayır", "Bilinemez"] if x != ans], why, None, nopt=3)
    if t == "disj":
        a, b, c = rng.choice(DJ)
        text = "Her %s %s. Hiçbir %s %s değildir. Hangisi kesin doğrudur?" % (a, cop_word(b), b, c)
        ans = "Hiçbir %s %s değildir." % (a, c)
        w = ["Bazı %s %s." % (plural(a), cop_word(c)), "Her %s %s." % (a, cop_word(c)), "Her %s %s." % (c, cop_word(a)),
             "Hiçbir %s %s değildir." % (c, b) if False else "Her %s %s." % (b, cop_word(a))]
        exp = "Her %s bir %s. Hiçbir %s %s olamaz. O halde %s da %s olamaz." % (a, b, b, c, a, c)
        return fin(rng, sub, d, text, ans, w, exp)
    a, b, c = rng.choice(DJ)
    nme = rng.choice(INST)
    text = "Her %s %s. Hiçbir %s %s değildir. %s bir %s. Hangisi kesin doğrudur?" % (a, cop_word(b), b, c, nme, cop_word(a))
    ans = "%s bir %s değildir." % (nme, c)
    w = ["%s bir %s." % (nme, cop_word(c)), "%s bir %s değildir." % (nme, b), "%s bir %s değildir." % (nme, a),
         "Her %s %s." % (c, cop_word(a))]
    exp = "%s bir %s, her %s bir %s. Hiçbir %s %s değil. O halde %s da %s değildir." % (nme, a, a, b, b, c, nme, c)
    return fin(rng, sub, d, text, ans, w, exp)


def c_some(rng, d):
    """Bazı/hepsi yargıları (d4-d5)."""
    (P, _), (Q, _), (R, _) = rng.sample(PROPS, 3)
    o = rng.choice(OBJS)
    op = plural(o)
    if d == 4:
        text = "Bütün %s %s %s. Bazı %s %s. Hangisi kesin doğrudur?" % (P, op, cop_word(Q), op, cop_word(P))
        ans = "Bazı %s %s." % (op, cop_word(Q))
        w = ["Bütün %s %s." % (op, cop_word(Q)), "Hiçbir %s %s değildir." % (o, Q), "Bütün %s %s %s." % (Q, op, cop_word(P)),
             "Bütün %s %s." % (op, cop_word(P))]
        exp = "%s olan %s var ve hepsi %s. O halde en az bir %s %s. Diğer cümleler kesin değil." % (P.capitalize(), op, Q, o, cop_word(Q))
        return fin(rng, "mantiksal_cikarim", d, text, ans, w, exp)
    text = "Bütün %s %s %s. Bazı %s %s. Bazı %s %s. Hangisi kesin doğrudur?" % (P, op, cop_word(Q), op, cop_word(P), op, cop_word(R))
    ans = "Bazı %s %s." % (op, cop_word(Q))
    w = ["Bütün %s %s." % (op, cop_word(Q)), "Bazı %s %s %s." % (R, op, cop_word(Q)), "Bütün %s %s %s." % (R, op, cop_word(P)),
         "Hiçbir %s %s değildir." % (o, R)]
    exp = "Bazı %s %s ve bütün %s %s %s. O halde %s olanlar da var. \"Bazı %s %s\" ise bu bilgiyle birleşmediği için kesin değildir." % (
        op, cop_word(P), P, op, cop_word(Q), Q, R, op)
    return fin(rng, "mantiksal_cikarim", d, text, ans, w, exp)


FACTS = [("Bir haftada 7 gün vardır.", True), ("Bir yılda 12 ay vardır.", True), ("Üçgenin 3 kenarı vardır.", True),
         ("Karenin 3 köşesi vardır.", False), ("Bir saatte 60 dakika vardır.", True), ("Bir günde 12 saat vardır.", False),
         ("Kuşların 4 ayağı vardır.", False), ("Örümceğin 8 bacağı vardır.", True), ("Bir dakikada 100 saniye vardır.", False),
         ("Dikdörtgenin 4 köşesi vardır.", True), ("Kışın günler yaz günlerinden uzundur.", False), ("Su 0 derecenin altında buz olur.", True),
         ("Bir elin 6 parmağı vardır.", False), ("Dünya Güneş'in etrafında döner.", True), ("Bir çift ayakkabı 3 tanedir.", False)]


def _mk_stmt(rng, kind, truth, d):
    if kind == "arith":
        a, b = rng.randint(6, 40 if d >= 4 else 20), rng.randint(3, 25 if d >= 4 else 12)
        if rng.random() < 0.5:
            r = a + b
            sym = "+"
        else:
            a, b = max(a, b) + 1, min(a, b)
            r = a - b
            sym = "−"
        shown = r if truth else r + rng.choice([-3, -2, -1, 1, 2, 10, -10])
        if shown < 0:
            shown = r + 1
        return "%d %s %d = %d" % (a, sym, b, shown)
    if kind == "parity":
        n = rng.randint(11, 98)
        even = n % 2 == 0
        word = "çift" if (even == truth) else "tek"
        return "%d %s sayıdır" % (n, word) if False else "%s %s bir sayıdır" % (num_str := str(n), word)
    if kind == "compare":
        a, b = rng.sample(range(5, 99), 2)
        bigger, smaller = max(a, b), min(a, b)
        if truth:
            return "%d, %s büyüktür" % (bigger, nn(smaller, "abl"))
        return "%d, %s büyüktür" % (smaller, nn(bigger, "abl"))
    if kind == "double":
        a = rng.randint(3, 40)
        r = 2 * a
        shown = r if truth else r + rng.choice([-2, -1, 1, 2, 4])
        return "%s iki katı %s" % (nn(a, "gen"), nn(shown, "cop"))
    if kind == "half":
        a = 2 * rng.randint(3, 40)
        r = a // 2
        shown = r if truth else r + rng.choice([-2, -1, 1, 2, 5])
        return "%s yarısı %s" % (nn(a, "gen"), nn(shown, "cop"))
    if kind == "two":
        a, b, c = rng.randint(10, 30), rng.randint(2, 9), rng.randint(2, 9)
        r = a + b - c
        shown = r if truth else r + rng.choice([-2, -1, 1, 2, c - b if c != b else 3])
        if shown == r and not truth:
            shown = r + 1
        return "%d + %d − %d = %d" % (a, b, c, shown)
    if kind == "mul":
        a, b = rng.randint(2, 9), rng.randint(2, 9)
        r = a * b
        shown = r if truth else r + rng.choice([-a, b, 1, -1, 2])
        return "%d × %d = %d" % (a, b, shown)
    if kind == "sumcmp":
        a, b, c, e = [rng.randint(3, 20) for _ in range(4)]
        if (a + b) == (c + e):
            e += 1
        left = (a + b) > (c + e)
        if truth == left:
            return "%d + %d işlemi %d + %d işleminden büyüktür" % (a, b, c, e)
        return "%d + %d işlemi %d + %d işleminden küçüktür" % (a, b, c, e) if left else "%d + %d işlemi %d + %d işleminden küçüktür" % (a, b, c, e)
    raise ValueError(kind)


def _truth_of(stmt):
    return None


def c_truth(rng, d):
    kinds_by_d = {2: ["fact", "parity", "arith"], 3: ["arith", "parity", "compare", "double", "fact"],
                  4: ["arith", "compare", "double", "half", "two", "parity"], 5: ["two", "mul", "sumcmp", "half", "double", "compare"]}
    kinds = kinds_by_d[d]
    mode = rng.choice(["one_true", "one_false"] if d <= 3 else ["one_true", "one_false", "count", "count"])
    chosen_kinds = rng.sample(kinds, min(4, len(kinds))) if len(kinds) >= 4 else [rng.choice(kinds) for _ in range(4)]
    if len(kinds) < 4:
        pass
    truths = [True, True, True, True]
    if mode == "one_true":
        truths = [False] * 4
        truths[rng.randint(0, 3)] = True
    elif mode == "one_false":
        truths = [True] * 4
        truths[rng.randint(0, 3)] = False
    else:
        truths = [rng.random() < 0.5 for _ in range(4)]
    stmts = []
    seen_fact = set()
    for k, t in zip(chosen_kinds, truths):
        if k == "fact":
            pool = [f for f in FACTS if f[1] == t and f[0] not in seen_fact]
            f = rng.choice(pool)
            seen_fact.add(f[0])
            stmts.append(f[0])
        else:
            s = _mk_stmt(rng, k, t, d)
            stmts.append(s + ".")
    if len(set(stmts)) < 4:
        return None
    # doğrulama: sayı ifadeleri kodla hesaplansın
    tv = [_eval_stmt(s, t) for s, t in zip(stmts, truths)]
    if tv != truths:
        return None
    if mode == "one_true":
        ans = stmts[truths.index(True)]
        txt = "Aşağıdaki cümlelerden hangisi DOĞRUDUR?"
        exp = "Cümleleri tek tek kontrol edince yalnızca bu cümle doğru çıkıyor: %s" % ans
        return fin(rng, "mantiksal_cikarim", d, txt, ans, [s for s in stmts if s != ans], exp, None, nopt=4)
    if mode == "one_false":
        ans = stmts[truths.index(False)]
        txt = "Aşağıdaki cümlelerden hangisi YANLIŞTIR?"
        exp = "Cümleleri tek tek kontrol edince yalnızca bu cümle yanlış çıkıyor: %s" % ans
        return fin(rng, "mantiksal_cikarim", d, txt, ans, [s for s in stmts if s != ans], exp, None, nopt=4)
    cnt = sum(truths)
    vis = "\n".join("%d) %s" % (i + 1, s) for i, s in enumerate(stmts))
    exp = "Cümleleri tek tek kontrol edelim: " + "; ".join("%d) %s" % (i + 1, "doğru" if t else "yanlış") for i, t in enumerate(truths)) + ". Doğru olan %d cümle var." % cnt
    return fin(rng, "mantiksal_cikarim", d, "Aşağıdaki cümlelerden kaç tanesi doğrudur?", cnt, [x for x in range(5) if x != cnt], exp, vis, nopt=4)


def _eval_stmt(s, intended):
    """Sayısal cümleleri bağımsız olarak yeniden değerlendirir; olgusal cümleler niyete göre."""
    import re
    s0 = s.rstrip(".")
    m = re.fullmatch(r"(\d+) ([+−×]) (\d+) = (\d+)", s0)
    if m:
        a, op, b, r = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
        return {"+": a + b, "−": a - b, "×": a * b}[op] == r
    m = re.fullmatch(r"(\d+) \+ (\d+) − (\d+) = (\d+)", s0)
    if m:
        a, b, c, r = map(int, m.groups())
        return a + b - c == r
    m = re.fullmatch(r"(\d+) (çift|tek) bir sayıdır", s0)
    if m:
        n = int(m.group(1))
        return (n % 2 == 0) == (m.group(2) == "çift")
    m = re.fullmatch(r"(\d+), (\d+)'\w+ büyüktür", s0)
    if m:
        return int(m.group(1)) > int(m.group(2))
    m = re.fullmatch(r"(\d+)'\w+ iki katı (\d+)'\w+", s0)
    if m:
        return 2 * int(m.group(1)) == int(m.group(2))
    m = re.fullmatch(r"(\d+)'\w+ yarısı (\d+)'\w+", s0)
    if m:
        return int(m.group(1)) // 2 == int(m.group(2)) and int(m.group(1)) % 2 == 0
    m = re.fullmatch(r"(\d+) \+ (\d+) işlemi (\d+) \+ (\d+) işleminden (büyüktür|küçüktür)", s0)
    if m:
        a, b, c, e = map(int, m.groups()[:4])
        return ((a + b) > (c + e)) == (m.group(5) == "büyüktür")
    return intended


def c_boxes(rng, d):
    n = 3 if d == 4 else 4
    names = [("kırmızı", "🟥"), ("mavi", "🟦"), ("yeşil", "🟩"), ("sarı", "🟨")][:n]
    for _ in range(300):
        labels = []
        for i in range(n):
            kind = rng.choice(["at", "not"])
            j = rng.randrange(n) if rng.random() < 0.6 else i
            labels.append((kind, j))
        need = 1  # yalnızca bir etiket doğru
        locs = []
        for b in range(n):
            tc = 0
            for kind, j in labels:
                tv = (b == j) if kind == "at" else (b != j)
                tc += tv
            if tc == need:
                locs.append(b)
        if len(locs) == 1:
            # ilk bakışta bariz olmasın: tek 'at' etiketi doğru ise sınırla
            break
    else:
        return None
    b = locs[0]
    lines = []
    for i, (kind, j) in enumerate(labels):
        if j == i:
            phrase = "Top bu kutuda." if kind == "at" else "Top bu kutuda değil."
        else:
            phrase = "Top %s kutuda." % names[j][0] if kind == "at" else "Top %s kutuda değil." % names[j][0]
        lines.append("%s %s kutu: \"%s\"" % (names[i][1], names[i][0], phrase))
    text = "Bir kutuda top saklı. Kutuların üzerindeki yazılardan yalnızca BİRİ doğru, diğerleri yanlış. Top hangi kutuda?"
    ans = "%s kutu" % names[b][0]
    w = ["%s kutu" % nme for k, (nme, _e) in enumerate(names) if k != b]
    exp = "Her kutu için 'top burada olsaydı kaç yazı doğru olurdu?' diye bak. Yalnızca %s kutuda tam 1 yazı doğru oluyor." % names[b][0]
    return fin(rng, "mantiksal_cikarim", d, text, ans, w, exp, "\n".join(lines))


# ====================================================================== ANALOJİ
REL = [
    ("zıt", "birbirinin zıddı", [("büyük", "küçük"), ("uzun", "kısa"), ("ağır", "hafif"), ("açık", "kapalı"), ("ıslak", "kuru"),
                              ("hızlı", "yavaş"), ("sıcak", "soğuk"), ("dolu", "boş"), ("gündüz", "gece"), ("tok", "aç")]),
    ("alet", "görevi", [("kalem", "yazmak"), ("makas", "kesmek"), ("fırça", "boyamak"), ("süpürge", "süpürmek"), ("kulak", "duymak"),
                      ("göz", "görmek"), ("burun", "koklamak"), ("diş", "çiğnemek")]),
    ("yavru", "yavrusu", [("inek", "buzağı"), ("koyun", "kuzu"), ("at", "tay"), ("tavuk", "civciv"), ("keçi", "oğlak")]),
    ("ev", "yaşadığı yer", [("arı", "kovan"), ("kuş", "yuva"), ("köpek", "kulübe"), ("balık", "akvaryum"), ("aslan", "in")]),
    ("meslek", "çalıştığı yer", [("doktor", "hastane"), ("öğretmen", "okul"), ("aşçı", "mutfak"), ("çiftçi", "tarla"), ("kütüphaneci", "kütüphane")]),
    ("parca", "parçası olduğu şey", [("tekerlek", "araba"), ("yaprak", "ağaç"), ("sayfa", "kitap"), ("kanat", "kuş"), ("tuş", "klavye"), ("sayfa", "defter")]),
    ("urun", "verdiği ürün", [("inek", "süt"), ("arı", "bal"), ("tavuk", "yumurta"), ("koyun", "yün")]),
    ("renk", "rengi", [("muz", "sarı"), ("çim", "yeşil"), ("gökyüzü", "mavi"), ("kar", "beyaz"), ("domates", "kırmızı"), ("havuç", "turuncu")]),
    ("ses", "çıkardığı ses", [("kedi", "miyavlamak"), ("köpek", "havlamak"), ("kuş", "ötmek"), ("aslan", "kükremek")]),
]
REL_EXP = {
    "zıt": "Her çift birbirinin zıt anlamlısı.", "alet": "İlk sözcük, ikinci sözcüğü yapmaya yarar.",
    "yavru": "İkinci sözcük, ilk hayvanın yavrusudur.", "ev": "İkinci sözcük, ilk canlının yaşadığı yerdir.",
    "meslek": "İkinci sözcük, ilk kişinin çalıştığı yerdir.", "parca": "İlk sözcük, ikinci şeyin bir parçasıdır.",
    "urun": "İlk hayvan, ikinci şeyi verir.", "renk": "İkinci sözcük, ilk şeyin rengidir.", "ses": "İlk hayvan, ikinci sesi çıkarır.",
}
DAYS = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
MONTHS = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]


def a_word(rng, d):
    if d <= 3:
        keys = ["zıt", "alet", "yavru", "ev", "meslek", "parca", "urun", "renk", "ses"]
        easy = ["zıt", "renk", "ses", "alet", "urun"]
        rel = REL[[r[0] for r in REL].index(rng.choice(easy if d == 2 else keys))]
        pairs = rel[2]
        (a, b), (c, e) = rng.sample(pairs, 2)
        same = [p[1] for p in pairs if p[1] != e]
        if d == 2:
            other = [p[1] for r in REL if r[0] != rel[0] for p in r[2]]
            w = rng.sample(other, 4)
        else:
            other = [p[1] for r in REL if r[0] != rel[0] for p in r[2]]
            w = same[:2] + rng.sample(other, 3)
        if b == e:
            return None
        vis = "%s : %s  ::  %s : ?" % (a, b, c)
        exp = "%s Yani %s ile %s arasındaki ilişki, %s ile ? arasında da var: %s." % (REL_EXP[rel[0]], a, b, c, e)
        w = [x for x in w if x != e]
        return fin(rng, "analoji", d, "İlişkiyi bul ve soru işaretini tamamla.", e, w, exp, vis)
    # d4: ters yön
    keys = ["yavru", "ev", "meslek", "parca", "urun", "alet"]
    rel = REL[[r[0] for r in REL].index(rng.choice(keys))]
    pairs = rel[2]
    (a, b), (c, e) = rng.sample(pairs, 2)
    if b == e or a == c:
        return None
    # ters: b : a :: e : ? -> c
    vis = "%s : %s  ::  %s : ?" % (b, a, e)
    w = [p[0] for p in pairs if p[0] != c] + [p[1] for p in pairs if p[1] != e] + [x for x in [c + "ler" if False else a]]
    w = [x for x in w if x != c]
    exp = "%s ile %s arasında '%s' ilişkisi var; ama bu kez sıra ters: ikinci söz, ilkinin %s. Aynı ters ilişki %s ile %s için de geçerli." % (
        a, b, REL_EXP[rel[0]].rstrip("."), "sahibi", e, c)
    exp = "Önce ilişkinin yönünü bul: %s ve %s (%s). Soruda yön tersine çevrilmiş: önce ikinci sözcük, sonra ilki yazılmış (%s, %s). Aynı ters yön %s için %s olur." % (
        a, b, REL_EXP[rel[0]].rstrip("."), b, a, e, c)
    return fin(rng, "analoji", d, "İlişkinin yönüne dikkat et ve soru işaretini tamamla.", c, w, exp, vis)


def a_seq(rng, d):
    which = rng.choice(["gun", "ay"])
    seq = DAYS if which == "gun" else MONTHS
    n = len(seq)
    step = {4: rng.choice([2, 3]), 5: rng.choice([3, 4, 5])}[d] if which == "ay" else {4: 2, 5: rng.choice([3, 4])}[d]
    back = d == 5 and rng.random() < 0.4
    sg = -step if back else step
    i, j = rng.sample(range(n), 2)
    if (i + sg) % n == j or (j + sg) % n == i:
        return None
    ans = seq[(j + sg) % n]
    vis = "%s : %s  ::  %s : ?" % (seq[i], seq[(i + sg) % n], seq[j])
    w = [seq[(j + sg + t) % n] for t in (1, -1, 2, -2, 3)]
    w = [x for x in w if x != ans]
    exp = "%s ile %s arasında %d adım var (%s doğru). Aynısını %s için yaparsak %s bulunur." % (
        seq[i], seq[(i + sg) % n], step, "geriye" if back else "ileriye", seq[j], ans)
    txt = "İlişkiyi bul (%s sırası döngüdür). Soru işaretini tamamla." % ("haftanın günleri" if which == "gun" else "ayların")
    return fin(rng, "analoji", d, txt, ans, w, exp, vis)


def a_num(rng, d):
    if d == 2:
        k = rng.randint(2, 6)
        fn, desc = (lambda n: n + k), "%d ekleniyor" % k
        ex = [rng.randint(2, 9)]
    elif d == 3:
        c = rng.choice(["x2", "x3", "half", "p10", "x5", "m4"])
        fn, desc = {"x2": (lambda n: n * 2, "2 ile çarpılıyor"), "x3": (lambda n: n * 3, "3 ile çarpılıyor"),
                    "half": (lambda n: n // 2, "yarısı alınıyor"), "p10": (lambda n: n + 10, "10 ekleniyor"),
                    "x5": (lambda n: n * 5, "5 ile çarpılıyor"), "m4": (lambda n: n - 4, "4 çıkarılıyor")}[c]
        ex = [rng.choice([6, 8, 10, 12, 14])] if c == "half" else [rng.randint(5 if c == "m4" else 2, 9)]
    else:
        pool = ["n*n", "n*n+1", "n*n-1", "2n+1", "3n-1", "4n+2", "n(n+1)", "digsum"] if d == 5 else ["n*n", "2n+1", "3n-1", "n*n+1"]
        if d == 4:
            pool = ["n*n", "2n+1", "3n-1", "digsum"]
        nmk = rng.choice(pool)
        fn = RULE_MAP[nmk]
        desc = {"n*n": "sayı kendisiyle çarpılıyor", "n*n+1": "sayı kendisiyle çarpılıp 1 ekleniyor", "n*n-1": "sayı kendisiyle çarpılıp 1 çıkarılıyor",
                "2n+1": "sayı 2 ile çarpılıp 1 ekleniyor", "3n-1": "sayı 3 ile çarpılıp 1 çıkarılıyor", "4n+2": "sayı 4 ile çarpılıp 2 ekleniyor",
                "n(n+1)": "sayı, kendisinden 1 büyük sayıyla çarpılıyor", "digsum": "rakamları toplanıyor"}[nmk]
        ex = sorted(rng.sample(range(10, 60) if nmk == "digsum" else range(2, 8), 2))
    for _ in range(100):
        q = rng.randint(4, 9) if d != 4 or True else 5
        if "rakam" in desc:
            q = rng.randint(10, 99)
        if q in ex:
            continue
        if d >= 4:
            ans = rule_unique(fn, ex, q)
        else:
            ans = fn(q)
        if ans is not None:
            break
    else:
        return None
    if len(ex) == 1:
        vis = "%d : %d  ::  %d : ?" % (ex[0], fn(ex[0]), q)
    else:
        vis = "%d : %d  ,  %d : %d  ::  %d : ?" % (ex[0], fn(ex[0]), ex[1], fn(ex[1]), q)
    w = nd(ans, [q + (fn(ex[0]) - ex[0]), q * 2, q + 1, fn(q) + 1])
    exp = "Kural: soldaki sayıdan sağdaki sayıya geçerken %s. Aynısı %d için: %d." % (desc, q, ans)
    return fin(rng, "analoji", d, "Sayılar arasındaki ilişkiyi bul ve soru işaretini tamamla.", ans, w, exp, vis)


# ====================================================================== FARKLI OLANI BUL
GROUPS = [
    (2, "meyve", ["elma", "armut", "muz", "çilek", "kiraz", "üzüm", "şeftali"], ["havuç", "patates", "soğan", "salatalık", "biber"],
     "Diğerleri meyve; %s ise sebze."),
    (2, "sebze", ["havuç", "patates", "soğan", "biber", "kabak", "domates?"], ["elma", "muz", "armut", "üzüm"], "Diğerleri sebze; %s ise meyve."),
    (2, "canlı", ["kedi", "ağaç", "balık", "kuş", "çiçek", "kurbağa"], ["taş", "masa", "kalem", "makas", "bulut"], "Diğerleri canlı; %s cansızdır."),
    (2, "ay", ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran"], ["pazartesi", "salı", "cuma", "pazar", "çarşamba"], "Diğerleri ay adı; %s ise haftanın günü."),
    (2, "giysi", ["kazak", "çorap", "pantolon", "gömlek", "ceket", "etek"], ["tabak", "bardak", "kaşık", "çatal"], "Diğerleri giysi; %s ise mutfak eşyası."),
    (3, "kara taşıtı", ["araba", "otobüs", "kamyon", "bisiklet", "tren", "motosiklet"], ["uçak", "gemi", "helikopter", "vapur"],
     "Diğerleri karada giden taşıt; %s karada gitmez."),
    (3, "yaz giysisi", ["şort", "tişört", "sandalet", "mayo", "şapka"], ["kaban", "bere", "bot", "atkı", "eldiven"], "Diğerleri yazın giyilir; %s ise kışlık."),
    (3, "su canlısı", ["balık", "yunus", "ahtapot", "balina", "deniz yıldızı"], ["kartal", "kedi", "tavşan", "aslan"], "Diğerleri suda yaşar; %s karada yaşar."),
    (3, "dörtgen", ["kare", "dikdörtgen", "yamuk", "eşkenar dörtgen"], ["üçgen", "daire", "yıldız"], "Diğerleri 4 kenarlı; %s 4 kenarlı değil."),
    (4, "yavru doğuran", ["inek", "koyun", "at", "keçi", "eşek"], ["tavuk", "ördek", "kaz", "hindi"], "Diğerleri yavru doğurur; %s yumurtlar."),
    (4, "uçan kuş", ["kartal", "serçe", "güvercin", "karga", "baykuş"], ["penguen", "devekuşu", "tavuk"], "Diğerleri uçabilir; %s uçamaz."),
    (4, "yazın giyilen/denizde", ["yüzme", "kürek", "güneş", "kum", "dalga"], ["kar", "kızak", "buz"], "Diğerleri yaz ve deniz ile ilgili; %s kış ile ilgili."),
    (4, "kış mevsimi", ["kar", "kızak", "buz", "soba", "kaban"], ["dondurma", "şemsiye?", "mayo", "deniz"], "Diğerleri kışla ilgili; %s yaz ile ilgili."),
    (4, "sert", ["taş", "demir", "cam", "tahta", "kaya"], ["pamuk", "sünger", "yastık", "bulut?"], "Diğerleri sert; %s yumuşaktır."),
]


def f_word(rng, d):
    cand = [g for g in GROUPS if g[0] == d]
    if not cand:
        return None
    g = rng.choice(cand)
    mem = [x for x in g[2] if "?" not in x]
    odds = [x for x in g[3] if "?" not in x]
    n = rng.choice([4, 5]) if d >= 3 else 4
    same = rng.sample(mem, n - 1)
    odd = rng.choice(odds)
    items = same + [odd]
    rng.shuffle(items)
    text = "Hangisi diğerlerinden farklıdır? " + ", ".join(items.copy())
    return fin(rng, "farkli_olani_bul", d, text, odd, [x for x in items if x != odd], g[4] % odd, None, nopt=n)


WORDS_LEN = {3: ["kuş", "göl", "gül", "dağ", "yol", "bal", "taş", "kar", "çam"], 4: ["kedi", "masa", "elma", "kuzu", "okul", "bulut", "ev?"],
             5: ["armut", "kalem", "bahçe", "çiçek", "sepet", "kitap"], 6: ["balina", "kelebek?", "çanta?"], 7: ["kelebek", "pencere", "arkadaş"]}
SYL_WORDS = ["kuş", "göl", "gül", "dağ", "taş", "kar", "kedi", "masa", "elma", "armut", "kalem", "çiçek", "okul", "bahçe", "sepet", "kitap",
             "araba", "pencere", "kelebek", "çocuk", "papatya", "ayakkabı", "bilgisayar", "kütüphane", "telefon", "öğretmen", "kaplumbağa"]


def _syl(w):
    return sum(1 for ch in w if ch in "aeıioöuü")


def f_wordlen(rng, d):
    mode = rng.choice(["len", "syl"]) if d == 4 else "syl"
    pool_all = [w for w in SYL_WORDS]
    if mode == "len":
        base = rng.choice([4, 5])
        same_pool = [w for w in pool_all if len(w) == base]
        odd_pool = [w for w in pool_all if len(w) in (base + 2, base + 3, base - 2) and len(w) > 2]
        key = lambda w: len(w)
        hint = "Harf sayılarına bak."
        what = "harf"
    else:
        base = rng.choice([2, 2, 3])
        same_pool = [w for w in pool_all if _syl(w) == base]
        odd_pool = [w for w in pool_all if _syl(w) in (base + 1, base - 1, base + 2) and _syl(w) >= 1 and abs(_syl(w) - base) >= 1]
        key = _syl
        hint = "Hece sayılarına bak (her ünlü bir hece yapar)."
        what = "hece"
    for _ in range(100):
        n = rng.choice([4, 5])
        same = rng.sample(same_pool, n - 1)
        odd = rng.choice(odd_pool)
        items = same + [odd]
        vals = [key(w) for w in items]
        if sorted(vals).count(key(odd)) == 1 and len(set(items)) == n:
            break
    else:
        return None
    rng.shuffle(items)
    text = "Hangisi diğerlerinden farklıdır? %s %s" % (hint, ", ".join(items))
    exp = "Diğerlerinin %s sayısı %d; %s sözcüğünün %s sayısı %d." % (what, base, odd, what, key(odd))
    return fin(rng, "farkli_olani_bul", d, text, odd, [x for x in items if x != odd], exp, None, nopt=n)


def _odd_candidates(items, feats):
    n = len(items)
    cands = []
    for f in feats:
        vals = [f(x) for x in items]
        for i in range(n):
            rest = vals[:i] + vals[i + 1:]
            if len(set(rest)) == 1 and vals[i] != rest[0]:
                cands.append(i)
    return sorted(set(cands))


def f_attr(rng, d):
    n = 4 if d == 3 else 5
    feat_names = ["renk", "sekil", "adet"]
    for _ in range(300):
        fo = rng.randrange(3)
        base = [rng.randrange(4), rng.randrange(3), rng.randint(1, 3)]
        vals = [list(base) for _ in range(n)]
        # çeşitlilik: diğer özelliklerde rastgele değerler
        odd_i = rng.randrange(n)
        for i in range(n):
            for f in range(3):
                if f == fo:
                    continue
                vals[i][f] = rng.randrange(4) if f == 0 else (rng.randrange(3) if f == 1 else rng.randint(1, 3))
        ovals = [x for x in range(4 if fo == 0 else (3 if fo == 1 else 3))]
        bv = base[fo] if fo != 2 else base[fo]
        if fo == 2:
            bv = base[2]
            for i in range(n):
                vals[i][2] = bv
            vals[odd_i][2] = rng.choice([x for x in (1, 2, 3) if x != bv])
        elif fo == 0:
            for i in range(n):
                vals[i][0] = base[0]
            vals[odd_i][0] = rng.choice([x for x in range(4) if x != base[0]])
        else:
            for i in range(n):
                vals[i][1] = base[1]
            vals[odd_i][1] = rng.choice([x for x in range(3) if x != base[1]])
        items = ["".join([SH[v[1]][v[0]]] * v[2]) for v in vals]
        if len(set(items)) != n:
            continue
        if d == 4:
            # başka özellikler de yarı-sistematik: en az bir diğer özellikte 2'şerli gruplar olsun diye şart yok; sadece tek aday
            pass
        cands = _odd_candidates(vals, [lambda v: v[0], lambda v: v[1], lambda v: v[2]])
        if cands != [odd_i]:
            continue
        break
    else:
        return None
    ans = items[odd_i]
    txt = "Hangi grup diğerlerinden farklıdır? Renge, şekle ve sayıya dikkat et."
    vis = "   ".join(items)
    if fo == 0:
        exp = "Diğerlerinin hepsi %s renkli; %s grubu farklı renkte." % (COL_NAME[base[0]], ans)
    elif fo == 1:
        exp = "Diğerlerinin hepsi %s; %s grubunun şekli farklı." % (SH_NAME[base[1]], ans)
    else:
        exp = "Diğerlerinin hepsinde %d tane simge var; %s grubunda farklı sayıda simge var." % (base[2], ans)
    return fin(rng, "farkli_olani_bul", d, txt, ans, [x for x in items if x != ans], exp, vis, nopt=n)


NUM_FEATS = [("2'nin katı", lambda x: x % 2 == 0), ("3'ün katı", lambda x: x % 3 == 0), ("4'ün katı", lambda x: x % 4 == 0),
             ("5'in katı", lambda x: x % 5 == 0), ("tek", lambda x: x % 2 == 1), ("10'dan küçük", lambda x: x < 10),
             ("kare sayı", lambda x: int(math.isqrt(x)) ** 2 == x), ("rakamları toplamı çift", lambda x: sum(map(int, str(x))) % 2 == 0)]


def f_num(rng, d):
    n = 5
    if d == 4:
        cfg = [(1, 3), (2, 4), (3, 5)]
    else:
        cfg = [(2, 5), (3, 6), (4, 8)]
    for _ in range(300):
        kind = rng.choice(["mult", "mult", "square", "digsum", "sumeq"] if d == 5 else ["mult", "mult", "mult", "square"])
        if kind == "mult":
            k = rng.choice([3, 4, 5, 6, 7, 9] if d == 5 else [3, 4, 5, 6])
            grp = rng.sample(range(k, 70, k), n - 1)
            odd = rng.randint(10, 70)
            if odd % k == 0:
                continue
            rule = "%d'in katı" % k if k in (5,) else ("%d'ün katı" % k if k in (3, 9, 6 if False else 3) else "%d'in katı" % k)
            rule = "%s katı" % nn(k, "gen")
            f = lambda x, k=k: x % k == 0
        elif kind == "square":
            grp = rng.sample([1, 4, 9, 16, 25, 36, 49, 64, 81], n - 1)
            odd = rng.randint(2, 80)
            if int(math.isqrt(odd)) ** 2 == odd:
                continue
            rule = "kare sayı"
            f = lambda x: int(math.isqrt(x)) ** 2 == x
        elif kind == "digsum":
            s = rng.choice([7, 8, 9, 10, 11])
            pool = [x for x in range(10, 100) if sum(map(int, str(x))) == s]
            if len(pool) < n:
                continue
            grp = rng.sample(pool, n - 1)
            odd = rng.randint(10, 99)
            if sum(map(int, str(odd))) == s:
                continue
            rule = "rakamları toplamı %d" % s
            f = lambda x, s=s: sum(map(int, str(x))) == s
        else:
            a = rng.randint(2, 6)
            pool = [x * 10 + y for x in range(1, 10) for y in range(10) if x - y == a]
            if len(pool) < n:
                continue
            grp = rng.sample(pool, n - 1)
            odd = rng.randint(10, 99)
            if (odd // 10) - (odd % 10) == a:
                continue
            rule = "onlar basamağı birler basamağından %d fazla" % a
            f = lambda x, a=a: (x // 10) - (x % 10) == a
        items = grp + [odd]
        if len(set(items)) != n:
            continue
        if not all(f(x) for x in grp) or f(odd):
            continue
        feats = [f] + [g for _nm, g in NUM_FEATS]
        cands = _odd_candidates(items, [g for _nm, g in NUM_FEATS] + [f])
        # kasıtlı olan odd dışında aday olmamalı
        if cands != [n - 1]:
            continue
        break
    else:
        return None
    rng.shuffle(items)
    exp = "Diğerleri %s; %d ise değil." % (rule, odd)
    txt = "Hangi sayı diğerlerinden farklıdır? " + ", ".join(str(x) for x in items)
    return fin(rng, "farkli_olani_bul", d, txt, odd, [x for x in items if x != odd], exp, None, nopt=n)


# ====================================================================== KOD ÇÖZME
TR_ALPH = "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ"
CODE_WORDS = ["KALEM", "ELMA", "KEDİ", "MASA", "KOLA", "BAL", "KAR", "SEL", "OKUL", "KUŞ", "ARI", "ALTI", "YOL", "DOKUZ", "ÇANTA", "KİTAP", "GÖL",
              "BULUT", "TOP", "ASLAN", "KURT", "ATLAS", "SALON", "KONSER?", "KOLAY", "DENİZ", "KAPI", "YILDIZ", "AĞAÇ", "BALIK"]
CODE_OK = [w for w in CODE_WORDS if "?" not in w]


def _wordsum(word, mp):
    return sum(mp[c] for c in word)


def k_wordsum(rng, d):
    for _ in range(100):
        w = rng.choice([x for x in CODE_OK if len(x) <= (4 if d <= 3 else 6)])
        letters = list(dict.fromkeys(w))
        if len(letters) > 6:
            continue
        mp = dict(zip(letters, rng.sample(range(1, 10 if d == 3 else 13), len(letters))))
        break
    else:
        return None
    tab = "  ".join("%s=%d" % (c, mp[c]) for c in letters)
    ans = _wordsum(w, mp)
    wr = nd(ans, [ans - mp[w[0]], ans + mp[w[-1]], sum(mp.values())])
    exp = "Her harfin sayısını yaz: " + " + ".join("%d" % mp[c] for c in w) + " = %d." % ans
    return fin(rng, "kod_cozme", d, "Şifre tablosuna göre %s sözcüğünün harflerinin sayıları toplamı kaçtır?" % w, ans, wr, exp, tab)


def k_decode(rng, d):
    for _ in range(100):
        w = rng.choice([x for x in CODE_OK if 3 <= len(x) <= 5])
        letters = list(dict.fromkeys(w))
        if len(letters) > 5:
            continue
        extra = rng.sample([c for c in "KALEMSOTRNYBD" if c not in letters], 2 if d == 3 else 3)
        allc = letters + extra
        nums = rng.sample(range(1, 10), len(allc))
        mp = dict(zip(allc, nums))
        break
    else:
        return None
    tab = "  ".join("%s=%d" % (c, mp[c]) for c in allc)
    code = "-".join(str(mp[c]) for c in w)
    inv = {v: k for k, v in mp.items()}
    # çeldirici sözcükler: sıra değişimi ve harf değişimi
    wrongs = []
    ws = list(w)
    if len(ws) > 1:
        t = ws[:]
        t[0], t[1] = t[1], t[0]
        wrongs.append("".join(t))
        t = ws[:]
        t[-1], t[-2] = t[-2], t[-1]
        wrongs.append("".join(t))
        wrongs.append("".join(reversed(ws)))
    for c in extra:
        t = ws[:]
        t[rng.randrange(len(t))] = c
        wrongs.append("".join(t))
    wrongs = [x for x in wrongs if x != w and _enc(x, mp) != code]
    if rng.random() < 0.5:
        txt = "Şifre tablosuna bak. %s sayı dizisi hangi sözcüğün şifresidir?" % code
        ans = w
        dec = "".join(inv[int(x)] for x in code.split("-"))
        assert dec == w
        exp = "Her sayıyı tablodaki harfe çevir: " + ", ".join("%s → %s" % (x, inv[int(x)]) for x in code.split("-")) + ". Sözcük %s." % w
        return fin(rng, "kod_cozme", d, txt, ans, wrongs, exp, tab)
    txt = "Şifre tablosuna göre %s sözcüğünün şifresi hangisidir?" % w
    ans = code
    wr = []
    for x in wrongs:
        wc = _enc(x, mp)
        if wc is not None:
            wr.append(wc)
    wr = [x for x in wr if x != code]
    exp = "Her harfi tablodaki sayıyla değiştir: " + ", ".join("%s → %d" % (c, mp[c]) for c in w) + ". Şifre %s." % code
    return fin(rng, "kod_cozme", d, txt, ans, wr, exp, tab)


def _enc(word, mp):
    try:
        return "-".join(str(mp[c]) for c in word)
    except KeyError:
        return None


def k_maxsum(rng, d):
    for _ in range(200):
        cands = rng.sample([x for x in CODE_OK if len(x) <= 5], 4)
        letters = sorted({c for w in cands for c in w}, key=lambda c: TR_ALPH.index(c))
        if len(letters) > 11:
            continue
        mp = dict(zip(letters, rng.sample(range(1, 13), len(letters))))
        sums = [_wordsum(w, mp) for w in cands]
        if sorted(sums)[-1] == sorted(sums)[-2]:
            continue
        break
    else:
        return None
    mx = rng.choice(["en büyük", "en küçük"])
    tgt = max(sums) if mx == "en büyük" else min(sums)
    if sorted(sums).count(tgt) != 1:
        return None
    ans = cands[sums.index(tgt)]
    tab = "  ".join("%s=%d" % (c, mp[c]) for c in letters)
    exp = "Toplamları hesapla: " + ", ".join("%s = %d" % (w, s) for w, s in zip(cands, sums)) + ". %s toplam %s." % (ans, mx)
    return fin(rng, "kod_cozme", d, "Harflerin sayı değerlerini topla. Hangi sözcüğün toplamı %s?" % mx, ans, [w for w in cands if w != ans], exp, tab, nopt=4)


def _shift_word(w, k):
    out = []
    for c in w:
        i = TR_ALPH.index(c) + k
        if not (0 <= i < len(TR_ALPH)):
            return None
        out.append(TR_ALPH[i])
    return "".join(out)


def k_shift(rng, d):
    wl = [x for x in CODE_OK if 3 <= len(x) <= 5]
    for _ in range(100):
        w = rng.choice(wl)
        if d == 3:
            k = rng.choice([1, 1, 2])
        elif d == 4:
            k = rng.choice([-1, -2, 2, 3])
        else:
            k = rng.choice([2, 3, -2])
        rev = d == 5
        enc = _shift_word(w, k)
        if enc is None:
            continue
        if rev:
            enc = enc[::-1]
        break
    else:
        return None
    alph = " ".join(TR_ALPH)
    if d == 3 or rng.random() < 0.5:
        # şifrele
        if d == 3:
            txt = "Şifre kuralı: her harf yerine alfabede %d harf sonraki yazılıyor. %s sözcüğünün şifresi nedir?" % (k, w)
        elif d == 4:
            txt = "Şifre kuralı: her harf yerine alfabede %d harf %s yazılıyor. %s sözcüğünün şifresi nedir?" % (abs(k), "sonraki" if k > 0 else "önceki", w)
        else:
            txt = "Şifre kuralı: önce her harf alfabede %d harf %s alınıyor, sonra sözcük TERSTEN yazılıyor. %s sözcüğünün şifresi nedir?" % (
                abs(k), "sonraki" if k > 0 else "önceki", w)
        ans = enc
        wr = []
        for kk in (k - 1, k + 1, -k):
            e2 = _shift_word(w, kk)
            if e2 and rev:
                e2 = e2[::-1]
            if e2:
                wr.append(e2)
        if rev:
            e3 = _shift_word(w, k)
            if e3:
                wr.append(e3)
        wr.append("".join(reversed(enc)) if not rev else _shift_word(w, k) or w)
        wr = [x for x in wr if x != ans]
        exp = "Harfleri tek tek kaydır: " + ", ".join("%s → %s" % (c, _shift_word(c, k)) for c in w) + (". Sonra tersten yaz: %s." % enc if rev else ". Şifre %s." % enc)
        return fin(rng, "kod_cozme", d, txt, ans, wr, exp, alph)
    # çöz
    if d == 4:
        txt = "Şifre kuralı: her harf yerine alfabede %d harf %s yazılıyor. Şifre: %s. Asıl sözcük nedir?" % (abs(k), "sonraki" if k > 0 else "önceki", enc)
    else:
        txt = "Şifre kuralı: önce her harf alfabede %d harf %s alınıyor, sonra sözcük TERSTEN yazılıyor. Şifre: %s. Asıl sözcük nedir?" % (
            abs(k), "sonraki" if k > 0 else "önceki", enc)
    ans = w
    wr = []
    base = enc[::-1] if rev else enc
    for kk in (-k + 1, -k - 1, k):
        x = _shift_word(base, kk)
        if x:
            wr.append(x)
    wr.append(base)
    wr = [x for x in wr if x != ans]
    exp = ("Önce şifreyi tersten oku: %s. Sonra her harfi alfabede %d geriye al." % (base, abs(k)) if rev else "Her harfi alfabede %d %s al: %s." % (abs(k), "geriye" if k > 0 else "ileriye", ans))
    return fin(rng, "kod_cozme", d, txt, ans, wr, exp, alph)


def k_emoji(rng, d):
    syms = rng.sample(FRUITS, 3 if d == 2 else 4)
    if d == 2:
        vals = rng.sample(range(1, 6), 3)
        mp = dict(zip(syms, vals))
        seq = [rng.choice(syms) for _ in range(4)]
        seq[0] = syms[0]
    elif d == 3:
        vals = rng.sample(range(1, 10), 4)
        mp = dict(zip(syms, vals))
        seq = [rng.choice(syms) for _ in range(5)]
    else:
        # ilişkili değerler
        a = rng.randint(2, 5)
        b_fac = rng.choice([2, 3])
        c_add = rng.randint(1, 4)
        mp = {syms[0]: a, syms[1]: a * b_fac, syms[2]: a * b_fac + c_add}
        syms = syms[:3]
        seq = [syms[2], syms[0], syms[1], syms[2]]
        tab = "%s = %d\n%s = %s'nın %d katı\n%s = %s'dan %d fazla" % (syms[0], a, syms[1], syms[0], b_fac, syms[2], syms[1], c_add)
        ans = sum(mp[s] for s in seq)
        wr = nd(ans, [ans - c_add, ans + a])
        exp = "Önce değerleri bul: %s = %d, %s = %d × %d = %d, %s = %d + %d = %d. Toplam: %s." % (
            syms[0], a, syms[1], a, b_fac, mp[syms[1]], syms[2], mp[syms[1]], c_add, mp[syms[2]], " + ".join(str(mp[s]) for s in seq) + " = %d" % ans)
        return fin(rng, "kod_cozme", d, "%s = ? Şifre değerlerine göre %s işleminin sonucu kaçtır?" % (" ".join(seq), "") if False else
                   "Emojilerin değerlerini bul. %s işleminin sonucu kaçtır? (Tüm emojileri topla.)" % "".join(seq), ans, wr, exp, tab)
    tab = "  ".join("%s = %d" % (s, mp[s]) for s in syms)
    if d == 3 and rng.random() < 0.5:
        # hedef toplam hangi dizi
        target = sum(mp[s] for s in seq)
        cands = [seq]
        tries = 0
        while len(cands) < 4 and tries < 200:
            tries += 1
            c = [rng.choice(syms) for _ in range(len(seq))]
            if sum(mp[s] for s in c) != target and c not in cands:
                cands.append(c)
        if len(cands) < 4:
            return None
        txt = "Hangi emoji sırasının değeri toplam %d eder?" % target
        ans = "".join(seq)
        wr = ["".join(c) for c in cands[1:]]
        exp = "Her sırayı topla. Doğru olan: " + " + ".join(str(mp[s]) for s in seq) + " = %d." % target
        return fin(rng, "kod_cozme", d, txt, ans, wr, exp, tab)
    ans = sum(mp[s] for s in seq)
    wr = nd(ans, [ans - mp[seq[0]], ans + mp[seq[-1]]])
    exp = "Değerleri yan yana yaz ve topla: " + " + ".join(str(mp[s]) for s in seq) + " = %d." % ans
    return fin(rng, "kod_cozme", d, "Emoji değerlerine göre %s toplamı kaçtır?" % "".join(seq), ans, wr, exp, tab)


def k_digits(rng, d):
    syms = rng.sample(["🔴", "🔵", "🟢", "🟡", "⭐", "🌙"], 3)
    vals = rng.sample(range(1, 10), 3)
    mp = dict(zip(syms, vals))
    seq = [rng.choice(syms) for _ in range(4)]
    if len(set(seq)) < 3:
        return None
    ans = "".join(str(mp[s]) for s in seq)
    tab = "  ".join("%s=%d" % (s, mp[s]) for s in syms)
    wr = []
    for i in range(3):
        t = seq[:]
        t[i], t[i + 1] = t[i + 1], t[i]
        wr.append("".join(str(mp[s]) for s in t))
    wr.append("".join(str(mp[s]) for s in reversed(seq)))
    wr.append(str(sum(mp[s] for s in seq)))
    return fin(rng, "kod_cozme", d, "Her renk bir rakamı gösteriyor. %s sırasının şifresi (rakamlar yan yana) hangisidir?" % "".join(seq), ans, wr,
               "Sırayla yaz: " + ", ".join("%s → %d" % (s, mp[s]) for s in seq) + ". Şifre %s." % ans, tab)


def k_rule(rng, d):
    if d == 4:
        pool = ["2n+1", "3n-1", "n*n", "4n-1", "3n+2"]
    else:
        pool = ["n*n+1", "n*n-1", "4n+2", "5n-2", "n(n+1)", "2n-3"]
    nmk = rng.choice(pool)
    if nmk in RULE_MAP:
        fn = RULE_MAP[nmk]
    else:
        return None
    for _ in range(100):
        ins = sorted(rng.sample(range(2, 10), 3))
        q = rng.randint(3, 12)
        if q in ins:
            continue
        ans = rule_unique(fn, ins, q)
        if ans is not None:
            break
    else:
        return None
    syms = rng.sample(["🔑", "🧩", "🚪", "📦", "🎁"], 1)[0]
    vis = "\n".join("%d  →  %d" % (x, fn(x)) for x in ins) + "\n%d  →  ?" % q
    w = nd(ans, [fn(q - 1), fn(q + 1), q + (fn(ins[-1]) - ins[-1]), q * 2])
    exp = "Gizli kural: %s. %d için sonuç %d." % ({"n+3": "3 ekle", "n*2": "2 ile çarp", "2n+1": "2 ile çarp, 1 ekle", "n*3": "3 ile çarp",
                                                   "3n-1": "3 ile çarp, 1 çıkar", "n*n": "kendisiyle çarp", "n*n+1": "kendisiyle çarp, 1 ekle",
                                                   "n*n-1": "kendisiyle çarp, 1 çıkar", "4n-1": "4 ile çarp, 1 çıkar", "3n+2": "3 ile çarp, 2 ekle", "4n+2": "4 ile çarp, 2 ekle", "5n-2": "5 ile çarp, 2 çıkar",
                                                   "n(n+1)": "sayıyı kendinden 1 büyük sayıyla çarp", "2n-3": "2 ile çarp, 3 çıkar"}[nmk], q, ans)
    return fin(rng, "kod_cozme", d, "Gizli şifre kuralını bul. Soru işareti kaçtır?", ans, w, exp, vis)


# ====================================================================== EŞİTLİK MANTIĞI
def _fmt_expr(ms):
    return " + ".join(ms)


def e_simple(rng, d):
    a, b = rng.sample(range(2, 10), 2)
    s1, s2 = rng.sample(FRUITS, 2)
    if d == 2:
        kind = rng.choice(["dbl", "tri"])
        if kind == "dbl":
            vis = "%s + %s = %d\n%s + %s = %d" % (s1, s1, 2 * a, s1, s2, a + b)
            exp = "%s + %s = %d ise %s = %d. Sonra %d + %s = %d ise %s = %d." % (s1, s1, 2 * a, s1, a, a, s2, a + b, s2, b)
            # ikili denklem: iki adım; d2 için tek adımlı sürümü seç
            vis = "%s = %d\n%s + %s = %d" % (s1, a, s1, s2, a + b)
            exp = "%s = %d. Sonra %d + %s = %d olduğundan %s = %d − %d = %d." % (s1, a, a, s2, a + b, s2, a + b, a, b)
            return fin(rng, "esitlik_mantigi", d, "%s kaçtır?" % s2, b, nd(b, [a, a + b, a - b if a > b else b + 2]), exp, vis)
        vis = "%s + %s + %s = %d" % (s1, s1, s1, 3 * a)
        exp = "Üç tane %s toplam %d ise tanesi %d ÷ 3 = %d." % (s1, 3 * a, 3 * a, a)
        return fin(rng, "esitlik_mantigi", d, "%s kaçtır?" % s1, a, nd(a, [3 * a, a + 3]), exp, vis)
    return None


def _nullspace(rows, n):
    M = [[Fraction(v) for v in r] for r in rows]
    piv = []
    r = 0
    for c in range(n):
        if r >= len(M):
            break
        p = None
        for i in range(r, len(M)):
            if M[i][c] != 0:
                p = i
                break
        if p is None:
            continue
        M[r], M[p] = M[p], M[r]
        pv = M[r][c]
        M[r] = [v / pv for v in M[r]]
        for i in range(len(M)):
            if i != r and M[i][c] != 0:
                f = M[i][c]
                M[i] = [x - f * y for x, y in zip(M[i], M[r])]
        piv.append(c)
        r += 1
    free = [c for c in range(n) if c not in piv]
    basis = []
    for f in free:
        v = [Fraction(0)] * n
        v[f] = Fraction(1)
        for i, c in enumerate(piv):
            v[c] = -M[i][f]
        basis.append(v)
    return basis


def _vec(ms, syms):
    return [ms.count(s) for s in syms]


def _dot(a, b):
    return sum(Fraction(x) * y for x, y in zip(a, b))


def e_lin(rng, d):
    k = {3: 2, 4: 3, 5: 4}[d]
    syms = rng.sample(FRUITS, k)
    maxv = 9 if d < 5 else 8
    for _ in range(400):
        vals = [rng.randint(1, maxv) for _ in range(k)]
        if len(set(vals)) < min(k, 3) and d > 3:
            continue
        mp = dict(zip(syms, vals))
        eqs = []
        for _e in range(k):
            ln = rng.randint(2, 3) if d >= 4 else 2
            lhs = sorted([rng.choice(syms) for _ in range(ln)], key=syms.index)
            eqs.append((lhs, sum(mp[x] for x in lhs)))
        if len({tuple(l) for l, _ in eqs}) < len(eqs):
            continue
        tl = rng.randint(1, 3) if d >= 4 else rng.choice([1, 2])
        tgt = sorted([rng.choice(syms) for _ in range(tl)], key=syms.index)
        if any(l == tgt for l, _ in eqs):
            continue
        rows = [_vec(l, syms) for l, _ in eqs]
        tv = _vec(tgt, syms)
        ns = _nullspace(rows, k)
        if any(_dot(tv, b) != 0 for b in ns):
            continue
        ok = True
        for i in range(len(eqs)):
            ns2 = _nullspace(rows[:i] + rows[i + 1:], k)
            if all(_dot(tv, b) == 0 for b in ns2):
                ok = False
                break
        if not ok:
            continue
        if {x for l, _ in eqs for x in l} != set(syms):
            continue
        ans = sum(mp[x] for x in tgt)
        if ans < 2:
            continue
        # tek bir denklem hedefi doğrudan veriyorsa (ör. aynı toplam) eleme
        known = [s_ for s_ in syms if all(_dot(_vec([s_], syms), b) == 0 for b in ns)]
        break
    else:
        return None
    vis = "\n".join("%s = %d" % (_fmt_expr(l), r) for l, r in eqs) + "\n%s = ?" % _fmt_expr(tgt)
    text = "Aynı meyve hep aynı sayıyı gösteriyor. Soru işareti kaçtır?"
    w = [x for x in nd(ans, [ans + 2, ans - 2, sum(mp.values())]) if x >= 1]
    parts = ", ".join("%s = %d" % (s_, mp[s_]) for s_ in known)
    if len(tgt) == 1:
        exp = "Denklemleri birlikte düşününce meyvelerin değerleri bulunur: %s. Cevap %d." % (parts, ans)
    else:
        exp = "Denklemleri birlikte düşününce: %s. Sonra %s = %s = %d." % (
            parts, _fmt_expr(tgt), " + ".join(str(mp[x]) for x in tgt), ans)
    return fin(rng, "esitlik_mantigi", d, text, ans, w, exp, vis)


def _rand_balance(rng, mp, syms):
    for _ in range(300):
        ll = rng.randint(1, 2)
        lhs = sorted([rng.choice(syms) for _ in range(ll)], key=syms.index)
        rl = rng.randint(1, 5)
        rhs = sorted([rng.choice(syms) for _ in range(rl)], key=syms.index)
        if sum(mp[x] for x in lhs) == sum(mp[x] for x in rhs) and not (set(lhs) & set(rhs)):
            return lhs, rhs
    return None


def e_scale(rng, d):
    k = {2: 2, 3: 3, 4: 3, 5: 4}[d]
    syms = rng.sample(FRUITS, k)
    unit = syms[-1]
    for _ in range(500):
        wv = rng.sample(range(2, 8 if d < 5 else 7), k - 1) + [1]
        if d == 2:
            wv = [rng.choice([2, 3, 4]), 1]
        mp = dict(zip(syms, wv))
        ne = {2: 1, 3: 2, 4: 2, 5: 3}[d]
        eqs = []
        for _e in range(ne):
            b = _rand_balance(rng, mp, syms)
            if not b:
                break
            eqs.append(b)
        if len(eqs) < ne or len({(tuple(l), tuple(r)) for l, r in eqs}) < ne:
            continue
        tl = rng.randint(2, 3) if d == 2 else rng.randint(1, 3)
        tgt = sorted([rng.choice(syms[:-1]) for _ in range(tl)], key=syms.index)
        if any(tgt == l or tgt == r for l, r in eqs):
            continue
        rows = [[a - b for a, b in zip(_vec(l, syms), _vec(r, syms))] for l, r in eqs]
        ns = _nullspace(rows, k)
        uvec = _vec([unit], syms)
        tv = _vec(tgt, syms)
        ratio = Fraction(sum(mp[x] for x in tgt), 1)
        if any(_dot(tv, b) != ratio * _dot(uvec, b) for b in ns):
            continue
        # tüm meyveler birim cinsinden belirli olsun
        if any(any(_dot(_vec([s_], syms), b) != mp[s_] * _dot(uvec, b) for b in ns) for s_ in syms):
            continue
        ok = True
        for i in range(len(eqs)):
            ns2 = _nullspace(rows[:i] + rows[i + 1:], k)
            if all(_dot(tv, b) == ratio * _dot(uvec, b) for b in ns2):
                ok = False
                break
        if not ok:
            continue
        used = {x for l, r in eqs for x in l + r}
        if used != set(syms):
            continue
        break
    else:
        return None
    ans = int(ratio)
    vis = "\n".join("%s  ⚖️  %s" % (" ".join(l), " ".join(r)) for l, r in eqs) + "\n%s  ⚖️  %s ?" % (" ".join(tgt), unit)
    text = "⚖️ iki kefenin dengede (eşit ağırlıkta) olduğunu gösterir. Son terazide ? yerine kaç tane %s gelmelidir?" % unit
    w = nd(ans, [ans + 1, ans - 1, ans * 2 if ans * 2 < 40 else ans + 4])
    w = [x for x in w if x >= 1]
    parts = ", ".join("1 %s = %d %s" % (s_, mp[s_], unit) for s_ in syms[:-1])
    exp = "Terazileri birlikte düşünüp her meyveyi %s cinsinden yaz: %s. Sorudaki kefede %s var: %s = %d %s." % (
        unit, parts, " ".join(tgt), " + ".join(str(mp[x]) for x in tgt), ans, unit)
    return fin(rng, "esitlik_mantigi", d, text, ans, w, exp, vis)


# ====================================================================== PLAN VE ÜRETİM
PLAN = [
    ("sayisal_oruntu", 2, 8, [s_const, s_skip]),
    ("sayisal_oruntu", 3, 13, [s_skip, s_altdiff, s_growing, s_powers, s_squares, s_digit, s_func]),
    ("sayisal_oruntu", 4, 20, [s_altdiff, s_growing, s_squares, s_tri, s_inter, s_fibo, s_muladd, s_digit, s_func]),
    ("sayisal_oruntu", 5, 10, [s_growing, s_squares, s_inter, s_fibo, s_muladd, s_digit, s_func]),
    ("sekil_oruntusu", 2, 5, [s_cycle, s_grow, s_rotate]),
    ("sekil_oruntusu", 3, 11, [s_cycle, s_grow, s_rotate, s_matrix]),
    ("sekil_oruntusu", 4, 13, [s_cycle, s_grow, s_rotate, s_matrix, s_dual]),
    ("sekil_oruntusu", 5, 7, [s_cycle, s_rotate, s_matrix, s_dual, s_grow]),
    ("mantiksal_siralama", 2, 4, [l_order]),
    ("mantiksal_siralama", 3, 8, [l_order]),
    ("mantiksal_siralama", 4, 11, [l_order]),
    ("mantiksal_siralama", 5, 7, [l_order]),
    ("mantiksal_cikarim", 2, 5, [c_cond, c_truth]),
    ("mantiksal_cikarim", 3, 11, [c_cond, c_elim, c_class, c_truth]),
    ("mantiksal_cikarim", 4, 11, [c_cond, c_elim, c_class, c_some, c_truth, c_boxes]),
    ("mantiksal_cikarim", 5, 9, [c_cond, c_elim, c_class, c_some, c_truth, c_boxes]),
    ("analoji", 2, 4, [a_word, a_num]),
    ("analoji", 3, 7, [a_word, a_num]),
    ("analoji", 4, 9, [a_word, a_seq, a_num]),
    ("analoji", 5, 4, [a_seq, a_num]),
    ("farkli_olani_bul", 2, 4, [f_word]),
    ("farkli_olani_bul", 3, 8, [f_word, f_attr]),
    ("farkli_olani_bul", 4, 8, [f_word, f_num, f_wordlen]),
    ("farkli_olani_bul", 5, 4, [f_num, f_wordlen]),
    ("kod_cozme", 2, 4, [k_emoji, k_digits]),
    ("kod_cozme", 3, 9, [k_wordsum, k_decode, k_shift, k_emoji, k_digits]),
    ("kod_cozme", 4, 6, [k_maxsum, k_shift, k_emoji, k_rule, k_decode]),
    ("kod_cozme", 5, 4, [k_shift, k_rule]),
    ("esitlik_mantigi", 2, 4, [e_simple, e_scale]),
    ("esitlik_mantigi", 3, 8, [e_lin, e_scale]),
    ("esitlik_mantigi", 4, 9, [e_lin, e_scale]),
    ("esitlik_mantigi", 5, 5, [e_lin, e_scale]),
]


def _check_q(q):
    assert q["category"] == CAT and q["qtype"] == "mcq"
    assert 2 <= q["difficulty"] <= 5
    assert q["correct"] in q["options"]
    assert q["options"].count(q["correct"]) == 1
    assert len(set(q["options"])) == len(q["options"])
    assert 2 <= len(q["options"]) <= 5
    assert q["text"] and q["explanation"]


def generate(rng):
    out = []
    seen_key = set()
    seen_vis = set()
    for sub, d, cnt, funcs in PLAN:
        got = 0
        i = 0
        attempts = 0
        while got < cnt:
            attempts += 1
            if attempts > 4000:
                raise RuntimeError("yetersiz çeşitlilik: %s d%d (%d/%d)" % (sub, d, got, cnt))
            f = funcs[i % len(funcs)]
            i += 1
            q = f(rng, d)
            if q is None or q["subskill"] != sub:
                continue
            key = (q["text"], q["visual"])
            if key in seen_key:
                continue
            if q["visual"] is not None and (sub, q["visual"]) in seen_vis:
                continue
            _check_q(q)
            seen_key.add(key)
            if q["visual"] is not None:
                seen_vis.add((sub, q["visual"]))
            out.append(q)
            got += 1
    return out


if __name__ == "__main__":
    import random
    import sys
    from collections import Counter

    def run():
        return generate(random.Random(20260605))

    a = run()
    b = run()
    print("Toplam soru:", len(a))
    print("Zorluk:", dict(sorted(Counter(q["difficulty"] for q in a).items())),
          {k: "%.0f%%" % (100.0 * v / len(a)) for k, v in sorted(Counter(q["difficulty"] for q in a).items())})
    print("Alt beceri:", dict(sorted(Counter(q["subskill"] for q in a).items())))
    sd = Counter((q["subskill"], q["difficulty"]) for q in a)
    for k in sorted(sd):
        print("   ", k, sd[k])
    keys = [(q["text"], q["visual"]) for q in a]
    print("Tekrar (text,visual) çifti:", len(keys) - len(set(keys)))
    print("Tekrar visual:", sum(1 for v in Counter(q["visual"] for q in a if q["visual"]).values() if v > 1))
    bad = 0
    for q in a:
        if q["correct"] not in q["options"] or len(set(q["options"])) != len(q["options"]) or q["options"].count(q["correct"]) != 1:
            bad += 1
    print("Hatalı soru (correct∉options / tekil olmayan seçenek):", bad)
    print("Seçenek sayısı dağılımı:", dict(Counter(len(q["options"]) for q in a)))
    print("Determinizm (aynı seed → aynı çıktı):", a == b)
    c = generate(random.Random(7))
    print("Farklı seed ile farklı çıktı:", a != c, "| farklı seed soru sayısı:", len(c))
    if "--dump" in sys.argv:
        for q in a:
            print("---", q["subskill"], q["difficulty"])
            print(q["text"])
            if q["visual"]:
                print(q["visual"])
            print(q["options"], "->", q["correct"])
            print("  >", q["explanation"])
