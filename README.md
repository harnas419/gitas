# Gitas — nauka gry na gitarze (macOS, offline)

Lokalna aplikacja na MacBooka. Słucha gitary przez **wbudowany mikrofon**: uczy chwytów,
ocenia, czy akord brzmi dobrze, ćwiczy zmiany chwytów na czas i z metronomem, prowadzi
przez popularne piosenki i zapisuje Twoje postępy. Ma też stroik.
**Wszystko działa na Twoim komputerze — nic nie jest wysyłane do internetu.**

## Aplikacja na Macu (Spotlight, Launchpad, pulpit)

Raz zbuduj aplikację – w Terminalu:

```bash
cd ~/Desktop/claude/gitara && ./zbuduj_aplikacje.sh
```

Powstanie **Gitas.app** w folderze `~/Applications` (Aplikacje w Twoim folderze domowym)
i skrót **Gitas** na pulpicie. Od teraz uruchamiasz ją jak każdą aplikację:

- **⌘ + spacja** → wpisz „Gitas” → Enter,
- albo dwuklik w skrót **Gitas** na pulpicie,
- albo z Launchpada; możesz też przeciągnąć ją do Docka.

Za pierwszym razem macOS zapyta o **dostęp do folderu Biurko** (tam leżą pliki programu)
i o **mikrofon** – w obu okienkach kliknij **Pozwól**. Gdyby coś poszło nie tak, aplikacja
pokaże okienko z błędem, a szczegóły zapisze w pliku `~/Library/Logs/Gitas.log`.

Okno działa jak w każdej aplikacji macOS: **czerwony** przycisk zamyka, **żółty** chowa
do Docka (aplikacja dalej działa – kliknij ikonę w Docku, żeby wrócić), **zielony** włącza
pełny ekran. W menu u góry ekranu: **Gitas → Zakończ** (⌘Q), **Ukryj** (⌘H),
**Okno → Minimalizuj** (⌘M), **Pełny ekran** (⌃⌘F).

Zbuduj ją ponownie (to samo polecenie), jeśli przeniesiesz folder `gitara` w inne miejsce.
Po przebudowaniu macOS jeszcze raz zapyta o zgody.

## Uruchomienie z Terminala (jedno polecenie)

Otwórz aplikację **Terminal** i wpisz:

```bash
cd ~/Desktop/claude/gitara && uv run gitara
```

Albo bez pisania: w Finderze wejdź do folderu `Desktop/claude/gitara` i kliknij dwukrotnie
**`Gitara.command`** (za pierwszym razem macOS może zapytać, czy na pewno otworzyć — wybierz *Otwórz*).

Przy pierwszym uruchomieniu przez kilkanaście sekund widać „Przygotowuję analizę
dźwięku…” — to jednorazowe przygotowanie. Kolejne starty są szybkie.

---

## Sekcje

**Poziom (tryb gry)** wybierasz w pasku menu macOS: **Poziom** (obok „Okno”, skróty ⌘1–⌘4)
albo pigułką obok logo „Gitas” (kliknij, rozwinie się lista). Aplikacja pokazuje wtedy tylko to,
co pasuje do poziomu. Chwyty, piosenki, ćwiczenia i Twoje przejścia, które wymagają chwytów
spoza poziomu, są niewidoczne i wracają po wybraniu wyższego poziomu.

| Tryb | Chwyty | Piosenki |
|---|---|---|
| **Pierwsze kroki** (na start) | 14 chwytów potrzebnych do piosenek z listy: C, G, D, A, E, Am, Em, Dm, F (łatwy), A7, D7, E7, G7, Hm | wszystkie z listy (także Far From Any Road) |
| **Początkujący** | wszystkie podstawowe (25) + Hm | wszystkie, których chwyty są w trybie |
| **Średni** | podstawowe i średniozaawansowane (49) | jw. |
| **Pro** | wszystkie 73 | wszystkie |

Wybrany poziom zapisuje się i zostaje po zamknięciu aplikacji. Zapisane układy we Własnych
widać zawsze (to Twoje układy), ale do nowych układów dodajesz tylko chwyty z poziomu.

**Wyszukiwarka chwytów (lupa)** jest wszędzie tam, gdzie wybierasz chwyty: w liście Chwytów,
w liście „Dodaj chwyt” we Własnych, w filtrze losowych chwytów i w edytorze przejścia
w Ćwiczeniach oraz w palecie edytora piosenek. Kliknij lupę i pisz, np. `am`, `h7`, `fis`
(= F#), `cism` (= C#m), `sus`, `moll`, `barré`. Wyniki pojawiają się od razu, **Enter** wybiera
(albo dodaje) pierwszy, **Esc** albo **×** zamyka wyszukiwanie. Gdy pole jest otwarte,
klawisze trafiają do niego (skróty typu 1–5 czy spacja wtedy nie działają).

**Przewijanie** list (gładzik albo kółko) jest płynne: lista rysuje się raz, a przewijanie tylko
przesuwa widoczny wycinek. Tuż po ruchu gładzika obraz odświeża się do 60 razy na sekundę,
potem wraca do oszczędnego trybu.

Aplikacja ma ciemny motyw i pięć zakładek u góry (klikasz albo naciskasz **1–5**).

**Wyciszenie mikrofonu:** naciśnij **M** albo kliknij **kwadrat w prawym dolnym rogu**
(na końcu paska „co słyszę”). Kwadrat robi się czerwony z **przekreślonym mikrofonem**
i program przestaje słuchać, np. gdy rozmawiasz albo robisz coś w tle. Kliknij jeszcze
raz (albo M), żeby włączyć. Jeśli zaczniesz piosenkę albo ćwiczenie z wyciszonym
mikrofonem, nad kwadratem pojawi się mała, dyskretna **podpowiedź** „Mikrofon wyciszony –
nie słyszę, co grasz • M – włącz”. Wyświetla się przez całe granie, dopóki nie włączysz
mikrofonu.
Przycisk **Stroik** w prawym górnym rogu (albo klawisz **T**) otwiera stroik w okienku
z każdej sekcji.

### 1. Chwyty — nauka akordów

- **73 chwyty w trzech poziomach** (lista przewija się gładzikiem albo kółkiem, nagłówki
  dzielą ją na poziomy):
  - **Podstawowe (25):** C, G, D, A, E, Am, Em, Dm, F (łatwy), A7, D7, E7, G7, C7, H7, Em7,
    Am7, Cmaj7, Fmaj7, Asus2, Asus4, Dsus2, Dsus4, Esus4, Cadd9,
  - **Średniozaawansowane (24):** pełne barré F, Hm, H, B (polskie B = ang. B♭), Fm, Gm, Cm,
    F#m, F#, C#m, a także Dm7, Hm7, Dmaj7, Amaj7, Emaj7, Gmaj7, G6, A6, Gsus4, Csus2,
    Csus4, G/H, Am (barré) i A (barré),
  - **Profesjonalne (24):** C#, G#, G#m, C (barré), D (barré), F#7, F#m7, Gm7, Fm7, Cm7,
    C#m7, Bmaj7, E6, Dm6, E9, A7sus4, D7sus4, E7sus4, Hdim, Cdim, Hm7b5, Adim7, Caug, Eaug.
  Każdy ma diagram, palce, opis i wskazówkę, a w nagłówku widać jego poziom. Chwyty wysoko
  na gryfie (np. D barré na 5. progu) diagram pokazuje od ich progu, z numerem progu z boku.
  **Zielony ptaszek** = akord zaliczony (zagrałeś go dobrze). Link **wyzeruj** obok
  „zaliczone N” (nad listą) kasuje wszystkie ptaszki. Kliknij dwa razy, bo pierwsze
  kliknięcie tylko pyta „wyzerować?” (pytanie znika po 3 s).
- **Rozpoznaj automatycznie** (pierwsza pozycja listy albo klawisz **R**) — aplikacja
  prosi: „Zagraj pierwszy chwyt”. Złap dowolny akord i uderz we wszystkie struny. Gdy go
  rozpozna (zwykle w niecałą sekundę), pokaże ten chwyt ze wszystkimi instrukcjami:
  diagram, „Jak złapać” i ocenę dźwięku. Zmienisz chwyt i uderzysz, a widok przełączy się
  na nowy. Wybrzmiewanie i pojedyncze struny niczego nie zmieniają. Akord, którego nie ma
  w aplikacji (np. B7), zostanie nazwany na dolnym pasku. Tryb wyłączasz, wybierając chwyt
  z listy (albo klawiszem R). Chwyty o tych samych dźwiękach (F i F (łatwy), Am i Am (barré))
  pokazują się w łatwiejszej wersji. Rozpoznawanie jest ostrożne: gdy dodatkowy dźwięk
  bogatszego akordu może być tylko alikwotem (np. F# w Gmaj7), pokaże prostszy akord
  (G zamiast Gmaj7, G zamiast G7, E7 zamiast E9). Ocena konkretnego chwytu (lista, Ćwiczenia,
  Piosenki, Własne) rozróżnia je dokładnie.
- **Diagram chwytu** (jak w śpiewniku): pionowe linie to struny — po lewej gruba E (struna 6),
  po prawej cienka e (struna 1); poziome linie to progi, biała belka u góry to siodełko.
  Białe kółko z numerem = palec (**1** wskazujący, **2** środkowy, **3** serdeczny,
  **4** mały), **X** = nie graj tej struny, **O** = pusta struna, pasek = **barré**.
- **„Jak złapać”** — palec po palcu: struna i próg.
- **„Słychać w mikrofonie”** — 12 słupków dźwięków; brakujące dźwięki akordu są czerwone,
  a struny, które pewnie są stłumione, świecą na czerwono na diagramie.
- **Ocena uderzenia** — jedno uderzenie = jedna ocena. Program ocenia akord w pierwszych
  ~1,5 s po uderzeniu i potem już nie zmienia zdania, gdy akord wybrzmiewa (cienkie struny
  cichną szybciej, więc wcześniej potrafił napisać „dobrze”, a chwilę później „źle”).
  Nowe uderzenie, także w górę, zaczyna ocenę od nowa.
- **Posłuchaj** (albo klawisz **P**) — aplikacja zagra ten chwyt: najpierw uderzenie,
  potem **struna po strunie** (grająca struna świeci na niebiesko na diagramie), na koniec
  znowu uderzenie. Tak ma brzmieć, gdy złapiesz go dobrze.
- **Losuj** — losowy akord do ćwiczenia; **Ćwicz zmiany** — przejście do ćwiczenia
  z tym akordem.

### 2. Ćwiczenia — przeskakiwanie między chwytami

**„Dzyń” za dobry akord:** gdy w Chwytach (poza automatycznym rozpoznawaniem) zagrasz chwyt
dobrze, a w Ćwiczeniach trafisz akord, zabrzmi krótki dzwoneczek (G6), zawsze tylko raz. W Chwytach
kolejny dzwonek zabrzmi dopiero po zmianie chwytu, po źle zagranym uderzeniu albo po chwili ciszy. Dźwięk jest dobrany tak,
żeby nie mieszał w ocenie i sam niczego nie „zaliczał”. Sprawdziłem to na wszystkich chwytach
i 36 zmianach z ćwiczeń.

**Oko (podpowiedzi):** przycisk z okiem obok Startu (albo klawisz **H**) chowa diagramy
chwytów. Zostają same nazwy i przekreślone oko, więc ćwiczysz z pamięci. Ustawienie się
zapamiętuje.

**Losowe chwyty** (na samej górze listy) — program losuje 10 chwytów (domyślnie z podstawowych), za
każdym razem w innej kolejności. Pierwsze dwa widzisz od razu jako „teraz” i „następny”.
Grasz je po kolei, a po 10. chwycie ćwiczenie się kończy i dostajesz wyniki. Działa w obu
trybach: „Zmiany na czas” (pierwszy chwyt + 9 mierzonych zmian) i „Z metronomem”
(10 taktów). Dwa kolejne chwyty nigdy nie są prawie takie same (np. A → A7) ani nie mają
tych samych dźwięków (np. Asus2 → Esus4), żeby zmiana nie zaliczyła się sama.

**Filtr chwytów:** po wybraniu „Losowe chwyty” panel po prawej ma zakładki poziomów
(**Podstawowe | Średnie | Pro**, przy nazwie liczba zaznaczonych), a pod nimi chwyty danego
poziomu jako przyciski. Zaznaczone (białe) biorą udział w losowaniu, a kliknięcie dodaje albo
usuwa chwyt. Możesz łączyć chwyty z różnych poziomów. Żółta kropka oznacza barré (palec
przyciska co najmniej 4 struny). Szybkie zestawy to **Podstawowe** (domyślnie),
**Bez barré** i **Wszystkie** (73). **Resetuj** (obok licznika „x z y”) odznacza wszystkie
chwyty, więc możesz zaznaczyć od zera tylko te, które chcesz. Do losowania potrzeba co najmniej
2 wyraźnie różnych chwytów. Dopóki ich nie zaznaczysz, panel o tym przypomina, a Start nie
rusza. Wybór zapisuje się i zostaje po zamknięciu aplikacji.

**Własne przejście** — przycisk **+ Własne przejście** pod listą otwiera edytor: wybierasz
2–4 chwyty (pigułki z poziomami Podstawowe / Średnie / Pro albo lupa), które grasz po kolei
w kółko (po ostatnim wraca pierwszy). Kliknięcie kafelka usuwa chwyt. Program nie zapisze
przejścia, w którym dwa sąsiednie chwyty brzmią prawie tak samo (np. A i A7, Asus2 i Esus4),
bo takiej zmiany nie da się sprawdzić. Twoje przejścia są na końcu listy (poziom „własne”),
działają w obu trybach i zostają po zamknięciu aplikacji. Przy zaznaczonym: **✎** poprawia,
**×** usuwa (drugie kliknięcie „Usuń?” potwierdza).

**Wyzeruj wyniki** (link w prawym górnym rogu listy ćwiczeń) kasuje rekordy, czasy przy
ćwiczeniach i ostatnie wyniki. Kliknij dwa razy (pierwsze pyta „wyzerować?”). Łączny czas
ćwiczeń i seria dni w Postępach zostają.

14 ćwiczeń, od łatwych (Em ↔ G, Am ↔ C) do trudnych (C → G → Am → F). Lista się przewija. Dwa tryby:

- **Zmiany na czas** — naciśnij **Start** (albo spację). Po odliczaniu 3-2-1 złap pierwszy
  akord. Gdy program go usłyszy, od razu pokazuje następny — zmieniaj jak najszybciej.
  Mierzy czas każdej z 10 zmian: na ekranie widać zegar, słupki czasów i średnią.
  Na koniec: średni czas zmiany, najlepsza zmiana, pudła, ile zmian na minutę
  i odznaka **„Nowy rekord!”**, gdy pobijesz swój wynik.
- **Z metronomem** — metronom stuka (pierwsze uderzenie taktu wyżej), a akord zmienia się
  co takt: co 4 albo co 2 uderzenia. Tempo zmieniasz przyciskami **−** / **+** (albo
  klawiszami - i +). Program sprawdza, czy w każdym z 8 taktów zagrałeś właściwy akord
  i jak szybko po „raz”. Na koniec podpowiada, czy przyspieszyć, czy zwolnić.

Czas zmiany liczony jest od pokazania akordu do momentu, w którym pierwszy raz go słychać
(dokładność ok. ±0,3 s — na tyle pozwala analiza dźwięku).

### 3. Piosenki — nauka bicia i akordów

Trzy kategorie (przełącznik nad listą):

- **Polskie** to 6 utworów Dawida Podsiadły (Trofea, Nie ma fal, Najnowszy klip,
  Pastempomat, Małomiasteczkowy, W dobrą stronę) i klasyka przy ognisku (Dżem: Wehikuł
  czasu, Whisky; Budka Suflera: Jolka, Jolka pamiętasz; Perfect: Autobiografia).
  Akordy pochodzą ze śpiewnika spiewnik.wywrota.pl. Utwory, które w oryginale wymagają
  trudnych akordów z barré (fis, cis, B), są przeniesione do łatwiejszej tonacji. W opisie
  piosenki jest napisane, jak zagrać jak w oryginale (z kapodastrem). Uwaga: przy grze
  z kapodastrem aplikacja nie rozpozna akordów, bo słyszy inne dźwięki.
- **Zagraniczne** to 12 utworów (Knockin' on Heaven's Door, Zombie, Stand By Me, Let It Be…, Far From Any Road – motyw z True Detective).
- **Kolędy** to 10 najpopularniejszych kolęd **z pełnym tekstem** (3 zwrotki) i akordami nad
  sylabami: Wśród nocnej ciszy, Bóg się rodzi, Cicha noc, Lulajże Jezuniu, Przybieżeli do
  Betlejem, Dzisiaj w Betlejem, Gdy się Chrystus rodzi, Pójdźmy wszyscy do stajenki, Jezus
  malusieńki, Mizerna cicha. Ich teksty są w domenie publicznej: to kolędy ludowe albo
  teksty autorów zmarłych ponad 70 lat temu (Karpiński, Lenartowicz, Maszyński, Żabczyc).
  Teksty sprawdziłem w Wikiźródłach i śpiewniku wywrota.pl (pisownia uwspółcześniona).
  Większość kolęd jest w metrum 3/4 (bicie ↓ ↓ ↓, „raz-dwa-trzy”). W kolędach akord zmienia
  się często, nawet co sylabę, a każdy akord to osobny krok. Dlatego po wejściu w Kolędy
  włącza się tryb **Krok po kroku**. Tryb w tempie też działa, ale wtedy każda zmiana akordu
  trwa cały takt, więc kolęda idzie wolniej niż przy śpiewaniu. Przycisk **Edytuj tekst**
  tworzy Twoją kopię kolędy w `dane/teksty/` (np. żeby dopisać zwrotki). Gdy usuniesz ten
  plik, wróci wersja wbudowana.

Tempo i bicie polskich piosenek to moja propozycja (śpiewniki ich nie podają). Jeśli
oryginał brzmi inaczej, ustaw wolniejsze albo szybsze tempo.

**Tryby gry** (w panelu „Jak grać”; klawisz **Z** przełącza):

- **W tempie z biciem** (domyślny) — piosenka idzie sama, takt po takcie, z metronomem,
  a każdy akord trwa jeden takt (jedno pełne bicie). Najpierw jest jeden takt odliczania.
  Na pasku bicia podświetla się uderzenie, które jest **teraz**. Twoje uderzenia
  kolorują pola:
  **zielone** – w rytm, **żółte** – za wcześnie / za późno, **czerwona strzałka** –
  pominięte uderzenie, **czerwona kropka** – uderzenie w pauzie (·). Panel po prawej
  pokazuje na bieżąco, ile uderzeń jest w rytm i w ilu taktach był dobry akord. Ma też
  wskaźnik „za wcześnie ↔ za późno” i podpowiedź trenera, np. „Gubisz ruchy w górę”
  albo „Spieszysz się”. Na końcu dostajesz podsumowanie i maksymalnie 3 rzeczy do poprawy.
  Tempo: **60% / 80% / 100%** oryginału (albo klawisze **+ / −**). Zacznij od 60%.
  Kierunku uderzenia (↓ czy ↑) mikrofon nie rozpozna pewnie, więc pilnuj strzałek sam.
  Ocenia się rytm i akordy.
- **Stop = pauza.** Gdy zatrzymasz piosenkę, w miejscu przycisku Graj pojawią się dwa
  piktogramy: **⏮** (na początek) i **▶** (dalej, od miejsca zatrzymania). **⏮** cofa
  piosenkę na początek i przywraca zwykłe przyciski „Posłuchaj” i „Graj”, więc nową grę
  zaczynasz przyciskiem Graj. Te same dwie opcje są w panelu „Pauza” jako duże wiersze,
  które też można kliknąć.
  W trybie w tempie wznawiasz od początku przerwanego taktu, po jednym takcie odliczania.
  Wyniki wcześniejszych taktów zostają. W trybie krok po kroku wracasz do tego samego
  akordu i uderzenia, a akord jest sprawdzany jeszcze raz.
  Klawisze: **spacja** = dalej, **R** = na początek.
- **Posłuchaj też ma pauzę:** w trakcie odsłuchu przycisk zmienia się w **Pauza**.
  Po zatrzymaniu pojawiają się te same piktogramy: **⏮** cofa odsłuch na początek
  (wraca przycisk „Posłuchaj”), a **▶** gra dalej od początku przerwanego taktu. Klawisz **P**: pauza / dalej. Tekst i diagramy zostają
  w miejscu zatrzymania.
- **Krok po kroku** (dawne „Czekam na akord”) — bez tempa i bez pośpiechu. Program
  pokazuje po kolei **każde uderzenie** wzoru bicia: dużą strzałkę **W DÓŁ ↓** albo
  **W GÓRĘ ↑**, numer uderzenia (np. 3 z 6) i krótką wskazówkę, jak je zrobić, np. „w dół od
  struny 5 – grubszych nie zahaczaj”, „w górę lżej, 3–4 cienkie struny”, „przed tym
  uderzeniem pauza – ręka mija struny”. Potem **czeka, aż je zagrasz**, i dopiero wtedy
  pokazuje następne. Na pasku bicia podświetla się bieżące uderzenie, a zagrane robią się
  zielone. Na każdym nowym akordzie po pierwszym uderzeniu sprawdza, czy akord brzmi dobrze.
  Jeśli nie, prosi: „popraw palce i uderz jeszcze raz” i czeka. Żadne uderzenie nie
  przepadnie, a piosenka nie pójdzie dalej, dopóki nie zagrasz całego bicia na każdym
  akordzie. Na koniec dostajesz liczbę zagranych uderzeń, liczbę poprawek akordu i
  najtrudniejszą zmianę. Czasu się tu nie mierzy.
  Kierunku uderzenia (↓/↑) mikrofon nie rozpozna. Sprawdziłem to: nawet na czystym
  dźwięku z syntezatora uderzenia w dół i w górę brzmią zbyt podobnie. Dlatego kierunku
  pilnujesz sam, patrząc na strzałkę.

**Metronom a głośniki:** gdy dźwięk idzie z głośników MacBooka, metronom klika tylko
w takcie odliczania, bo kliknięcia z głośnika mikrofon brałby za uderzenia w struny.
W słuchawkach metronom gra przez całą piosenkę. Słuchawki Bluetooth (np. AirPods)
opóźniają dźwięk. Jeśli w słuchawkach Bluetooth program stale pisze „Spóźniasz się”,
to wina tego opóźnienia. Wtedy lepiej użyć słuchawek na kabel.

**Tekst piosenki z akordami nad sylabami.** Tekstów nie mogę dołączyć do aplikacji, bo są
chronione prawem autorskim. Możesz je wpisać sam, np. ze swojego śpiewnika:

1. Kliknij **Dodaj tekst**. Aplikacja utworzy plik `dane/teksty/<piosenka>.txt`
   z gotowymi akordami i otworzy go w TextEdit.
2. Zamień „tekst...” na słowa piosenki. Akord w [nawiasie] stawiaj tuż przed sylabą,
   na której go zmieniasz:
   ```
   # Zwrotka
   [Am]Pierwsze słowa [F]dalej tekst [C]i tak da[G]lej
   [Am:2]ten akord trwa dwa takty
   // komentarz – pomijany
   ```
   Każdy akord to jeden takt. Możesz pisać po polsku: a = Am, e = Em, d = Dm, h = Hm.
3. Zapisz plik (⌘S). Gitas wczyta go sam. Zamiast kafelków akordów zobaczysz bieżącą
   linijkę tekstu z akordami nad słowami (bieżący akord podświetlony) i następną
   linijkę pod spodem. Niżej, jak dotąd, są diagramy: jak złapać bieżący i następny chwyt.
   Gdy plik z tekstem istnieje, piosenka idzie według akordów z tekstu.

**Twoje piosenki (budowanie z klocków, jak w Scratchu – w spokojnych szarościach) i usuwanie:**

- **Zbuduj piosenkę** (przycisk na samym dole listy) pyta o nazwę i otwiera edytor z klockami:
  - **kolorowe klocki-części:** Wstęp, Zwrotka, Przed refrenem, Refren, Przejście, Solo
    i Zakończenie. Klik dodaje klocek za zaznaczonym (albo na końcu),
  - **akordy z palety** dopisują się do zaznaczonego klocka (każdy akord to jeden takt);
    nad paletą wybierasz poziom: **Podstawowe / Średnie / Pro**,
  - **na pasku klocka:**
    - **powtórz − 2× +** ustawia, ile razy część się powtarza,
    - **∞ do Dalej** sprawia, że część kręci się w kółko, dopóki w czasie gry nie naciśniesz
      **Dalej** (przycisk w miejscu „Posłuchaj” albo Enter / D),
    - **↑ ↓** przesuwa klocek,
    - **⧉** kopiuje go (np. drugi refren),
    - **×** usuwa go (po potwierdzeniu),
  - **klik w akord w klocku** zaznacza go: ◀ ▶ przesuwa, „usuń akord” kasuje,
  - na górze ustawiasz nazwę, wykonawcę (ołówki), tempo i kategorię,
  - **własne bicie:** wybierasz metrum (4/4, 3/4, 6/8), a potem klikasz pola z liczeniem
    („1 i 2 i…”). Każde kliknięcie zmienia pole: **↓** (w dół) → **↑** (w górę) → **·**
    (pauza). Przycisk **„wzór ↻”** wstawia po kolei gotowe bicia dla wybranego metrum,
    które możesz potem poprawić,
  - stos klocków przewijasz gładzikiem albo kółkiem myszy,
  - **Zapisz** dodaje piosenkę do listy. Grasz ją jak każdą inną, w obu trybach.
- **Usuwanie:** przy zaznaczonej piosence jest **×**. Pierwsze kliknięcie pokazuje „Usuń?”,
  drugie usuwa. Twoje piosenki znikają na stałe. Wbudowane są tylko chowane i wracają
  linkiem **„przywróć usunięte (n)”** w nagłówku listy. Twoją piosenkę poprawisz
  przyciskiem **✎**. W kategorii musi zostać co najmniej jedna piosenka.
- **Wyzeruj zagrane** (link w prawym górnym rogu listy piosenek) zdejmuje ptaszki „zagrane”
  i najlepsze wyniki piosenek. Kliknij dwa razy (pierwsze pyta „wyzerować?”). Łączny czas
  ćwiczeń w Postępach zostaje.
- **Listy się przewijają** (dwa palce na gładziku albo kółko myszy), bez przełączania stron.

Przy każdej piosence:

- **Bicie** — pasek z rytmem jednego taktu: liczenie „1 i 2 i 3 i 4 i” (albo „1–6” w metrum
  6/8) i strzałki: **↓** uderzenie w dół, **↑** w górę, **·** ręka przechodzi bez uderzenia.
- **Posłuchaj** (albo klawisz **P**) — aplikacja zagra pierwszą część piosenki gitarą
  (syntezator, bez nagrań) z tym biciem i w tym tempie. Gdy piosenka ma tekst (kolędy albo
  Twój plik), zagra pierwszą zwrotkę z refrenem takt po takcie, a **tekst idzie za
  muzyką**: podświetla się akord nad sylabą, która właśnie gra, i linijki same się zmieniają.
- **YouTube ↗** — otwiera w przeglądarce wyszukiwanie oryginalnego nagrania.

Podczas odsłuchu (w Chwytach i Piosenkach) aplikacja **nie ocenia mikrofonu** — żeby nie
„zaliczyć” akordu, który sama zagrała z głośników. Mikrofon wraca chwilę po zakończeniu.

### 4. Własne — Twój układ chwytów w pętli

Sam „programujesz”, jakie chwyty grać i w jakiej kolejności:

- **Lista po lewej** zawiera wszystkie 73 chwyty, podzielone na poziomy i przewijane.
  Kliknięcie (**+**) dopisuje chwyt na koniec układu. Gdy zaznaczysz kafelek, nowy chwyt
  wstawi się zaraz za nim.
- **Kafelki układu** pokazują Twoją kolejność (do 22 chwytów). Strzałka ↻ na końcu znaczy,
  że po ostatnim chwycie wracasz do pierwszego. Kliknij kafelek, żeby go zaznaczyć:
  **◀ ▶** przesuwa go w lewo albo w prawo, **Usuń** go kasuje (albo klawisz Backspace),
  a **Wyczyść** usuwa cały układ.
- **Posłuchaj** (ikona głośnika, albo klawisz **P**) zagra Twój układ na syntezatorze
  gitary, z głośników laptopa albo w słuchawkach. Każdy chwyt to jeden takt bicia, a grany
  kafelek się podświetla. Diagram pokazuje grany chwyt. W trakcie przycisk zmienia się
  w **Pauza**, a po zatrzymaniu masz dwa piktogramy: **⏮** wraca na początek (znów przycisk
  „Posłuchaj”), a **▶** gra dalej od chwytu, na którym zatrzymałeś.
- **Start** (albo spacja) gra układ **w pętli**. Masz dwa tryby:
  - **Czekam na akord**: następny chwyt pojawia się, gdy usłyszę bieżący,
  - **Z metronomem**: chwyt zmienia się co takt (co 4 albo co 2 uderzenia). Tempo ustawiasz
    przyciskami − / + (albo klawiszami + i −).
  Panel pokazuje numer pętli, który chwyt teraz grasz, średni czas zmiany albo procent
  trafionych taktów. **Stop** (albo spacja) to pauza: zamiast Startu pojawiają się **⏮**
  (od początku, znów przycisk „Start”) i **▶** (dalej od chwytu, na którym zatrzymałeś;
  z metronomem najpierw krótkie odliczanie). Spacja w pauzie też gra dalej.
- **Oko** obok Startu (albo klawisz **H**) chowa podpowiedzi. Zamiast diagramów widać wtedy
  tylko nazwy chwytów (oko jest przekreślone), więc grasz z pamięci. Kliknij jeszcze raz,
  żeby pokazać podpowiedzi.
- **Zapisane układy z własną nazwą:** przycisk **Zapisz** przy tytule otwiera okienko,
  w którym wpisujesz nazwę (można używać polskich liter). Podpowiedź to chwyty układu.
  Zapisują się chwyty, tryb, tempo i „co ile uderzeń”. Gdy zmienisz wczytany układ, przycisk
  zmienia się w **Zapisz zmiany** (nazwa zostaje). Kliknięcie w tytuł (ołówek) zmienia
  nazwę. **Wyczyść** zaczyna nowy układ, więc nie nadpisze zapisanego.
- **Lewa karta → „Zapisane”** pokazuje listę Twoich układów (do 200, przewijana gładzikiem albo kółkiem).
  Kliknięcie wczytuje układ, **✎** zmienia nazwę, a **×** usuwa po potwierdzeniu („Usuń?”).
  **„Zapisz obecny układ jako nowy”** zawsze dodaje nową pozycję.
- Wszystko (zapisane układy, ostatnio wczytany układ, podpowiedzi) zostaje po zamknięciu
  aplikacji.

### 5. Postępy — statystyki

- kafelki: łączny czas ćwiczeń, liczba sesji, najszybsza zmiana, seria dni z rzędu,
- **wykres średniego czasu zmiany** z każdej sesji (niżej = szybciej) — dla wszystkich
  ćwiczeń albo wybranego z listy po lewej, z informacją, o ile przyspieszyłeś,
- opanowane akordy osobno dla każdego poziomu (pasek postępu i lista zaliczonych),
- ostatnie sesje.

Postępy zapisują się w pliku `dane/postepy.json` w folderze aplikacji (zostają tylko
na tym komputerze). Żeby zacząć od zera, wystarczy usunąć ten plik.

### Stroik (okienko)

Szarpnij **jedną pustą strunę**: duża nazwa dźwięku, struna, skala jak fala dźwięku
(zielony środek = nastrojona), odchyłka w centach i rada **„Za nisko → napnij strunę”** /
**„Za wysoko → poluzuj strunę”** / **„Nastrojona!”**. Kafelki strun robią się zielone po
nastrojeniu. Strój standardowy: **E A D G H e** — 82, 110, 147, 196, 247, 330 Hz.
Zamykasz krzyżykiem, kliknięciem obok, **T** albo **Esc**.

---

## Oszczędzanie baterii

- Gdy nic się nie dzieje, ekran odświeża się tylko 6 razy na sekundę. Przy graniu,
  ćwiczeniu i w stroiku odświeża się 20 razy na sekundę.
- Obraz trafia na ekran przez kartę graficzną, a nie przez procesor.
- Gdy okno jest w Docku, ukryte (⌘H), całkiem zasłonięte albo ekran jest zablokowany,
  aplikacja nic nie rysuje, a mikrofon odpoczywa (chyba że trwa ćwiczenie albo piosenka).
- Wyciszony mikrofon (**M**) to też mniej pracy dla procesora.

Pomiar na MacBooku Air: stara wersja zużywała ~100–140% procesora (ponad cały rdzeń).
Nowa zużywa ~1% w tle, ~11% przy otwartym oknie bez grania i ~30% przy graniu
albo otwartym stroiku.

## Klawisze

| Klawisz | Działanie |
|---|---|
| **1 2 3 4 5** | sekcje: Chwyty, Ćwiczenia, Piosenki, Własne, Postępy |
| **H** | Ćwiczenia i Własne: schowaj / pokaż podpowiedzi (gra z pamięci) |
| **Backspace** | Własne: usuń zaznaczony (albo ostatni) chwyt z układu |
| **← → ↑ ↓** | poprzedni / następny element listy |
| **spacja** | start / stop ćwiczenia albo piosenki |
| **Z** | Ćwiczenia: na czas ↔ z metronomem; Piosenki: w tempie ↔ krok po kroku |
| **+ / −** | tempo metronomu (Ćwiczenia) / tempo piosenki 60–100% (Piosenki) |
| **L** | losuj akord (w sekcji Chwyty) |
| **R** | Chwyty: rozpoznaj automatycznie (wł./wył.); w otwartym stroiku: wyczyść ptaszki |
| **P** | posłuchaj chwytu / piosenki |
| **T** | stroik |
| **M** | wycisz / włącz mikrofon (to samo co kliknięcie kwadratu w prawym dolnym rogu; działa też **W**) |
| **Esc** | zamknij wyszukiwanie / edytor / stroik, zatrzymaj ćwiczenie |
| **Enter** | w otwartej wyszukiwarce: wybierz (dodaj) pierwszy wynik |
| **Q** | wyjście |

Nazewnictwo jest polskie: **H** to angielskie **B** (np. Hm = Bm). Krzyżyki zostają.

---

## Uprawnienia do mikrofonu (macOS)

macOS daje dostęp do mikrofonu **aplikacji, z której uruchamiasz program** — zwykle Terminalowi.

1. Przy pierwszym uruchomieniu kliknij **Pozwól** w okienku „Terminal chce uzyskać dostęp
   do mikrofonu”.
2. Jeśli kliknąłeś „Nie pozwalaj”: **Ustawienia systemowe → Prywatność i ochrona →
   Mikrofon** → włącz **Terminal**, potem zamknij Terminal (⌘Q) i otwórz ponownie.
3. Objaw braku uprawnień: fala głośności stoi i pojawia się komunikat „Mikrofon daje samą ciszę”.

```bash
tccutil reset Microphone com.apple.Terminal
```

### Wskazówki

- Trzymaj gitarę ok. 0,5–1 m od MacBooka.
- Metronom gra przez aktualne wyjście dźwięku (głośniki albo słuchawki). W słuchawkach
  kliknięcia nie przeszkadzają mikrofonowi.
- Gdy w pokoju jest głośno (rozmowa, muzyka), ocena może skakać.

---

## Dodatkowe opcje

```bash
uv run gitara --section 2         # start w sekcji (1–5)
uv run gitara --chord Am          # start od wybranego akordu
uv run gitara --tuner             # start z otwartym stroikiem
uv run gitara --list-audio        # lista mikrofonów
uv run gitara --audio-device 1    # inny mikrofon (numer z listy)
uv run gitara --log-audio         # wypisuj w Terminalu, co program słyszy
```

Testy (bez mikrofonu, na syntetycznej gitarze):

```bash
uv run python tests/test_practice.py
```

```bash
uv run python tests/test_feedback_synth.py
```

```bash
uv run python tests/test_audio_synth.py
```

```bash
uv run python tests/test_synth.py
```

```bash
uv run python tests/test_strum_judge.py
```

```bash
uv run python tests/test_rhythm.py
```

```bash
uv run python tests/test_auto_chord.py
```

```bash
uv run python tests/test_guided.py
```

```bash
uv run python tests/test_loop.py
```

```bash
uv run python tests/test_song_parts.py
```

Baza chwytów (poziomy, palce, barré) i rozróżnianie chwytów na syntetycznej gitarze:

```bash
uv run python tests/test_chords_db.py
```

Wyszukiwarka, resety i własne przejścia (klikanie i pisanie jak użytkownik):

```bash
uv run python tests/test_search_reset.py
```

Tryby (Pierwsze kroki / Początkujący / Średni / Pro) – co jest widoczne w każdym:

```bash
uv run python tests/test_modes.py
```

Wcześniejsza wersja z kamerą (wykrywanie dłoni) dalej jest w projekcie: `uv run gitara-kamera`
(wymaga uprawnienia do kamery dla Terminala).

---

## Wysyłanie komuś (gotowa paczka)

```bash
./zbuduj_paczke.sh
```

Tworzy `dist/Gitas-macOS.zip` (ok. 190 MB): samodzielną **Gitas.app** z Pythonem i bibliotekami
w środku oraz plik „Jak zainstalować.txt”. Odbiorca nie potrzebuje Terminala, Pythona ani
internetu. Wymagania: Mac z procesorem Apple (M1 i nowsze), macOS 13 lub nowszy.

- W paczce **nie ma Twoich danych** (postępów, wpisanych tekstów piosenek) ani ścieżek z tego
  komputera. Skrypt to sprawdza i przerywa, jeśli coś by zostało.
- U odbiorcy postępy zapisują się w `~/Library/Application Support/Gitas`.
- Aplikacja jest podpisana tylko lokalnie (bez płatnego konta Apple Developer), więc przy
  pierwszym uruchomieniu macOS ostrzega: prawy klik → Otwórz albo Ustawienia systemowe →
  Prywatność i ochrona → „Otwórz mimo to”. Opisane jest to w instrukcji w paczce.
- Zip jest za duży na e-mail. Wyślij przez AirDrop, Dysk Google, iCloud Drive albo WeTransfer.
- Po zmianach w programie uruchom skrypt ponownie, żeby paczka miała najnowszą wersję.

## Instalacja od zera (na innym Macu)

1. Zainstaluj **uv**:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
   i otwórz Terminal ponownie.
2. W folderze projektu uruchom `uv run gitara` — uv sam pobierze Pythona i biblioteki
   (jednorazowo, potrzebny internet). Potem internet nie jest potrzebny.

---

## Budowa programu

```
src/gitara/
  learn_app.py   główna aplikacja: pętla okna, sekcje, klawisze, mysz, zapis wyników
  audio.py       mikrofon (wątek w tle) + analiza: głośność, chromagram, wysokość dźwięku
  theory.py      nuty, szablony akordów, polskie nazwy (H)
  chords_db.py   baza 73 chwytów w 3 poziomach: progi, palce, barré, opisy
  feedback.py    ocena akordu (co stłumione / obce), „jedno uderzenie = jedna ocena”,
                 szybki test „czy słychać akord”
  tuner.py       stroik
  practice.py    ćwiczenia: lista, „Zmiany na czas”, „Z metronomem”
  metronome.py   metronom (kliknięcia w strumieniu audio, równy rytm)
  guitar_synth.py  syntezator gitary (Karplus-Strong): podgląd chwytów i piosenek
  player.py      odtwarzacz podglądów (+ wyciszenie oceny mikrofonu w trakcie)
  macwin.py      okno i menu macOS (zamknij / minimalizuj / pełny ekran, ⌘Q),
                 oszczędne wyświetlanie obrazu przez kartę graficzną
  koledy.py      kolędy z tekstem (domena publiczna) i akordami nad sylabami
  songs.py       piosenki (kategorie, akordy, części, bicie, tempo) i tryb „krok po kroku” (czeka na każde uderzenie)
  loop.py        zakładka „Własne”: Twój układ chwytów w pętli
  sfx.py         delikatne „dzyń” przy dobrym akordzie
  rhythm.py      tryb „w tempie z biciem”: ocena każdego uderzenia i podpowiedzi
  lyrics.py      teksty z Twoich plików (dane/teksty/*.txt), akordy nad sylabami
  progress.py    zapis postępów i statystyki (dane/postepy.json)
  ui/shell.py          pasek zakładek + składanie ekranu + okienko stroika
  ui/chords_view.py    sekcja Chwyty
  ui/practice_view.py  sekcja Ćwiczenia
  ui/songs_view.py     sekcja Piosenki
  ui/song_editor.py    edytor „Zbuduj piosenkę”
  ui/chord_list.py     przewijana lista chwytów z poziomami (Chwyty, Własne)
  ui/builder_view.py   sekcja Własne (układanie chwytów, oko = schowaj podpowiedzi)
  ui/stats_view.py     sekcja Postępy
  ui/tuner_popup.py    stroik w okienku
  ui/common.py         wspólne elementy (listy, przyciski, pasek „Co słyszę”)
  ui/chord_diagram.py  diagram chwytu
  ui/theme.py          ciemny motyw: kolory, karty, cienie, ikony
  ui/text.py           napisy z polskimi znakami (czcionka SF Pro)
  app.py, camera.py, hands.py, ui/overlay.py   wersja z kamerą (etap 1)
tests/
  test_practice.py        ćwiczenia, metronom, piosenki, zapis postępów, rozpoznanie akordów
  test_feedback_synth.py  ocena chwytów i dokładność stroika
  test_audio_synth.py     rozpoznawanie akordów i nut
  test_synth.py           czy podglądy brzmią jak właściwe akordy i czy struny są nastrojone
macos/
  launcher.c, Info.plist, make_icon.py   aplikacja Gitas.app (budowana przez zbuduj_aplikacje.sh)
```
