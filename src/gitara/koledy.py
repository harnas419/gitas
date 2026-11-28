"""Kolędy – z tekstem i akordami nad sylabami.

Teksty są w domenie publicznej: kolędy ludowe (autor nieznany) albo autorzy zmarli ponad
70 lat temu (Franciszek Karpiński †1825, Teofil Lenartowicz †1893, Piotr Maszyński †1934,
Jan Żabczyc, XVII w.). Teksty sprawdzone w Wikiźródłach (pl.wikisource.org) i śpiewniku
spiewnik.wywrota.pl (pisownia uwspółcześniona), akordy ze śpiewnika – w łatwych tonacjach.
Format tekstu jak w lyrics.py: [Akord] przed sylabą, # nazwa części.
"""

KOLEDY = [
    {
        "id": "wsrod-nocnej-ciszy", "title": "Wśród nocnej ciszy", "origin": "kolęda ludowa",
        "meter": "4/4", "bpm": 100, "pattern": "D-D-D-D-",
        "text": """
# Zwrotka 1
[C]Wśród [G7]nocnej [C]ci[G]szy [C]głos się [G7]rozcho[C]dzi:[G]
[C]Wstań[G7]cie, pas[C]te[G]rze, [C]Bóg się [G7]wam ro[C]dzi![G]
[C]Czym prędzej się [Dm]wybie[G]rajcie,
[C]Do Betlejem [Dm]pospie[G]szajcie
[C]Przywi[G7]tać Pa[Am]na.
[C]Przywi[G]tać Pa[C]na.
# Zwrotka 2
[C]Po[G7]szli, zna[C]leź[G]li [C]Dziecią[G7]tko w żło[C]bie[G]
[C]Z wszyst[G7]kimi [C]zna[G]ki [C]dany[G7]mi so[C]bie.[G]
[C]Jako Bogu [Dm]cześć Mu [G]dali,
[C]A witając [Dm]zawo[G]łali
[C]Z wielkiej [G7]rado[Am]ści.
[C]Z wielkiej [G]rado[C]ści.
# Zwrotka 3
[C]Ach, [G7]witaj, [C]Zba[G]wco, [C]z dawna [G7]żąda[C]ny,[G]
[C]Czte[G7]ry ty[C]sią[G]ce [C]lat wy[G7]gląda[C]ny![G]
[C]Na Ciebie kró[Dm]le, pro[G]rocy
[C]Czekali, a [Dm]Tyś tej [G]nocy
[C]Nam się [G7]obja[Am]wił.
[C]Nam się [G]obja[C]wił.
""",
    },
    {
        "id": "bog-sie-rodzi", "title": "Bóg się rodzi",
        "origin": "sł. Franciszek Karpiński (1792)", "meter": "3/4", "bpm": 100,
        "pattern": "D-D-D-",
        "text": """
# Zwrotka 1
[C]Bóg się rodzi, [F]moc truchleje, [C]Pan niebiosów obna[G7]żony;
[C]Ogień krzepnie, [F]blask ciemnieje, [C]ma granice Niesko[G7]ńczony.
[G7]Wzgardzony, okryty [C]chwałą, [G7]śmiertelny Król nad [C]wiekami!
# Refren
[G7]A Słowo Ciałem [C]się sta[A7]ło [Dm]i mieszkało mię[G7]dzy na[C]mi.
# Zwrotka 2
[C]Cóż, niebo, masz [F]nad ziemiany? [C]Bóg porzucił szczęście [G7]twoje,
[C]Wszedł między lud [F]ukochany, [C]dzieląc z nim trudy i [G7]znoje.
[G7]Niemało cierpiał, nie[C]mało, [G7]żeśmy byli winni [C]sami.
# Refren
[G7]A Słowo Ciałem [C]się sta[A7]ło [Dm]i mieszkało mię[G7]dzy na[C]mi.
# Zwrotka 3
[C]W nędznej szopie [F]urodzony, [C]żłób mu za kolebkę [G7]dano!
[C]Cóż jest, czym był [F]otoczony? [C]Bydło, pasterze i [G7]siano.
[G7]Ubodzy, was to spo[C]tkało [G7]witać Go przed boga[C]czami!
# Refren
[G7]A Słowo Ciałem [C]się sta[A7]ło [Dm]i mieszkało mię[G7]dzy na[C]mi.
""",
    },
    {
        "id": "cicha-noc", "title": "Cicha noc", "origin": "sł. pol. Piotr Maszyński",
        "meter": "3/4", "bpm": 66, "pattern": "D-D-D-",
        "text": """
# Zwrotka 1
[G]Cicha noc, święta noc,
[D]Pokój [D7]niesie [G]ludziom [G7]wszem,
[C]A u [Am]żłóbka [G]Matka Święta
[C]Czuwa [Am]sama [G]uśmiechnięta
[D]Nad Dzie[D7]ciątka [G]snem, [Em]
[G]Nad Dzie[D]ciątka [G]snem.
# Zwrotka 2
[G]Cicha noc, święta noc,
[D]Pastusz[D7]kowie [G]od swych [G7]trzód
[C]Biegną [Am]wielce [G]zadziwieni
[C]Za a[Am]nielskim [G]głosem pieni,
[D]Gdzie się [D7]spełnił [G]cud, [Em]
[G]Gdzie się [D]spełnił [G]cud.
# Zwrotka 3
[G]Cicha noc, święta noc,
[D]Naro[D7]dzony [G]Boży [G7]Syn.
[C]Pan Wiel[Am]kiego [G]Majestatu
[C]Niesie [Am]dziś ca[G]łemu światu
[D]Odku[D7]pienie [G]win, [Em]
[G]Odku[D]pienie [G]win.
""",
    },
    {
        "id": "lulajze-jezuniu", "title": "Lulajże, Jezuniu", "origin": "kolęda ludowa",
        "meter": "3/4", "bpm": 80, "pattern": "D-D-D-",
        "text": """
# Zwrotka 1
[C]Lulajże, [Dm]Jezuniu, [G7]moja pe[C]rełko,
[Am]Lulaj, u[Dm]lubione [G7]me pieści[C]dełko.
# Refren
[C]Lulajże, [F]Jezuniu, [G7]lulajże, [C]lulaj,
[Am]A Ty Go, [Dm]Matulu, [G7]w płaczu u[C]tulaj.
# Zwrotka 2
[C]Zamknijże [Dm]znużone [G7]płaczem po[C]wieczki,
[Am]Utulże [Dm]zemdlone [G7]łkaniem u[C]steczki.
# Refren
[C]Lulajże, [F]Jezuniu, [G7]lulajże, [C]lulaj,
[Am]A Ty Go, [Dm]Matulu, [G7]w płaczu u[C]tulaj.
# Zwrotka 3
[C]Lulajże, [Dm]piękniuchny [G7]nasz anio[C]łeczku,
[Am]Lulajże, [Dm]wdzięczniuchny [G7]świata kwia[C]teczku.
# Refren
[C]Lulajże, [F]Jezuniu, [G7]lulajże, [C]lulaj,
[Am]A Ty Go, [Dm]Matulu, [G7]w płaczu u[C]tulaj.
""",
    },
    {
        "id": "przybiezeli", "title": "Przybieżeli do Betlejem",
        "origin": "sł. Jan Żabczyc (1630)", "meter": "3/4", "bpm": 120, "pattern": "D-D-DU",
        "text": """
# Zwrotka 1
[C]Przybieżeli do Betlejem [C]pas[F]te[C]rze,
[C]Grając skocznie Dzieciąteczku [C]na [F]li[C]rze.
# Refren
[C]Chwała na wy[A7]sokości, [Dm]chwała na wy[G7]sokości,
[C]A [F]po[C]kój [C]na [G]zie[C]mi.
# Zwrotka 2
[C]Oddawali swe ukłony [C]w po[F]ko[C]rze,
[C]Tobie z serca ochotnego, [C]o [F]Bo[C]że!
# Refren
[C]Chwała na wy[A7]sokości, [Dm]chwała na wy[G7]sokości,
[C]A [F]po[C]kój [C]na [G]zie[C]mi.
# Zwrotka 3
[C]Anioł Pański sam ogłosił [C]te [F]dzi[C]wy,
[C]Których oni nie słyszeli [C]jak [F]ży[C]wi.
# Refren
[C]Chwała na wy[A7]sokości, [Dm]chwała na wy[G7]sokości,
[C]A [F]po[C]kój [C]na [G]zie[C]mi.
""",
    },
    {
        "id": "dzisiaj-w-betlejem", "title": "Dzisiaj w Betlejem", "origin": "kolęda ludowa",
        "meter": "4/4", "bpm": 112, "pattern": "D-DUD-DU",
        "text": """
# Zwrotka 1
[G]Dzisiaj w Betlejem, dzisiaj w Betlejem wesoła [C]no[G]wi[D7]na,
[G]Że Panna czysta, że Panna czysta porodziła [C]Sy[G]na.[D7]
# Refren
[D]Chrystus się rodzi, [G]nas oswobodzi,
[D]Anieli grają, [G]króle witają,
[G]Pasterze śpiewają, bydlęta klękają,
[G]Cuda, [E]cu[E7]da [Am]ogła[D7]sza[G]ją.
# Zwrotka 2
[G]Maryja Panna, Maryja Panna Dzieciątko [C]pia[G]stu[D7]je,
[G]I Józef Święty, i Józef Święty ono [C]pie[G]lę[D7]gnuje.
# Refren
[D]Chrystus się rodzi, [G]nas oswobodzi,
[D]Anieli grają, [G]króle witają,
[G]Pasterze śpiewają, bydlęta klękają,
[G]Cuda, [E]cu[E7]da [Am]ogła[D7]sza[G]ją.
# Zwrotka 3
[G]Choć w stajeneczce, choć w stajeneczce Panna Syna [C]ro[G]dzi,[D7]
[G]Przecież On wkrótce, przecież On wkrótce ludzi [C]oswo[G]bo[D7]dzi.
# Refren
[D]Chrystus się rodzi, [G]nas oswobodzi,
[D]Anieli grają, [G]króle witają,
[G]Pasterze śpiewają, bydlęta klękają,
[G]Cuda, [E]cu[E7]da [Am]ogła[D7]sza[G]ją.
""",
    },
    {
        "id": "gdy-sie-chrystus-rodzi", "title": "Gdy się Chrystus rodzi",
        "origin": "kolęda ludowa", "meter": "3/4", "bpm": 108, "pattern": "D-D-D-",
        "text": """
# Zwrotka 1
[C]Gdy się [F]Chrystus [C]rodzi [Am]i na [Dm]świat przy[G7]cho[C]dzi,
[C]Ciemna [F]noc w ja[C]snościach [Am]promie[Dm]nistych [G7]bro[C]dzi.
[G]Aniołowie [C]się radują, [G]pod niebiosy [C]wykrzykują:
# Refren
[C]Gloria, [F]gloria, [G7]gloria [C]in ex[F]celsis [C]De[G7]o![C]
# Zwrotka 2
[C]Mówią [F]do pa[C]sterzy, [Am]którzy [Dm]trzód swych [G7]strze[C]gli,
[C]Aby [F]do Be[C]tlejem [Am]czym prę[Dm]dzej po[G7]bie[C]gli,
[G]Bo się naro[C]dził Zbawiciel, [G]wszego świata [C]Odkupiciel.
# Refren
[C]Gloria, [F]gloria, [G7]gloria [C]in ex[F]celsis [C]De[G7]o![C]
# Zwrotka 3
[C]O nie[F]bieskie [C]duchy [Am]i po[Dm]słowie [G7]nie[C]ba,
[C]Powiedz[F]cież wy[C]raźniej, [Am]co nam [Dm]czynić [G7]trze[C]ba,
[G]Bo my nic nie [C]pojmujemy, [G]ledwie od stra[C]chu żyjemy.
# Refren
[C]Gloria, [F]gloria, [G7]gloria [C]in ex[F]celsis [C]De[G7]o![C]
""",
    },
    {
        "id": "pojdzmy-wszyscy", "title": "Pójdźmy wszyscy do stajenki",
        "origin": "kolęda ludowa", "meter": "3/4", "bpm": 100, "pattern": "D-D-DU",
        "text": """
# Zwrotka 1
[G]Pójdźmy wszyscy do stajenki, do Jezusa i Panienki,
[Am]Powi[D]tajmy [G]Maleń[Em]kiego [D]i Maryję, [G]Matkę [G7]Jego,
[Am]Powi[D]tajmy [G]Maleń[Em]kiego [D]i Maryję, [C]Matkę [G]Jego.
# Zwrotka 2
[G]Witaj, Jezu ukochany, od patriarchów czekany,
[Am]Od pro[D]roków [G]ogło[Em]szony, [D]od narodów [G]upra[G7]gniony,
[Am]Od pro[D]roków [G]ogło[Em]szony, [D]od narodów [C]upra[G]gniony.
# Zwrotka 3
[G]Witaj, Dziecineczko w żłobie, wyznajemy Boga w Tobie,
[Am]Coś się [D]naro[G]dził tej [Em]nocy, [D]byś nas wyrwał [G]z czarta [G7]mocy,
[Am]Coś się [D]naro[G]dził tej [Em]nocy, [D]byś nas wyrwał [C]z czarta [G]mocy.
""",
    },
    {
        "id": "jezus-malusienki", "title": "Jezus malusieńki", "origin": "kolęda ludowa",
        "meter": "3/4", "bpm": 110, "pattern": "D-D-D-",
        "text": """
# Zwrotka 1
[Am]Jezus malu[E7]sieńki [Am]leży wśród sta[E7]jenki,
[Dm]Płacze z zim[G]na, [C]nie dała [A7]Mu [Dm]Matula [G]su[C]kienki.
# Zwrotka 2
[Am]Bo uboga [E7]była, [Am]rąbek z głowy [E7]zdjęła,
[Dm]W który Dzie[G]cię [C]owinąw[A7]szy, [Dm]siankiem Go [G]o[C]kryła.
# Zwrotka 3
[Am]Nie ma kole[E7]beczki [Am]ani podu[E7]szeczki,
[Dm]We żłobie [G]Mu [C]położy[A7]ła [Dm]siana pod [G]głó[C]weczki.
""",
    },
    {
        "id": "mizerna-cicha", "title": "Mizerna, cicha",
        "origin": "sł. Teofil Lenartowicz", "meter": "3/4", "bpm": 70, "pattern": "D-D-D-",
        "text": """
# Zwrotka 1
[Dm]Mizerna, [C]cicha, [F]stajenka [A]licha,
[Dm]Pełna nie[F]bieskiej [A]chwa[A7]ły.
[Dm]Oto le[C]żący, [F]przed nami [A]śpiący
[Dm]W promieniach [F]Jezus [Dm]mały.
# Zwrotka 2
[Dm]Przed nami a[C]nieli [F]w locie sta[A]nęli
[Dm]I pochy[F]leni [A]klę[A7]czą
[Dm]Z włosy zło[C]tymi, [F]skrzydły bia[A]łymi,
[Dm]Pod malo[F]waną [Dm]tęczą.
# Zwrotka 3
[Dm]Wielkie zdzi[C]wienie, [F]wszelkie stwo[A]rzenie,
[Dm]Cały świat [F]orzeź[A]wio[A7]ny;
[Dm]Mądrość mą[C]drości, [F]światłość świa[A]tłości,
[Dm]Jezus [F]wcielo[Dm]ny.
""",
    },
]
