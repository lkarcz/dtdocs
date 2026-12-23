# Instrukcje dla modelu: repozytorium lkarcz/dtdocs

To repozytorium służy **wyłącznie do wersjonowania skilla tłumaczącego** (polskie tłumaczenie dokumentacji darktable)
i opisu procesu. Pełny proces: [TRANSLATION-PL.md](TRANSLATION-PL.md).

## Twarde zasady

- **Nigdy nie twórz pull requestów z tłumaczeniami**: ani do `darktable-org/dtdocs`, ani do `lkarcz/dtdocs`.
  Nie uruchamiaj `gh pr create` w tym repozytorium. Repozytorium jest forkiem, więc `gh` domyślnie celowałoby w darktable-org.
- **Nigdy nie wypychaj do `origin`** (darktable-org/dtdocs). `origin` służy tylko do `git fetch`.
- Aktualizacja tłumaczeń w projekcie darktable odbywa się **wyłącznie przez wgranie pliku `po/content.pl.po`
  do hosted Weblate** (https://hosted.weblate.org/projects/darktable-documentation/dtdocs-github/pl/).
  Robi to człowiek. Model może najwyżej przygotować plik i przypomnieć o tym kroku.
- Przy łączeniu z `origin/master` zawsze zostawiaj lokalny `po/content.pl.po` (`git checkout HEAD -- po/content.pl.po`).
  Oznaczenia fuzzy z upstreamu celowo nie są przenoszone.
- Projekt nie przyjmuje tłumaczeń AI bez przeglądu człowieka. Propozycje modelu trafiają do lokalnego Weblate
  do przeglądu, nigdy bezpośrednio do hosted Weblate.
- Przy tłumaczeniu zachowuj Markdown, linki i shortcody dokładnie jak w oryginale. Stosuj
  `content/contributing/styles-conventions.md`.

## Gdzie co jest

- Remote `local` (`../git/dtdocs.git`): repozytorium lokalnego Weblate (http://localhost:8080). Remote `lkarcz`: to repozytorium.
- Podgląd: `tools/generate-translations.sh --no-update` (w kontenerze), potem `hugo server -D --disableFastRender`.
