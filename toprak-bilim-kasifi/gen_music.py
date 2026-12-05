# -*- coding: utf-8 -*-
"""Müzik / ritim ve işitsel hafıza soruları üreteci (zorluk 2-5).

generate(rng) -> sözlük listesi (deterministik; yalnızca verilen rng kullanılır).
Tüm cevaplar kodla hesaplanır.
"""
import json
import random

W7 = ["C", "D", "E", "F", "G", "A", "B"]
TRN = {"C": "Do", "D": "Re", "E": "Mi", "F": "Fa", "G": "Sol", "A": "La", "B": "Si"}
W = ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"]  # beyaz tuşlar (klavye)
TR_ORDER = ["Do", "Re", "Mi", "Fa", "Sol", "La", "Si"]


def n2i(n):
    return int(n[-1]) * 7 + W7.index(n[0])


def i2n(i):
    return W7[i % 7] + str(i // 7)


def nm(n):
    return "tiz Do" if n == "C5" else TRN[n[0]]


def nms(notes, sep="-"):
    return sep.join(nm(n) for n in notes)


def widx_names(idxs, sep="-"):
    return nms([W[i] for i in idxs], sep)


def trlow(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def clean(beats):
    return [int(b) if float(b).is_integer() else b for b in beats]


def fm(b):
    return "%g" % b


def rc(beats, beat=None):
    c = {"type": "rhythm", "beats": clean(beats)}
    if beat:
        c["beat"] = beat
    return c


def mc(notes, dur):
    return {"type": "melody", "notes": list(notes), "dur": dur}


def onsets(beats):
    out, t = [], 0.0
    for b in beats:
        out.append(round(t, 4))
        t += b
    return out


RN = {0.5: "kısa", 1: "orta", 1.5: "orta-uzun", 2: "uzun"}


def rnames(beats):
    return ", ".join(RN[b] for b in clean(beats))


class Ctx:
    def __init__(self):
        self.out = []
        self.seen = set()
        self.pos = 0
        self.ticks = {}

    def tick(self, key):
        v = self.ticks.get(key, 0)
        self.ticks[key] = v + 1
        return v

    def opts(self, rng, correct, wrongs):
        w = []
        for x in wrongs:
            if x != correct and x not in w:
                w.append(x)
        rng.shuffle(w)
        w = w[:3]
        p = self.pos % (len(w) + 1)
        self.pos += 1
        w.insert(p, correct)
        return w

    def emit(self, cat, sub, d, text, options, correct, expl, qtype="mcq", media=None, visual=None):
        if qtype == "mcq":
            assert correct in options and len(set(options)) == len(options), (text, options, correct)
        key = (text, json.dumps(media, sort_keys=True, ensure_ascii=False))
        if key in self.seen:
            return False
        self.seen.add(key)
        self.out.append({"category": cat, "subskill": sub, "difficulty": d, "text": text, "options": options,
                         "correct": correct, "explanation": expl, "qtype": qtype, "visual": visual, "media": media})
        return True


MR = "muzik_ritim"
IH = "isitsel_hafiza"


# ------------------------------------------------------------ yardımcılar
def walk(rng, n, maxstep, lo=0, hi=7, rep=False, start=None):
    """Rastgele melodi (beyaz tuş indeksleri)."""
    for _ in range(200):
        cur = rng.randint(lo, hi) if start is None else start
        seq = [cur]
        ok = True
        for _ in range(n - 1):
            cand = [x for x in range(max(lo, cur - maxstep), min(hi, cur + maxstep) + 1) if (rep or x != cur)]
            if not cand:
                ok = False
                break
            cur = rng.choice(cand)
            seq.append(cur)
        if ok and len(set(seq)) >= min(3, n):
            return seq
    return seq


def melody_signs(idxs):
    return [(b > a) - (b < a) for a, b in zip(idxs, idxs[1:])]


def shape_of(idxs):
    s = melody_signs(idxs)
    if all(x == 0 for x in s):
        return "same"
    if 0 in s:
        return None
    ch = sum(1 for a, b in zip(s, s[1:]) if a != b)
    if ch == 0:
        return "up" if s[0] > 0 else "down"
    if ch == 1:
        return "arch" if s[0] > 0 else "valley"
    return "zigzag"


def change_note(rng, idxs, pos, delta_choices):
    cur = idxs[pos]
    cand = [cur + dd for dd in delta_choices if 0 <= cur + dd <= 7 and cur + dd != cur]
    if not cand:
        return None
    new = list(idxs)
    new[pos] = rng.choice(cand)
    return new


def sub_options(rng, correct_n, total, k=4, label="%d. nota"):
    others = [i for i in range(1, total + 1) if i != correct_n]
    rng.shuffle(others)
    chosen = sorted([correct_n] + others[:k - 1])
    return [label % i for i in chosen]


def rand_rhythm(rng, n, vals, wts=None, last=(1, 2)):
    for _ in range(300):
        b = [rng.choices(vals, wts)[0] if wts else rng.choice(vals) for _ in range(n - 1)] + [rng.choice(last)]
        if len(set(b)) >= 2:
            return b
    return b


# =========================================================== MÜZİK VE RİTİM
def g_ses(c, rng, d):
    t = c.tick("ses%d" % d)
    if d == 2:
        lo = ["C3", "D3", "E3", "G3", "A3"]
        hi = ["C5", "E5", "G5", "A5", "C6"]
        a, b = rng.choice(lo), rng.choice(hi)
        notes = [a, b] if rng.random() < .5 else [b, a]
        k = 2
    else:
        conf = {3: [(2, 3), (3, 3)], 4: [(2, 2), (3, 2)], 5: [(2, 1), (3, 1), (4, 1)]}[d]
        k, g = conf[t % len(conf)]
        for _ in range(300):
            idx = rng.sample(range(8), k)
            s = sorted(idx)
            if all(s[i + 1] - s[i] >= g for i in range(k - 1)):
                break
        notes = [W[i] for i in idx]
    vals = [n2i(n) for n in notes]
    hi_q = rng.random() < .5
    target = vals.index(max(vals) if hi_q else min(vals))
    word = "İNCE (yüksek)" if hi_q else "KALIN (alçak)"
    if k == 2:
        text = "İki ses duyacaksın. Hangisi daha %s?" % word
        options = ["Birinci ses", "İkinci ses"]
        correct = options[target]
    else:
        nn = {3: "Üç", 4: "Dört"}[k]
        text = "%s ses duyacaksın. Hangisi en %s?" % (nn, word)
        options = ["%d. ses" % (i + 1) for i in range(k)]
        correct = options[target]
    ex = "İnce sesler piyanoda sağda, kalın sesler solda yer alır. En %s ses %s." % ("ince" if hi_q else "kalın", trlow(correct))
    if d > 2:
        ex += " Sesler sırayla: " + nms(notes) + "."
    return c.emit(MR, "ses_karsilastirma", d, text, options, correct, ex,
                  media={"audio": {"clips": [mc(notes, 0.8 if d < 4 else 0.7)]}})


def build_from_gaps(rng, gaps):
    for _ in range(100):
        cur = rng.randint(0, 7)
        seq = [cur]
        ok = True
        for g in gaps:
            cands = [x for x in (cur + g, cur - g) if 0 <= x <= 7]
            if not cands:
                ok = False
                break
            cur = rng.choice(cands)
            seq.append(cur)
        if ok:
            return seq
    return None


def pick_gaps(rng, n, kind, margin):
    for _ in range(300):
        g = [rng.randint(1, 5) for _ in range(n)]
        srt = sorted(g)
        if kind == "max" and srt[-1] - srt[-2] >= margin:
            return g, g.index(srt[-1])
        if kind == "min" and srt[1] - srt[0] >= margin:
            return g, g.index(srt[0])
    return None, None


def g_aralik(c, rng, d):
    t = c.tick("aralik%d" % d)
    if d == 2:
        step = t % 2 == 0
        gaps = [1 if step else rng.choice([3, 4, 5])]
        seq = build_from_gaps(rng, gaps)
        correct = "Adım" if step else "Sıçrama"
        return c.emit(MR, "aralik", d, "İki ses duyacaksın. Sesler yan yana tuşlarda mı (ADIM), yoksa tuş atlayarak mı (SIÇRAMA)?",
                      ["Adım", "Sıçrama"], correct,
                      "%s ve %s: %s. Yan yana tuşlar adım, uzak tuşlar sıçramadır." % (
                          nm(W[seq[0]]), nm(W[seq[1]]),
                          "yan yana tuşlar" if abs(seq[1] - seq[0]) == 1 else "arada %d tuş atlanıyor" % (abs(seq[1] - seq[0]) - 1)),
                      media={"audio": {"clips": [mc([W[i] for i in seq], 0.9)]}})
    if d == 3:
        cnt = t % 3
        leaps = rng.sample(range(2), cnt)
        gaps = [rng.choice([2, 3, 4]) if i in leaps else 1 for i in range(2)]
        seq = build_from_gaps(rng, gaps)
        if not seq:
            return False
        return c.emit(MR, "aralik", d, "Melodiyi dinle. Yan yana tuşlar arası geçiş ADIM, tuş atlayarak geçiş SIÇRAMA'dır. Kaç tane SIÇRAMA duydun?",
                      ["0", "1", "2"], str(cnt),
                      "Melodi %s. Geçişler: %s. Sıçrama sayısı %d." % (
                          widx_names(seq), ", ".join("adım" if g == 1 else "sıçrama" for g in gaps), cnt),
                      media={"audio": {"clips": [mc([W[i] for i in seq], 0.7)]}})
    gap_q = (d == 4 and t % 2 == 1) or (d == 5 and t % 3 == 2)
    if gap_q:
        g = rng.choice([2, 3, 4]) if d == 4 else rng.choice([4, 5, 6])
        seq = build_from_gaps(rng, [g])
        if not seq:
            return False
        correct = str(g)
        wr = [str(x) for x in (g - 1, g + 1, g - 2, g + 2, g + 3) if 1 <= x <= 7]
        o = c.opts(rng, correct, wr)
        way = "yukarı" if seq[1] > seq[0] else "aşağı"
        return c.emit(MR, "aralik", d, "İki ses duyacaksın. İkinci ses birinciden kaç basamak uzakta? (Do'dan Re'ye 1 basamak, Do'dan Mi'ye 2 basamak.)",
                      o, correct,
                      "%s'dan %s'ya %s doğru %d basamak: %s." % (nm(W[seq[0]]), nm(W[seq[1]]), way, g,
                                                              "-".join(nm(W[i]) for i in range(min(seq), max(seq) + 1))),
                      media={"audio": {"clips": [mc([W[i] for i in seq], 0.9)]}})
    ntr = 3 if d == 4 else 4
    kind = "max" if (t % 2 == 0) else "min"
    gaps, pos = pick_gaps(rng, ntr, kind, 2 if d == 4 else 1)
    if gaps is None:
        return False
    seq = build_from_gaps(rng, gaps)
    if not seq:
        return False
    options = ["%d. ile %d. nota arası" % (i + 1, i + 2) for i in range(ntr)]
    word = "BÜYÜK" if kind == "max" else "KÜÇÜK"
    return c.emit(MR, "aralik", d, "Melodiyi dinle. En %s atlama hangi iki nota arasında?" % word,
                  options, options[pos],
                  "Melodi %s. Geçişlerdeki basamak sayıları: %s. En %s atlama %d. ile %d. nota arasında (%d basamak)." % (
                      widx_names(seq), ", ".join(str(g) for g in gaps), trlow(word), pos + 1, pos + 2, gaps[pos]),
                  media={"audio": {"clips": [mc([W[i] for i in seq], 0.7)]}})


def modify_rhythm(rng, p, mode):
    n = len(p)
    for _ in range(100):
        q = list(p)
        if mode == "swap":
            i = rng.randint(0, n - 2)
            if q[i] == q[i + 1]:
                continue
            q[i], q[i + 1] = q[i + 1], q[i]
        else:
            i = rng.randint(0, n - 2)
            q[i] = rng.choice([v for v in (0.5, 1, 2) if v != q[i]])
        if onsets(q) != onsets(p):
            return q
    return None


def g_ritim_ayirt(c, rng, d):
    t = c.tick("ra%d" % d)
    n = {2: 4, 3: 5, 4: rng.choice([6, 7]), 5: 8}[d]
    vals = [0.5, 1, 2] if d >= 3 else [1, 2, 0.5]
    wts = [3, 4, 2] if d >= 4 else None
    p1 = rand_rhythm(rng, n, vals, wts)
    useB = (d == 4 and t % 3 == 2) or (d == 5 and t % 2 == 1)
    if useB:
        p2 = modify_rhythm(rng, p1, "swap")
        if not p2:
            return False
        diff = [i for i, (a, b) in enumerate(zip(onsets(p1), onsets(p2))) if a != b]
        if len(diff) != 1:
            return False
        j = diff[0] + 1
        options = sub_options(rng, j, n, 4, "%d. vuruş")
        correct = "%d. vuruş" % j
        if correct not in options:
            return False
        return c.emit(MR, "ritim_ayirt", d, "İki ritim dinleyeceksin. İkinci ritimde bir vuruş başka zamanda çalındı. Kaçıncı vuruş değişti?",
                      options, correct,
                      "İki ritimde vuruşların yerini karşılaştırınca %d. vuruşun kaydığını duyarız. Birinci ritim: %s; ikinci ritim: %s." % (
                          j, rnames(p1), rnames(p2)),
                      media={"audio": {"clips": [rc(p1), rc(p2)]}})
    same = c.tick("ra_same") % 2 == 0
    if same:
        p2 = list(p1)
    else:
        p2 = modify_rhythm(rng, p1, "change" if d <= 3 else "swap")
        if not p2:
            return False
    ans = "Aynı" if onsets(p1) == onsets(p2) else "Farklı"
    if ans == "Aynı":
        ex = "İki ritim de aynı: %s." % rnames(p1)
    else:
        j = [i for i, (a, b) in enumerate(zip(onsets(p1), onsets(p2))) if a != b][0] + 1
        ex = "İki ritim %d. vuruştan itibaren ayrılıyor. Birinci: %s; ikinci: %s." % (j, rnames(p1), rnames(p2))
    return c.emit(MR, "ritim_ayirt", d, "İki ritim dinleyeceksin. Aynı mı, farklı mı?", ["Aynı", "Farklı"], ans, ex,
                  media={"audio": {"clips": [rc(p1), rc(p2)]}})


def g_vurus(c, rng, d):
    t = c.tick("vs%d" % d)
    cmp_q = (d == 4 and t % 2 == 1) or d == 5
    if not cmp_q:
        n = {2: rng.randint(3, 5), 3: rng.randint(5, 7), 4: rng.randint(7, 9)}[d]
        vals = [1, 2] if d == 2 else [0.5, 1, 2]
        wts = None if d == 2 else ([4, 3, 1] if d == 4 else None)
        p = rand_rhythm(rng, n, vals, wts)
        correct = str(n)
        o = c.opts(rng, correct, [str(x) for x in (n - 1, n + 1, n - 2, n + 2) if x >= 1])
        return c.emit(MR, "vurus_sayma", d, "Ritmi dinle. Kaç vuruş duydun?", o, correct,
                      "Ritimde toplam %d vuruş vardı: %s." % (n, rnames(p)), media={"audio": {"clips": [rc(p)]}})
    n1 = rng.randint(6, 8)
    mode = c.tick("vs_cmp") % 3
    if mode == 2:
        n2 = n1
    else:
        n2 = n1 + (rng.choice([1, 2]) if mode == 0 else -rng.choice([1, 2]))
    n1, n2 = n1, max(4, n2)
    p1 = rand_rhythm(rng, n1, [0.5, 1, 2], [3, 3, 1])
    p2 = rand_rhythm(rng, n2, [0.5, 1, 2], [3, 3, 1])
    b2 = rng.choice([None, 0.4, 0.7]) if d == 5 else None
    options = ["Birinci ritim", "İkinci ritim", "İkisinde de aynı"]
    correct = options[2] if n1 == n2 else (options[0] if n1 > n2 else options[1])
    return c.emit(MR, "vurus_sayma", d, "İki ritim dinleyeceksin. Hangisinde daha ÇOK vuruş var?", options, correct,
                  "Birinci ritimde %d, ikinci ritimde %d vuruş vardı." % (n1, n2),
                  media={"audio": {"clips": [rc(p1), rc(p2, b2)]}})


def g_uzun_kisa(c, rng, d):
    t = c.tick("uk%d" % d)
    n = {2: 4, 3: 5, 4: rng.choice([6, 7]), 5: rng.choice([7, 8])}[d]
    vals = {2: [1, 2], 3: [0.5, 1, 2], 4: [0.5, 1, 2], 5: [0.5, 1, 1.5, 2]}[d]
    kind = "max" if t % 2 == 0 else "min"
    for _ in range(500):
        first = [rng.choice(vals) for _ in range(n - 1)]
        tgt = max(first) if kind == "max" else min(first)
        if first.count(tgt) != 1 or len(set(first)) < min(len(vals), 2 if d <= 3 else 3):
            continue
        if kind == "max" and tgt != 2:
            continue
        if kind == "min" and tgt != 0.5 and d > 2:
            continue
        if kind == "min" and d == 2:
            continue
        break
    else:
        return False
    p = first + [1]
    pos = first.index(tgt) + 1
    options = sub_options(rng, pos, n - 1, min(4, n - 1), "%d. vuruş")
    correct = "%d. vuruş" % pos
    word = "UZUN" if kind == "max" else "KISA"
    return c.emit(MR, "uzun_kisa", d,
                  "Bir vuruştan sonraki bekleme ne kadar uzunsa o vuruş o kadar uzundur. En %s vuruş kaçıncı? (Son vuruş sayılmaz.)" % word,
                  options, correct,
                  "Vuruşlar sırayla: %s. En %s vuruş %d. vuruş." % (rnames(p), trlow(word), pos),
                  media={"audio": {"clips": [rc(p)]}})


def g_tempo(c, rng, d):
    t = c.tick("tp%d" % d)
    speeds = {2: [(0.3, 0.8), (0.3, 0.7), (0.35, 0.8)], 3: [(0.35, 0.6), (0.4, 0.65), (0.3, 0.5)],
              4: [(0.4, 0.52), (0.45, 0.58), (0.4, 0.5)], 5: [(0.4, 0.46), (0.45, 0.52), (0.5, 0.58)]}[d]
    use_melody = t % 2 == 1
    if use_melody:
        notes = [W[i] for i in walk(rng, rng.choice([4, 5]), 2)]
        pat = None
    else:
        pat = rand_rhythm(rng, rng.choice([4, 5, 6]), [0.5, 1, 1, 2])
    def clip(s):
        return mc(notes, s) if use_melody else rc(pat, s)
    if d == 5 and t % 3 == 2:
        trio = list(rng.choice(speeds))
        extra = rng.choice([0.33, 0.62, 0.7])
        sp = [trio[0], trio[1], extra]
        rng.shuffle(sp)
        fast = sp.index(min(sp))
        options = ["1. çalış", "2. çalış", "3. çalış"]
        return c.emit(MR, "tempo", d, "Aynı müziği üç kez çalacağım. Hangisi en HIZLI?", options, options[fast],
                      "Hız arttıkça sesler daha sık gelir. En hızlı çalış %s." % trlow(options[fast]),
                      media={"audio": {"clips": [clip(s) for s in sp]}})
    a, b = rng.choice(speeds)
    if rng.random() < .5:
        a, b = b, a
    fast_q = rng.random() < .5
    if d >= 4:
        mode = c.tick("tp_mode") % 3
        if mode == 2:
            b = a
        options = ["Birinci daha %s" % ("hızlı" if fast_q else "yavaş"), "İkinci daha %s" % ("hızlı" if fast_q else "yavaş"),
                   "İkisi de aynı hızda"]
        if a == b:
            correct = options[2]
        else:
            first_fast = a < b
            correct = options[0] if first_fast == fast_q else options[1]
        text = "Aynı müziği iki kez çalacağım. Hangisi daha %s? (Aynı hızda da olabilir.)" % ("HIZLI" if fast_q else "YAVAŞ")
    else:
        options = ["Birinci çalış", "İkinci çalış"]
        first_fast = a < b
        correct = options[0] if first_fast == fast_q else options[1]
        text = "Aynı müziği iki kez çalacağım. Hangisi daha %s?" % ("HIZLI" if fast_q else "YAVAŞ")
    ex = "Hızlı çalışta sesler birbirine daha yakındır, yavaş çalışta aralıklar açılır. Cevap: %s." % trlow(correct)
    return c.emit(MR, "tempo", d, text, options, correct, ex, media={"audio": {"clips": [clip(a), clip(b)]}})


TOK = {"q": [1], "h": [2], "ee": [0.5, 0.5], "sy": [0.5, 1, 0.5]}


def g_echo(c, rng, d):
    lo, hi, toks, wts = {2: (4, 5, "q q h ee".split(), [4, 3, 2, 2]),
                         3: (5, 6, "q q h ee ee".split(), [3, 2, 2, 3, 1]),
                         4: (6, 7, "q h ee ee sy".split(), [2, 2, 3, 2, 1]),
                         5: (7, 8, "q h ee ee sy".split(), [2, 1, 3, 2, 3])}[d]
    for _ in range(500):
        b = []
        while len(b) < lo:
            b += TOK[rng.choices(toks, wts)[0]]
        if not (lo <= len(b) <= hi):
            continue
        if b[-1] == 0.5:
            b[-1] = 1
        if len(set(b)) < (2 if d <= 3 else 3):
            continue
        break
    else:
        return False
    text = {2: "Ritmi dinle, sonra ekrandaki davula dokunarak aynısını çal!",
            3: "Ritmi dinle, sonra ekrandaki davula dokunarak aynısını çal!",
            4: "Ritmi dikkatle dinle ve davula dokunarak tekrar et. Uzun ve kısa vuruşlara dikkat!",
            5: "Zor ritim! İyi dinle, sonra davula dokunarak aynısını çal."}[d]
    beat = rng.choice([None, 0.4, 0.7]) if d == 5 else None
    return c.emit(MR, "ritim_tekrari", d, text, [], ",".join(fm(x) for x in b),
                  "Ritimde %d vuruş vardı: %s. Vuruşların aralıklarını aynı tutmaya çalış." % (len(b), rnames(b)),
                  qtype="rhythm_echo", media={"audio": {"clips": [rc(b, beat)]}, "echo": {"beats": clean(b)}})


def g_nota_bulma(c, rng, d):
    kb = {"mode": "find"}
    t = c.tick("nb%d" % d)
    if d == 2:
        n = rng.choice(W)
        return c.emit(MR, "nota_bulma", d, "Duyduğun sesi piyano klavyesinde bul ve bas!", [], n,
                      "Duyduğun ses %s notasıydı. Klavyede %s tuşuna basmalıydın." % (nm(n), nm(n)),
                      qtype="find_note", media={"audio": {"clips": [mc([n], 1.5)]}, "keyboard": kb})
    if d == 3:
        tg = rng.choice(W)
        ref = rng.choice([x for x in W if x != tg])
        return c.emit(MR, "nota_bulma", d, "İki ses duyacaksın. İkinci sesi klavyede bul ve bas!", [], tg,
                      "İlk ses %s, ikinci ses %s idi. Bulman gereken %s tuşuydu." % (nm(ref), nm(tg), nm(tg)),
                      qtype="find_note", media={"audio": {"clips": [mc([ref], 0.8), mc([tg], 1.2)]}, "keyboard": kb})
    if d == 4:
        a, b = rng.sample(W, 2)
        kind = t % 3
        if kind == 0:
            tg, txt = b, "İki ses duyacaksın. SON sesi klavyede bul ve bas!"
        elif kind == 1:
            tg, txt = a, "İki ses duyacaksın. İLK sesi klavyede bul ve bas!"
        else:
            tg = a if n2i(a) > n2i(b) else b
            txt = "İki ses duyacaksın. Daha İNCE (yüksek) olan sesi klavyede bul ve bas!"
        return c.emit(MR, "nota_bulma", d, txt, [], tg, "Sesler sırayla %s ve %s idi. Doğru tuş %s." % (nm(a), nm(b), nm(tg)),
                      qtype="find_note", media={"audio": {"clips": [mc([a, b], 0.9)]}, "keyboard": kb})
    notes = rng.sample(W, 3)
    kind = t % 3
    if kind == 0:
        tg, txt = max(notes, key=n2i), "Üç ses duyacaksın. En İNCE (yüksek) sesi klavyede bul ve bas!"
    elif kind == 1:
        tg, txt = min(notes, key=n2i), "Üç ses duyacaksın. En KALIN (alçak) sesi klavyede bul ve bas!"
    else:
        tg, txt = notes[1], "Üç ses duyacaksın. ORTADAKİ (ikinci) sesi klavyede bul ve bas!"
    return c.emit(MR, "nota_bulma", d, txt, [], tg, "Sesler sırayla %s idi. Doğru tuş %s." % (nms(notes), nm(tg)),
                  qtype="find_note", media={"audio": {"clips": [mc(notes, 0.8)]}, "keyboard": kb})


def parent_music(c, rng, d):
    P = [
        (2, "sarki_soyleme", "Bildiğin bir çocuk şarkısını söyle, sonra aynı şarkının ritmini alkışla!", None,
         "Ebeveyn için not: Ezginin ve ritmin tutarlılığını gözlemleyin; 'tuttu / çalışılabilir' bakışı yeterlidir.",
         {"parent_hint": "Cevabı mikrofonsuz, ebeveyn değerlendirir."}),
        (3, "ritim_alkislama", "Ritmi dinle, sonra aynısını alkışla. Sonra bu ritmi bir de yürüyerek (adımlayarak) dene!",
         [1, 1, 0.5, 0.5, 1, 2],
         "Ebeveyn için not: Çocuk uzun ve kısa vuruşları ayırt ederek alkışlıyorsa doğru işaretleyin.", None),
        (4, "piyano_calma", "Piyanoda Do'dan tiz Do'ya kadar yukarı, sonra aşağı doğru notaları sırayla çal ve adlarını söyle.", None,
         "Ebeveyn için not: Do-Re-Mi-Fa-Sol-La-Si-Do ve geri dönüş sırayla ve doğru adlarla yapılırsa doğru işaretleyin.",
         {"keyboard": {"mode": "free"}}),
        (5, "ritim_alkislama", "Ritmi dinle. Bir elinle ritmi alkışla, diğer elinle düzenli vuruşu (1-2-3-4) diz üstüne vur!",
         [1, 0.5, 0.5, 1, 1, 0.5, 0.5, 2],
         "Ebeveyn için not: İki ayrı vuruşu birlikte tutabilmek zor bir beceridir; ritim ve düzenli vuruşun büyük kısmı tutarsa doğru kabul edin.", None),
    ]
    for dd, sub, text, rhy, expl, extra in P:
        if dd == d:
            media = dict(extra) if extra else None
            if rhy:
                media = {"audio": {"clips": [rc(rhy)]}}
            return c.emit(MR, sub, d, text, [], "", expl, qtype="parent_task", media=media)
    return False


# ====================================================== İŞİTSEL HAFIZA
LAB = {"up": "Yukarı", "down": "Aşağı", "same": "Aynı kalıyor", "arch": "Önce yukarı sonra aşağı",
       "valley": "Önce aşağı sonra yukarı", "zigzag": "Zigzag (inip çıkıyor)"}
LAB_ORDER = ["up", "down", "same", "arch", "valley", "zigzag"]


def make_shape(rng, shape, n):
    for _ in range(500):
        if shape == "same":
            i = rng.randint(0, 7)
            return [i] * n
        if shape in ("up", "down"):
            s = sorted(rng.sample(range(8), n))
            return s if shape == "up" else s[::-1]
        if shape in ("arch", "valley"):
            k = rng.randint(1, n - 2)
            peak = rng.sample(range(8), n)
            m = walk(rng, n, 3)
            if shape_of(m) == shape:
                return m
            continue
        m = walk(rng, n, 4)
        if shape_of(m) == "zigzag":
            return m
    return None


def g_yon(c, rng, d):
    t = c.tick("yon%d" % d)
    pool = {2: ["up", "down", "same"], 3: ["up", "down", "same", "arch"],
            4: ["up", "down", "arch", "valley", "zigzag"], 5: ["up", "down", "arch", "valley", "zigzag", "same"]}[d]
    shape = pool[t % len(pool)]
    n = {2: rng.choice([3, 4]), 3: rng.choice([4, 5]), 4: rng.choice([5, 6]), 5: rng.choice([6, 7])}[d]
    if shape == "zigzag" and n < 5:
        n = 5
    if shape in ("up", "down") and d == 2:
        pass
    m = make_shape(rng, shape, n)
    if not m or shape_of(m) != shape:
        return False
    show = {2: ["up", "down", "same"], 3: ["up", "down", "same", "arch"],
            4: ["up", "down", "same", "arch", "valley"], 5: ["up", "down", "arch", "valley", "zigzag"]}[d]
    if d == 4 and shape == "zigzag":
        show = ["up", "down", "arch", "valley", "zigzag"]
    if shape not in show:
        show = show[:-1] + [shape]
    show = sorted(show, key=LAB_ORDER.index)
    options = [LAB[s] for s in show]
    return c.emit(IH, "melodi_yonu", d, "Melodi nasıl hareket ediyor?", options, LAB[shape],
                  "Notalar: %s. Melodi: %s." % (widx_names(m), trlow(LAB[shape])),
                  media={"audio": {"clips": [mc([W[i] for i in m], 0.6 if d < 5 else 0.5)]}})


def g_tekrar(c, rng, d):
    t = c.tick("mt%d" % d)
    rev = (d == 4 and t % 4 == 3) or (d == 5 and t % 3 == 2)
    if rev:
        n = 4 if d == 4 else 5
        m = walk(rng, n, 3 if d == 4 else 4)
    else:
        n = {2: 3, 3: rng.choice([4, 5]), 4: rng.choice([5, 6]), 5: rng.choice([6, 7])}[d]
        m = walk(rng, n, {2: 2, 3: 3, 4: 4, 5: 5}[d], rep=(d >= 4))
        if d >= 4 and len(set(m)) < 4:
            return False
    notes = [W[i] for i in m]
    ans = notes[::-1] if rev else notes
    text = ("Melodiyi dinle, sonra klavyede TERSTEN çal: son notadan başla, ilk notada bitir!" if rev
            else "Melodiyi dinle ve klavyede aynı sırayla çal!")
    ex = ("Melodi %s idi. Tersten: %s." % (nms(notes), nms(ans))) if rev else "Melodi %s notalarından oluşuyordu." % nms(notes)
    return c.emit(IH, "melodi_tekrari", d, text, [], ",".join(ans), ex, qtype="melody_repeat",
                  media={"audio": {"clips": [mc(notes, {2: 0.65, 3: 0.6, 4: 0.55, 5: 0.5}[d])]},
                         "keyboard": {"mode": "repeat", "length": len(notes)}})


def g_karsi(c, rng, d):
    same = c.tick("mk") % 2 == 0
    n = {2: rng.choice([3, 4]), 3: rng.choice([4, 5]), 4: rng.choice([5, 6]), 5: rng.choice([6, 7])}[d]
    m = walk(rng, n, 3 if d < 5 else 4)
    if same:
        m2 = list(m)
        ex = "İki melodi de aynı: %s." % widx_names(m)
    else:
        if d >= 4 and rng.random() < .35:
            pos = [i for i in range(n - 1) if m[i] != m[i + 1]]
            if not pos:
                return False
            i = rng.choice(pos)
            m2 = list(m)
            m2[i], m2[i + 1] = m2[i + 1], m2[i]
            ex = "İki melodide %d. ve %d. notaların yeri değişmişti: %s ile %s." % (i + 1, i + 2, widx_names(m), widx_names(m2))
        else:
            pos = rng.randint(0, n - 1)
            dl = {2: [-4, -3, 3, 4], 3: [-3, -2, 2, 3], 4: [-2, -1, 1, 2], 5: [-1, 1]}[d]
            m2 = change_note(rng, m, pos, dl)
            if not m2:
                return False
            ex = "%d. nota %s iken %s oldu: %s ile %s." % (pos + 1, nm(W[m[pos]]), nm(W[m2[pos]]), widx_names(m), widx_names(m2))
    ans = "Aynı" if m == m2 else "Farklı"
    if ans == "Farklı" and m == m2:
        return False
    dur = {2: 0.6, 3: 0.55, 4: 0.5, 5: 0.45}[d]
    return c.emit(IH, "melodi_karsilastirma", d, "İki melodi dinleyeceksin. Aynı mı, farklı mı?", ["Aynı", "Farklı"], ans, ex,
                  media={"audio": {"clips": [mc([W[i] for i in m], dur), mc([W[i] for i in m2], dur)]}})


def g_degisen(c, rng, d):
    n = {2: 4, 3: rng.choice([4, 5]), 4: rng.choice([5, 6]), 5: rng.choice([6, 7])}[d]
    m = walk(rng, n, 3 if d < 5 else 4)
    pos = rng.randint(0, n - 1)
    dl = {2: [-4, -3, 3, 4], 3: [-3, -2, 2, 3], 4: [-2, 2, -1, 1], 5: [-1, 1]}[d]
    m2 = change_note(rng, m, pos, dl)
    if not m2:
        return False
    options = sub_options(rng, pos + 1, n, 4)
    correct = "%d. nota" % (pos + 1)
    dur = {2: 0.6, 3: 0.55, 4: 0.5, 5: 0.45}[d]
    return c.emit(IH, "degisen_nota", d, "İki melodide bir nota değişti. Kaçıncı nota farklı?", options, correct,
                  "Birinci melodi: %s; ikinci melodi: %s. %d. nota %s iken %s oldu." % (
                      widx_names(m), widx_names(m2), pos + 1, nm(W[m[pos]]), nm(W[m2[pos]])),
                  media={"audio": {"clips": [mc([W[i] for i in m], dur), mc([W[i] for i in m2], dur)]}})


TR_OPTS = ["Aynı melodi, aynı yerden", "Aynı melodi, daha yüksekten (ince)", "Aynı melodi, daha alçaktan (kalın)", "Farklı melodi"]


def g_transpoze(c, rng, d):
    t = c.tick("trall")
    ans = t % 4
    n = {2: 3, 3: 4, 4: 5, 5: rng.choice([5, 6])}[d]
    m = walk(rng, n, 2 if d <= 3 else 3, 0, 6)
    base = [i for i in m]
    if ans == 3:
        pos = rng.randint(0, n - 1)
        dl = {2: [-3, 3], 3: [-2, 2], 4: [-2, -1, 1, 2], 5: [-1, 1]}[d]
        ch = change_note(rng, base, pos, [x for x in dl if 0 <= base[pos] + x <= 6])
        if not ch:
            return False
        shift = rng.choice([0, 7, -7])
        second = [i + shift for i in ch]
    else:
        shift = [0, 7, -7][ans]
        second = [i + shift for i in base]
    dur = {2: 0.6, 3: 0.55, 4: 0.5, 5: 0.45}[d]
    return c.emit(IH, "transpoze", d,
                  "İki melodi dinleyeceksin. İkinci melodi birincinin aynısı mı, aynısı ama daha yüksekten ya da daha alçaktan mı, yoksa farklı mı?",
                  list(TR_OPTS), TR_OPTS[ans],
                  "Birinci melodi %s. İkinci melodi %s." % (
                      widx_names(base), {0: "tıpatıp aynıydı", 1: "aynı notalardı ama bir oktav yukarıdan (daha ince) çalındı",
                                         2: "aynı notalardı ama bir oktav aşağıdan (daha kalın) çalındı",
                                         3: "farklıydı: bir nota değişmişti"}[ans]),
                  media={"audio": {"clips": [mc([i2n(i + 28) for i in base], dur), mc([i2n(i + 28) for i in second], dur)]}})


def pattern_melody(rng, period, reps, d):
    for _ in range(200):
        pat = [rng.randint(0, 7) for _ in range(period)]
        if len(set(pat)) >= min(period, 3) and all(a != b for a, b in zip(pat, pat[1:])):
            return pat
    return pat


def name_opts(c, rng, ans_idx, pool_idxs):
    ans = TRN[W[ans_idx][0]]
    wr = []
    for i in pool_idxs:
        nme = TRN[W[i][0]]
        if nme != ans and nme not in wr:
            wr.append(nme)
    for nme in TR_ORDER:
        if nme != ans and nme not in wr:
            wr.append(nme)
    w = wr[:3] if len(pool_idxs) >= 3 else wr
    # çeldiriciler: önce melodideki notalar, sonra diğerleri
    first = [x for x in wr if any(TRN[W[i][0]] == x for i in pool_idxs)]
    rest = [x for x in wr if x not in first]
    rng.shuffle(rest)
    cand = (first[:3] + rest)[:3]
    return c.opts(rng, ans, cand), ans


def g_oruntu(c, rng, d):
    t = c.tick("or%d" % d)
    useA = (d == 3 and t < 2) or (d == 4 and t < 2) or (d == 5 and t % 2 == 0)
    dur = {2: 0.55, 3: 0.5, 4: 0.45, 5: 0.4}[d]
    if useA:
        period, reps = {3: (2, 3), 4: (3, 2), 5: rng.choice([(3, 2), (4, 2)])}[d]
        pat = pattern_melody(rng, period, reps, d)
        m = pat * reps
        yes = c.tick("or_yes") % 2 == 0
        if not yes:
            pos = rng.randint(period, len(m) - 1)
            m2 = change_note(rng, m, pos, [-3, -2, 2, 3] if d < 5 else [-1, 1])
            if not m2:
                return False
            m = m2
        opts = ["Evet, kalıp tekrar ediyor", "Hayır, kalıp bir yerde bozuldu"]
        correct = opts[0] if yes else opts[1]
        ex = ("Kalıp %s, %d kez tekrar ediyor." % (widx_names(pat), reps)) if yes else \
            "Kalıp %s ile başlıyor ama sonra bir nota değişiyor: %s." % (widx_names(pat), widx_names(m))
        return c.emit(IH, "oruntu", d, "Melodiyi dinle. Aynı kalıp baştan sona tekrar ediyor mu?", opts, correct, ex,
                      media={"audio": {"clips": [mc([W[i] for i in m], dur)]}})
    # sıradaki nota
    if d == 5:
        for _ in range(100):
            pat = [rng.randint(0, 5) for _ in range(3)]
            if len(set(pat)) == 3 and max(pat) + 2 <= 7:
                break
        else:
            return False
        seq = pat + [x + 1 for x in pat] + [x + 2 for x in pat]
        m, ans_i = seq[:-1], seq[-1]
        ex = "Kalıp %s her tekrarda bir basamak yukarı kayıyor. Sıradaki nota %s olmalı." % (widx_names(pat), nm(W[ans_i]))
    else:
        period = 2 if d <= 3 else 3
        pat = pattern_melody(rng, period, 3, d)
        full = pat * 4
        cut = (period * 2 + (1 if d == 2 else 0)) if d <= 3 else (period * 2 + 2)
        if d == 3:
            cut = 5 if rng.random() < .5 else 7
        m, ans_i = full[:cut], full[cut]
        ex = "Kalıp %s sürekli tekrar ediyor. Sıradaki nota %s olmalı." % (widx_names(pat), nm(W[ans_i]))
    o, ans = name_opts(c, rng, ans_i, m)
    return c.emit(IH, "oruntu", d, "Melodiyi dinle. Kalıp devam ederse SIRADAKİ nota hangisi olmalı?", o, ans, ex,
                  media={"audio": {"clips": [mc([W[i] for i in m], dur)]}})


def g_nota_adi(c, rng, d):
    t = c.tick("na%d" % d)
    dur = {2: 0.65, 3: 0.55, 4: 0.5, 5: 0.5}[d]
    kinds = {2: ["first"], 3: ["last", "first"], 4: ["distinct", "twice"], 5: ["high", "distinct", "twice"]}[d]
    kind = kinds[t % len(kinds)]
    if kind in ("first", "last", "high"):
        n = {2: rng.choice([3, 4]), 3: rng.choice([4, 5]), 5: 6}[d]
        for _ in range(100):
            m = walk(rng, n, 4, 0, 6)
            if len({W[i][0] for i in m}) == n or kind != "high":
                break
        if kind == "high":
            mx = max(m)
            if m.count(mx) != 1:
                return False
        ai = m[0] if kind == "first" else (m[-1] if kind == "last" else max(m))
        word = {"first": "İLK", "last": "SON", "high": "EN İNCE (en yüksek)"}[kind]
        o, ans = name_opts(c, rng, ai, m)
        return c.emit(IH, "nota_adi", d, "Melodinin %s notası hangisi?" % word, o, ans,
                      "Melodi: %s. %s nota %s." % (widx_names(m), word.split(" ")[0].capitalize(), ans),
                      media={"audio": {"clips": [mc([W[i] for i in m], dur)]}})
    if kind == "distinct":
        n = rng.choice([5, 6])
        k = rng.randint(2, 4)
        pool = rng.sample(range(7), k)
        for _ in range(200):
            m = [rng.choice(pool) for _ in range(n)]
            if len(set(m)) == k and all(a != b for a, b in zip(m, m[1:])):
                break
        else:
            return False
        correct = str(k)
        o = c.opts(rng, correct, [str(x) for x in (k - 1, k + 1, k + 2, k - 2) if x >= 1])
        return c.emit(IH, "nota_adi", d, "Melodiyi dinle. Kaç FARKLI nota çalındı? (Aynı nota tekrar gelirse bir sayılır.)", o, correct,
                      "Melodi: %s. Farklı notalar: %d tane." % (widx_names(m), k),
                      media={"audio": {"clips": [mc([W[i] for i in m], dur)]}})
    # twice
    n = 6
    base = rng.sample(range(7), 5)
    rep = rng.choice(base)
    m = list(base) + [rep]
    for _ in range(100):
        rng.shuffle(m)
        if all(a != b for a, b in zip(m, m[1:])):
            break
    else:
        return False
    o, ans = name_opts(c, rng, rep, m)
    return c.emit(IH, "nota_adi", d, "Melodide bir nota İKİ KEZ çalındı. Hangi nota?", o, ans,
                  "Melodi: %s. %s notası iki kez çalındı." % (widx_names(m), ans),
                  media={"audio": {"clips": [mc([W[i] for i in m], dur)]}})


def g_hatirla(c, rng, d):
    t = c.tick("ht%d" % d)
    n = {2: 3, 3: 4, 4: rng.choice([4, 5]), 5: 5}[d]
    dur = {2: 0.5, 3: 0.45, 4: 0.4, 5: 0.4}[d]
    if d <= 3:
        ms = []
        for _ in range(100):
            ms = [walk(rng, n, 3) for _ in range(3)]
            if len({tuple(x) for x in ms}) == 3:
                break
    else:
        b = walk(rng, n, 3)
        ms = [b]
        for _ in range(50):
            pos = rng.randint(0, n - 1)
            x = change_note(rng, b, pos, [-2, -1, 1, 2] if d == 4 else [-1, 1])
            if x and x not in ms:
                ms.append(x)
            if len(ms) == 3:
                break
        if len(ms) < 3:
            return False
        rng.shuffle(ms)
    if len({tuple(x) for x in ms}) < 3:
        return False
    ans = c.tick("ht_all") % 3
    clips = [mc([W[i] for i in x], dur) for x in ms] + [mc([W[i] for i in ms[ans]], dur)]
    return c.emit(IH, "hatirla", d,
                  "Üç melodi dinleyeceksin, sonra bir melodi daha çalınacak. Dördüncü melodi ilk üç melodiden hangisiyle aynı?",
                  ["1. melodi", "2. melodi", "3. melodi"], "%d. melodi" % (ans + 1),
                  "Melodiler: 1) %s 2) %s 3) %s. Son çalınan melodi %s idi, yani %d. melodi." % (
                      widx_names(ms[0]), widx_names(ms[1]), widx_names(ms[2]), widx_names(ms[ans]), ans + 1),
                  media={"audio": {"clips": clips}})


def parent_aud(c, rng, d):
    P = [
        (2, "melodi_soyleme", "Melodiyi iki kez dinle. Sonra ezgiyi söyleyerek veya ıslık çalarak tekrar et.", ["D4", "F4", "A4", "F4", "D4"],
         "Ebeveyn için not: Melodinin yönünü (yukarı/aşağı) ve ritmini yakalayıp yakalamadığına bakın."),
        (3, "melodi_soyleme", "Melodiyi dinle. Notaların adlarını söyleyerek (Do, Re, Mi...) melodiyi tekrar et.", ["C4", "E4", "G4", "E4", "D4", "C4"],
         "Ebeveyn için not: Do-Mi-Sol-Mi-Re-Do. Adlar sırayla söylenirse doğru işaretleyin; ezginin tutması şart değildir."),
        (3, "melodi_soyleme", "Melodiyi dinle ve aynı melodiyi mırıldan. Sonra melodinin yukarı mı aşağı mı gittiğini söyle.", ["G4", "A4", "B4", "C5", "B4", "G4"],
         "Ebeveyn için not: Melodinin önce yukarı sonra aşağı gittiğini söyleyip mırıldanabiliyorsa doğru işaretleyin."),
        (4, "piyano_calma", "Melodiyi dinle. Piyanoda aynı melodiyi bulup çal ve notaların adlarını söyle.", ["E4", "D4", "C4", "D4", "E4", "E4", "E4"],
         "Ebeveyn için not: Mi-Re-Do-Re-Mi-Mi-Mi. Piyanoda doğru tuşları sırayla bulursa doğru işaretleyin."),
        (4, "melodi_soyleme", "Melodiyi dinle, sonra TERSTEN söylemeye çalış (son notadan başla)!", ["C4", "D4", "E4", "G4", "A4"],
         "Ebeveyn için not: Tersten sıra La-Sol-Mi-Re-Do. Nota adlarıyla sırayı doğru söylerse doğru işaretleyin."),
        (5, "piyano_calma", "Bildiğin bir şarkıyı hafızandan piyanoda çalmayı dene. Önce ritmini alkışla, sonra tuşlara geç!", None,
         "Ebeveyn için not: Notaların büyük kısmı ve ritim tutarsa doğru kabul edin. Hataları cesaretlendirerek düzeltin."),
        (5, "melodi_soyleme", "Melodiyi sadece bir kez dinle. Sonra hem söyle hem de ritmini alkışla!", ["C4", "G4", "A4", "G4", "E4", "F4", "D4"],
         "Ebeveyn için not: Do-Sol-La-Sol-Mi-Fa-Re. Yön ve ritim büyük ölçüde tutarsa doğru işaretleyin."),
    ]
    i = c.tick("pa")
    cand = [p for p in P if p[0] == d]
    p = cand[i % len(cand)]
    media = {"audio": {"clips": [mc(p[3], 0.6)]}} if p[3] else {"keyboard": {"mode": "free"}}
    return c.emit(IH, p[1], d, p[2], [], "", p[4], qtype="parent_task", media=media)


# ------------------------------------------------------------------ plan
PLAN = [
    (g_ses, (6, 6, 8, 4)), (g_aralik, (2, 6, 8, 6)), (g_ritim_ayirt, (3, 7, 10, 6)), (g_vurus, (4, 4, 4, 2)),
    (g_uzun_kisa, (2, 4, 6, 4)), (g_tempo, (2, 4, 5, 3)), (g_echo, (3, 7, 11, 7)), (g_nota_bulma, (3, 5, 6, 3)),
    (parent_music, (1, 1, 1, 1)),
    (g_yon, (3, 4, 5, 2)), (g_tekrar, (4, 9, 9, 4)), (g_karsi, (3, 6, 6, 3)), (g_degisen, (1, 4, 5, 4)),
    (g_transpoze, (1, 4, 4, 3)), (g_oruntu, (2, 5, 5, 2)), (g_nota_adi, (2, 5, 4, 1)), (g_hatirla, (1, 5, 4, 4)),
    (parent_aud, (0, 2, 2, 2)),
]


def generate(rng):
    c = Ctx()
    for fn, counts in PLAN:
        for d, need in zip((2, 3, 4, 5), counts):
            got, tries = 0, 0
            while got < need and tries < 600:
                tries += 1
                if fn(c, rng, d):
                    got += 1
    return c.out


# ------------------------------------------------------------ doğrulama
if __name__ == "__main__":
    from collections import Counter
    qs = generate(random.Random(2024))
    print("adet:", len(qs))
    print("kategori:", dict(Counter(q["category"] for q in qs)))
    print("zorluk:", dict(sorted(Counter(q["difficulty"] for q in qs).items())))
    print("qtype:", dict(Counter(q["qtype"] for q in qs)))
    print("altbeceri:", dict(sorted(Counter((q["category"][:3], q["subskill"]) for q in qs).items())))
    keys = Counter((q["text"], json.dumps(q["media"], sort_keys=True)) for q in qs)
    print("tekrar:", sum(1 for v in keys.values() if v > 1))
    bad = []
    white = set(W)
    for q in qs:
        t = q["qtype"]
        if t == "mcq" and (q["correct"] not in q["options"] or len(set(q["options"])) != len(q["options"])):
            bad.append(("mcq", q["text"]))
        if t == "find_note" and q["correct"] not in white:
            bad.append(("find", q["correct"]))
        if t == "melody_repeat":
            ns = q["correct"].split(",")
            if not all(n in white for n in ns) or not (3 <= len(ns) <= 7) or q["media"]["keyboard"]["length"] != len(ns):
                bad.append(("rep", q["correct"]))
        if t == "rhythm_echo":
            bs = q["correct"].split(",")
            if not (4 <= len(bs) <= 8) or [float(x) for x in bs] != [float(x) for x in q["media"]["echo"]["beats"]]:
                bad.append(("echo", q["correct"]))
        if t == "parent_task" and not (q["correct"] == "" and q["explanation"].startswith("Ebeveyn için not:")):
            bad.append(("parent", q["text"]))
        if t != "mcq" and q["options"]:
            bad.append(("opts", q["text"]))
    print("hata:", bad)
    print("parent_task:", sum(1 for q in qs if q["qtype"] == "parent_task"))
    # seçenek konumu dengesi (rastgele konumlu mcq)
    pos = Counter(q["options"].index(q["correct"]) for q in qs if q["qtype"] == "mcq")
    print("doğru seçenek konumu:", dict(sorted(pos.items())))
    af = Counter(q["correct"] for q in qs if q["qtype"] == "mcq" and q["options"] == ["Aynı", "Farklı"])
    print("Aynı/Farklı:", dict(af))
    tr = Counter(q["correct"] for q in qs if q["subskill"] == "transpoze")
    print("transpoze cevap:", dict(tr))
    print("determinizm:", generate(random.Random(7)) == generate(random.Random(7)))
