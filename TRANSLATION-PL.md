# Polskie tłumaczenie dtdocs: do czego służy to repozytorium i jak wygląda proces

> **English summary:** this repository (`lkarcz/dtdocs`) is a personal working copy used only to version
> a translation skill and the Polish translation workflow. It is **not** a place for pull requests.
> Translations reach darktable-org/dtdocs only by uploading `po/content.pl.po` to
> [hosted Weblate](https://hosted.weblate.org/projects/darktable-documentation/dtdocs-github/pl/),
> which then opens its own pull request. Pull requests opened here are closed automatically.

## Do czego służy to repozytorium

- Wersjonuje **skill tłumaczący** (instrukcje i narzędzia dla modelu, katalog `.claude/`) oraz ten opis procesu.
- Przechowuje historię polskiego pliku `po/content.pl.po` z lokalnego Weblate.
- **Nie służy do robienia pull requestów z tłumaczeniami**: ani do darktable-org/dtdocs, ani do tego repozytorium.
  W darktable-org/dtdocs pliki PO są w całości zarządzane przez Weblate
  (`content/contributing/translations-setup.md`). PR zmieniający `content.pl.po` z pominięciem Weblate
  powoduje konflikty z jego kopią i nie zostanie scalony.
- PR-y otwierane w tym repozytorium są automatycznie zamykane przez
  `.github/workflows/close-pull-requests.yml`, z komentarzem odsyłającym tutaj.
  GitHub domyślnie blokuje `pull_request_target` w publicznych repozytoriach, dlatego w repozytorium jest polityka Actions
  „allow pull_request_target for close-pull-requests” (Settings → Actions → Policies), ograniczona do tego jednego pliku.
  Workflowy skopiowane z darktable są w tym repozytorium wyłączone.

**Aktualizacja tłumaczeń w projekcie darktable odbywa się wyłącznie przez wgranie pliku PO do hosted Weblate.**

## Elementy środowiska (lokalnie, `D:\repos\dtdocs_Hugo`)

| Element | Rola |
|---|---|
| `dtdocs/` | ten klon; gałąź `weblate-pl` ↔ `lkarcz/dtdocs` `master` |
| remote `origin` | darktable-org/dtdocs: tylko pobieranie (push wyłączony) |
| remote `lkarcz` | to repozytorium: wersjonowanie |
| remote `local` → `git/dtdocs.git` | repozytorium, z którym synchronizuje się lokalny Weblate |
| `weblate/` | lokalny Weblate (Docker), http://localhost:8080, komponent `darktable-documentation/dtdocs-github`, dodatek msgmerge |
| `tools/hugo`, `tools/dart-sass` | podgląd strony (http://localhost:1313/usermanual/development/pl/) |

## Proces krok po kroku

### 1. Pobranie nowych tekstów źródłowych z darktable-org

Nocna akcja w darktable-org/dtdocs aktualizuje `po/content.pot`. Żeby wciągnąć nowe teksty:

```
cd dtdocs
git fetch origin
git merge --no-ff --no-commit origin/master
git checkout HEAD -- po/content.pl.po      # zawsze zostaw lokalne tłumaczenie
git add po/content.pl.po && git commit
git push local weblate-pl
```

W lokalnym Weblate: Repozytorium → Pobierz. Dodatek „msgmerge” dopisuje nowe teksty do `pl.po`:
puste albo wstępnie wypełnione podobnym starym tłumaczeniem i oznaczone fuzzy. Usunięte teksty trafiają do archiwum (`#~`).
Uwaga: oznaczeń fuzzy z upstreamowego `content.pl.po` celowo nie przenosimy.

### 2. Tłumaczenie

Tłumaczenie odbywa się w lokalnym Weblate, ręcznie albo z pomocą skilla tłumaczącego.
Projekt darktable **nie przyjmuje tłumaczeń AI bez przeglądu i kontroli człowieka**
(`content/contributing/translators-guide.md`), więc każdy tekst zaproponowany przez model musi przejrzeć człowiek.
Zasady stylu: `content/contributing/styles-conventions.md`. Formatowanie Markdown, linki i shortcody muszą zostać identyczne jak w oryginale.

### 3. Przegląd w podglądzie Hugo

1. W Weblate: Repozytorium → Zatwierdź, potem Wypchnij (do `git/dtdocs.git`).
2. `git -C dtdocs pull local weblate-pl`
3. Wygeneruj strony (po4a w kontenerze referencyjnym; Git Bash):
   ```
   MSYS_NO_PATHCONV=1 docker run --rm --user root -v "D:/repos/dtdocs_Hugo/dtdocs:/dtdocs" -w /dtdocs \
     registry.opensuse.org/home/darix/apps/containers/hugo:latest ./tools/generate-translations.sh --no-update
   ```
4. `hugo server -D --disableFastRender` (z `tools/hugo` w PATH) → http://localhost:1313/usermanual/development/pl/
   Strony przetłumaczone w mniej niż 80% nie są generowane.
5. Błędne teksty oznacz w lokalnym Weblate jako „wymaga edycji” i popraw. Wróć do kroku 3.

### 4. Wersjonowanie w tym repozytorium

```
git -C dtdocs push lkarcz weblate-pl:master
```

To tylko kopia robocza i historia. Na tym etapie nic nie trafia do darktable.

### 5. Publikacja: wgranie pliku PO do hosted Weblate

1. Upewnij się, że lokalny `po/content.pl.po` jest zgodny z aktualnym szablonem upstreamu (krok 1),
   tzn. że lokalny Weblate pokazuje tę samą liczbę tekstów co hosted Weblate.
2. Na https://hosted.weblate.org/projects/darktable-documentation/dtdocs-github/pl/ wybierz **Plik → Wyślij tłumaczenie**
   i wskaż `dtdocs/po/content.pl.po`.
   - Zalecana metoda: **zastąp istniejący plik tłumaczenia** („Replace existing translation file”). Dzięki niej
     stan pliku przechodzi 1:1, łącznie ze zdjętymi oznaczeniami fuzzy. Może wymagać rozszerzonych uprawnień w projekcie.
   - Wariant zapasowy: **dodaj jako tłumaczenie**, z obsługą konfliktów „zmień przetłumaczone teksty”.
     Po wgraniu sprawdź licznik „Wymaga edycji”.
3. Hosted Weblate zapisze zmiany i w ramach swojej paczki otworzy pull request do darktable-org/dtdocs.
   Opiekunowie przeglądają go i scalają.
4. Po scaleniu i kolejnej nocnej aktualizacji wróć do kroku 1.

### Ręcznie przez PR do darktable-org (wyjątek z dokumentacji projektu)

Teksty interfejsu motywów (`themes/*/i18n/pl.yaml`) nie są w Weblate i zgodnie z `translations-setup.md`
zgłasza się je pull requestem do darktable-org/dtdocs. To jedyny przypadek, w którym PR jest właściwą drogą,
i robi go człowiek, nie automat ani model.
