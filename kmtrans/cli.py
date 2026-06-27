#!/usr/bin/env python3
"""kmtrans — CLI de tradução de mods .mod do Kenshi, operável por humanos e IA.

Subcomandos:
  extract <mod.mod> <out.json>         extrai strings traduzíveis -> JSON [{loc,en}]
  apply   <mod.mod> <tr.json> <out.mod> reaplica traduções [{loc,pt}] e grava novo .mod
  roundtrip <mod.mod>                  verifica que ler+reescrever dá bytes idênticos

Fluxo típico:
  1. extract  -> gera JSON com os textos em inglês
  2. traduzir o JSON (LLM, equipe de agentes, ou Poedit/humano): cada item ganha "pt"
  3. apply    -> injeta o PT no .mod, preservando todo o resto byte a byte
"""
import sys
import json
import re

try:
    from . import kenshimod as km
except ImportError:  # execução direta: python cli.py
    import kenshimod as km

# Heurística do que é texto exibido ao jogador (vs id/ref técnica).
_DLG = re.compile(r"^DIALOGUE_LINE\d+$")
_ID = re.compile(r"^[A-Za-z0-9_]+$")
_REF = re.compile(r"-(gamedata\.base|\w+\.mod)$|^\d+-")


def is_player_text(s: str) -> bool:
    """True se a string parece texto natural exibido, não um identificador."""
    s = s.strip()
    if not s or _DLG.match(s) or _REF.search(s):
        return False
    if not re.search(r"[A-Za-zÀ-ÿ]", s):
        return False
    if " " in s:
        return True
    if _ID.match(s) and not re.search(r"[a-z]", s):
        return False  # CONSTANTE / enum em CAPS
    if _ID.match(s) and "_" in s:
        return False  # snake_case id
    return len(s) >= 3


def cmd_extract(mod_path: str, out_path: str):
    mod = km.load(mod_path)
    items = [
        {"loc": loc, "en": txt}
        for loc, txt in km.iter_translatable(mod)
        if is_player_text(txt)
    ]
    json.dump(items, open(out_path, "w"), ensure_ascii=False, indent=1)
    print(f"extract: {len(items)} strings -> {out_path}")


def cmd_apply(mod_path: str, tr_path: str, out_path: str):
    mod = km.load(mod_path)
    tr = json.load(open(tr_path))
    n = 0
    for item in tr:
        pt = item.get("pt")
        if pt:
            km.apply_translation(mod, item["loc"], pt)
            n += 1
    km.save(mod, out_path)
    km.load(out_path)  # valida reabertura
    print(f"apply: {n} traduções aplicadas -> {out_path} (reabre OK)")


def cmd_roundtrip(mod_path: str):
    mod = km.load(mod_path)
    tmp = mod_path + ".rt"
    km.save(mod, tmp)
    a = open(mod_path, "rb").read()
    b = open(tmp, "rb").read()
    import os
    os.remove(tmp)
    print("roundtrip: OK byte-exato" if a == b else f"roundtrip: DIVERGE {len(a)} vs {len(b)}")


def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv:
        print(__doc__)
        return 1
    cmd, rest = argv[0], argv[1:]
    if cmd == "extract" and len(rest) == 2:
        cmd_extract(*rest)
    elif cmd == "apply" and len(rest) == 3:
        cmd_apply(*rest)
    elif cmd == "roundtrip" and len(rest) == 1:
        cmd_roundtrip(*rest)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
