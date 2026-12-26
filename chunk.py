"""Etapa 1 do RAG: dividir os .md em pedaços (chunks), um por título.

Uso: python3 chunk.py          mostra os pedaços
     python3 chunk.py --test   roda o teste
"""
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
    print("ok")


if __name__ == "__main__":
    if "--test" in sys.argv:
        test()
    else:
        for i, chunk in enumerate(load_chunks(), 1):
            print(f"[{i}] {chunk['where']} ({len(chunk['text'])} caracteres)")
