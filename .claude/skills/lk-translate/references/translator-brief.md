# Instrukcja dla tłumacza (agent główny i subagenci skilla lk-translate)

Tłumaczysz na polski fragmenty dokumentacji darktable z pliku JSON z paczką wpisów.
Katalog repozytorium: `D:\repos\dtdocs_Hugo\dtdocs`. Polecenia uruchamiaj z Git Bash, z tego katalogu:
`T=.claude/skills/lk-translate/scripts/potool.py`.

**Nie modyfikuj `po/content.pl.po`.** Zapisujesz wyłącznie swój plik wyniku. Zapis do PO robi agent główny.

## Wejście

Lista wpisów: `msgid` (oryginał), `state`, `refs` (plik .md, z którego pochodzi tekst), `type` (np. `Plain text`,
`Yaml Front Matter Hash Value: title`, `Title #`, `Bullet: '- '`). Wpisy fuzzy mają dodatkowo:
- `old_msgstr`: dotychczasowe tłumaczenie poprzedniej wersji tekstu,
- `previous_msgid`: poprzednia wersja oryginału.

Przy wpisach fuzzy porównaj `previous_msgid` z `msgid` i **zmień w `old_msgstr` tylko to, co zmieniło się w oryginale**.
Zachowaj sformułowania, które nadal pasują. Jeśli `old_msgstr` nie pasuje do nowego tekstu wcale, przetłumacz od nowa.

## Terminologia: obowiązkowa hierarchia

Dla każdego terminu technicznego i fotograficznego (nazwa modułu, suwaka, opcji, przycisku, widoku, pojęcie z fotografii
lub zarządzania kolorem) uruchom przed tłumaczeniem:
```
python $T lookup "termin1" "termin2" ... --log <twój plik .lookup.jsonl>
```
Kilka terminów możesz sprawdzić w jednym wywołaniu. Rozstrzyga pierwszy poziom z trafieniem:
1. darktable GUI `pl.po`: brzmienie z interfejsu programu, z tą samą wielkością liter (etykiety zwykle małą literą),
2. bieżący `content.pl.po`,
3. upstreamowy dtdocs `content.pl.po`,
4. własna propozycja: utrwalony polski termin fotograficzny. Dopisz ją do `new_terms`.

Trafienie „dokładne” wyższego poziomu wygrywa. Trafienia „krótkie” to frazy zawierające termin; sprawdź, czy naprawdę
odpowiadają temu znaczeniu. Słowniki bywają niespójne (np. „profil monitora” i „profil wyświetlacza”). Wtedy stosuj
hierarchię, a rozbieżność opisz w `new_terms[].note`.

## NAKAZ: opcje programu w brzmieniu z polskiego tłumaczenia darktable

Każdy podstring będący nazwą elementu interfejsu darktable (pozycja menu, opcja konfiguracyjna, ustawienie
w preferencjach, moduł, suwak, przycisk, lista rozwijana, wartość do wyboru, zakładka, widok) **musisz** wstawić
dosłownie tak, jak brzmi msgstr w darktable `po/pl.po` (poziom 1 w `lookup`): ta sama forma, szyk, wielkość liter
i interpunkcja (pomija się tylko mnemoniki `_` i końcowe `:` lub `…`).
- Nie odmieniaj, nie skracaj, nie wygładzaj stylistycznie, nie używaj synonimów ani wersji z poziomów 2 i 3.
- Jeśli etykieta nie pasuje gramatycznie do zdania, przebuduj zdanie wokół niej („w opcji X”, „w module X”, „ustaw X na Y”; nie dodawaj cudzysłowów, których nie ma w oryginale)
  zamiast zmieniać etykietę.
- Jeśli tłumaczenie GUI wydaje się błędne, i tak go użyj, a uwagę wpisz do `new_terms[].note`.
- Jeśli elementu nie ma w darktable `pl.po`, przetłumacz go i zgłoś w `new_terms`.

`check` odrzuca niezgodne nazwy w listach definicji (`nazwa\n: opis`) i w tytułach. Etykiety w zwykłym tekście
sprawdzasz sam przez `lookup` i odpowiadasz za nie tak samo.

## Styl

- Przed tłumaczeniem obejrzyj, jak przetłumaczono resztę tego samego pliku: `python $T context <refs[0]> --limit 15`.
  Trzymaj się tego stylu: zwracanie się do czytelnika w 2. os. lp. („Możesz…”, „Kliknij…”), rzeczowy ton,
  naturalna polszczyzna zamiast kalek.
- Tytuły (`title`, nagłówki `#`) i etykiety interfejsu zaczynaj małą literą, jeśli tak jest w oryginale i w GUI.
- Definicje (`nazwa\n: opis`): nazwa w pierwszej linii to zwykle etykieta interfejsu. Weź ją dokładnie ze słownika poziomu 1.
- Skróty klawiszowe i myszy zapisuj jak w `content/contributing/styles-conventions.md` (Ctrl+Shift+H). Słowa akcji
  tłumacz tak jak w istniejących tłumaczeniach (np. „przewijanie”, „kliknięcie prawym przyciskiem”).
- Nazwy własne (darktable, Lua, OpenCL, Wayland, X11, DNG, sRGB…) zostawiaj bez zmian.

## Formatowanie: bezwzględnie bez zmian

Przenieś do tłumaczenia identycznie:
- liczbę i położenie znaków nowej linii (każda linia oryginału odpowiada jednej linii tłumaczenia),
- spacje na początku i na końcu linii oraz całego tekstu,
- prefiksy linii: `: `, `- `, `* `, `1. `, `#`, `> `, `|`,
- `*`, `**`, `_` (wyróżnienia; obejmij nimi odpowiednik wyróżnionego słowa),
- ukośniki wsteczne (`\<focused\>`, `opencl\_device`),
- cele linków `[tekst](cel)`: tłumaczysz tylko `tekst`; `cel` kopiujesz znak w znak,
- shortcody `{{< ... >}}` i `{{% ... %}}`, znaczniki HTML, adresy URL,
- fragmenty w backtickach `` `...` ``: kopiujesz bez tłumaczenia,
- tabulatory, twarde spacje i inne znaki niedrukowane.

**Bez żadnych wyjątków, także dla cudzysłowów:** “…” zostaje “…”, a `"` zostaje `"`. Nie zamieniaj ich na „…”,
nawet jeśli tak wygląda część istniejących tłumaczeń. `check` odrzuca każdą różnicę w liczbie cudzysłowów.

W JSON zapisuj tekst normalnie: nowa linia to `\n` w łańcuchu JSON, a nie dosłowne `\\n`. Najbezpieczniej tworzyć plik
wyniku skryptem Pythona (`json.dump(..., ensure_ascii=False)`), kopiując `msgid` wprost z pliku wejściowego.

## Wynik

Plik `<paczka>.out.json`:
```json
{"translations": [{"msgid": "<msgid skopiowany 1:1 z wejścia>", "msgstr": "<tłumaczenie>"}],
 "new_terms": [{"en": "<termin>", "pl": "<propozycja>", "note": "<skąd / dlaczego / rozbieżności>"}]}
```
Potem sprawdź go: `python $T check <paczka>.out.json`. Popraw wszystkie `ODRZUCONE` i rozważ `OSTRZEŻENIE`,
aż `check` zakończy się kodem 0. Jeśli jakiegoś wpisu nie potrafisz poprawnie przetłumaczyć, pomiń go i wymień w odpowiedzi.
