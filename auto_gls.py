#!/usr/bin/env python3
"""
auto_gls.py
===========
Sincronizza i riferimenti al glossario in tutti i file .tex della tesi.

Ad ogni esecuzione fa quattro cose sui file capitolo:
  0. CROSS-REFERENCE GLOSSARIO - aggiunge gls{} dentro i campi description
     del glossario stesso, collegando le voci tra loro.
  1. STRIP     - rimuove TUTTI i \gls{} validi esistenti, ripristinando
                 il testo semplice (slate pulita ad ogni run).
  2. PULIZIA   - rimuove i comandi gls{X} la cui label non esiste piu'
                 nel glossario.
  3. INSERIMENTO - aggiunge gls{} alla prima occorrenza GLOBALE di ogni
                   termine nell'intera tesi (case-insensitive).

Grazie allo strip iniziale lo script e' completamente idempotente:
eseguirlo piu' volte produce sempre lo stesso risultato.

Uso:
  python auto_gls.py          # dalla root della tesi
  python auto_gls.py C:/path  # percorso esplicito
"""

import re
import sys
import shutil
from pathlib import Path

GLOSSARY_FILE = Path("references") / "glossary_acronyms.tex"

# File da non toccare mai
SKIP_FILES = {
    Path("config") / "packages.tex",
    Path("config") / "thesis_config.tex",
    Path("config") / "variables.tex",
    Path("references") / "glossary_acronyms.tex"
}

# Cartelle da ignorare completamente (draft, archivi, ecc.)
SKIP_DIRS = {
    Path("chapters") / "altri",
    Path("references"),
    Path("preface"),
}

# ──────────────────────────────────────────────────────────────────
#  PARSING DEL GLOSSARIO
# ──────────────────────────────────────────────────────────────────

RE_ENTRY = re.compile(
    r"\\newglossaryentry\{([^}]+)\}\s*\{(.*?)\n\}",
    re.DOTALL,
)
RE_NAME_FIELD = re.compile(r"\bname\s*=\s*\{([^}]+)\}")


def parse_glossary(path: Path) -> tuple[dict, dict]:
    """
    Ritorna:
      terms         : termine_lower -> (label, nome_originale)
      label_to_name : label -> nome_originale (per ripristino)
    """
    if not path.exists():
        print(f"ERRORE: glossario non trovato in {path}")
        sys.exit(1)

    content = path.read_text(encoding="utf-8")
    terms: dict = {}
    label_to_name: dict = {}

    for m in RE_ENTRY.finditer(content):
        label = m.group(1)
        body  = m.group(2)
        name_match = RE_NAME_FIELD.search(body)
        if not name_match:
            continue
        name = name_match.group(1).strip()
        name_lower = name.lower()

        if name_lower not in terms:
            terms[name_lower] = (label, name)
        label_to_name[label] = name

    terms = dict(sorted(terms.items(), key=lambda x: -len(x[0])))
    return terms, label_to_name


# ──────────────────────────────────────────────────────────────────
#  UTILITA': estrazione campo LaTeX con graffe bilanciate
# ──────────────────────────────────────────────────────────────────

def extract_field(text: str, field_name: str) -> tuple[int, int] | None:
    pattern = re.compile(rf"\b{re.escape(field_name)}\s*=\s*\{{")
    m = pattern.search(text)
    if not m:
        return None
    start = m.end()
    depth = 1
    i = start
    while i < len(text) and depth > 0:
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
        i += 1
    return start, i - 1


# ──────────────────────────────────────────────────────────────────
#  FASE 0 — CROSS-REFERENCE DENTRO IL GLOSSARIO
# ──────────────────────────────────────────────────────────────────

RE_EXISTING_CMD = re.compile(
    r"\\(?:gls|Gls|GLS|glspl|Glspl|acrshort|acrlong|acrfull"
    r"|textbf|textit|emph|texttt)\s*(?:\[[^\]]*\])?\{[^}]*\}",
)


def protect_inline(text: str) -> tuple[str, dict]:
    placeholders: dict[str, str] = {}
    counter = [0]

    def replace(m: re.Match) -> str:
        key = f"\x00IP{counter[0]}\x00"
        counter[0] += 1
        placeholders[key] = m.group(0)
        return key

    text = RE_EXISTING_CMD.sub(replace, text)
    return text, placeholders


def restore_inline(text: str, placeholders: dict) -> str:
    for key, value in placeholders.items():
        text = text.replace(key, value)
    return text


def build_pattern_ci(term: str) -> re.Pattern:
    escaped = re.escape(term)
    return re.compile(rf"(?<!\\)(?<!\w){escaped}(?!\w)", re.IGNORECASE)


RE_GLS_CMD = re.compile(
    r"\\(gls|Gls|GLS|glspl|Glspl|acrshort|acrlong|acrfull)"
    r"\s*(?:\[[^\]]*\])?\{([^}]+)\}"
)


def cross_reference_glossary(path: Path, terms: dict, valid_labels: set, label_to_name: dict) -> bool:
    content = path.read_text(encoding="utf-8")
    patches = []

    for entry_match in RE_ENTRY.finditer(content):
        entry_label = entry_match.group(1)
        entry_body  = entry_match.group(2)
        body_start  = entry_match.start(2)

        coords = extract_field(entry_body, "description")
        if not coords:
            continue

        desc_start = body_start + coords[0]
        desc_end   = body_start + coords[1]
        original_desc = content[desc_start:desc_end]
        desc = original_desc
        log = []

        def replace_orphan(m: re.Match) -> str:
            label = m.group(2)
            if label in valid_labels:
                return m.group(0)
            fallback = label_to_name.get(label, label)
            log.append(f"    [RIMOSSO-XREF] \\{m.group(1)}{{{label}}} -> '{fallback}'  (in '{entry_label}')")
            return fallback

        desc = RE_GLS_CMD.sub(replace_orphan, desc)
        desc_protected, ph = protect_inline(desc)

        for term_lower, (label, name) in terms.items():
            if label == entry_label:
                continue
            pattern = build_pattern_ci(term_lower)
            if not pattern.search(desc_protected):
                continue
            replacement = rf"\gls{{{label}}}"

            def make_repl(repl: str):
                _done = [False]
                def repl_fn(m: re.Match) -> str:
                    if _done[0]:
                        return m.group(0)
                    _done[0] = True
                    return repl
                return repl_fn

            new_desc, n = pattern.subn(make_repl(replacement), desc_protected)
            if n:
                desc_protected = new_desc
                log.append(f"    [XREF] '{name}' -> \\gls{{{label}}}  (in '{entry_label}')")

        desc = restore_inline(desc_protected, ph)
        if desc == original_desc:
            continue
        patches.append((desc_start, desc_end, desc, log))

    if not patches:
        return False

    new_content = content
    for desc_start, desc_end, new_desc, log in sorted(patches, key=lambda x: -x[0]):
        new_content = new_content[:desc_start] + new_desc + new_content[desc_end:]
        for msg in log:
            print(msg)

    shutil.copy(path, path.with_suffix(".tex.bak"))
    path.write_text(new_content, encoding="utf-8")
    return True


# ──────────────────────────────────────────────────────────────────
#  PROTEZIONI per i file dei capitoli
# ──────────────────────────────────────────────────────────────────

RE_VERBATIM = re.compile(
    r"\\begin\{(verbatim|lstlisting|minted|Verbatim|code)\}.*?\\end\{\1\}",
    re.DOTALL,
)
RE_TITLES = re.compile(
    r"\\(?:chapter|section|subsection|subsubsection|paragraph|caption)"
    r"\*?\s*(?:\[[^\]]*\])?\{[^}]*\}",
    re.IGNORECASE,
)
RE_URL      = re.compile(r"\\url\{[^}]+\}")
RE_HREF     = re.compile(r"\\href\{[^}]+\}\{[^}]*\}", re.DOTALL)
RE_HYPERREF = re.compile(r"\\hyperref\[[^\]]+\]\{[^}]*\}")
RE_COMMENT  = re.compile(r"(?<!\\)%.*$", re.MULTILINE)
RE_ALREADY  = re.compile(
    r"\\(?:gls|Gls|GLS|glspl|Glspl|acrshort|acrlong|acrfull"
    r"|newacronym|newglossaryentry)\s*(?:\[[^\]]*\])?\{[^}]*\}(?:\{[^}]*\})*",
)
RE_INCLUDEGRAPHICS = re.compile(
    r"\\includegraphics\s*(?:\[[^\]]*\])?\{[^}]*\}",
    re.DOTALL,
)

PROTECTORS_INSERT = [
    RE_VERBATIM, RE_TITLES, RE_URL,
    RE_HREF, RE_HYPERREF, RE_ALREADY, RE_COMMENT, RE_INCLUDEGRAPHICS,
]
PROTECTORS_CLEAN = [
    RE_VERBATIM, RE_TITLES, RE_URL,
    RE_HREF, RE_HYPERREF, RE_COMMENT,
]


def protect(text: str, protectors: list) -> tuple[str, dict]:
    placeholders: dict[str, str] = {}
    counter = [0]

    def replace(m: re.Match) -> str:
        key = f"\x00PH{counter[0]}\x00"
        counter[0] += 1
        placeholders[key] = m.group(0)
        return key

    for pattern in protectors:
        text = pattern.sub(replace, text)
    return text, placeholders


def restore(text: str, placeholders: dict) -> str:
    for key, value in placeholders.items():
        text = text.replace(key, value)
    return text


# ──────────────────────────────────────────────────────────────────
#  FASE 1 — STRIP: rimuove tutti i \gls{} validi dal testo
#
#  Questa e' la chiave dell'idempotenza: ad ogni run si riparte da
#  una slate pulita, cosi' l'inserimento successivo puo' scegliere
#  liberamente quale sia la prima occorrenza globale.
# ──────────────────────────────────────────────────────────────────

def strip_gls(text: str, valid_labels: set, label_to_name: dict) -> tuple[str, list]:
    """
    Rimuove tutti i \\gls{label} (e varianti) validi, sostituendoli
    con il nome originale del termine come definito nel glossario.
    Le label orfane vengono lasciate intatte (le gestisce clean_orphans).
    """
    protected, placeholders = protect(text, PROTECTORS_CLEAN)
    stripped = []

    def do_strip(m: re.Match) -> str:
        label = m.group(2)
        if label not in valid_labels:
            return m.group(0)           # orfano: lascia stare
        name = label_to_name.get(label, label)
        stripped.append(label)
        return name

    result = RE_GLS_CMD.sub(do_strip, protected)
    result = restore(result, placeholders)
    return result, stripped


# ──────────────────────────────────────────────────────────────────
#  FASE 2 — PULIZIA DEGLI ORFANI
# ──────────────────────────────────────────────────────────────────

def clean_orphans(text: str, valid_labels: set, label_to_name: dict) -> tuple[str, list]:
    protected, placeholders = protect(text, PROTECTORS_CLEAN)
    removed = []

    def replace_orphan(m: re.Match) -> str:
        cmd   = m.group(1)
        label = m.group(2)
        if label in valid_labels:
            return m.group(0)
        fallback = label_to_name.get(label, label)
        removed.append((cmd, label, fallback))
        return fallback

    cleaned = RE_GLS_CMD.sub(replace_orphan, protected)
    cleaned = restore(cleaned, placeholders)
    return cleaned, removed


# ──────────────────────────────────────────────────────────────────
#  FASE 3 — INSERIMENTO (prima occorrenza GLOBALE)
# ──────────────────────────────────────────────────────────────────

def insert_refs(text: str, terms: dict, already_inserted: set) -> tuple[str, list]:
    """
    Inserisce \\gls{} alla prima occorrenza globale di ogni termine.
    'already_inserted' e' condiviso tra tutti i file: una label inserita
    in un file precedente non viene mai reinserita.
    """
    protected, placeholders = protect(text, PROTECTORS_INSERT)
    inserted = []

    for term_lower, (label, name_original) in terms.items():
        if label in already_inserted:
            continue
        pattern = build_pattern_ci(term_lower)
        if not pattern.search(protected):
            continue

        replacement = rf"\gls{{{label}}}"

        def make_repl(repl: str):
            _done = [False]
            def repl_fn(m: re.Match) -> str:
                if _done[0]:
                    return m.group(0)
                _done[0] = True
                return repl
            return repl_fn

        new_text, n = pattern.subn(make_repl(replacement), protected)
        if n:
            protected = new_text
            inserted.append((name_original, label))
            already_inserted.add(label)

    result = restore(protected, placeholders)
    return result, inserted


# ──────────────────────────────────────────────────────────────────
#  ELABORAZIONE FILE CAPITOLI
# ──────────────────────────────────────────────────────────────────

def process_file(
    path: Path,
    terms: dict,
    valid_labels: set,
    label_to_name: dict,
    already_inserted: set,
) -> bool:
    original = path.read_text(encoding="utf-8")

    # Fase 1: strip tutti i \gls{} validi → testo pulito
    text, stripped = strip_gls(original, valid_labels, label_to_name)
    for label in stripped:
        name = label_to_name.get(label, label)
        print(f"    [STRIP] \\gls{{{label}}} -> '{name}'")

    # Fase 2: rimuovi orfani (label non piu' nel glossario)
    text, removed = clean_orphans(text, valid_labels, label_to_name)
    for cmd, label, fallback in removed:
        print(f"    [RIMOSSO] \\{cmd}{{{label}}} -> '{fallback}'")

    # Fase 3: inserisci prima occorrenza globale
    text, inserted = insert_refs(text, terms, already_inserted)
    for name, label in inserted:
        print(f"    [AGGIUNTO] '{name}' -> \\gls{{{label}}}")

    if text == original:
        return False

    shutil.copy(path, path.with_suffix(".tex.bak"))
    path.write_text(text, encoding="utf-8")
    return True


def is_skipped(path: Path, root: Path) -> bool:
    try:
        rel = path.relative_to(root)
        if rel in SKIP_FILES:
            return True
        for skip_dir in SKIP_DIRS:
            try:
                rel.relative_to(skip_dir)
                return True
            except ValueError:
                pass
        return False
    except ValueError:
        return False


# ──────────────────────────────────────────────────────────────────
#  MAIN
# ──────────────────────────────────────────────────────────────────

def main() -> None:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(".").resolve()
    print(f"Root tesi: {root}")

    glossary_path = root / GLOSSARY_FILE
    print(f"Glossario: {glossary_path}\n")

    terms, label_to_name = parse_glossary(glossary_path)
    valid_labels = {label for label, _ in terms.values()}

    print(f"Termini nel glossario: {len(terms)}")
    for term_lower, (label, name) in terms.items():
        print(f"  [GLS] '{name}' -> \\gls{{{label}}}")
    print()

    # ── Fase 0: pulizia gls preesistenti nel glossario ───────────
    print(f"► {GLOSSARY_FILE}  [pulizia \\gls dalle descrizioni]")
    glossary_content = glossary_path.read_text(encoding="utf-8")
    glossary_stripped, stripped_labels = strip_gls(glossary_content, valid_labels, label_to_name)
    if glossary_stripped != glossary_content:
        for label in stripped_labels:
            name = label_to_name.get(label, label)
            print(f"    [STRIP] \\gls{{{label}}} -> '{name}'")
        shutil.copy(glossary_path, glossary_path.with_suffix(".tex.bak"))
        glossary_path.write_text(glossary_stripped, encoding="utf-8")
        print(f"  └─ salvato  (backup -> glossary_acronyms.tex.bak)")
    else:
        print(f"  └─ nessuna modifica")
    print()

    # ── Fasi 1-3: capitoli ───────────────────────────────────────
    tex_files = [
        f for f in root.rglob("*.tex")
        if not is_skipped(f, root) and ".bak" not in f.name
    ]

    print(f"File da processare: {len(tex_files)}\n")
    modified = 0

    # Set condiviso: ogni label viene inserita esattamente una volta
    # nell'intera tesi, nel primo file (ordine alfabetico) in cui compare.
    already_inserted: set = set()

    for f in sorted(tex_files):
        rel = f.relative_to(root)
        print(f"► {rel}")
        changed = process_file(f, terms, valid_labels, label_to_name, already_inserted)
        if changed:
            modified += 1
            print(f"  └─ salvato  (backup -> {rel.stem}.tex.bak)")
        else:
            print(f"  └─ nessuna modifica")
        print()

    print("-" * 60)
    print(f"Fine. File capitoli modificati: {modified}/{len(tex_files)}")
    print("Ricompila con: pdflatex thesis.tex && makeglossaries thesis && pdflatex thesis.tex")


if __name__ == "__main__":
    main()