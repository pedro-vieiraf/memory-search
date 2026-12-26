"""Etapa 3 do RAG: buscar por significado, com embeddings.

Uso: .venv/bin/python semantic.py "sua pergunta"
     .venv/bin/python semantic.py --compare   compara com a busca por palavra (--compare --mine: nas minhas notas)
     .venv/bin/python semantic.py --test
"""
import sys
from functools import cache
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

from chunk import load_chunks

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"  # lê só os primeiros 128 tokens


@cache
def load_model():
    return TextEmbedding(MODEL, cache_dir=str(Path(__file__).parent / "models"))


@cache
def embed(texts):
    """Transforma cada texto (tupla) em um vetor de 384 números, todos com tamanho 1."""
    vectors = np.array(list(load_model().embed(texts)))
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def search(question, chunks, top=3):
    """Devolve os pedaços mais parecidos: [(semelhança, pedaço, {})]."""
    if not chunks:
        return []
    # shortcut: recalcula os vetores a cada execução; salvar em disco quando ficar lento
    vectors = embed(tuple(c["where"] + "\n" + c["text"] for c in chunks))
    similarity = vectors @ embed((question,))[0]  # cosseno: 1 = mesma direção, perto de 0 = sem relação
    return [(float(similarity[i]), chunks[i], {}) for i in np.argsort(-similarity)[:top]]


def test():
    chunks = [{"where": "a", "text": "o cachorro late"}, {"where": "b", "text": "imposto de renda"}]
    assert search("um cão fazendo barulho", chunks)[0][1]["where"] == "a"
    assert search("x", []) == []
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    elif sys.argv[1:2] == ["--compare"]:
        import evaluate
        print("=== POR PALAVRA")
        evaluate.evaluate()
        print("=== POR SIGNIFICADO")
        evaluate.evaluate(search)
    elif len(sys.argv) < 2:
        sys.exit(__doc__)
    else:
        for score, chunk, _ in search(" ".join(sys.argv[1:]), load_chunks()):
            print(f"\nSEMELHANÇA {score:.2f}\n{chunk['where']}\n{chunk['text'][:200]}")
        print()
