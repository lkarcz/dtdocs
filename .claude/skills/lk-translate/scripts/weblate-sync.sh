#!/usr/bin/env bash
# weblate-sync.sh: synchronizacja dtdocs/po/content.pl.po z lokalnym Weblate (Docker).
#
#   weblate-sync.sh pre            przed tłumaczeniem: Weblate zatwierdza i wypycha swoje zmiany,
#                                  klon dostaje je przez fast-forward z remote 'local'
#   weblate-sync.sh post "opis"    po tłumaczeniu: commit pliku PO, push do 'local',
#                                  Weblate pobiera zmiany (updategit) i jest weryfikowany
#
# Nigdy nie wypycha do 'origin' ani do 'lkarcz'.
set -euo pipefail
export MSYS_NO_PATHCONV=1   # ścieżki kontenera (/app/...) nie mogą być konwertowane przez Git Bash

# pwd -W daje ścieżkę w postaci D:/... (potrzebne przy wyłączonej konwersji ścieżek)
REPO="$(cd "$(dirname "$0")/../../../.." && (pwd -W 2>/dev/null || pwd))"
BRANCH=weblate-pl
COMP=darktable-documentation/dtdocs-github
CONTAINER=weblate-weblate-1
PO=po/content.pl.po
VCS=/app/data/vcs/$COMP
API=http://localhost:8080/api/translations/$COMP/pl/

die() { echo "BŁĄD: $*" >&2; exit 1; }
g() { git -C "$REPO" "$@"; }

check_env() {
    docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null | grep -q true \
        || die "kontener $CONTAINER nie działa (cd weblate && docker compose up -d)"
    [ "$(g rev-parse --abbrev-ref HEAD)" = "$BRANCH" ] || die "klon nie jest na gałęzi $BRANCH"
}

weblate_stats() {
    curl -fsS "$API" | python -c "import json,sys;d=json.load(sys.stdin);print(d['translated'],d['fuzzy'],d['total']-d['translated'])"
}

local_stats() {
    # tłumaczone (bez fuzzy), fuzzy, nieprzetłumaczone razem z fuzzy (jak w Weblate: total - translated)
    python "$REPO/.claude/skills/lk-translate/scripts/potool.py" --po "$REPO/$PO" stats \
        | python -c "import json,sys;d=json.load(sys.stdin);print(d['translated'],d['fuzzy'],d['fuzzy']+d['untranslated'])"
}

case "${1:-}" in
pre)
    check_env
    g diff --quiet -- "$PO" && g diff --cached --quiet -- "$PO" \
        || die "$PO ma niezatwierdzone zmiany w klonie; rozstrzygnij je przed startem"
    echo "== Weblate: zatwierdzanie i wypychanie oczekujących zmian"
    docker exec "$CONTAINER" weblate commitgit "$COMP"
    docker exec "$CONTAINER" weblate pushgit "$COMP"
    echo "== klon: pobieranie z local i origin"
    g fetch local
    g fetch origin || echo "UWAGA: nie udało się pobrać origin; poziom 3 słownika może być nieaktualny"
    g merge --ff-only "local/$BRANCH" \
        || die "gałąź $BRANCH rozjechała się z local/$BRANCH; potrzebna decyzja człowieka"
    W="$(docker exec "$CONTAINER" git -C "$VCS" rev-parse HEAD)"
    [ "$W" = "$(g rev-parse HEAD)" ] || die "repozytorium Weblate ($W) ≠ HEAD klonu po synchronizacji"
    echo "OK: klon i Weblate na $(g rev-parse --short HEAD); statystyki Weblate (przetł./fuzzy/do zrobienia): $(weblate_stats)"
    ;;
post)
    MSG="${2:-lk-translate: propozycje tłumaczeń (fuzzy)}"
    check_env
    if g diff --quiet -- "$PO"; then
        echo "Brak zmian w $PO; nic do wysłania."
        exit 0
    fi
    g add -- "$PO"
    g commit -q -m "chore(l10n): $MSG" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- "$PO"
    echo "== push do local/$BRANCH"
    g push local "$BRANCH"
    echo "== Weblate: pobieranie zmian (updategit)"
    docker exec "$CONTAINER" weblate updategit --foreground "$COMP"   # domyślnie działa w tle
    L="$(g rev-parse HEAD)"
    docker exec "$CONTAINER" git -C "$VCS" merge-base --is-ancestor "$L" HEAD \
        || die "repozytorium Weblate nie zawiera commita $L; w Weblate: Repozytorium → Pobierz"
    # Weblate przelicza tłumaczenia w tle także po updategit --foreground: czekaj do 60 s
    LS="$(local_stats)"
    for _ in $(seq 20); do
        WS="$(weblate_stats)"
        [ "$WS" = "$LS" ] && break
        sleep 3
    done
    echo "statystyki (przetł./fuzzy/do zrobienia)  Weblate: $WS   plik: $LS"
    [ "$WS" = "$LS" ] || echo "UWAGA: statystyki się różnią; Weblate może jeszcze przeliczać. Sprawdź za chwilę lub użyj Repozytorium → Pobierz."
    echo "OK: http://localhost:8080/projects/$COMP/pl/"
    ;;
*)
    echo "użycie: $0 pre | post \"opis commita\"" >&2
    exit 2
    ;;
esac
