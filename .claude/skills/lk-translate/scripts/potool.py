#!/usr/bin/env python3
"""potool.py: narzędzie pomocnicze skilla lk-translate (tylko biblioteka standardowa).

Polecenia:
  stats                      statystyki pliku PO
  roundtrip                  test zgodności serializatora z formatem pliku (bez zapisu)
  extract  --out DIR [--batch-size N]
                             wypisuje stringi nieprzetłumaczone i fuzzy do JSON (z podziałem na paczki)
  context  SRC.md [--limit N]
                             przetłumaczone wpisy z tego samego pliku źródłowego (dla spójności stylu)
  lookup   TERM... [--log F] [--langs de,fr]
                             szuka terminu w hierarchii słowników (darktable pl.po → bieżący pl.po → dtdocs/po)
  check    FILE.json...      sprawdza tłumaczenia bez zapisu
  apply    FILE.json...      sprawdza i zapisuje tłumaczenia jako fuzzy
  report   --logs F... [--translations F...]
                             lista terminów nieznalezionych w słownikach

Format pliku z tłumaczeniami (JSON):
  {"translations": [{"msgid": "...", "msgstr": "..."}],
   "new_terms": [{"en": "...", "pl": "...", "note": "..."}]}
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO = SKILL_DIR.parents[2]
DEFAULT_PO = REPO / "po" / "content.pl.po"
CACHE = SKILL_DIR / ".cache"
DT_URL = "https://raw.githubusercontent.com/darktable-org/darktable/master/po/pl.po"
DT_CACHE = CACHE / "darktable-pl.po"
DT_MAX_AGE = 7 * 24 * 3600

# ---------------------------------------------------------------- parsowanie

_ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "a": "\a", "b": "\b", "f": "\f", "v": "\v"}


def unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] in _ESC:
            out.append(_ESC[s[i + 1]])
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def escape(s):
    return (s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            .replace("\t", "\\t").replace("\r", "\\r"))


_KW = re.compile(r'^(#~\s*)?(#\|\s*)?(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+"(.*)"\s*$')
_CONT = re.compile(r'^(#~\s*)?(#\|\s*)?"(.*)"\s*$')


class Entry:
    def __init__(self, lines, start, end):
        self.lines = lines          # surowe linie bloku
        self.start, self.end = start, end
        self.flags = []
        self.refs = []
        self.extracted = []
        self.fields = {}            # klucz → tekst (po odescapowaniu)
        self.prev = {}              # pola #| (poprzedni msgid)
        self.obsolete = False
        self._parse()

    def _parse(self):
        cur = None
        for ln in self.lines:
            if ln.startswith("#~"):
                self.obsolete = True
            if ln.startswith("#,"):
                self.flags += [f.strip() for f in ln[2:].split(",") if f.strip()]
                continue
            if ln.startswith("#:"):
                self.refs += ln[2:].split()
                continue
            if ln.startswith("#."):
                self.extracted.append(ln[2:].strip())
                continue
            m = _KW.match(ln)
            if m:
                target = self.prev if m.group(2) else self.fields
                cur = (target, m.group(3))
                target[m.group(3)] = unescape(m.group(4))
                continue
            m = _CONT.match(ln)
            if m and cur:
                cur[0][cur[1]] = cur[0][cur[1]] + unescape(m.group(3))
                continue
            if not ln.startswith("#"):
                raise ValueError(f"Nieznana linia w PO: {ln!r}")

    @property
    def msgid(self):
        return self.fields.get("msgid")

    @property
    def msgstr(self):
        if "msgstr" in self.fields:
            return self.fields["msgstr"]
        return self.fields.get("msgstr[0]", "")

    @property
    def is_header(self):
        return self.msgid == "" and not self.obsolete

    @property
    def fuzzy(self):
        return "fuzzy" in self.flags

    @property
    def state(self):
        if self.obsolete or self.is_header or self.msgid is None:
            return "other"
        if self.fuzzy:
            return "fuzzy"
        strs = [v for k, v in self.fields.items() if k.startswith("msgstr")]
        if not strs or any(s == "" for s in strs):
            return "untranslated"
        return "translated"


class PoFile:
    def __init__(self, path=None, text=None):
        self.path = Path(path) if path else None
        if text is None:
            text = self.path.read_text(encoding="utf-8")
        if "\r\n" in text:
            raise SystemExit("Plik PO ma końce linii CRLF; oczekiwano LF.")
        self.trailing_nl = text.endswith("\n")
        self.lines = text.split("\n")
        if self.trailing_nl:
            self.lines.pop()
        self.entries = []
        i, n = 0, len(self.lines)
        while i < n:
            if self.lines[i].strip() == "":
                i += 1
                continue
            j = i
            while j < n and self.lines[j].strip() != "":
                j += 1
            self.entries.append(Entry(self.lines[i:j], i, j))
            i = j
        self.by_msgid = {}
        for e in self.entries:
            if not e.obsolete and e.msgid is not None and "msgctxt" not in e.fields:
                self.by_msgid.setdefault(e.msgid, e)

    def render(self, replacements):
        """replacements: {start_line: new_lines}"""
        out = []
        i = 0
        starts = {e.start: e for e in self.entries}
        while i < len(self.lines):
            if i in replacements:
                out += replacements[i]
                i = starts[i].end
            else:
                out.append(self.lines[i])
                i += 1
        return "\n".join(out) + ("\n" if self.trailing_nl else "")


def fmt_field(keyword, text):
    """Serializacja w stylu Weblate dla wpisów no-wrap: łamanie tylko po \\n."""
    pieces = re.findall(r"[^\n]*\n|[^\n]+", text)
    if len(pieces) <= 1:
        return [f'{keyword} "{escape(text)}"']
    return [f'{keyword} ""'] + [f'"{escape(p)}"' for p in pieces]


def rebuild_entry(e, msgstr):
    """Nowe linie wpisu: msgstr zastąpiony, flaga fuzzy dodana, linie #| usunięte."""
    flags = ["fuzzy"] + [f for f in e.flags if f != "fuzzy"]
    head, body = [], []
    in_msg = False
    for ln in e.lines:
        if ln.startswith("msgctxt") or ln.startswith("msgid"):
            in_msg = True
        if not in_msg:
            if ln.startswith("#|") or ln.startswith("#,"):
                continue
            head.append(ln)
        else:
            if ln.startswith("msgstr"):
                break
            body.append(ln)
    # flaga po komentarzach '#', '#.', '#:'
    head.append("#, " + ", ".join(flags))
    return head + body + fmt_field("msgstr", msgstr)


# ---------------------------------------------------------------- walidacja

_LINK = re.compile(r"\]\(\s*([^)\s]*)(?:\s+\"[^\"]*\")?\s*\)")
_REFDEF = re.compile(r"^\s*\[[^\]]+\]:\s*(\S+)", re.M)
_AUTOLINK = re.compile(r"<(https?://[^>]+)>")
_SHORTCODE = re.compile(r"\{\{[<%].*?[%>]\}\}", re.S)
_HTML = re.compile(r"</?[a-zA-Z][a-zA-Z0-9-]*(?:\s[^<>]*)?/?>")
_CODE = re.compile(r"(`+)(.+?)\1", re.S)
_PREFIX = re.compile(r"^(\s*(?:[-*+]\s+|\d+[.)]\s+|#{1,6}\s+|>\s?|:\s+|\|)?)")
_URL = re.compile(r"https?://\S+")
_INVISIBLE = {"\t", "\u00a0", "\u202f", "\u2007", "\u200b", "\u200c", "\u200d", "\u2060", "\u00ad", "\ufeff", "\r"}


def _special_chars(s):
    c = Counter()
    for ch in s:
        if ch in _INVISIBLE or (unicodedata.category(ch) in ("Cc", "Cf") and ch != "\n"):
            c[f"U+{ord(ch):04X}"] += 1
    return c


def validate(msgid, msgstr):
    """Zwraca (błędy, ostrzeżenia)."""
    err, warn = [], []
    if not msgstr.strip():
        return ["pusty msgstr"], warn
    if msgid.count("\n") != msgstr.count("\n"):
        err.append(f"liczba \\n: oryginał {msgid.count(chr(10))}, tłumaczenie {msgstr.count(chr(10))}")
    else:
        for k, (a, b) in enumerate(zip(msgid.split("\n"), msgstr.split("\n")), 1):
            pa, pb = _PREFIX.match(a).group(1), _PREFIX.match(b).group(1)
            if pa != pb:
                err.append(f"linia {k}: prefiks Markdown {pa!r} ≠ {pb!r}")
            ta, tb = a[len(a.rstrip()):], b[len(b.rstrip()):]
            if ta != tb:
                err.append(f"linia {k}: końcowe białe znaki {ta!r} ≠ {tb!r}")
            if (a == "") != (b == ""):
                err.append(f"linia {k}: pusta linia w jednym z tekstów")
    if msgid[: len(msgid) - len(msgid.lstrip())] != msgstr[: len(msgstr) - len(msgstr.lstrip())]:
        err.append("różne początkowe białe znaki")

    def same(name, rx, group=0, level=err):
        a = Counter(m.group(group) for m in rx.finditer(msgid))
        b = Counter(m.group(group) for m in rx.finditer(msgstr))
        if a != b:
            miss, extra = a - b, b - a
            level.append(f"{name}: brakuje {list(miss.elements())}, nadmiarowe {list(extra.elements())}")

    same("cele linków", _LINK, 1)
    same("definicje linków", _REFDEF, 1)
    same("autolinki", _AUTOLINK, 1)
    same("adresy URL", _URL)
    same("shortcody Hugo", _SHORTCODE)
    same("znaczniki HTML", _HTML)
    same("fragmenty kodu `…`", _CODE)
    if _special_chars(msgid) != _special_chars(msgstr):
        err.append(f"znaki specjalne/niedrukowane: {dict(_special_chars(msgid))} ≠ {dict(_special_chars(msgstr))}")
    for ch, name in (("\\", "ukośniki wsteczne"), ("*", "gwiazdki (*)"), ("_", "podkreślenia (_)"),
                     ("[", "nawiasy ["), ("]", "nawiasy ]"), ("|", "kreski |"), ("{", "nawiasy {"), ("}", "nawiasy }"),
                     # cudzysłowy: bez wyjątków, także bez zamiany “…” na „…”
                     ('"', 'cudzysłowy ASCII (")'), ("“", "cudzysłowy “"), ("”", "cudzysłowy ”"), ("„", "cudzysłowy „"),
                     ("«", "cudzysłowy «"), ("»", "cudzysłowy »"), ("‹", "cudzysłowy ‹"), ("›", "cudzysłowy ›")):
        if msgid.count(ch) != msgstr.count(ch):
            err.append(f"{name}: {msgid.count(ch)} ≠ {msgstr.count(ch)}")
    if msgstr.strip() == msgid.strip() and len(msgid.split()) > 3:
        warn.append("tłumaczenie identyczne z oryginałem")
    return err, warn


# ---------------------------------------------------------------- słowniki

def dt_po(refresh=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    fresh = DT_CACHE.exists() and time.time() - DT_CACHE.stat().st_mtime < DT_MAX_AGE
    if refresh or not fresh:
        try:
            with urllib.request.urlopen(DT_URL, timeout=60) as r:
                data = r.read()
            DT_CACHE.write_bytes(data)
        except Exception as ex:
            if not DT_CACHE.exists():
                raise SystemExit(f"Nie udało się pobrać {DT_URL}: {ex}")
            print(f"UWAGA: nie udało się odświeżyć darktable pl.po ({ex}); używam kopii z cache.", file=sys.stderr)
    return PoFile(DT_CACHE, DT_CACHE.read_text(encoding="utf-8").replace("\r\n", "\n"))


def upstream_po(lang="pl"):
    name = f"po/content.{lang}.po"
    try:
        text = subprocess.run(["git", "-C", str(REPO), "show", f"origin/master:{name}"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    except subprocess.CalledProcessError:
        return None
    return PoFile(text=text.replace("\r\n", "\n"))


def norm(s):
    s = s.replace("_", "") if "_" in s and " " not in s.strip("_") else s
    s = s.strip().lower().rstrip(":").rstrip("…").rstrip(".").strip()
    return re.sub(r"\s+", " ", s)


def norm_dt(s):
    s = re.sub(r"(?<!\w)_(?=\w)", "", s)  # mnemoniki GTK
    return norm(s)


def search(po, term, normf, include_fuzzy, limit):
    t = norm(term)
    word = re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)")
    exact, short, long_ = [], [], []
    for e in po.entries:
        if e.obsolete or e.is_header or e.msgid is None:
            continue
        if e.state == "untranslated" or (e.fuzzy and not include_fuzzy):
            continue
        mid = normf(e.msgid)
        rec = {"msgid": e.msgid, "msgstr": e.msgstr}
        if e.fuzzy:
            rec["fuzzy"] = True
        if "msgctxt" in e.fields:
            rec["msgctxt"] = e.fields["msgctxt"]
        if mid == t:
            exact.append(rec)
        elif word.search(mid):
            (short if len(mid.split()) <= 8 else long_).append(rec)
    return {"exact": exact[:limit], "short": short[:limit], "long": long_[: max(2, limit // 3)],
            "counts": {"exact": len(exact), "short": len(short), "long": len(long_)}}


def _clip(s, n=300):
    s = s.replace("\n", "⏎")
    return s if len(s) <= n else s[:n] + "…"


def cmd_lookup(a):
    po = PoFile(a.po)
    tiers = [("1 darktable/po/pl.po (GUI)", dt_po(a.refresh), norm_dt, True),
             ("2 bieżący content.pl.po", po, norm, False)]
    up = upstream_po("pl")
    if up is not None:
        tiers.append(("3 dtdocs/po content.pl.po (origin/master)", up, norm, True))
    others = []
    if a.langs:
        for lang in a.langs.split(","):
            p = upstream_po(lang.strip())
            if p is not None:
                others.append((lang.strip(), p))
    results = []
    for term in a.terms:
        res = {"term": term, "tiers": {}, "found_tier": None, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        print(f"\n=== {term}")
        for name, p, nf, fz in tiers:
            r = search(p, term, nf, fz, a.limit)
            res["tiers"][name] = r["counts"]
            hit = r["counts"]["exact"] or r["counts"]["short"]
            if hit and res["found_tier"] is None:
                res["found_tier"] = name
            print(f"--- [{name}] dokładne: {r['counts']['exact']}, krótkie: {r['counts']['short']}, w dłuższych tekstach: {r['counts']['long']}")
            for kind in ("exact", "short", "long"):
                for rec in r[kind]:
                    ctx = f" (ctx: {rec['msgctxt']})" if "msgctxt" in rec else ""
                    fz_ = " [fuzzy]" if rec.get("fuzzy") else ""
                    print(f"  {kind:5}{ctx}{fz_}: {_clip(rec['msgid'])}  →  {_clip(rec['msgstr'])}")
        for lang, p in others:
            r = search(p, term, norm, False, 3)
            for rec in r["exact"] + r["short"]:
                print(f"  (inne języki, tylko podpowiedź) {lang}: {_clip(rec['msgid'], 80)} → {_clip(rec['msgstr'], 80)}")
        if res["found_tier"] is None:
            longest = [n for n, c in res["tiers"].items() if c["long"]]
            print("  >>> NIE ZNALEZIONO w słownikach" + (f" (występuje tylko w dłuższych tekstach: {', '.join(longest)})" if longest else ""))
        else:
            print(f"  >>> rozstrzyga poziom: {res['found_tier']}")
        results.append(res)
    if a.log:
        with open(a.log, "a", encoding="utf-8") as f:
            for r in results:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- polecenia

def cmd_stats(a):
    po = PoFile(a.po)
    c = Counter(e.state for e in po.entries)
    print(json.dumps({k: c[k] for k in ("translated", "fuzzy", "untranslated")}, ensure_ascii=False))


def cmd_roundtrip(a):
    po = PoFile(a.po)
    bad = 0
    for e in po.entries:
        if e.state in ("other",) or "no-wrap" not in e.flags or "msgstr" not in e.fields:
            continue
        idx = next(i for i, ln in enumerate(e.lines) if ln.startswith("msgstr"))
        if e.lines[idx:] != fmt_field("msgstr", e.msgstr):
            bad += 1
            if bad <= 3:
                print("ROZBIEŻNOŚĆ:", e.lines[idx:][:3], "≠", fmt_field("msgstr", e.msgstr)[:3])
    print(f"roundtrip: {bad} rozbieżności")
    sys.exit(1 if bad else 0)


def cmd_extract(a):
    po = PoFile(a.po)
    items = []
    for e in po.entries:
        if e.state not in ("untranslated", "fuzzy"):
            continue
        if "msgctxt" in e.fields or "msgid_plural" in e.fields:
            print(f"POMINIĘTO (msgctxt/plural nieobsługiwane): {_clip(e.msgid, 80)}", file=sys.stderr)
            continue
        it = {"n": len(items) + 1, "state": e.state, "refs": e.refs, "type": e.extracted, "msgid": e.msgid}
        if e.state == "fuzzy":
            it["old_msgstr"] = e.msgstr
            if "msgid" in e.prev:
                it["previous_msgid"] = e.prev["msgid"]
        items.append(it)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "all.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    bs = a.batch_size or len(items) or 1
    batches = [items[i:i + bs] for i in range(0, len(items), bs)]
    for k, b in enumerate(batches, 1):
        (out / f"batch-{k:02d}.json").write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    c = Counter(i["state"] for i in items)
    print(f"Do tłumaczenia: {len(items)} (nieprzetłumaczone: {c['untranslated']}, fuzzy: {c['fuzzy']}), "
          f"paczek: {len(batches)} w {out}")


def cmd_context(a):
    po = PoFile(a.po)
    n = 0
    for e in po.entries:
        if e.state == "translated" and any(r == a.src or r.startswith(a.src + ":") for r in e.refs):
            print(f"- {_clip(e.msgid, 400)}\n  → {_clip(e.msgstr, 400)}")
            n += 1
            if n >= a.limit:
                break
    if not n:
        print("(brak przetłumaczonych wpisów z tego pliku)")


def _label(s):
    """Etykieta interfejsu do porównań: bez mnemoników GTK, końcowego ':' i '…', wielkość liter zachowana."""
    s = re.sub(r"(?<!\w)_(?=\w)", "", s.strip())
    s = re.sub(r"\s*(?::|…|\.\.\.)$", "", s)
    return re.sub(r"\s+", " ", s).strip()


_DT_INDEX = None


def dt_index():
    """msgid → zbiór msgstr z tłumaczenia GUI darktable (bez fuzzy i pustych)."""
    global _DT_INDEX
    if _DT_INDEX is None:
        idx = {}
        for e in dt_po().entries:
            if e.state == "translated":
                idx.setdefault(_label(e.msgid), set()).add(_label(e.msgstr))
        _DT_INDEX = idx
    return _DT_INDEX


def ui_label_candidates(e):
    """Pary (nr linii, tekst) etykiet interfejsu w msgid: nazwy w listach definicji oraz tytuły."""
    lines = e.msgid.split("\n")
    out = []
    for k in range(len(lines) - 1):
        if lines[k + 1].startswith(": ") and lines[k].strip() and not lines[k].startswith(": "):
            out.append(k)
    if not out and any("title" in t.lower() for t in e.extracted) and len(lines) == 1:
        out.append(0)
    return out


def ui_label_check(e, msgstr, idx):
    """NAKAZ: etykiety opcji programu muszą brzmieć dokładnie jak w polskim tłumaczeniu darktable."""
    err, warn = [], []
    src_lines, dst_lines = e.msgid.split("\n"), msgstr.split("\n")
    if len(src_lines) != len(dst_lines):
        return err, warn
    lower = None
    for k in ui_label_candidates(e):
        en, pl = _label(src_lines[k]), _label(dst_lines[k])
        if en in idx:
            allowed = idx[en]
            if pl not in allowed:
                err.append(f"etykieta interfejsu „{en}”: w darktable pl.po brzmi {sorted(allowed)}, a jest „{pl}”")
        else:
            if lower is None:
                lower = {}
                for kk, v in idx.items():
                    lower.setdefault(kk.lower(), set()).update(v)
            if en.lower() in lower and not any(pl.lower() == x.lower() for x in lower[en.lower()]):
                warn.append(f"etykieta „{en}” (inna wielkość liter) w darktable pl.po: {sorted(lower[en.lower()])}, a jest „{pl}”")
    return err, warn


def load_translations(files):
    trans, terms = [], []
    for f in files:
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if isinstance(d, list):
            d = {"translations": d}
        for t in d.get("translations", []):
            t["_file"] = str(f)
            trans.append(t)
        terms += d.get("new_terms", [])
    return trans, terms


def check_all(po, trans):
    ok, rejected = [], []
    seen = set()
    for t in trans:
        mid, mstr = t.get("msgid"), t.get("msgstr")
        label = _clip(mid or "", 70)
        if mid is None or mstr is None:
            rejected.append((label, ["brak pola msgid/msgstr"], []))
            continue
        e = po.by_msgid.get(mid)
        if e is None:
            rejected.append((label, ["msgid nie istnieje w pliku PO (musi być skopiowany dokładnie)"], []))
            continue
        if e.state not in ("untranslated", "fuzzy"):
            rejected.append((label, [f"wpis ma stan '{e.state}': wolno tłumaczyć tylko nieprzetłumaczone i fuzzy"], []))
            continue
        if mid in seen:
            rejected.append((label, ["zduplikowane tłumaczenie tego samego msgid"], []))
            continue
        seen.add(mid)
        err, warn = validate(mid, mstr)
        e2, w2 = ui_label_check(e, mstr, dt_index())
        err += e2
        warn += w2
        (rejected if err else ok).append((label, err, warn, e, mstr) if not err else (label, err, warn))
    return ok, rejected


def print_check(ok, rejected):
    for item in ok:
        if item[2]:
            print(f"OSTRZEŻENIE  {item[0]}")
            for w in item[2]:
                print(f"    - {w}")
    for label, err, warn in rejected:
        print(f"ODRZUCONE    {label}")
        for x in err:
            print(f"    ✗ {x}")
        for w in warn:
            print(f"    - {w}")
    print(f"\nPoprawne: {len(ok)}, odrzucone: {len(rejected)}")


def msgfmt_check(path):
    fd, tmp = tempfile.mkstemp(suffix=".mo")
    os.close(fd)
    try:
        r = subprocess.run(["msgfmt", "-c", "--statistics", "-o", tmp, str(path)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    finally:
        os.unlink(tmp)
    return r.returncode, (r.stdout + r.stderr).strip()


def cmd_check(a):
    po = PoFile(a.po)
    trans, _ = load_translations(a.files)
    ok, rejected = check_all(po, trans)
    print_check(ok, rejected)
    sys.exit(1 if rejected else 0)


def cmd_apply(a):
    po = PoFile(a.po)
    trans, _ = load_translations(a.files)
    ok, rejected = check_all(po, trans)
    print_check(ok, rejected)
    if not ok:
        print("Nic do zapisania.")
        sys.exit(1)
    repl = {item[3].start: rebuild_entry(item[3], item[4]) for item in ok}
    new_text = po.render(repl)
    # kontrola integralności: zmienione wyłącznie zamierzone wpisy
    new = PoFile(text=new_text)
    old_ids = [e.msgid for e in po.entries]
    if [e.msgid for e in new.entries] != old_ids:
        raise SystemExit("BŁĄD INTEGRALNOŚCI: zmieniła się lista msgid. Nic nie zapisano.")
    changed_starts = set(repl)
    for eo, en in zip(po.entries, new.entries):
        if eo.start in changed_starts:
            want = next(i[4] for i in ok if i[3] is eo)
            if en.msgstr != want or not en.fuzzy or en.msgid != eo.msgid:
                raise SystemExit(f"BŁĄD INTEGRALNOŚCI we wpisie {_clip(eo.msgid, 60)}. Nic nie zapisano.")
        elif eo.lines != en.lines:
            raise SystemExit(f"BŁĄD INTEGRALNOŚCI: zmienił się niezamierzony wpis {_clip(eo.msgid or '', 60)}.")
    fd, tmp = tempfile.mkstemp(suffix=".po", dir=str(Path(a.po).parent))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_text)
    rc, out = msgfmt_check(tmp)
    if rc != 0:
        os.unlink(tmp)
        raise SystemExit(f"msgfmt -c odrzucił wynik, nic nie zapisano:\n{out}")
    os.replace(tmp, a.po)
    print(f"Zapisano {len(ok)} tłumaczeń jako fuzzy do {a.po}\nmsgfmt: {out}")
    if rejected:
        sys.exit(2)


def cmd_report(a):
    notfound, partial = {}, {}
    for f in a.logs or []:
        for ln in Path(f).read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            key = r["term"].strip().lower()
            if r["found_tier"] is None:
                if any(c["long"] for c in r["tiers"].values()):
                    partial[key] = r["term"]
                else:
                    notfound[key] = r["term"]
    _, terms = load_translations(a.translations or [])
    proposals = {}
    for t in terms:
        if t.get("en"):
            proposals.setdefault(t["en"].strip().lower(), t)
    keys = sorted(set(notfound) | set(partial) | set(proposals))
    if not keys:
        print("Wszystkie sprawdzone terminy znaleziono w słownikach.")
        return
    print("| termin (en) | propozycja (pl) | status | uwagi |\n|---|---|---|---|")
    for k in keys:
        p = proposals.get(k, {})
        if k in notfound:
            st = "brak w słownikach"
        elif k in partial:
            st = "tylko w dłuższych tekstach"
        else:
            st = "zgłoszony przez tłumacza"
        en = notfound.get(k) or partial.get(k) or p.get("en", k)
        print(f"| {en} | {p.get('pl', '')} | {st} | {p.get('note', '')} |")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--po", default=str(DEFAULT_PO))
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("stats").set_defaults(f=cmd_stats)
    sp.add_parser("roundtrip").set_defaults(f=cmd_roundtrip)
    p = sp.add_parser("extract"); p.add_argument("--out", required=True); p.add_argument("--batch-size", type=int, default=0); p.set_defaults(f=cmd_extract)
    p = sp.add_parser("context"); p.add_argument("src"); p.add_argument("--limit", type=int, default=15); p.set_defaults(f=cmd_context)
    p = sp.add_parser("lookup"); p.add_argument("terms", nargs="+"); p.add_argument("--log"); p.add_argument("--langs", default="")
    p.add_argument("--limit", type=int, default=6); p.add_argument("--refresh", action="store_true"); p.set_defaults(f=cmd_lookup)
    p = sp.add_parser("check"); p.add_argument("files", nargs="+"); p.set_defaults(f=cmd_check)
    p = sp.add_parser("apply"); p.add_argument("files", nargs="+"); p.set_defaults(f=cmd_apply)
    p = sp.add_parser("report"); p.add_argument("--logs", nargs="*"); p.add_argument("--translations", nargs="*"); p.set_defaults(f=cmd_report)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
