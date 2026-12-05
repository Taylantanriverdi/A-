# -*- coding: utf-8 -*-
"""Toprak Bilim Kaşifi - özgün soru havuzu (V1).

Tüm sorular bu proje için özgün olarak hazırlanmıştır; resmî BİLSEM sınav
sorularının kopyası veya taklidi değildir. Havuz deterministiktir: her
çalıştırmada aynı ID'ler aynı sorulara karşılık gelir (yeni sorular sona eklenir).

Soru alanları: id, category, subskill, grade, difficulty, text, visual, media,
options, correct, explanation, qtype, world
"""
import random

R = random.Random(20260601)
QUESTIONS = []
_counters = {}

PREFIX = {"mantik_oruntu": "MO", "gorsel_algi": "GA", "hafiza_dikkat": "HD",
          "problem_cozme": "PC", "muzik_ritim": "MR", "isitsel_hafiza": "IH"}
WORLD = {"mantik_oruntu": "zeka", "gorsel_algi": "zeka", "hafiza_dikkat": "hafiza",
         "problem_cozme": "kesif", "muzik_ritim": "muzik", "isitsel_hafiza": "muzik"}

TR_NOTE = {"C": "Do", "D": "Re", "E": "Mi", "F": "Fa", "G": "Sol", "A": "La", "B": "Si"}
WHITE = ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"]


def tr(note):
    return TR_NOTE[note[0]] + ("" if note[1:] in ("4",) else (" (tiz)" if note[1:] == "5" else " (kalın)"))


def add(cat, sub, diff, text, options, correct, expl, qtype="mcq",
        visual=None, media=None, shuffle=True):
    n = _counters.get(cat, 0) + 1
    _counters[cat] = n
    opts = list(options)
    if qtype in ("mcq",):
        assert correct in opts, (cat, n, correct, opts)
        assert len(set(opts)) == len(opts), (cat, n, opts)
        if shuffle:
            R.shuffle(opts)
    QUESTIONS.append(dict(
        id="%s-%03d" % (PREFIX[cat], n), category=cat, subskill=sub, grade=2,
        difficulty=diff, text=text, visual=visual, media=media or {},
        options=opts, correct=correct, explanation=expl, qtype=qtype,
        world=WORLD[cat]))


def gen(n):
    """Sayıya Türkçe tamlayan (-in) eki ekler: 8'in, 16'nın, 24'ün."""
    suf = {0: "'ın", 1: "'in", 2: "'nin", 3: "'ün", 4: "'ün", 5: "'in", 6: "'nın", 7: "'nin", 8: "'in", 9: "'un"}
    return "%d%s" % (n, suf[n % 10])


def distract(ans, cands, k=3):
    out = []
    for c in cands:
        if c != ans and c not in out and c >= 0:
            out.append(c)
        if len(out) == k:
            break
    return out


# ======================================================= MANTIK VE ÖRÜNTÜ
def numeric_questions():
    # sabit artış / azalış
    for start, step in [(2, 2), (5, 5), (10, 10), (1, 3), (3, 3), (4, 4), (20, -2), (50, -5), (100, -10)]:
        seq = [start + step * i for i in range(5)]
        ans = start + step * 5
        d = distract(ans, [ans + 1, ans - 1, ans + step, ans - step, ans + 2, ans + 10])
        txt = "Sayı örüntüsünde soru işaretinin yerine hangi sayı gelmelidir?"
        word = "artıyor" if step > 0 else "azalıyor"
        add("mantik_oruntu", "sayisal_oruntu", 1, txt, [str(ans)] + [str(x) for x in d], str(ans),
            "Her sayı bir öncekinden %d %s. %d %s %d = %d." % (abs(step), word, seq[-1], "+" if step > 0 else "-", abs(step), ans),
            visual=", ".join(map(str, seq)) + ", ?")
    # iki adımlı değişen artış
    for start, a, b in [(1, 1, 2), (2, 1, 3), (0, 2, 1), (5, 2, 3)]:
        seq = [start]
        for i in range(5):
            seq.append(seq[-1] + (a if i % 2 == 0 else b))
        shown, ans = seq[:5], seq[5]
        d = distract(ans, [ans + 1, ans - 1, ans + 2, ans - 2, ans + 3])
        add("mantik_oruntu", "sayisal_oruntu", 2, "Örüntüde sıradaki sayı hangisidir?",
            [str(ans)] + [str(x) for x in d], str(ans),
            "Sayılar sırayla +%d, +%d, +%d, +%d diye gidiyor. Sıradaki artış +%d olduğu için %d + %d = %d." % (a, b, a, b, a, shown[-1], a, ans),
            visual=", ".join(map(str, shown)) + ", ?")
    # katlanma
    for start in [1, 2, 3]:
        seq = [start * 2 ** i for i in range(4)]
        ans = start * 2 ** 4
        d = distract(ans, [ans - 2, ans + 2, seq[-1] + 4, ans + 4, ans - 4])
        add("mantik_oruntu", "sayisal_oruntu", 3, "Her sayı bir öncekiyle ilişkili. Soru işareti kaçtır?",
            [str(ans)] + [str(x) for x in d], str(ans),
            "Her sayı bir öncekinin 2 katı. %s 2 katı %d eder." % (gen(seq[-1]), ans),
            visual=", ".join(map(str, seq)) + ", ?")
    # toplayarak giden dizi
    add("mantik_oruntu", "sayisal_oruntu", 3, "Her sayı kendinden önceki iki sayının toplamıdır. Soru işareti kaçtır?",
        ["13", "11", "12", "14"], "13", "5 + 8 = 13. Her sayı, kendinden önceki iki sayının toplamı.", visual="1, 2, 3, 5, 8, ?")
    add("mantik_oruntu", "sayisal_oruntu", 3, "Örüntüde sıradaki sayı kaçtır?",
        ["16", "15", "14", "17"], "16", "Artışlar 1, 2, 3, 4, 5 diye büyüyor. 11 + 5 = 16.", visual="1, 2, 4, 7, 11, ?")
    add("mantik_oruntu", "sayisal_oruntu", 3, "Dikkatli bak: iki örüntü iç içe. Soru işareti kaçtır?",
        ["30", "4", "40", "20"], "30", "Tek sıradakiler 1, 2, 3 diye; çift sıradakiler 10, 20, 30 diye gidiyor. Sıradaki 30.", visual="1, 10, 2, 20, 3, ?")


def shape_patterns():
    pairs = [("🔴", "🔵"), ("🐱", "🐶"), ("🌞", "🌙"), ("🍎", "🍌"), ("⭐", "❤️"), ("🟩", "🟨")]
    pool = ["🔴", "🔵", "🟢", "🟡", "🟣", "🟠"]
    def opts(ans, extras):
        o = [ans] + [e for e in extras if e != ans][:3]
        return o
    # ABAB
    for a, b in pairs[:2]:
        add("mantik_oruntu", "sekil_oruntusu", 1, "Hangi şekil soru işaretinin yerine gelir?",
            opts(b, [a, "🍀", "🚗"]), b, "Örüntü %s %s diye tekrar ediyor; en sondaki %s işaretinin ardından %s gelir." % (a, b, a, b),
            visual=" ".join([a, b, a, b, a, "❓"]))
    # AAB
    for a, b in pairs[2:4]:
        add("mantik_oruntu", "sekil_oruntusu", 1, "Hangi şekil soru işaretinin yerine gelir?",
            opts(b, [a, "🍀", "🚗"]), b, "Örüntü iki %s, bir %s diye tekrar ediyor. Şimdi sıra %s'de." % (a, b, b),
            visual=" ".join([a, a, b, a, a, "❓"]))
    # ABC
    for tri in [("🔴", "🔵", "🟢"), ("🐱", "🐶", "🐰")]:
        a, b, c = tri
        add("mantik_oruntu", "sekil_oruntusu", 2, "Hangi şekil soru işaretinin yerine gelir?",
            opts(c, [a, b, "🚗"]), c, "Üçlü grup %s %s %s sürekli tekrar ediyor; %s ve %s'den sonra %s gelir." % (a, b, c, a, b, c),
            visual=" ".join([a, b, c, a, b, "❓"]))
    # AABB ve ABB
    a, b = pairs[4]
    add("mantik_oruntu", "sekil_oruntusu", 2, "Hangi şekil soru işaretinin yerine gelir?",
        opts(a, [b, "🍀", "🚗"]), a, "İkişerli tekrar ediyor: %s%s %s%s %s%s... Şimdi yeni bir %s grubu başlıyor." % (a, a, b, b, a, a, a),
        visual=" ".join([a, a, b, b, a, "❓"]))
    a, b = pairs[5]
    add("mantik_oruntu", "sekil_oruntusu", 2, "Hangi şekil soru işaretinin yerine gelir?",
        opts(b, [a, "🍀", "🚗"]), b, "Örüntü bir %s ve iki %s diye tekrar ediyor." % (a, b),
        visual=" ".join([a, b, b, a, b, "❓"]))
    # büyüyen örüntü
    for n0, step in [(1, 1), (2, 2), (1, 2)]:
        rows = [n0 + step * i for i in range(3)]
        ans = n0 + step * 3
        visual = "\n".join("⭐" * r for r in rows) + "\n❓"
        add("mantik_oruntu", "sekil_oruntusu", 2, "Soru işaretinin yerinde kaç yıldız olmalı?",
            ["%d yıldız" % ans] + ["%d yıldız" % x for x in distract(ans, [ans - 1, ans + 1, ans + 2, ans - 2])],
            "%d yıldız" % ans, "Her satırda %d yıldız artıyor. %d + %d = %d yıldız." % (step, rows[-1], step, ans), visual=visual)


def logic_questions():
    add("mantik_oruntu", "mantiksal_siralama", 2, "Ali, Ece'den uzundur. Ece, Can'dan uzundur. En kısa boylu kim?",
        ["Can", "Ali", "Ece", "Hepsi aynı"], "Can", "Boy sırası: Ali > Ece > Can. En kısa olan Can'dır.")
    add("mantik_oruntu", "mantiksal_siralama", 2, "Mavi kutu kırmızı kutudan ağır. Yeşil kutu mavi kutudan ağır. En hafif kutu hangisidir?",
        ["Kırmızı", "Mavi", "Yeşil", "Bilinmez"], "Kırmızı", "Ağırlık sırası: Yeşil > Mavi > Kırmızı. En hafif kırmızı kutudur.")
    add("mantik_oruntu", "mantiksal_siralama", 2, "Ayşe, Beren'in önünde sırada. Beren de Cem'in önünde. Sırada en arkada kim var?",
        ["Cem", "Ayşe", "Beren", "Bilinmez"], "Cem", "Sıra: Ayşe, Beren, Cem. En arkada Cem var.")
    add("mantik_oruntu", "analoji", 1, "Kuş uçar. Balık ne yapar?", ["Yüzer", "Koşar", "Uçar", "Öter"], "Yüzer",
        "Kuş havada uçar, balık suda yüzer.")
    add("mantik_oruntu", "analoji", 1, "Gündüz ile gece birbirinin zıttıdır. Sıcak kelimesinin zıttı nedir?",
        ["Soğuk", "Ilık", "Güneş", "Yaz"], "Soğuk", "Sıcağın zıttı soğuktur.")
    add("mantik_oruntu", "analoji", 2, "Arı bal yapar. İnek ne verir?", ["Süt", "Ot", "Ahır", "Çan"], "Süt",
        "Arı bal yapar, inek de süt verir.")
    add("mantik_oruntu", "farkli_olani_bul", 1, "Hangisi diğerlerinden farklıdır? Elma, armut, havuç, muz",
        ["Havuç", "Elma", "Armut", "Muz"], "Havuç", "Elma, armut ve muz meyvedir. Havuç ise bir sebzedir.")
    add("mantik_oruntu", "farkli_olani_bul", 1, "Hangisi diğerlerinden farklıdır? Kedi, köpek, kuş, inek",
        ["Kuş", "Kedi", "Köpek", "İnek"], "Kuş", "Kedi, köpek ve inek dört ayaklıdır. Kuş iki ayaklıdır ve kanatları vardır.")
    add("mantik_oruntu", "farkli_olani_bul", 1, "Hangisi diğerlerinden farklıdır? Masa, sandalye, dolap, yağmur",
        ["Yağmur", "Masa", "Sandalye", "Dolap"], "Yağmur", "Masa, sandalye ve dolap eşyadır. Yağmur ise bir hava olayıdır.")
    add("mantik_oruntu", "farkli_olani_bul", 1, "Hangisi diğerlerinden farklıdır? Pazartesi, Salı, Mart, Cuma",
        ["Mart", "Salı", "Cuma", "Pazartesi"], "Mart", "Diğerleri haftanın günü; Mart ise yılın aylarından biri.")
    add("mantik_oruntu", "farkli_olani_bul", 1, "Hangi şeklin hiç köşesi yoktur?",
        ["Daire", "Üçgen", "Kare", "Dikdörtgen"], "Daire", "Üçgenin 3, karenin ve dikdörtgenin 4 köşesi vardır. Dairenin köşesi yoktur.")
    add("mantik_oruntu", "sayisal_mantik", 2, "5'ten büyük, 8'den küçük ve çift olan sayı hangisidir?",
        ["6", "5", "7", "9"], "6", "5'ten büyük ve 8'den küçük sayılar 6 ve 7'dir. Bunlardan çift olan 6'dır.")
    add("mantik_oruntu", "sayisal_mantik", 2, "Tüm kuşların kanadı vardır. Serçe bir kuştur. Bu durumda doğru olan hangisidir?",
        ["Serçenin kanadı vardır", "Serçenin dört ayağı vardır", "Serçe balıktır", "Serçe yüzer"], "Serçenin kanadı vardır",
        "Tüm kuşların kanadı varsa, bir kuş olan serçenin de kanadı vardır.")


# ======================================================= GÖRSEL ALGI
def visual_questions():
    # farklı olanı bul (satır)
    sets = [("🐱", "🐶"), ("🔺", "🔻"), ("🌞", "🌙"), ("⬆️", "⬇️"), ("🍎", "🍇"), ("🔵", "🟣")]
    for i, (base, odd) in enumerate(sets):
        pos = [3, 5, 2, 4, 1, 6][i]
        row = [base] * 6
        row[pos - 1] = odd
        wrong = [p for p in range(1, 7) if p != pos]
        R.shuffle(wrong)
        opts = ["%d. sıra" % pos] + ["%d. sıra" % p for p in wrong[:3]]
        add("gorsel_algi", "farkli_olani_bul", 1 if i < 3 else 2, "Soldan başlayarak say. Farklı olan kaçıncı sırada?",
            opts, "%d. sıra" % pos, "Satırdaki simgelerin hepsi %s, yalnızca %d. sıradaki %s." % (base, pos, odd), visual=" ".join(row))
    # sayma
    counts = [("🍎", ["🍎", "🍌", "🍎", "🍇", "🍎", "🍌"], 1), ("🐟", ["🐟", "🐟", "🐙", "🐟", "🐙", "🐟", "🐟"], 2),
              ("⭐", ["⭐", "🌙", "⭐", "⭐", "🌙", "🌙", "⭐", "⭐"], 2), ("🔴", ["🔴", "🔵", "🔴", "🔵", "🔴", "🔴", "🔵", "🔴", "🔵"], 3),
              ("🚗", ["🚗", "🚌", "🚗", "🚲", "🚗", "🚌", "🚲", "🚗", "🚗", "🚌"], 3)]
    for target, items, diff in counts:
        n = items.count(target)
        add("gorsel_algi", "dikkatli_sayma", diff, "Aşağıda kaç tane %s var?" % target,
            ["%d" % n] + ["%d" % x for x in distract(n, [n + 1, n - 1, n + 2, n - 2])], "%d" % n,
            "Her %s'i birer birer sayınca toplam %d tane buluruz." % (target, n), visual=" ".join(items))
    # yön ve dönme
    dirs = ["⬆️", "➡️", "⬇️", "⬅️"]
    rots = [(0, "saat yönünde çeyrek tur (sağa dönmek)", 1), (3, "saat yönünün tersine çeyrek tur (sola dönmek)", 1),
            (2, "yarım tur (arkanı dönmek)", 2)]
    cases = [(0, 0), (1, 1), (2, 2), (3, 0), (0, 1), (2, 1)]
    for k, (di, ri) in enumerate(cases):
        step = [1, 3, 2][ri]
        ans = dirs[(di + step) % 4]
        d = [x for x in dirs if x != ans]
        add("gorsel_algi", "uzamsal_dusunme", rots[ri][2] + (1 if k >= 4 else 0),
            "%s oku %s yaparsa hangi yöne bakar?" % (dirs[di], rots[ri][1]),
            [ans] + d, ans, "Ok yön değiştirirken saat yönünde sıra: ⬆️ → ➡️ → ⬇️ → ⬅️. Doğru cevap %s." % ans, visual=dirs[di])
    # sıra / konum
    seqs = [["🟥", "🟦", "🟩", "🟨", "🟪"], ["🍎", "🍌", "🍇", "🍓", "🍊"], ["🐱", "🐶", "🐰", "🐸", "🐼"], ["🚗", "🚌", "🚲", "🚂", "✈️"]]
    names = {1: "1.", 2: "2.", 3: "3.", 4: "4.", 5: "5."}
    qs = [(0, "soldan", 3), (1, "sağdan", 2), (2, "soldan", 5), (3, "sağdan", 4)]
    for si, side, n in qs:
        s = seqs[si]
        ans = s[n - 1] if side == "soldan" else s[len(s) - n]
        add("gorsel_algi", "sira_konum", 1 if n <= 3 else 2, "%s sayınca %d. sıradaki hangisidir?" % (side.capitalize(), n),
            [ans] + [x for x in s if x != ans][:3], ans, "%s başlayıp %d'e kadar sayarsak %s'e ulaşırız." % (side.capitalize(), n, ans), visual=" ".join(s))
    # ızgara
    add("gorsel_algi", "uzamsal_dusunme", 1, "🍌 hangi köşede?", ["Sağ alt", "Sol üst", "Sağ üst", "Sol alt"], "Sağ alt",
        "Üstte 🍎 solda, altta 🍌 sağda. Yani 🍌 sağ alt köşede.", visual="🍎⬜\n⬜🍌")
    add("gorsel_algi", "uzamsal_dusunme", 1, "⭐ hangi köşede?", ["Sol alt", "Sol üst", "Sağ üst", "Sağ alt"], "Sol alt",
        "⭐ alt satırın solunda; yani sol alt köşede.", visual="🌙⬜\n⭐⬜")
    add("gorsel_algi", "uzamsal_dusunme", 2, "Kırmızı, mavinin solunda. Yeşil, mavinin sağında. Ortadaki hangisi?",
        ["Mavi", "Kırmızı", "Yeşil", "Sarı"], "Mavi", "Soldan sağa sıralama: kırmızı, mavi, yeşil. Ortada mavi var.", visual="🟥 🟦 🟩")
    # parça-bütün
    add("gorsel_algi", "parca_butun", 1, "İki yarım daireyi birleştirirsek hangi şekil olur?", ["Daire", "Üçgen", "Kare", "Yıldız"], "Daire",
        "İki yarım daire tam bir daire yapar.")
    add("gorsel_algi", "parca_butun", 2, "Bir kareyi köşeden köşeye keserek ikiye ayırırsak hangi şekiller çıkar?",
        ["İki üçgen", "İki daire", "İki kare", "Dört çizgi"], "İki üçgen", "Karenin köşegeni onu iki eş üçgene böler.")
    add("gorsel_algi", "parca_butun", 2, "Bir kareyi köşeden köşeye kesip iki aynı üçgen yaptık. Bu üçgenleri uzun kenarlarından birleştirirsek hangi şekil oluşur?",
        ["Kare", "Daire", "Yıldız", "Kalp"], "Kare", "İki eş dik üçgen uzun kenarlarından birleşince kare olabilir.")
    add("gorsel_algi", "parca_butun", 1, "Bir pizzayı 4 eşit parçaya böldük. 1 parçayı yedik. Kaç parça kaldı?",
        ["3", "4", "2", "1"], "3", "4 parçadan 1'ini yersek 4 − 1 = 3 parça kalır.", visual="🍕")
    add("gorsel_algi", "parca_butun", 3, "Bir kare kâğıdı ortadan iki kere katlayıp açarsak kaç eşit parça (küçük kare) görürüz?",
        ["4", "2", "3", "8"], "4", "Her katlama parçaları 2'ye böler: önce 2, sonra 4 parça olur.")
    add("gorsel_algi", "ayna", 2, "➡️ okunun ayna görüntüsü (sağ-sol çevrilmiş hali) hangisidir?", ["⬅️", "➡️", "⬆️", "⬇️"], "⬅️",
        "Ayna soldan sağa çevirir; sağa bakan ok sola bakıyor gibi görünür.", visual="➡️ | ?")


# ======================================================= HAFIZA VE DİKKAT
POOLS = {
    "meyve": ["🍎", "🍌", "🍇", "🍓", "🍊", "🍉", "🍒", "🍍"],
    "hayvan": ["🐱", "🐶", "🐰", "🐸", "🐼", "🦁", "🐵", "🐧"],
    "tasit": ["🚗", "🚌", "🚲", "🚂", "✈️", "🚀", "⛵", "🚁"],
    "uzay": ["🌙", "⭐", "🌕", "☀️", "🌍", "🚀", "☄️", "👽"],
    "nesne": ["⚽", "🎈", "🎁", "📚", "🔑", "🎨", "🎸", "🧸"],
}


def memory_questions():
    kinds = ["present", "absent", "first", "last", "count", "present", "absent", "second", "first", "present", "last", "absent", "count", "second"]
    pool_names = list(POOLS)
    for i, kind in enumerate(kinds):
        pool = POOLS[pool_names[i % len(pool_names)]]
        n = 3 if i < 4 else (4 if i < 10 else 5)
        diff = 1 if n == 3 else (2 if n == 4 else 3)
        if kind == "count":
            base = R.sample(pool, 3)
            items = [base[0], base[1], base[0], base[2], base[0]][:4 if diff < 3 else 5]
            target = base[0]
            cnt = items.count(target)
            media = {"memory": {"items": " ".join(items), "seconds": 5 + diff}}
            add("hafiza_dikkat", "gorsel_hafiza", diff, "Ekranda kaç tane %s vardı?" % target,
                ["%d" % cnt] + ["%d" % x for x in distract(cnt, [cnt + 1, cnt - 1, cnt + 2, 1, 4])], "%d" % cnt,
                "Gösterilen sırada %s toplam %d kez vardı." % (target, cnt), media=media)
            continue
        items = R.sample(pool, n)
        others = [x for x in pool if x not in items]
        media = {"memory": {"items": " ".join(items), "seconds": 3 + n}}
        if kind == "present":
            ans = R.choice(items)
            opts = [ans] + R.sample(others, 3)
            add("hafiza_dikkat", "gorsel_hafiza", diff, "Hangisi ekranda vardı?", opts, ans, "Gösterilen simgelerden biri %s idi." % ans, media=media)
        elif kind == "absent":
            ans = R.choice(others)
            opts = [ans] + R.sample(items, 3 if n >= 3 else n)
            add("hafiza_dikkat", "gorsel_hafiza", diff, "Hangisi ekranda YOKTU?", opts, ans, "Ekranda %s yoktu; diğerlerinin hepsi gösterilmişti." % ans, media=media)
        elif kind == "first":
            ans = items[0]
            opts = [ans] + R.sample(items[1:] + others, 3)
            add("hafiza_dikkat", "sirali_hafiza", diff, "En başta hangisi gösterildi?", opts, ans, "İlk gösterilen %s idi." % ans, media=media)
        elif kind == "last":
            ans = items[-1]
            opts = [ans] + R.sample(items[:-1] + others, 3)
            add("hafiza_dikkat", "sirali_hafiza", diff, "En sonda hangisi gösterildi?", opts, ans, "Son gösterilen %s idi." % ans, media=media)
        elif kind == "second":
            ans = items[1]
            opts = [ans] + R.sample([x for x in items if x != ans] + others, 3)
            add("hafiza_dikkat", "sirali_hafiza", diff, "İkinci sırada hangisi gösterildi?", opts, ans, "Soldan ikinci gösterilen %s idi." % ans, media=media)


def attention_questions():
    add("hafiza_dikkat", "dikkat", 1, "Hangi sayı iki kez yazılmış?", ["7", "3", "5", "2"], "7", "7 sayısı listede iki kere geçiyor.", visual="3  7  5  7  2")
    add("hafiza_dikkat", "dikkat", 1, "Hangi sayı iki kez yazılmış?", ["4", "9", "1", "6"], "4", "4 sayısı iki kez yazılmış.", visual="9  4  1  4  6")
    add("hafiza_dikkat", "dikkat", 2, "Sadece 🔴 renkli topları say. Kaç tane?", ["4", "3", "5", "6"], "4", "Kırmızı toplar: 4 tane. Mavi ve sarı toplar sayılmaz.",
        visual="🔴🔵🔴🟡🔴🔵🟡🔴")
    add("hafiza_dikkat", "dikkat", 2, "Kaç tane 🌙 var? (⭐'ları sayma!)", ["3", "2", "4", "5"], "3", "Ay işaretleri: 3 tane.",
        visual="⭐🌙⭐⭐🌙⭐🌙⭐")
    add("hafiza_dikkat", "dikkat", 2, "Hangi harf bu listede iki kez yazılmış?", ["M", "A", "K", "S"], "M", "M harfi iki kez geçiyor.", visual="A  M  K  S  M")
    add("hafiza_dikkat", "dikkat", 3, "Satırda hangi hayvan YOK?", ["🐼", "🐱", "🐰", "🐸"], "🐼", "Listede 🐱 🐶 🐰 🐸 var; 🐼 yok.",
        visual="🐸 🐰 🐶 🐱")
    add("hafiza_dikkat", "dikkat", 3, "Satırda yan yana iki aynı simge hangisidir?", ["🔵🔵", "🔴🔴", "🟢🟢", "🟡🟡"], "🔵🔵",
        "Yan yana duran iki mavi daire var.", visual="🔴 🔵 🔵 🟢 🔴 🟡")


# ======================================================= PROBLEM ÇÖZME
def problem_questions():
    P = lambda *a, **k: add("problem_cozme", *a, **k)
    P("toplama_cikarma", 1, "Ayşe'nin 5 elması var. Annesi 4 elma daha verdi. Ayşe'nin kaç elması oldu?", ["9", "8", "10", "1"], "9", "5 + 4 = 9 elma.")
    P("toplama_cikarma", 1, "Can'ın 12 bilyesi vardı. 5 tanesini arkadaşına verdi. Kaç bilyesi kaldı?", ["7", "6", "8", "17"], "7", "12 − 5 = 7 bilye kaldı.")
    P("carpma_hazirlik", 1, "Bir kutuda 4 kalem var. 3 kutuda kaç kalem olur?", ["12", "7", "9", "16"], "12", "4 + 4 + 4 = 12 kalem.")
    P("paylasim", 1, "12 şekeri 3 arkadaşa eşit paylaştırırsan her biri kaç şeker alır?", ["4", "3", "6", "9"], "4", "12 şekeri 3 kişiye dağıtınca herkese 4 şeker düşer: 4 + 4 + 4 = 12.")
    P("kombinasyon", 3, "2 farklı tişörtün ve 3 farklı pantolonun var. Kaç farklı kombin yapabilirsin?", ["6", "5", "3", "2"], "6",
      "Her tişörtü 3 pantolonla giyebilirsin: 3 + 3 = 6 kombin.")
    P("bilinmeyen", 2, "Bir sayıya 6 ekleyince 15 oluyor. Bu sayı kaçtır?", ["9", "21", "8", "10"], "9", "15'ten 6 çıkarırsak sayıyı buluruz: 15 − 6 = 9.")
    P("bilinmeyen", 2, "Bir sayının iki katı 14'tür. Bu sayı kaçtır?", ["7", "28", "6", "12"], "7", "7 + 7 = 14 olduğu için sayı 7'dir.")
    P("zaman", 1, "Saat 3'ü gösteriyor. 2 saat sonra saat kaç olur?", ["5", "6", "4", "1"], "5", "3 + 2 = 5. Saat 5 olur.")
    P("zaman", 1, "Bugün Pazartesi. 3 gün sonra hangi gün olur?", ["Perşembe", "Çarşamba", "Cuma", "Salı"], "Perşembe", "Salı, Çarşamba, Perşembe diye sayarsak 3 gün sonra Perşembe olur.")
    P("para", 2, "5 TL'm var. 2 TL'lik sakız ve 1 TL'lik bonibon aldım. Kaç TL'm kaldı?", ["2", "3", "1", "4"], "2", "2 + 1 = 3 TL harcadım. 5 − 3 = 2 TL kaldı.")
    P("denge", 2, "1 elma 2 kirazı dengeler. 3 elma kaç kirazı dengeler?", ["6", "5", "3", "8"], "6", "Her elma 2 kiraz ediyor: 2 + 2 + 2 = 6 kiraz.")
    P("toplama_cikarma", 1, "Bir kutuda 10 top var. 4 tanesi kırmızı, geri kalanı mavi. Kaç top mavi?", ["6", "4", "14", "5"], "6", "10 − 4 = 6 mavi top.")
    P("farkli_yollar", 2, "Aşağıdakilerden hangisinin sonucu 10 ETMEZ?", ["5 + 4", "6 + 4", "7 + 3", "8 + 2"], "5 + 4", "5 + 4 = 9'dur. Diğerlerinin hepsi 10 eder.")
    P("farkli_yollar", 2, "Hangi toplamın sonucu en büyüktür?", ["5 + 8", "3 + 9", "4 + 7", "6 + 5"], "5 + 8", "Sonuçlar: 13, 12, 11, 11. En büyük 5 + 8 = 13.")
    P("yas", 2, "Ali, Ece'den 3 yaş büyüktür. Ece 6 yaşındadır. Ali kaç yaşındadır?", ["9", "3", "10", "8"], "9", "6 + 3 = 9 yaşında.")
    P("coklu_adim", 2, "Bahçede 8 kuş vardı. 3'ü uçup gitti, sonra 2 yeni kuş geldi. Şimdi kaç kuş var?", ["7", "6", "13", "9"], "7", "8 − 3 = 5, sonra 5 + 2 = 7 kuş.")
    P("paylasim", 2, "Bir kitap 20 sayfa. Her gün 5 sayfa okursan kitabı kaç günde bitirirsin?", ["4", "5", "15", "3"], "4", "5 + 5 + 5 + 5 = 20 olduğu için 4 günde biter.")
    P("carpma_hazirlik", 1, "Dolapta 6 çift ayakkabı var. Toplam kaç ayakkabı vardır?", ["12", "6", "8", "10"], "12", "Her çiftte 2 ayakkabı var: 6 çift için 12 ayakkabı.")
    P("carpma_hazirlik", 2, "Bir örümceğin 8 bacağı var. 2 örümceğin toplam kaç bacağı vardır?", ["16", "10", "8", "18"], "16", "8 + 8 = 16 bacak.")
    P("bilinmeyen", 3, "Bir sayı düşündüm. Ona 3 ekleyip sonra 2 çıkarınca 10 buldum. Düşündüğüm sayı kaç?", ["9", "11", "10", "15"], "9",
      "+3 ve −2 yapınca sayı 1 artar. Sonuç 10 ise sayı 9'dur. Kontrol: 9 + 3 − 2 = 10.")
    P("bilinmeyen", 2, "İki kutuda da aynı sayı var. Kutu kaçtır?", ["5", "4", "10", "2"], "5", "5 + 5 = 10 olduğu için kutu 5'tir.", visual="⬜ + ⬜ = 10")
    P("paylasim", 2, "Merdiveni her adımda 2 basamak çıkarak 10 basamaklık merdivene kaç adımda çıkarsın?", ["5", "2", "8", "10"], "5", "2 + 2 + 2 + 2 + 2 = 10. Yani 5 adım.")
    P("kombinasyon", 3, "Elinde kırmızı, mavi, yeşil 3 boya var. Aynı anda 2 farklı boya seçersen kaç farklı ikili olur?", ["3", "2", "6", "9"], "3",
      "Kırmızı-mavi, kırmızı-yeşil, mavi-yeşil olmak üzere 3 ikili var.")
    P("denge", 3, "🍎 + 🍎 = 8 ise 🍎 + 🍎 + 🍎 kaç eder?", ["12", "8", "10", "16"], "12", "İki elma 8 ise bir elma 4'tür. Üç elma 4 + 4 + 4 = 12.", visual="🍎 + 🍎 = 8")
    P("farkli_yollar", 2, "Defterde 7 resim çizdin: 3 tanesi hayvan, geri kalanı çiçek. Kaç çiçek çizdin?", ["4", "3", "10", "5"], "4", "7 − 3 = 4 çiçek.")
    # yaratıcılık: ebeveyn değerlendirir
    add("problem_cozme", "yaraticilik", 2, "Bir kâğıt bardakla yapabileceğin en az 3 şeyi söyle.", [], "",
        "Ebeveyn için not: 3 farklı kullanım (kalemlik, telefon, saksı...) 'doğru' sayılabilir. Amaç özgün düşünmeyi cesaretlendirmek.", qtype="parent_task")
    add("problem_cozme", "yaraticilik", 2, "Sonucu 7 olan en az 3 farklı toplama veya çıkarma işlemi söyle.", [], "",
        "Ebeveyn için not: 3+4, 5+2, 10−3, 8−1 gibi. En az 3 doğru farklı işlem varsa doğru kabul edilebilir.", qtype="parent_task")
    add("problem_cozme", "yaraticilik", 3, "Başka bir gezegende yaşayan hayali bir canlı düşün. Kaç gözü var, ne yer, nerede yaşıyor? Anlat!", [], "",
        "Ebeveyn için not: Doğru cevap yoktur; ayrıntı ve mantıklı bağlantı kurma becerisini gözlemleyin.", qtype="parent_task")


# ======================================================= MÜZİK VE RİTİM
def seq_note_diff(a, b):
    return WHITE.index(b) - WHITE.index(a)


def music_questions():
    M = lambda *a, **k: add("muzik_ritim", *a, **k)
    # kalın - ince tek ses
    for note, ans in [("C3", "Kalın ses"), ("C6", "İnce ses"), ("G2", "Kalın ses"), ("A5", "İnce ses")]:
        M("kalin_ince", 1, "Dinle! Duyduğun ses kalın mı, ince mi?", ["Kalın ses", "İnce ses"], ans,
          "Düşük (pes) sesler kalın, yüksek (tiz) sesler ince duyulur. Bu ses %s." % {"Kalın ses": "kalın ses", "İnce ses": "ince ses"}[ans],
          media={"audio": {"clips": [{"type": "melody", "notes": [note], "dur": 1.2}]}}, shuffle=False)
    # iki ses karşılaştırma
    pairs = [("C4", "G4"), ("A4", "D4"), ("E4", "C5"), ("F4", "C4"), ("B4", "E4"), ("D4", "F4")]
    for k, (a, b) in enumerate(pairs):
        higher = "Birinci ses" if WHITE.index(a) > WHITE.index(b) else "İkinci ses"
        M("ses_karsilastirma", 1 if k < 3 else 2, "İki ses duyacaksın. Hangisi daha İNCE (yüksek)?", ["Birinci ses", "İkinci ses"], higher,
          "İnce ses piyanoda sağa doğru, kalın ses sola doğru çalınır. %s daha ince, yani sağa daha yakın bir tuş." % higher,
          media={"audio": {"clips": [{"type": "melody", "notes": [a, b], "dur": 0.9}]}}, shuffle=False)
    # ritim aynı mı farklı mı
    pats = [([1, 1, 1, 1], [1, 1, 1, 1], "Aynı"), ([1, 0.5, 0.5, 1, 1], [1, 0.5, 0.5, 1, 1], "Aynı"),
            ([1, 1, 2], [1, 1, 1, 1], "Farklı"), ([0.5, 0.5, 1, 1, 1], [0.5, 1, 0.5, 1, 1], "Farklı"),
            ([1, 0.5, 0.5, 2], [1, 0.5, 0.5, 2], "Aynı"), ([1, 1, 0.5, 0.5, 1], [1, 1, 1, 0.5, 0.5], "Farklı")]
    for k, (p1, p2, ans) in enumerate(pats):
        M("ritim_ayirt", 1 if k < 2 else 2, "İki ritim dinleyeceksin. Aynı mı, farklı mı?", ["Aynı", "Farklı"], ans,
          "İki ritmi karşılaştırınca %s olduğunu duyarız. Vuruşların aralığına dikkat et." % ans.lower(),
          media={"audio": {"clips": [{"type": "rhythm", "beats": p1}, {"type": "rhythm", "beats": p2}]}}, shuffle=False)
    # ritim tekrar (dokunarak)
    echos = [([1, 1, 1, 1], 1), ([1, 1, 2, 1], 1), ([1, 0.5, 0.5, 1, 1], 2), ([0.5, 0.5, 1, 1, 1], 2), ([1, 0.5, 0.5, 0.5, 0.5, 1], 3)]
    for beats, diff in echos:
        M("ritim_tekrari", diff, "Ritmi dinle, sonra ekrandaki davula dokunarak aynısını çal!", [], ",".join(str(b) for b in beats),
          "Ritimde %d vuruş vardı. Uzun ve kısa vuruşların aralıklarını aynı tutmaya çalış." % len(beats),
          qtype="rhythm_echo", media={"audio": {"clips": [{"type": "rhythm", "beats": beats}]}, "echo": {"beats": beats}})
    # piyanoda notayı bul
    for note, diff in [("C4", 1), ("E4", 1), ("G4", 1), ("D4", 2), ("F4", 2), ("A4", 2), ("B4", 3)]:
        M("nota_bulma", diff, "Duyduğun sesi piyano klavyesinde bul ve bas!", [], note,
          "Duyduğun ses %s notasıydı. Piyanoda %s tuşuna basmalıydın." % (TR_NOTE[note[0]], TR_NOTE[note[0]]),
          qtype="find_note", media={"audio": {"clips": [{"type": "melody", "notes": [note], "dur": 1.5}]}, "keyboard": {"mode": "find"}})
    # ebeveyn destekli müzik görevleri
    M("sarki_soyleme", 2, "Bildiğin bir çocuk şarkısının ilk iki cümlesini söyle ya da mırıldan. Sonra ritmini alkışla!", [], "",
      "Ebeveyn için not: Ezgi ve ritmin tutarlılığını gözlemleyin; doğru/yanlış yerine 'tuttu / çalışılabilir' bakışı yeterlidir.", qtype="parent_task",
      media={"parent_hint": "Cevabı mikrofonsuz, ebeveyn değerlendirir."})
    M("piyano_calma", 3, "Piyanoda Do notasından başlayarak Do-Re-Mi-Fa-Sol'u çal ve notaların adlarını söyle.", [], "",
      "Ebeveyn için not: Notalar sırayla ve doğru adlarla söylenirse doğru işaretleyin.", qtype="parent_task",
      media={"keyboard": {"mode": "free"}})


def auditory_memory_questions():
    I = lambda *a, **k: add("isitsel_hafiza", *a, **k)
    # melodi tekrar (klavye)
    for notes, diff in [(["C4", "E4", "G4"], 1), (["G4", "E4", "C4"], 1), (["C4", "D4", "E4", "C4"], 2), (["E4", "E4", "G4", "F4"], 2),
                        (["D4", "F4", "E4", "G4", "C4"], 3)]:
        names = "-".join(TR_NOTE[n[0]] for n in notes)
        I("melodi_tekrari", diff, "Melodiyi dinle ve klavyede aynı sırayla çal!", [], ",".join(notes),
          "Melodi %s notalarından oluşuyordu." % names, qtype="melody_repeat",
          media={"audio": {"clips": [{"type": "melody", "notes": notes, "dur": 0.6}]}, "keyboard": {"mode": "repeat", "length": len(notes)}})
    # aynı mı farklı mı
    ex = [(["C4", "E4", "G4"], ["C4", "E4", "G4"], "Aynı", 1), (["C4", "E4", "G4"], ["C4", "F4", "G4"], "Farklı", 1),
          (["D4", "E4", "F4", "G4"], ["D4", "E4", "F4", "G4"], "Aynı", 2), (["G4", "F4", "E4", "D4"], ["G4", "F4", "D4", "D4"], "Farklı", 2),
          (["C4", "G4", "E4", "C5"], ["C4", "G4", "E4", "C5"], "Aynı", 3)]
    for a, b, ans, diff in ex:
        I("melodi_karsilastirma", diff, "İki melodi dinleyeceksin. Aynı mı, farklı mı?", ["Aynı", "Farklı"], ans,
          "İki melodiyi sırayla karşılaştırdığımızda %s olduklarını duyarız." % ans.lower(),
          media={"audio": {"clips": [{"type": "melody", "notes": a, "dur": 0.55}, {"type": "melody", "notes": b, "dur": 0.55}]}}, shuffle=False)
    # hangi nota değişti
    I("degisen_nota", 3, "İki melodide bir nota değişti. Kaçıncı nota farklı?", ["1. nota", "2. nota", "3. nota", "4. nota"], "3. nota",
      "Birinci melodide 3. nota Mi idi; ikinci melodide Sol oldu. Diğer notalar aynı.",
      media={"audio": {"clips": [{"type": "melody", "notes": ["C4", "D4", "E4", "F4"], "dur": 0.55}, {"type": "melody", "notes": ["C4", "D4", "G4", "F4"], "dur": 0.55}]}}, shuffle=False)
    I("degisen_nota", 3, "İki melodide bir nota değişti. Kaçıncı nota farklı?", ["1. nota", "2. nota", "3. nota", "4. nota"], "1. nota",
      "Birinci melodi Sol ile başlıyordu, ikincisi Do ile başladı. Diğer notalar aynı.",
      media={"audio": {"clips": [{"type": "melody", "notes": ["G4", "E4", "F4", "D4"], "dur": 0.55}, {"type": "melody", "notes": ["C4", "E4", "F4", "D4"], "dur": 0.55}]}}, shuffle=False)
    # yön
    for notes, ans in [(["C4", "D4", "E4", "G4"], "Yukarı"), (["A4", "G4", "E4", "C4"], "Aşağı"), (["C4", "E4", "D4", "C4"], "Önce yukarı sonra aşağı")]:
        I("melodi_yonu", 1 if ans != "Önce yukarı sonra aşağı" else 2, "Melodi nasıl hareket ediyor?",
          ["Yukarı", "Aşağı", "Önce yukarı sonra aşağı"], ans,
          "Notalar %s gidiyor: %s." % (ans.lower(), "-".join(TR_NOTE[n[0]] for n in notes)),
          media={"audio": {"clips": [{"type": "melody", "notes": notes, "dur": 0.6}]}}, shuffle=False)
    # kaç ses
    for notes in [["C4", "E4", "C4"], ["D4", "G4", "E4", "C4", "F4"]]:
        n = len(notes)
        I("ses_sayma", 1 if n == 3 else 2, "Kaç ses duydun?", ["%d" % n] + ["%d" % x for x in distract(n, [n + 1, n - 1, n + 2])], "%d" % n,
          "Melodide toplam %d nota vardı." % n,
          media={"audio": {"clips": [{"type": "melody", "notes": notes, "dur": 0.45}]}})
    I("melodi_soyleme", 2, "Melodiyi iki kez dinle. Sonra ezgiyi söyleyerek veya ıslık çalarak tekrar et.", [], "",
      "Ebeveyn için not: Melodinin yönünü (yukarı/aşağı) ve ritmini yakalayıp yakalamadığına bakın.", qtype="parent_task",
      media={"audio": {"clips": [{"type": "melody", "notes": ["E4", "G4", "A4", "G4", "E4"], "dur": 0.6}]}})


numeric_questions()
shape_patterns()
logic_questions()
visual_questions()
memory_questions()
attention_questions()
problem_questions()
music_questions()
auditory_memory_questions()


# ---------------------------------------------------- V1.1 ek sorular (sona eklenir; mevcut ID'ler değişmez)
M, G, H, P, MR, IH = ("mantik_oruntu", "gorsel_algi", "hafiza_dikkat", "problem_cozme", "muzik_ritim", "isitsel_hafiza")
add(M, "sekil_oruntusu", 3, "Tabloda her satır ve sütunda 🔴 ile 🔵 sırayla gidiyor. ❓ yerine hangisi gelir?", ["🔴", "🔵", "🟢", "🟡"], "🔴", "Üçüncü satır 🔴 🔵 ile başlıyor, devamı 🔴 olur. Tablo dama tahtası gibi.", visual="🔴 🔵 🔴\n🔵 🔴 🔵\n🔴 🔵 ❓")
add(M, "sayisal_oruntu", 3, "Örüntüde sıradaki sayı hangisidir?", ["10", "9", "8", "11"], "10", "Sayılar sırayla +3, −1, +3, −1 diye gidiyor. Sıradaki +3 olduğu için 7 + 3 = 10.", visual="3, 6, 5, 8, 7, ?")
add(M, "sekil_oruntusu", 2, "Hangi şekil soru işaretinin yerine gelir?", ["🐶", "🐱", "🐰", "🐸"], "🐶", "Örüntü 🐱 🐶 🐶 diye tekrar ediyor. Son 🐱'den sonra 🐶 gelir.", visual="🐱 🐶 🐶 🐱 🐶 🐶 🐱 ❓")
add(M, "mantiksal_siralama", 3, "Deniz, Efe'den hızlıdır. Efe, Gül'den hızlıdır. Gül, Han'dan hızlıdır. En hızlıdan başlarsak Efe kaçıncı sıradadır?", ["2.", "1.", "3.", "4."], "2.", "Hız sırası: Deniz, Efe, Gül, Han. Efe 2. sıradadır.")
add(M, "analoji", 1, "Gözle görürüz. Kulakla ne yaparız?", ["Duyarız", "Koklarız", "Yürürüz", "Yeriz"], "Duyarız", "Göz görmek için, kulak duymak için kullanılır.")
add(M, "farkli_olani_bul", 2, "Hangi sayı diğerlerinden farklıdır?  2, 4, 7, 8", ["7", "2", "4", "8"], "7", "2, 4 ve 8 çift sayıdır. 7 ise tek sayıdır.")
add(M, "sayisal_mantik", 2, "Yağmur yağarsa şemsiye açarım. Bugün yağmur yağıyor. Ne yaparım?", ["Şemsiye açarım", "Yüzmeye giderim", "Güneş gözlüğü takarım", "Hiçbir şey yapmam"], "Şemsiye açarım", "Yağmur yağınca şemsiye açılacağı söylenmiş. Bugün yağmur var, o hâlde şemsiye açarım.")
add(G, "parca_butun", 2, "Ekrandaki büyük kare kaç küçük kareden yapılmıştır?", ["4", "2", "3", "8"], "4", "2 sıra var ve her sırada 2 kare var: 2 + 2 = 4.", visual="🟦🟦\n🟦🟦")
add(G, "parca_butun", 2, "Her şekeri ikiye böldük. 3 şekerden kaç yarım parça olur?", ["6", "3", "5", "4"], "6", "Her şeker 2 yarım olur: 2 + 2 + 2 = 6.", visual="🍬 🍬 🍬")
add(G, "uzamsal_dusunme", 1, "🐶'nin hemen sağında hangisi var?", ["🐰", "🐱", "🐸", "🐶"], "🐰", "Soldan sağa sıra: 🐱, 🐶, 🐰, 🐸. 🐶'nin sağında 🐰 var.", visual="🐱 🐶 🐰 🐸")
add(G, "uzamsal_dusunme", 3, "Kapıdan çıkarken ağaç sol yanında, ev sağ yanında. Arkanı dönüp kapıya bakarsan ağaç hangi yanında olur?", ["Sağ yanımda", "Sol yanımda", "Önümde", "Arkamda"], "Sağ yanımda", "Arkanı dönünce sağ ve sol yer değiştirir. Sol yandaki ağaç sağ yanına geçer.")
add(G, "dikkatli_sayma", 2, "Aşağıda kaç tane 🐱 var?", ["4", "3", "5", "6"], "4", "🐱'ler 1., 3., 4. ve 7. sırada: toplam 4.", visual="🐱 🐶 🐱 🐱 🐶 🐰 🐱 🐶")
add(H, "sirali_hafiza", 2, "Simgeler hangi sırayla gösterildi?", ["🐱 🌳 🚗", "🌳 🐱 🚗", "🚗 🌳 🐱", "🐱 🚗 🌳"], "🐱 🌳 🚗", "Gösterilen sıra: önce 🐱, sonra 🌳, en son 🚗.", media={"memory": {"items": "🐱 🌳 🚗", "seconds": 6}})
add(H, "sirali_hafiza", 2, "Üçüncü sırada hangisi gösterildi?", ["🥕", "🍆", "🍋", "🍓"], "🥕", "Soldan üçüncü gösterilen 🥕 idi.", media={"memory": {"items": "🍓 🍋 🥕 🍆", "seconds": 7}})
add(H, "gorsel_hafiza", 2, "🟢'dan hemen sonra hangisi gösterildi?", ["🔵", "🔴", "🟡", "🟣"], "🔵", "Gösterilen sıra 🔴, 🟢, 🔵. 🟢'dan sonra 🔵 geldi.", media={"memory": {"items": "🔴 🟢 🔵", "seconds": 6}})
add(H, "gorsel_hafiza", 2, "Hangi sayı ekranda YOKTU?", ["7", "9", "4", "2"], "7", "Gösterilen sayılar 4, 9 ve 2 idi. 7 gösterilmedi.", media={"memory": {"items": "4 9 2", "seconds": 6}})
add(H, "dikkat", 2, "5'ten büyük kaç sayı var?", ["3", "2", "4", "5"], "3", "5'ten büyük sayılar 8, 9 ve 6'dır. Toplam 3 tane.", visual="3  8  5  9  2  6")
add(P, "para", 2, "10 TL'n var. 3 TL'lik defter ve 4 TL'lik kalem aldın. Kaç TL'n kaldı?", ["3", "7", "6", "1"], "3", "3 + 4 = 7 TL harcadın. 10 − 7 = 3 TL kaldı.")
add(P, "farkli_yollar", 1, "7 + 5 işleminin sonucuna eşit olan işlem hangisidir?", ["6 + 6", "8 + 3", "9 + 4", "5 + 5"], "6 + 6", "7 + 5 = 12. 6 + 6 = 12, 8 + 3 = 11, 9 + 4 = 13, 5 + 5 = 10.")
add(P, "coklu_adim", 2, "Ela'nın 6 kalemi var. Babası ona 3 kalem daha aldı. Sonra 4 kalemini arkadaşına verdi. Ela'nın kaç kalemi kaldı?", ["5", "4", "7", "9"], "5", "6 + 3 = 9, sonra 9 − 4 = 5 kalem.")
add(P, "bilinmeyen", 3, "Bir sayının yarısı 5'tir. Bu sayı kaçtır?", ["10", "5", "2", "15"], "10", "Yarısı 5 olan sayı, 5 + 5 = 10'dur.")
add(P, "carpma_hazirlik", 2, "Salonda 4 sıra var. Her sırada 5 koltuk var. Toplam kaç koltuk vardır?", ["20", "9", "16", "25"], "20", "5 + 5 + 5 + 5 = 20 koltuk.")
add(P, "yaraticilik", 2, "Bir kutu ve bir ip ile yapabileceğin yeni bir oyuncak veya icat düşün. Nasıl çalışır, anlat!", [], "", "Ebeveyn için not: Doğru cevap yoktur. Özgün fikir ve nasıl çalıştığını açıklama çabasını takdir edin.", qtype="parent_task")
add(P, "farkli_yollar", 3, "10 sayısına iki farklı yolla ulaş: biri toplama, biri çıkarma olsun. Örneğin 6 + 4 gibi.", [], "", "Ebeveyn için not: 5 + 5 ve 15 − 5 gibi iki doğru işlem yeterlidir. Farklı yolları bulma çabasını cesaretlendirin.", qtype="parent_task")
add(MR, "ses_karsilastirma", 2, "Üç ses duyacaksın. Hangisi en İNCE (yüksek)?", ["3. ses", "1. ses", "2. ses"], "3. ses", "Sesler Mi, Do, Sol. Sol en yüksek, yani en ince sestir; üçüncü sestir.", media={"audio": {"clips": [{"type": "melody", "notes": ["E4", "C4", "G4"], "dur": 0.8}]}})
add(MR, "ritim_ayirt", 2, "İki ritim dinleyeceksin. Aynı mı, farklı mı?", ["Aynı", "Farklı"], "Aynı", "İki ritim de aynı vuruş aralıklarına sahip.", media={"audio": {"clips": [{"type": "rhythm", "beats": [0.5, 0.5, 0.5, 0.5, 2]}, {"type": "rhythm", "beats": [0.5, 0.5, 0.5, 0.5, 2]}]}})
add(MR, "nota_bulma", 2, "Duyduğun sesi piyano klavyesinde bul ve bas!", [], "C5", "Duyduğun ses tiz Do notasıydı. Klavyede sağdaki en son Do tuşuna basmalıydın.", qtype="find_note", media={"audio": {"clips": [{"type": "melody", "notes": ["C5"], "dur": 1.5}]}, "keyboard": {"mode": "find"}})
add(IH, "melodi_tekrari", 1, "Melodiyi dinle ve klavyede aynı sırayla çal!", [], "C4,G4", "Melodi Do-Sol notalarından oluşuyordu.", qtype="melody_repeat", media={"audio": {"clips": [{"type": "melody", "notes": ["C4", "G4"], "dur": 0.6}]}, "keyboard": {"mode": "repeat", "length": 2}})
add(IH, "melodi_yonu", 2, "Melodi nasıl hareket ediyor?", ["Önce yukarı sonra aşağı", "Yukarı", "Aşağı"], "Önce yukarı sonra aşağı", "Sol'dan La'ya yükseliyor, sonra Sol ve Mi'ye iniyor: Sol-La-Sol-Mi.", media={"audio": {"clips": [{"type": "melody", "notes": ["G4", "A4", "G4", "E4"], "dur": 0.6}]}})
add(IH, "melodi_karsilastirma", 2, "İki melodi dinleyeceksin. Aynı mı, farklı mı?", ["Aynı", "Farklı"], "Farklı", "Melodilerin son notası farklı: Do-Re-Mi-Do ile Do-Re-Mi-Re.", media={"audio": {"clips": [{"type": "melody", "notes": ["C4", "D4", "E4", "C4"], "dur": 0.55}, {"type": "melody", "notes": ["C4", "D4", "E4", "D4"], "dur": 0.55}]}})

# ---- V1.2: parametrik üreteçler (zorluk 2-5, deterministik; yeni sorular sona eklenir, ID'ler sabit kalır)
import importlib
_seen = set()
for _name, _seed in (("gen_logic", 101), ("gen_visual", 102), ("gen_memory", 103), ("gen_problem", 104), ("gen_music", 105)):
    try:
        _mod = importlib.import_module(_name)
    except ImportError:
        continue
    for _d in _mod.generate(random.Random(_seed)):
        _key = (_d["category"], _d["text"], _d.get("visual"), repr(_d.get("media")))
        if _key in _seen:
            continue
        _seen.add(_key)
        add(_d["category"], _d["subskill"], _d["difficulty"], _d["text"], _d.get("options", []), _d["correct"],
            _d["explanation"], qtype=_d.get("qtype", "mcq"), visual=_d.get("visual"), media=_d.get("media"), shuffle=False)

_DIFF = {"GA-013": 2, "GA-015": 2, "GA-014": 1, "GA-029": 2, "GA-030": 1, "GA-024": 1, "GA-011": 2, "HD-020": 2, "HD-021": 2,
         "IH-011": 2, "IH-012": 2, "PC-005": 2}
_SUB = {"MO-041": "sekil_bilgisi", "MO-042": "mantiksal_cikarim", "MO-043": "mantiksal_cikarim", "PC-025": "toplama_cikarma"}
for _q in QUESTIONS:
    if _q["id"] in _DIFF:
        _q["difficulty"] = _DIFF[_q["id"]]
    if _q["id"] in _SUB:
        _q["subskill"] = _SUB[_q["id"]]


if __name__ == "__main__":
    from collections import Counter
    print(len(QUESTIONS), Counter(q["category"] for q in QUESTIONS))
