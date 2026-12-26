"""Busca híbrida: junta a busca por palavra e a por significado.

Uso: .venv/bin/python hybrid.py "sua pergunta"
     .venv/bin/python hybrid.py --compare   nas notas de exemplo (--mine: nas minhas; --conversations: nas conversas)
     .venv/bin/python hybrid.py --test
"""
import sys
from functools import partial

import search as by_word
import semantic as by_meaning
from chunk import load_chunks

K = 60  # valor usual do RRF: suaviza a vantagem do 1º lugar


def merge(rankings, top):
    """RRF: cada lista dá 1/(K + posição) pontos ao pedaço. As notas originais não são usadas."""
    scores, chunks, places = {}, {}, {}
    for name, ranking in rankings.items():
        for place, (_, chunk, _) in enumerate(ranking, 1):
            key = (chunk["where"], chunk["text"])
            chunks[key] = chunk
            scores[key] = scores.get(key, 0) + 1 / (K + place)
            places.setdefault(key, {})[name] = place
    best = sorted(scores, key=lambda key: -scores[key])[:top]
    return [(scores[key], chunks[key], places[key]) for key in best]


def search(question, chunks, top=3, meaning=by_meaning.search):
    return merge({
        "palavra": by_word.search(question, chunks, len(chunks)),
        "significado": meaning(question, chunks, len(chunks)),
    }, top)


def test():
    a, b, c = ({"where": w, "text": w} for w in "abc")
    result = merge({"palavra": [(9, a, {}), (1, b, {})], "significado": [(0.9, b, {}), (0.8, c, {}), (0.1, a, {})]}, 3)
    assert [r[1]["where"] for r in result] == ["b", "a", "c"]  # 2º e 1º ganha de 1º e 3º
    assert result[0][2] == {"palavra": 2, "significado": 1}
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    elif sys.argv[1:2] == ["--compare"]:
        import evaluate
        meaning = by_meaning.search
        if len(sys.argv) > 2:  # dados reais: vetores guardados no banco
            import store
            meaning = store.search
        for name, find in (("PALAVRA", by_word.search), ("SIGNIFICADO", meaning), ("HÍBRIDA", partial(search, meaning=meaning))):
            print(f"=== {name}")
            evaluate.evaluate(find)
    elif len(sys.argv) < 2:
        sys.exit(__doc__)
    else:
        for _, chunk, places in search(" ".join(sys.argv[1:]), load_chunks()):
            print(f"\n{places}\n{chunk['where']}\n{chunk['text'][:200]}")
        print()
