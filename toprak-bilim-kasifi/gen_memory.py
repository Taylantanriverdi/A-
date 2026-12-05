# -*- coding: utf-8 -*-
"""Hafiza & dikkat sorulari (zorluk 2..5). generate(rng) -> list[dict]. Deterministik."""
import json
import random

CAT = "hafiza_dikkat"

POOLS = {
    "hayvan": ["🐶", "🐱", "🐭", "🐹", "🐰", "🦊", "🐻", "🐼", "🐨", "🐯", "🦁", "🐮", "🐷", "🐸", "🐵",
               "🐔", "🐧", "🐦", "🦉", "🐴", "🦄", "🐝", "🐢", "🐙"],
    "yiyecek": ["🍎", "🍌", "🍇", "🍓", "🍉", "🍊", "🍋", "🍒", "🍑", "🍍", "🥝", "🍐", "🥕", "🌽", "🍅", "🥦", "🍆"],
    "taşıt": ["🚗", "🚕", "🚌", "🚓", "🚑", "🚒", "🚜", "🚲", "🚂", "🚁", "🚀", "🚢", "🛴", "🚤"],
    "doğa unsuru": ["🌙", "⭐", "🌈", "🔥", "💧", "🌸", "🌻", "🌵", "🌲", "🍀", "🌍", "🌊", "🍄"],
    "eşya": ["⚽", "🎈", "🎁", "📚", "🔑", "🎨", "🎸", "🧸", "🔔", "🎺", "👑", "🎒", "🔭", "🎻", "🏀", "🎲"],
}
LETTERS = list("ABCDEFGHKLMNPRSTVYZ")
DIGITS = list("123456789")

# birbirine benzeyen simge gruplari (dikkat sorulari)
LOOK = [
    ["🍎", "🍅", "🍓", "🍒", "🔴"],
    ["💙", "💜", "💚", "💛", "🧡"],
    ["😀", "😃", "😄", "😁", "😆"],
    ["🌕", "🌝", "⭐", "🌟", "🌙"],
    ["🐶", "🐕", "🐺", "🦊", "🐱"],
    ["🔵", "🔷", "🔹", "💙", "🌀"],
    ["🍊", "🍑", "🥕", "🍋", "🍌"],
]
COLORS = [("KIRMIZI", "🔴"), ("MAVİ", "🔵"), ("YEŞİL", "💚"), ("SARI", "💛"), ("MOR", "💜"), ("TURUNCU", "🧡")]
PAIRS = [("b", "d"), ("p", "q"), ("m", "n"), ("u", "n"), ("E", "F"), ("O", "Q"), ("M", "N"),
         ("a", "e"), ("h", "n"), ("c", "o"), ("6", "9"), ("2", "5"), ("3", "8"), ("ı", "i"), ("O", "Ö")]
ABL = {0: "dan", 1: "den", 2: "den", 3: "ten", 4: "ten", 5: "ten", 6: "dan", 7: "den", 8: "den", 9: "dan"}

_REPEAT = set()  # jetonlari tekrar eden (bilerek) hafiza gosterimleri


# ------------------------------------------------------------------ yardimcilar
def mk(rng, sub, diff, text, correct, distractors, expl, visual=None, media=None):
    ds = []
    for d in distractors:
        if d != correct and d not in ds:
            ds.append(d)
    assert len(ds) >= 3, (text, correct, distractors)
    opts = [correct] + ds[:3]
    rng.shuffle(opts)
    return {"category": CAT, "subskill": sub, "difficulty": diff, "text": text, "options": opts,
            "correct": correct, "explanation": expl, "qtype": "mcq", "visual": visual, "media": media or {}}


def nums(rng, c, lo=0, hi=99):
    cands = [x for x in (c - 1, c + 1, c - 2, c + 2, c + 3, c - 3, c + 4) if lo <= x <= hi and x != c]
    rng.shuffle(cands)
    return [str(x) for x in cands]


def mem(rng, items, seconds, rep=False):
    s = " ".join(items)
    if rep:
        _REPEAT.add(s)
    return {"memory": {"items": s, "seconds": seconds}}


def n_for(rng, d):
    return {2: 4, 3: 5, 4: 6}.get(d) or rng.choice([6, 7, 7, 8])


def sec_for(d, n):
    if d == 5:
        return 3 if n <= 6 else 5
    return {2: 7, 3: 6, 4: 5}[d]


def rows(tokens, per, sep=" "):
    return "\n".join(sep.join(tokens[i:i + per]) for i in range(0, len(tokens), per))


def pick_pool(rng, with_chars=False):
    names = list(POOLS)
    if with_chars:
        names += ["harf", "rakam"]
    nm = rng.choice(names)
    if nm == "harf":
        return LETTERS
    if nm == "rakam":
        return DIGITS
    return POOLS[nm]


def pair_join(a, b):
    return "%s ve %s" % (a, b)


# ------------------------------------------------------------------ GORSEL HAFIZA
def g_present(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    items = rng.sample(pool, n)
    others = [x for x in pool if x not in items]
    ans = rng.choice(items)
    return mk(rng, "gorsel_hafiza", d, "Hangisi ekranda vardı?", ans, rng.sample(others, 3),
              "Gösterilenler arasında %s vardı; diğer seçenekler gösterilmedi." % ans,
              media=mem(rng, items, sec_for(d, n)))


def g_absent(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    items = rng.sample(pool, n)
    others = [x for x in pool if x not in items]
    ans = rng.choice(others)
    return mk(rng, "gorsel_hafiza", d, "Hangisi ekranda YOKTU?", ans, rng.sample(items, 3),
              "%s ekranda yoktu; diğer üçü gösterilmişti." % ans, media=mem(rng, items, sec_for(d, n)))


def g_absent2(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    items = rng.sample(pool, n)
    others = [x for x in pool if x not in items]
    miss = rng.sample(others, 2)
    ans = pair_join(*miss)
    seen = {frozenset(miss)}
    ds = []
    while len(ds) < 3:
        a = rng.choice(items)
        b = rng.choice(others + items)
        if a == b or frozenset((a, b)) in seen:
            continue
        if b in others and b in miss and a in miss:
            continue
        seen.add(frozenset((a, b)))
        ds.append(pair_join(a, b))
    return mk(rng, "gorsel_hafiza", d, "Aşağıdakilerden hangi İKİ simge ekranda YOKTU?", ans, ds,
              "%s ikisi de gösterilmedi. Diğer seçeneklerde gösterilmiş bir simge var." % ans.replace(" ve ", " ile "),
              media=mem(rng, items, sec_for(d, n)))


def g_count(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    k = rng.choice([2, 3]) if d <= 3 else rng.choice([3, 3, 4])
    t = rng.choice(pool)
    rest = [x for x in pool if x != t]
    decoy = []
    if d >= 4:
        dd = rng.choice(rest)
        decoy = [dd, dd]
        rest = [x for x in rest if x != dd]
    free = n - k - len(decoy)
    items = [t] * k + decoy + rng.sample(rest, free)
    rng.shuffle(items)
    return mk(rng, "gorsel_hafiza", d, "Ekranda kaç tane %s vardı?" % t, str(k), nums(rng, k, 1, 8),
              "%s ekranda %d kez gösterildi." % (t, k), media=mem(rng, items, sec_for(d, n), rep=True))


def g_twice(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    base = rng.sample(pool, n - 1)
    dup = rng.choice(base)
    items = base + [dup]
    rng.shuffle(items)
    ds = [x for x in base if x != dup]
    ds = ds + rng.sample([x for x in pool if x not in base], 3)
    return mk(rng, "gorsel_hafiza", d, "Hangi simge İKİ kez gösterildi?", dup, ds[:2] + ds[-1:] if len(ds) > 3 and n < 5 else rng.sample(ds, 3),
              "%s iki kez gösterildi; diğerleri bir kez." % dup, media=mem(rng, items, sec_for(d, n), rep=True))


def g_distinct(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    m = n - rng.choice([1, 2]) if d <= 3 else n - rng.choice([2, 3])
    m = max(m, 3)
    base = rng.sample(pool, m)
    items = base + [rng.choice(base) for _ in range(n - m)]
    rng.shuffle(items)
    m = len(set(items))
    return mk(rng, "gorsel_hafiza", d, "Ekranda kaç FARKLI simge vardı?", str(m), nums(rng, m, 2, n + 1),
              "Toplam %d simge gösterildi ama bazıları tekrar etti; farklı olanlar %d tane." % (n, m),
              media=mem(rng, items, sec_for(d, n), rep=True))


def g_category(rng, d):
    names = list(POOLS)
    a, b = rng.sample(names, 2)
    n = n_for(rng, d)
    ka = rng.randint(2, n - 2)
    items = rng.sample(POOLS[a], ka) + rng.sample(POOLS[b], n - ka)
    rng.shuffle(items)
    return mk(rng, "gorsel_hafiza", d, "Ekranda kaç tane %s vardı?" % a, str(ka), nums(rng, ka, 1, n),
              "Gösterilen %d simgeden %d tanesi %s idi." % (n, ka, a), media=mem(rng, items, sec_for(d, n)))


# ------------------------------------------------------------------ SIRALI HAFIZA
def seq_items(rng, d):
    pool = pick_pool(rng, with_chars=True)
    n = n_for(rng, d)
    n = min(n, 8)
    return pool, n, rng.sample(pool, n)


def s_nth(rng, d):
    pool, n, items = seq_items(rng, d)
    k = rng.randint(2 if d >= 4 else 1, n)
    ans = items[k - 1]
    ds = [x for x in items if x != ans]
    rng.shuffle(ds)
    ds = ds[:3] if len(ds) >= 3 else ds
    return mk(rng, "sirali_hafiza", d, "%d. sırada hangisi gösterildi?" % k, ans, ds + [x for x in pool if x not in items],
              "Gösterim sırası: %s. %d. sıradaki öğe %s idi." % (" ".join(items), k, ans), media=mem(rng, items, n))


def s_before(rng, d):
    pool, n, items = seq_items(rng, d)
    i = rng.randint(1, n - 1)
    x, ans = items[i], items[i - 1]
    ds = [t for t in items if t != ans and t != x] + [t for t in pool if t not in items]
    rng.shuffle(ds)
    return mk(rng, "sirali_hafiza", d, "%s öğesinden hemen ÖNCE hangisi gösterildi?" % x, ans, ds,
              "Sıra: %s. %s öğesinin hemen öncesi %s idi." % (" ".join(items), x, ans), media=mem(rng, items, n))


def s_after(rng, d):
    pool, n, items = seq_items(rng, d)
    i = rng.randint(0, n - 2)
    x, ans = items[i], items[i + 1]
    ds = [t for t in items if t != ans and t != x] + [t for t in pool if t not in items]
    rng.shuffle(ds)
    return mk(rng, "sirali_hafiza", d, "%s öğesinden hemen SONRA hangisi gösterildi?" % x, ans, ds,
              "Sıra: %s. %s öğesinden hemen sonra %s geldi." % (" ".join(items), x, ans), media=mem(rng, items, n))


def s_second_last(rng, d):
    pool, n, items = seq_items(rng, d)
    ans = items[-2]
    ds = [t for t in items if t != ans] + [t for t in pool if t not in items]
    rng.shuffle(ds)
    ds = [items[-1]] + [t for t in ds if t != items[-1]]
    return mk(rng, "sirali_hafiza", d, "SONDAN ikinci olarak hangisi gösterildi?", ans, ds,
              "Sıra: %s. Sondan ikinci öğe %s idi." % (" ".join(items), ans), media=mem(rng, items, n))


def _swap(seq, i, j):
    s = list(seq)
    s[i], s[j] = s[j], s[i]
    return s


def _order_distractors(rng, base, n):
    out = []
    tries = 0
    while len(out) < 3 and tries < 200:
        tries += 1
        r = rng.random()
        if r < 0.5:
            i = rng.randint(0, n - 2)
            s = _swap(base, i, i + 1)
        elif r < 0.8:
            i, j = rng.sample(range(n), 2)
            s = _swap(base, i, j)
        else:
            k = rng.randint(1, n - 1)
            s = base[k:] + base[:k]
        t = " ".join(s)
        if s != base and t not in out:
            out.append(t)
    return out


def s_order(rng, d):
    pool, n, items = seq_items(rng, d)
    ans = " ".join(items)
    return mk(rng, "sirali_hafiza", d, "Öğeler hangi sırayla gösterildi?", ans, _order_distractors(rng, items, n),
              "Doğru sıra: %s." % ans, media=mem(rng, items, n))


def s_reverse(rng, d):
    pool, n, items = seq_items(rng, d)
    rev = items[::-1]
    ans = " ".join(rev)
    ds = [" ".join(items)] + _order_distractors(rng, rev, n)
    return mk(rng, "sirali_hafiza", d, "Öğeleri sondan başa doğru (TERS sırayla) yazarsak hangisi olur?", ans, ds,
              "Gösterim sırası %s idi. Tersten okursak: %s." % (" ".join(items), ans), media=mem(rng, items, n))


def s_position(rng, d):
    pool, n, items = seq_items(rng, d)
    i = rng.randint(0, n - 1)
    x = items[i]
    return mk(rng, "sirali_hafiza", d, "%s öğesi kaçıncı sırada gösterildi?" % x, "%d. sırada" % (i + 1),
              ["%s. sırada" % v for v in nums(rng, i + 1, 1, n)],
              "Sıra: %s. %s öğesi %d. sıradaydı." % (" ".join(items), x, i + 1), media=mem(rng, items, n))


def s_firstlast(rng, d):
    pool, n, items = seq_items(rng, d)
    f, l = items[0], items[-1]
    mid = items[1:-1]
    oth = [t for t in pool if t not in items]
    ds = [pair_join(l, f), pair_join(f, rng.choice(mid)), pair_join(rng.choice(mid), l), pair_join(f, rng.choice(oth))]
    return mk(rng, "sirali_hafiza", d, "İlk ve en son gösterilen öğeler sırasıyla hangileriydi?", pair_join(f, l), ds,
              "İlk öğe %s, son öğe %s idi." % (f, l), media=mem(rng, items, n))


# ------------------------------------------------------------------ SAYI HAFIZASI
def digits_for(rng, d, nz_edges=False):
    n = {2: rng.choice([3, 4]), 3: rng.choice([4, 5]), 4: 5, 5: 6}[d]
    while True:
        ds = rng.sample("0123456789", n)
        if not nz_edges or (ds[0] != "0" and ds[-1] != "0"):
            return ds


def num_media(rng, ds, d):
    return mem(rng, ds, 5 if d <= 3 else 4)


def n_first(rng, d):
    ds = digits_for(rng, d)
    ans = ds[0]
    dist = [x for x in "0123456789" if x != ans]
    rng.shuffle(dist)
    dist = [ds[-1]] + [x for x in dist if x != ds[-1]]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen sayı dizisinin İLK rakamı kaçtı?", ans, dist,
              "Dizi: %s. İlk rakam %s idi." % (" ".join(ds), ans), media=num_media(rng, ds, d))


def n_last(rng, d):
    ds = digits_for(rng, d)
    ans = ds[-1]
    dist = [x for x in "0123456789" if x != ans]
    rng.shuffle(dist)
    dist = [ds[0]] + [x for x in dist if x != ds[0]]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen sayı dizisinin SON rakamı kaçtı?", ans, dist,
              "Dizi: %s. Son rakam %s idi." % (" ".join(ds), ans), media=num_media(rng, ds, d))


def n_second(rng, d):
    ds = digits_for(rng, d)
    k = rng.choice([2, 3]) if len(ds) > 3 else 2
    ans = ds[k - 1]
    dist = [x for x in ds if x != ans] + [x for x in "0123456789" if x not in ds]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen dizide %d. rakam kaçtı?" % k, ans, dist,
              "Dizi: %s. %d. rakam %s idi." % (" ".join(ds), k, ans), media=num_media(rng, ds, d))


def n_sum(rng, d):
    ds = digits_for(rng, d)
    s = sum(int(x) for x in ds)
    return mk(rng, "sayi_hafizasi", d, "Gösterilen rakamların TOPLAMI kaçtı?", str(s), nums(rng, s, 1, 60),
              "%s = %d." % (" + ".join(ds), s), media=num_media(rng, ds, d))


def n_max(rng, d):
    ds = digits_for(rng, d)
    ans = max(ds)
    dist = [x for x in ds if x != ans]
    rng.shuffle(dist)
    dist = dist[:2] + [x for x in "0123456789" if x not in ds and x > ans] + [x for x in "0123456789" if x not in ds]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen rakamların en BÜYÜĞÜ hangisiydi?", ans, dist,
              "Rakamlar: %s. En büyüğü %s." % (" ".join(ds), ans), media=num_media(rng, ds, d))


def n_min(rng, d):
    ds = digits_for(rng, d)
    ans = min(ds)
    dist = [x for x in ds if x != ans]
    rng.shuffle(dist)
    dist = dist[:2] + [x for x in "0123456789" if x not in ds]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen rakamların en KÜÇÜĞÜ hangisiydi?", ans, dist,
              "Rakamlar: %s. En küçüğü %s." % (" ".join(ds), ans), media=num_media(rng, ds, d))


def n_read(rng, d):
    ds = digits_for(rng, d, nz_edges=True)
    ans = "".join(ds)
    out = []
    for o in _order_distractors(rng, ds, len(ds)):
        t = o.replace(" ", "")
        if not t.startswith("0"):
            out.append(t)
    out += ["".join(rng.sample(ds, len(ds))) for _ in range(30)]
    out = [o for o in out if not o.startswith("0")]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen rakamlar yan yana yazılırsa hangi sayı olur?", ans, out,
              "Rakamlar sırayla yan yana yazılınca %s olur." % ans, media=num_media(rng, ds, d))


def n_reversed(rng, d):
    ds = digits_for(rng, d, nz_edges=True)
    ans = "".join(ds[::-1])
    out = ["".join(ds)]
    for o in _order_distractors(rng, ds[::-1], len(ds)):
        out.append(o.replace(" ", ""))
    out += ["".join(rng.sample(ds, len(ds))) for _ in range(30)]
    out = [o for o in out if not o.startswith("0")]
    return mk(rng, "sayi_hafizasi", d, "Gösterilen sayı sağdan sola (TERSTEN) okunursa hangi sayı olur?", ans, out,
              "Sayı %s idi; tersten okuyunca %s." % ("".join(ds), ans), media=num_media(rng, ds, d))


def n_even(rng, d):
    while True:
        ds = digits_for(rng, d)
        k = sum(1 for x in ds if int(x) % 2 == 0)
        if 1 <= k <= len(ds) - 1:
            break
    return mk(rng, "sayi_hafizasi", d, "Gösterilen rakamlardan kaç tanesi ÇİFT sayıydı?", str(k),
              nums(rng, k, 0, len(ds)),
              "Rakamlar: %s. Çift olanlar (0, 2, 4, 6, 8) %d tane." % (" ".join(ds), k), media=num_media(rng, ds, d))


def n_greater(rng, d):
    while True:
        ds = digits_for(rng, d)
        th = rng.choice([3, 4, 5, 6])
        k = sum(1 for x in ds if int(x) > th)
        if 1 <= k <= len(ds) - 1:
            break
    return mk(rng, "sayi_hafizasi", d, "Gösterilen rakamlardan kaç tanesi %d'%s büyüktü?" % (th, ABL[th]), str(k),
              nums(rng, k, 0, len(ds)),
              "Rakamlar: %s. %d'%s büyük olanlar %d tane." % (" ".join(ds), th, ABL[th], k), media=num_media(rng, ds, d))


# ------------------------------------------------------------------ CIFT GOREV
def c_count_distinct(rng, d):
    pool = pick_pool(rng)
    n = n_for(rng, d)
    t = rng.choice(pool)
    k = rng.choice([2, 3]) if d <= 3 else rng.choice([2, 3, 4])
    rest = [x for x in pool if x != t]
    others = n - k
    m_o = rng.randint(max(2, others - 2), others)
    base = rng.sample(rest, m_o)
    items = [t] * k + base + [rng.choice(base) for _ in range(others - m_o)]
    rng.shuffle(items)
    m = len(set(items))
    ans = "%d tane, %d farklı" % (k, m)
    ds = ["%d tane, %d farklı" % (a, b) for a, b in
          [(k + 1, m), (k, m + 1), (k - 1, m), (k, m - 1), (m, k), (k + 1, m + 1)] if a >= 1 and b >= 1 and (a, b) != (k, m)]
    return mk(rng, "cift_gorev", d, "Ekranda kaç tane %s vardı ve toplam kaç FARKLI simge vardı?" % t, ans, ds,
              "%s %d kez gösterildi; farklı simge sayısı %d idi." % (t, k, m),
              media=mem(rng, items, sec_for(d, n) + 1, rep=True))


def c_animal_food(rng, d):
    n = n_for(rng, d)
    ka = rng.randint(1, n - 2)
    kb = n - ka
    if d >= 4:
        kc = 1
        kb = max(1, kb - 1)
        n = ka + kb + kc
    else:
        kc = 0
    items = rng.sample(POOLS["hayvan"], ka) + rng.sample(POOLS["yiyecek"], kb) + rng.sample(POOLS["taşıt"], kc)
    rng.shuffle(items)
    ans = "%d hayvan, %d yiyecek" % (ka, kb)
    ds = ["%d hayvan, %d yiyecek" % (a, b) for a, b in
          [(kb, ka), (ka + 1, kb), (ka, kb + 1), (ka - 1, kb), (ka, kb - 1), (ka + 1, kb - 1)]
          if a >= 0 and b >= 0 and (a, b) != (ka, kb)]
    return mk(rng, "cift_gorev", d, "Ekranda kaç hayvan ve kaç yiyecek simgesi vardı?", ans, ds,
              "Hayvanlar %d, yiyecekler %d tane idi." % (ka, kb), media=mem(rng, items, sec_for(d, n) + 1))


def _mixed_digits_emoji(rng, d):
    n = n_for(rng, d)
    kd = rng.randint(2, n - 2)
    digs = rng.sample(DIGITS, kd)
    ems = rng.sample(POOLS[rng.choice(["hayvan", "yiyecek", "eşya"])], n - kd)
    items = digs + ems
    rng.shuffle(items)
    return n, digs, items


def c_digit_count(rng, d):
    n, digs, items = _mixed_digits_emoji(rng, d)
    k = len(digs)
    return mk(rng, "cift_gorev", d, "Ekranda kaç tane RAKAM vardı? (Simgeleri sayma!)", str(k), nums(rng, k, 1, n),
              "Gösterilenlerde %d rakam vardı: %s." % (k, " ".join(sorted(digs))), media=mem(rng, items, sec_for(d, n) + 1))


def c_digit_sum(rng, d):
    n, digs, items = _mixed_digits_emoji(rng, d)
    s = sum(int(x) for x in digs)
    return mk(rng, "cift_gorev", d, "Ekranda gösterilen RAKAMLARIN toplamı kaçtı? (Simgeleri katma!)", str(s),
              nums(rng, s, 1, 40),
              "Rakamlar: %s. Toplam %d." % (" + ".join(digs), s), media=mem(rng, items, sec_for(d, n) + 1))


def c_letter_digit(rng, d):
    n = n_for(rng, d)
    kl = rng.randint(2, n - 2)
    lets = rng.sample(LETTERS, kl)
    digs = rng.sample(DIGITS, n - kl)
    items = lets + digs
    rng.shuffle(items)
    s = sum(int(x) for x in digs)
    ans = "%d harf, toplam %d" % (kl, s)
    ds = ["%d harf, toplam %d" % (a, b) for a, b in
          [(n - kl, s), (kl + 1, s), (kl, s + 1), (kl, s - 1), (kl - 1, s), (kl, s + 2)] if a >= 1 and b >= 1 and (a, b) != (kl, s)]
    return mk(rng, "cift_gorev", d, "Ekranda kaç HARF vardı ve rakamların toplamı kaçtı?", ans, ds,
              "%d harf vardı; rakamlar %s, toplamları %d." % (kl, " + ".join(digs), s),
              media=mem(rng, items, sec_for(d, n) + 1))


# ------------------------------------------------------------------ DIKKAT
def _group(rng, k):
    g = rng.choice(LOOK)
    return rng.sample(g, k)


def grid_params(d):
    return {2: (2, 5), 3: (3, 5), 4: (4, 5), 5: (4, 6)}[d]


def d_count(rng, d):
    r, c = grid_params(d)
    tot = r * c
    types = _group(rng, {2: 3, 3: 4, 4: 5, 5: 5}[d])
    t = types[0]
    k = rng.randint(3, min(7, tot // 2))
    cells = [t] * k + [rng.choice(types[1:]) for _ in range(tot - k)]
    rng.shuffle(cells)
    return mk(rng, "dikkat", d, "Aşağıdaki simgeler arasında kaç tane %s var?" % t, str(k), nums(rng, k, 1, 9),
              "Dikkatle sayınca %s %d tane çıkar." % (t, k), visual=rows(cells, c))


def d_two(rng, d):
    r, c = grid_params(d)
    tot = r * c
    types = _group(rng, 5)
    a, b = types[0], types[1]
    ka, kb = rng.randint(2, 4), rng.randint(2, 4)
    cells = [a] * ka + [b] * kb + [rng.choice(types[2:]) for _ in range(tot - ka - kb)]
    rng.shuffle(cells)
    s = ka + kb
    return mk(rng, "dikkat", d, "%s ve %s simgeleri birlikte toplam kaç tane?" % (a, b), str(s), nums(rng, s, 2, 12),
              "%s %d, %s %d tane; birlikte %d." % (a, ka, b, kb, s), visual=rows(cells, c))


def d_count_cat(rng, d):
    r, c = grid_params(d)
    tot = r * c
    a, b, e = rng.sample(list(POOLS), 3)
    k = rng.randint(3, 7)
    cells = rng.sample(POOLS[a], min(k, len(POOLS[a])))
    k = len(cells)
    rest = tot - k
    cells += [rng.choice(POOLS[b] + POOLS[e]) for _ in range(rest)]
    rng.shuffle(cells)
    return mk(rng, "dikkat", d, "Aşağıda kaç tane %s simgesi var? (Diğerlerini sayma!)" % a, str(k), nums(rng, k, 1, 9),
              "%s türünden %d simge var." % (a, k), visual=rows(cells, c))


def _stroop_rows(rng, L, matches):
    idx = set(rng.sample(range(L), matches))
    out = []
    for i in range(L):
        w, e = rng.choice(COLORS)
        if i in idx:
            out.append((w, e, True))
        else:
            e2 = rng.choice([x for _, x in COLORS if x != e])
            out.append((w, e2, False))
    return out


def d_stroop(rng, d):
    L = {2: 4, 3: 5, 4: 6, 5: 7}[d]
    m = rng.randint(1, L - 1)
    rs = _stroop_rows(rng, L, m)
    visual = "\n".join("%s %s" % (w, e) for w, e, _ in rs)
    if d == 5 and rng.random() < 0.5:
        ans = L - m
        return mk(rng, "dikkat", d, "Kaç satırda yazıdaki renk adı ile simgenin rengi UYUŞMUYOR?", str(ans),
                  nums(rng, ans, 0, L), "Yazı ile simge rengi uyuşmayan %d satır var." % ans, visual=visual)
    return mk(rng, "dikkat", d, "Kaç satırda yazıdaki renk adı ile simgenin rengi UYUŞUYOR?", str(m),
              nums(rng, m, 0, L), "Yazı ile simge rengi uyuşan %d satır var." % m, visual=visual)


def d_stroop_one(rng, d):
    L = {2: 4, 3: 5, 4: 6, 5: 7}[d]
    rs = _stroop_rows(rng, L, 1)
    pos = [i for i, r in enumerate(rs) if r[2]][0] + 1
    visual = "\n".join("%s %s" % (w, e) for w, e, _ in rs)
    return mk(rng, "dikkat", d, "Hangi satırda yazıdaki renk adı ile simgenin rengi UYUŞUYOR?", "%d. satır" % pos,
              ["%s. satır" % x for x in range(1, L + 1) if x != pos], "Sadece %d. satırda yazı ile renk aynı." % pos,
              visual=visual)


def d_repeat(rng, d):
    L = {2: 6, 3: 8, 4: 10, 5: 12}[d]
    kind = rng.choice(["emoji", "harf", "rakam"] if d >= 3 else ["emoji", "rakam", "harf"])
    if kind == "harf":
        pool, word = LETTERS, "harf"
    elif kind == "rakam":
        pool, word = DIGITS, "rakam"
        L = min(L, 9)
    else:
        pool, word = [x for p in POOLS.values() for x in p], "simge"
    base = rng.sample(pool, L - 1)
    dup = rng.choice(base)
    cells = base + [dup]
    rng.shuffle(cells)
    ds = [x for x in base if x != dup]
    return mk(rng, "dikkat", d, "Hangi %s İKİ kez yazılmış?" % word, dup, rng.sample(ds, 3),
              "%s listede iki kez geçiyor, diğerleri bir kez." % dup, visual=rows(cells, 8))


def d_odd_letter(rng, d):
    L = {2: 6, 3: 8, 4: 9, 5: 10}[d]
    a, b = rng.choice(PAIRS)
    if rng.random() < 0.5:
        a, b = b, a
    p = rng.randint(1, L)
    cells = [a] * L
    cells[p - 1] = b
    return mk(rng, "dikkat", d, "Dizide diğerlerinden farklı olan harf/rakam kaçıncı sırada?", "%d. sırada" % p,
              ["%s. sırada" % x for x in nums(rng, p, 1, L)], "Farklı olan %s, %d. sırada." % (b, p), visual=" ".join(cells))


def _min_period(seq):
    n = len(seq)
    for p in range(1, n + 1):
        if all(seq[i] == seq[i % p] for i in range(n)):
            return p
    return n


def _pattern(rng, d):
    p = {2: 2, 3: 3, 4: rng.choice([3, 4]), 5: 4}[d]
    pool = _group(rng, 4) if rng.random() < 0.5 else rng.sample(["🔴", "🔵", "⚫", "⚪", "🔺", "🔻", "⭐", "🌙", "🍎", "🐱", "🔶", "🔷"], 4)
    while True:
        base = [rng.choice(pool[:3]) for _ in range(p)]
        if _min_period(base) == p and len(set(base)) >= 2:
            break
    L = 2 * p + {2: 3, 3: 3, 4: 3, 5: 2}[d]
    pos = rng.randint(2 * p, L - 2)
    seq = [base[i % p] for i in range(L)]
    exp = seq[pos]
    wrong = rng.choice([x for x in pool if x != exp])
    seq[pos] = wrong
    return seq, pos, exp, pool


def d_pattern(rng, d):
    seq, pos, exp, pool = _pattern(rng, d)
    return mk(rng, "dikkat", d, "Desen kaçıncı simgede bozuluyor?", "%d. simgede" % (pos + 1),
              ["%s. simgede" % x for x in nums(rng, pos + 1, 1, len(seq))],
              "Desen tekrar ediyordu; %d. simge desene uymuyor." % (pos + 1), visual=rows(seq, 8))


def d_pattern_exp(rng, d):
    seq, pos, exp, pool = _pattern(rng, d)
    return mk(rng, "dikkat", d, "Bozulan yerde (%d. simge) desene göre hangi simge olmalıydı?" % (pos + 1), exp,
              [x for x in pool if x != exp] + ["🌈", "🍀"], "Desen tekrarına göre %d. yerde %s olmalıydı." % (pos + 1, exp),
              visual=rows(seq, 8))


def d_missing(rng, d):
    nums_l = list(DIGITS)
    rng.shuffle(nums_l)
    if d == 5:
        miss = sorted(rng.sample(DIGITS, 2))
        shown = [x for x in nums_l if x not in miss]
        ans = pair_join(*miss)
        seen = {frozenset(miss)}
        ds = []
        while len(ds) < 3:
            a = rng.choice(DIGITS)
            b = rng.choice(DIGITS)
            if a == b or frozenset((a, b)) in seen:
                continue
            if a in miss and b in miss:
                continue
            seen.add(frozenset((a, b)))
            ds.append(pair_join(*sorted((a, b))))
        return mk(rng, "dikkat", d, "1'den 9'a kadar rakamlardan hangi İKİ tanesi listede YOK?", ans, ds,
                  "Listede %s yok." % ans.replace(" ve ", " ile "), visual=rows(shown, 4))
    miss = rng.choice(DIGITS)
    shown = [x for x in nums_l if x != miss]
    ds = rng.sample([x for x in DIGITS if x != miss], 3)
    return mk(rng, "dikkat", d, "1'den 9'a kadar rakamlardan hangisi listede YOK?", miss, ds,
              "1-9 arasında %s eksik." % miss, visual=rows(shown, 4))


def d_odd_emoji(rng, d):
    L = {2: 6, 3: 8, 4: 10, 5: 12}[d]
    g = rng.choice(LOOK)
    base, odd = rng.sample(g, 2)
    p = rng.randrange(L)
    cells = [base] * L
    cells[p] = odd
    ds = [base] + rng.sample([x for x in g if x not in (base, odd)], 3)
    return mk(rng, "dikkat", d, "Hangi simge diğerlerinden FARKLI?", odd, ds,
              "Hepsi %s iken tek %s farklıydı." % (base, odd), visual=rows(cells, 6))


def d_most(rng, d):
    L = {2: 8, 3: 10, 4: 12, 5: 14}[d]
    g = rng.choice(LOOK)
    k = {2: 3, 3: 3, 4: 4, 5: 4}[d]
    types = rng.sample(g, k)
    while True:
        cnt = [1] * k
        for _ in range(L - k):
            cnt[rng.randrange(k)] += 1
        s = sorted(cnt, reverse=True)
        if s[0] > s[1] and s[-1] >= 1:
            break
    cells = []
    for t, c in zip(types, cnt):
        cells += [t] * c
    rng.shuffle(cells)
    ans = types[cnt.index(max(cnt))]
    ds = [t for t in types if t != ans] + [t for t in g if t not in types]
    return mk(rng, "dikkat", d, "En ÇOK hangi simge var?", ans, ds,
              "Sayınca %s en çok çıkıyor (%d tane)." % (ans, max(cnt)), visual=rows(cells, 7))


KINDS = {
    "gorsel_hafiza": [g_present, g_absent, g_count, g_absent2, g_twice, g_category, g_distinct],
    "sirali_hafiza": [s_nth, s_before, s_order, s_after, s_reverse, s_second_last, s_position, s_firstlast],
    "sayi_hafizasi": [n_first, n_sum, n_max, n_read, n_last, n_reversed, n_even, n_second, n_min, n_greater],
    "dikkat": [d_count, d_two, d_stroop, d_repeat, d_odd_letter, d_pattern, d_missing, d_odd_emoji, d_most,
               d_count_cat, d_pattern_exp, d_stroop_one],
    "cift_gorev": [c_count_distinct, c_animal_food, c_digit_count, c_digit_sum, c_letter_digit],
}
QUOTA = [("gorsel_hafiza", 40), ("sirali_hafiza", 40), ("sayi_hafizasi", 25), ("dikkat", 50), ("cift_gorev", 20)]


def generate(rng):
    _REPEAT.clear()
    diffs = [2] * 26 + [3] * 52 + [4] * 61 + [5] * 36
    rng.shuffle(diffs)
    out, seen = [], set()
    di = 0
    for sub, quota in QUOTA:
        kinds = KINDS[sub]
        for i in range(quota):
            d = diffs[di]
            di += 1
            fn = kinds[i % len(kinds)]
            for _ in range(80):
                q = fn(rng, d)
                key = (q["text"], q["visual"], json.dumps(q["media"], sort_keys=True, ensure_ascii=False))
                if key not in seen:
                    seen.add(key)
                    out.append(q)
                    break
            else:
                raise RuntimeError("tekil soru uretilemedi: %s" % fn.__name__)
    return out


if __name__ == "__main__":
    from collections import Counter
    qs = generate(random.Random(2024))
    qs2 = generate(random.Random(2024))
    print("adet:", len(qs))
    print("zorluk:", sorted(Counter(q["difficulty"] for q in qs).items()))
    print("alt beceri:", sorted(Counter(q["subskill"] for q in qs).items()))
    keys = [(q["text"], q["visual"], json.dumps(q["media"], sort_keys=True, ensure_ascii=False)) for q in qs]
    print("tekrar (text,visual,media):", len(keys) - len(set(keys)))
    bad = 0
    for q in qs:
        o = q["options"]
        if q["correct"] not in o or o.count(q["correct"]) != 1 or len(set(o)) != len(o) or len(o) != 4:
            bad += 1
            print("HATA secenek:", q)
        if not (2 <= q["difficulty"] <= 5) or q["qtype"] != "mcq":
            bad += 1
        if q["subskill"] in ("gorsel_hafiza", "sirali_hafiza", "sayi_hafizasi", "cift_gorev") and "memory" not in q["media"]:
            bad += 1
            print("HATA media:", q)
        if q["subskill"] == "dikkat" and (q["media"] or not q["visual"]):
            bad += 1
            print("HATA dikkat:", q)
        if "memory" in q["media"]:
            its = q["media"]["memory"]["items"].split(" ")
            if len(set(its)) != len(its) and q["media"]["memory"]["items"] not in _REPEAT:
                bad += 1
                print("HATA jeton tekrar:", q)
            if q["subskill"] == "sirali_hafiza" and len(set(its)) != len(its):
                bad += 1
    print("hatali:", bad)
    print("deterministik:", qs == qs2)
    print("tekrarli jetonlu hafiza sorusu:", sum(1 for q in qs if "memory" in q["media"] and
          len(set(q["media"]["memory"]["items"].split(" "))) != len(q["media"]["memory"]["items"].split(" "))))
    print("hafiza uzunlugu / zorluk:", sorted(Counter((q["difficulty"], len(q["media"]["memory"]["items"].split(" ")))
          for q in qs if "memory" in q["media"]).items()))
    for sub in ("gorsel_hafiza", "sirali_hafiza", "sayi_hafizasi", "dikkat", "cift_gorev"):
        q = next(x for x in qs if x["subskill"] == sub and x["difficulty"] >= 4)
        print("-", q["subskill"], q["difficulty"], q["text"], repr(q["visual"]), q["media"], q["options"], q["correct"])
