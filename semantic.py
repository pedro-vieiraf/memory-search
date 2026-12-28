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

from chunk import load_chunks, split_to_fit

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
LIMIT = 128  # tokens que o modelo lê; o resto do texto é ignorado, sem aviso


@cache
def load_model():
    return TextEmbedding(MODEL, cache_dir=str(Path(__file__).parent / "models"))


@cache
def embed(texts):
    """Transforma cada texto (tupla) em um vetor de 384 números, todos com tamanho 1."""
    vectors = np.array(list(load_model().embed(texts)))
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def pieces(chunk):
    """Divide um pedaço em textos que o modelo lê inteiros. Todos levam o título, para não perder o assunto."""
    title = chunk["where"][-200:] + "\n"  # um título enorme não deixaria espaço para o texto
    # token_count para de contar em LIMIT, então "= LIMIT" pode ser um texto cortado
    parts = split_to_fit(chunk["text"], lambda part: load_model().token_count(title + part) < LIMIT)
    return [title + part for part in parts]


def search(question, chunks, top=3):
    """Devolve os pedaços mais parecidos: [(semelhança, pedaço, {})]. Vale a melhor parte de cada pedaço."""
    if not chunks:
        return []
    # shortcut: recalcula tudo a cada execução; para muitas notas, use o store.py
    owners, texts = zip(*((i, text) for i, c in enumerate(chunks) for text in pieces(c)))
    parts = embed(texts) @ embed((question,))[0]  # cosseno: 1 = mesma direção, perto de 0 = sem relação
    similarity = np.full(len(chunks), -1.0)
    np.maximum.at(similarity, np.array(owners), parts)  # fica com a melhor parte de cada pedaço
    return [(float(similarity[i]), chunks[i], {}) for i in np.argsort(-similarity)[:top]]


def test():
    chunks = [{"where": "a", "text": "o cachorro late"}, {"where": "b", "text": "imposto de renda"}]
    assert search("um cão fazendo barulho", chunks)[0][1]["where"] == "a"
    assert search("x", []) == []
    # o fim de um pedaço longo também é achado, e o pedaço volta inteiro
    long = {"where": "c", "text": "o cachorro late no quintal\n" * 40 + "declarar o imposto de renda"}
    assert len(pieces(long)) > 1 and all(load_model().token_count(p) < LIMIT for p in pieces(long))
    score, found, _ = search("pagar tributos ao governo", [long])[0]
    assert found == long and score > float(embed((long["text"],))[0] @ embed(("pagar tributos ao governo",))[0])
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
