"""Mede a busca com perguntas de resposta conhecida.

Uso: python3 evaluate.py          mede a busca por palavra nas notas de exemplo
     python3 evaluate.py --mine   usa as minhas notas e o my-questions.json (fora do Git)
     python3 evaluate.py --conversations   usa as conversas e o my-conversation-questions.json (fora do Git)
Acerto = um pedaço que contém um dos trechos esperados aparece entre os primeiros.
"""
import json
import sys
from pathlib import Path

from chunk import load_chunks
from conversations import load_conversations
from search import search

HERE = Path(__file__).parent


def load_cases():
    """Devolve (pedaços, {tipo: [(pergunta, trechos que identificam a resposta)]})."""
    if "--conversations" in sys.argv:
        return load_conversations(), json.loads((HERE / "my-conversation-questions.json").read_text(encoding="utf-8"))
    if "--mine" in sys.argv:
        return load_chunks(), json.loads((HERE / "my-questions.json").read_text(encoding="utf-8"))
    return load_chunks([HERE / "examples"]), json.loads((HERE / "examples/questions.json").read_text(encoding="utf-8"))


def position(question, answers, chunks, find):
    """Lugar do primeiro pedaço certo (1 = primeiro), ou None."""
    for place, (_, chunk, _) in enumerate(find(question, chunks, len(chunks)), 1):
        if any(answer in chunk["text"] for answer in answers):
            return place
    return None


def evaluate(find=search):
    chunks, groups = load_cases()
    for name, cases in groups.items():
        places = []
        for question, answers in cases:
            # se a nota mudar, o teste avisa em vez de contar como erro da busca
            assert any(a in c["text"] for a in answers for c in chunks), f"resposta sumiu das notas: {question}"
            places.append(position(question, answers, chunks, find))
            print(f"  {str(places[-1] or '-'):>3}  {question}")
        first, top3, top5 = (sum(p is not None and p <= n for p in places) for n in (1, 3, 5))
        print(f"{name} ({len(cases)}): em 1º {first}, entre os 3 primeiros {top3}, entre os 5 {top5}\n")


if __name__ == "__main__":
    evaluate()
