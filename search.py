"""Etapa 2 do RAG: buscar por palavra, com a fórmula BM25.

Uso: python3 search.py "sua pergunta"
     python3 search.py --test
"""
import math
import re
import sys
import unicodedata
from collections import Counter

from chunk import load_chunks

K1 = 1.5  # quanto a repetição de uma palavra ainda soma pontos
B = 0.75  # quanto um pedaço longo é penalizado


def words(text):
    """'Não usar a Bland!' -> ['nao', 'usar', 'a', 'bland']"""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.findall(r"\w+", text)


def search(question, chunks, top=3):
    """Devolve os melhores pedaços: [(nota, pedaço, {palavra: pontos})]."""
    if not chunks:
        return []
    counts = [Counter(words(c["where"] + " " + c["text"])) for c in chunks]
    average = sum(c.total() for c in counts) / len(counts)
    found_in = Counter(word for c in counts for word in c)  # em quantos pedaços cada palavra aparece

    results = []
    for chunk, count in zip(chunks, counts):
        points = {}
        for word in set(words(question)) & count.keys():
            rarity = math.log(1 + (len(chunks) - found_in[word] + 0.5) / (found_in[word] + 0.5))
            size = 1 - B + B * count.total() / average
            points[word] = rarity * count[word] * (K1 + 1) / (count[word] + K1 * size)
        if points:
            results.append((sum(points.values()), chunk, points))
    return sorted(results, key=lambda r: -r[0])[:top]


def test():
    chunks = [{"where": "a", "text": "o gato dorme"}, {"where": "b", "text": "o cão e o osso"}, {"where": "c", "text": "o sol"}]
    assert words("Não usar a Bland!") == ["nao", "usar", "a", "bland"]
    assert search("CAO", chunks)[0][1]["where"] == "b"
    points = search("o gato", chunks)[0][2]
    assert points["gato"] > points["o"]  # palavra rara vale mais
    assert search("avião", chunks) == [] and search("x", []) == []
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    elif len(sys.argv) < 2:
        sys.exit(__doc__)
    else:
        for score, chunk, points in search(" ".join(sys.argv[1:]), load_chunks()):
            best = ", ".join(f"{w} {p:.1f}" for w, p in sorted(points.items(), key=lambda x: -x[1])[:5])
            print(f"\nNOTA {score:.1f}  ({best})\n{chunk['where']}\n{chunk['text'][:200]}")
        print()
