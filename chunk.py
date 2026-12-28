"""Etapa 1 do RAG: dividir os .md em pedaços (chunks), um por título.

Uso: python3 chunk.py          mostra os pedaços
     python3 chunk.py --test   roda o teste
"""
import re
import sys
from pathlib import Path

FOLDERS = [Path.home() / "Documents/diary", Path.home() / "Documents/ai-studies"]


def split_by_heading(text, source):
    """Devolve uma lista de {"where": caminho dos títulos, "text": conteúdo}."""
    chunks = []
    titles = []  # títulos abertos no momento, ex.: ["O que foi feito", "Bland"]
    levels = []  # quantos # cada um tem
    lines = []
    in_code = False

    def save():
        content = "\n".join(lines).strip()
        if content:
            chunks.append({"where": " > ".join([source] + titles), "text": content})
        lines.clear()

    for line in text.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        hashes = len(line) - len(line.lstrip("#"))
        # dentro de um bloco de código, "# algo" é comentário, não título
        if not in_code and 1 <= hashes <= 6 and line[hashes:].startswith(" "):
            save()
            while levels and levels[-1] >= hashes:  # fecha os títulos do mesmo nível ou abaixo
                levels.pop()
                titles.pop()
            levels.append(hashes)
            titles.append(line[hashes:].strip())
        else:
            lines.append(line)
    save()
    return chunks


def split_to_fit(text, fits):
    """Corta o texto em partes em que fits(parte) é verdadeiro: entre linhas ou, se a linha for longa, entre palavras."""
    if fits(text):
        return [text]
    parts, current = [], ""
    for line in text.splitlines(keepends=True):
        for unit in [line] if fits(line) else re.findall(r"\S+\s*", line):
            if current.strip() and not fits(current + unit):
                parts.append(current.strip())
                current = ""
            current += unit  # uma palavra que não cabe sozinha vira uma parte só dela
    if current.strip():
        parts.append(current.strip())
    return parts


def load_chunks(folders=FOLDERS):
    chunks = []
    for folder in folders:
        for path in sorted(folder.glob("*.md")):
            chunks += split_by_heading(path.read_text(encoding="utf-8"), path.name)
    return chunks


def test():
    text = "# A\nintro\n## B\num\n```\n# comentário\n```\n### C\ndois\n## D\ntrês\n## Vazio\n"
    got = [(c["where"], c["text"]) for c in split_by_heading(text, "x.md")]
    assert got == [
        ("x.md > A", "intro"),
        ("x.md > A > B", "um\n```\n# comentário\n```"),
        ("x.md > A > B > C", "dois"),
        ("x.md > A > D", "três"),
    ], got

    def fits(part):
        return len(part.split()) <= 3
    assert split_to_fit("a b\nc", fits) == ["a b\nc"]  # já cabe: não mexe
    assert split_to_fit("a b\nc d\ne", fits) == ["a b", "c d\ne"]  # corta entre linhas
    assert split_to_fit("a\nb c d e f", fits) == ["a\nb c", "d e f"]  # linha longa: corta entre palavras
    print("ok")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        for i, chunk in enumerate(load_chunks(), 1):
            print(f"[{i}] {chunk['where']} ({len(chunk['text'])} caracteres)")
