---
name: lk-translate
description: Tłumaczy na polski stringi nieprzetłumaczone i fuzzy w po/content.pl.po (dokumentacja darktable, dtdocs), z terminologią według hierarchii słowników (darktable GUI pl.po → bieżący pl.po → dtdocs/po). Wyniki zapisuje jako fuzzy („wymaga edycji”) i odświeża lokalny Weblate. Używaj, gdy trzeba przetłumaczyć pliki PO, uzupełnić brakujące lub fuzzy tłumaczenia albo przygotować propozycje do przeglądu w lokalnym Weblate.
---

# lk-translate: tłumaczenie `po/content.pl.po`

Repozytorium: klon `dtdocs` (gałąź `weblate-pl`). Ścieżki poniżej są względne wobec jego katalogu głównego.
Narzędzia: `T=.claude/skills/lk-translate/scripts/potool.py` (Python, tylko biblioteka standardowa) oraz
`.claude/skills/lk-translate/scripts/weblate-sync.sh` (Git Bash). Uruchamiaj je z Git Bash.
Katalog roboczy przebiegu: `W=.claude/skills/lk-translate/.work/$(date +%Y%m%d-%H%M)` (ignorowany przez git).

## Zasady nadrzędne (bez wyjątków)

1. **Tłumacz wyłącznie wpisy nieprzetłumaczone i fuzzy.** Nie zmieniaj żadnego innego wpisu, nagłówka ani archiwum `#~`,
   nawet jeśli widzisz w nich błąd. Błędy zauważone gdzie indziej możesz najwyżej wymienić w raporcie.
   `potool apply` odrzuca każdą próbę zmiany innego wpisu.
2. **Każde tłumaczenie zapisuj jako fuzzy** („wymaga edycji” w Weblate). Projekt darktable nie przyjmuje tłumaczeń AI
   bez przeglądu człowieka. `potool apply` dodaje flagę sam; nigdy jej nie zdejmuj.
3. **Formatowanie oryginału przenoś bez zmian:** znaki `\n` i układ linii, początkowe i końcowe spacje,
   prefiksy Markdown na początku linii (`: `, `- `, `1. `, `#`, `>`), znaczniki `*`, `_`, `**`, ukośniki wsteczne
   (`\<`, `\_`), cele linków `](...)` (tłumaczysz tylko tekst w `[...]`), shortcody `{{< ... >}}`, znaczniki HTML,
   fragmenty kodu w backtickach (bez tłumaczenia ich zawartości), adresy URL, tabulatory, twarde spacje
   i inne znaki niedrukowane. **Bez żadnych wyjątków, także dla cudzysłowów:** “…” zostaje “…”, `"` zostaje `"`.
   Nie zamieniaj ich na polskie „…”, nawet jeśli tak jest w części istniejących tłumaczeń.
4. **NAKAZ: opcje programu w brzmieniu z polskiego tłumaczenia darktable.** Każdy fragment tekstu
   (podstring), który jest nazwą elementu interfejsu (pozycja menu, opcja konfiguracyjna, ustawienie w preferencjach,
   moduł, suwak, przycisk, lista rozwijana, wartość do wyboru, zakładka, widok), musi pochodzić z darktable `po/pl.po`:
   te same słowa, w tym samym szyku. Nie wolno go skracać, „poprawiać” stylistycznie, zastępować synonimem
   ani brać z poziomów 2 i 3, jeśli istnieje na poziomie 1.
   - **Brzmienie dosłowne** (ta sama forma, wielkość liter i interpunkcja), gdy etykieta stoi samodzielnie:
     nazwa w liście definicji (`nazwa\n: opis`), tytuł lub nagłówek, tekst w cudzysłowie lub backtickach,
     ścieżka menu, wartość do wyboru wymieniona jako taka.
   - **Odmiana dozwolona** w zwykłym zdaniu, jeśli wymaga jej polska składnia, ale tylko taka, jaką stosuje samo GUI:
     odmieniasz wyrazy etykiety (przypadek, liczba), bez zmiany słów i szyku. Wzorem są odmienione użycia
     w krótkich trafieniach `lookup` na poziomie 1, np. GUI ma „ciemnia” i „włącz gesty touchpada w ciemni”, więc piszesz
     „w ciemni”, a nie „w widoku ciemnia”. Jeśli GUI nie zawiera odmienionej formy danej etykiety, odmień ją
     zgodnie z gramatyką albo przebuduj zdanie (np. „w module X…”, „ustaw X na Y”; bez dodawania cudzysłowów,
     których nie ma w oryginale), jeśli odmiana byłaby niejednoznaczna lub zniekształcałaby nazwę.
   - Jeśli tłumaczenie GUI wydaje się błędne, i tak je zastosuj, a uwagę zapisz w `new_terms[].note`.
     Jeśli elementu nie ma w darktable `pl.po`, zgłoś go w `new_terms`.
   - `potool check` i `apply` egzekwują brzmienie dosłowne automatycznie dla nazw w listach definicji i dla tytułów.
     Etykiety w zwykłym tekście sprawdzasz sam poleceniem `lookup`.
5. **Nie twórz PR-ów i nie wypychaj do `origin` ani `lkarcz`.** Jedyny push to `local` (lokalny Weblate) w kroku 5.
   Do hosted Weblate plik wgrywa człowiek.

## Hierarchia terminologii

Dla każdego terminu technicznego lub fotograficznego (nazwy modułów, suwaków, opcji, widoków, pojęcia typu
„ekspozycja”, „zakres dynamiczny”, „profil monitora”) obowiązuje pierwsze trafienie w tej kolejności:

1. **darktable `po/pl.po`** (tłumaczenie interfejsu, https://github.com/darktable-org/darktable/blob/master/po/pl.po).
   Dla opcji programu obowiązuje NAKAZ z zasady 4: słowa z GUI, odmiana tylko taka jak w GUI.
2. **bieżący `po/content.pl.po`**: jak termin przetłumaczono już w dokumentacji (tylko wpisy przetłumaczone, bez fuzzy).
3. **dtdocs `po/`** (https://github.com/darktable-org/dtdocs/tree/master/po): upstreamowy `content.pl.po` z `origin/master`.
   Pliki innych języków (`--langs de,fr`) są tylko podpowiedzią, np. czy termin zostaje po angielsku. Nie rozstrzygają.
4. **Dopiero potem własna propozycja**, oparta na utrwalonych polskich terminach fotograficznych.
   Każdą taką propozycję zapisz w `new_terms` (patrz niżej).

Sprawdzaj terminy poleceniem (log jest potrzebny do raportu końcowego):
```
python $T lookup "termin" "inny termin" --log $W/lookup.jsonl
```
Wynik pokazuje dla każdego poziomu trafienia dokładne, krótkie (etykiety ≤ 8 słów) i w dłuższych tekstach
oraz wiersz `>>> rozstrzyga poziom: …` albo `>>> NIE ZNALEZIONO`. Ocena należy do Ciebie:
- Trafienie dokładne na wyższym poziomie wygrywa z każdym trafieniem niższego poziomu.
- Trafienia „krótkie” to frazy zawierające termin. Sprawdź, czy rzeczywiście tłumaczą ten termin w tym znaczeniu.
  Przy `msgctxt` wybierz kontekst pasujący do zdania.
- Jeśli słowniki są ze sobą niespójne, zastosuj hierarchię i odnotuj rozbieżność w `new_terms` (pole `note`).
- Nazwy własne, formaty i skróty (darktable, Lua, OpenCL, DNG, JPEG, sRGB) zostają bez zmian, chyba że słownik mówi inaczej.

## Przebieg

### 1. Synchronizacja z lokalnym Weblate
```
bash .claude/skills/lk-translate/scripts/weblate-sync.sh pre
```
Skrypt każe Weblate zatwierdzić i wypchnąć oczekujące zmiany, robi fast-forward klonu z `local/weblate-pl`
i pobiera `origin` (poziom 3 słownika). Jeśli zakończy się błędem, **zatrzymaj się i opisz problem użytkownikowi**.
Nie rozwiązuj rozjazdów gałęzi samodzielnie.

### 2. Wyciągnięcie stringów
```
python $T roundtrip          # musi dać 0 rozbieżności; inaczej przerwij (zmienił się format pliku)
python $T extract --out $W --batch-size 25
```
`$W/all.json` zawiera wszystkie wpisy do tłumaczenia, `$W/batch-NN.json` zawiera paczki. Każdy wpis ma `msgid`, `state`
(`untranslated`/`fuzzy`), `refs` (plik .md), `type`, a fuzzy dodatkowo `old_msgstr` i `previous_msgid`.
Jeśli nic nie ma do tłumaczenia, powiedz to i zakończ.

### 3. Tłumaczenie
- **Do ok. 40 stringów** tłumacz sam według `references/translator-brief.md`.
- **Powyżej** deleguj paczki subagentom (typ `general-purpose`, wszystkie w jednej wiadomości, żeby szły równolegle,
  maksymalnie 6 naraz; przy większej liczbie paczek rób kolejne tury). Prompt dla subagenta:
  > Przeczytaj `D:\repos\dtdocs_Hugo\dtdocs\.claude\skills\lk-translate\references\translator-brief.md` i wykonaj go dla paczki
  > `<pełna ścieżka do batch-NN.json>`. Wynik zapisz do `<ta sama ścieżka>.out.json`, a log wyszukiwań do `<ta sama ścieżka>.lookup.jsonl`.
  > Nie modyfikuj pliku PO. Na końcu podaj liczbę przetłumaczonych wpisów i listę wątpliwości.

  Po zakończeniu sprawdź, czy dla każdej paczki istnieje `.out.json`. Brakujące paczki przetłumacz sam
  albo zleć ponownie.
- Plik wyniku ma format:
  ```json
  {"translations": [{"msgid": "<dokładna kopia msgid>", "msgstr": "<tłumaczenie>"}],
   "new_terms": [{"en": "gain map", "pl": "mapa wzmocnienia", "note": "brak w słownikach; termin z ..."}]}
  ```

### 4. Kontrola i zapis
```
python $T check $W/*.out.json      # albo plik z własnymi tłumaczeniami
```
Popraw każde `ODRZUCONE` (błędy formatowania są twarde) i przejrzyj `OSTRZEŻENIE`. Potem:
```
python $T apply $W/*.out.json
```
`apply` zapisuje tylko poprawne wpisy jako fuzzy, usuwa z nich nieaktualne `#| msgid`, sprawdza integralność
(zmienione są wyłącznie zamierzone wpisy) i wynik `msgfmt -c`. Plik w formacie Weblate (LF, bez zawijania)
jest gotowy do wczytania. Kod wyjścia 2 oznacza, że część wpisów odrzucono; popraw je i uruchom `apply` jeszcze raz
tylko dla nich.

### 5. Aktualizacja lokalnego Weblate
```
bash .claude/skills/lk-translate/scripts/weblate-sync.sh post "lk-translate: N propozycji tłumaczeń (fuzzy)"
```
Skrypt robi commit `po/content.pl.po`, push do `local/weblate-pl` i `weblate updategit`, a potem porównuje statystyki
Weblate z plikiem. Jeśli zgłosi rozbieżność albo błąd, poproś użytkownika o Repozytorium → Pobierz w Weblate.

### 6. Raport końcowy (zawsze)
```
python $T report --logs $W/*.jsonl --translations $W/*.out.json
```
Podaj użytkownikowi:
1. Liczbę przetłumaczonych wpisów (z podziałem na dawne nieprzetłumaczone i fuzzy) oraz listę wpisów odrzuconych lub pominiętych.
2. **Tabelę terminów technicznych, których nie było w żadnym ze słowników z hierarchii**, z zaproponowanym tłumaczeniem.
   Dodaj też rozbieżności między słownikami.
3. Link do przeglądu: http://localhost:8080/projects/darktable-documentation/dtdocs-github/pl/ (filtr „Wymaga edycji”).
4. Przypomnienie: po przeglądzie i zatwierdzeniu w lokalnym Weblate plik do hosted Weblate wgrywa człowiek
   (`TRANSLATION-PL.md`, krok 5).
