"""Guarda os vetores no PostgreSQL (pgvector), para calcular só o que mudou.

Uso: .venv/bin/python store.py          atualiza o banco com as notas e conversas atuais
     .venv/bin/python store.py --test   (não toca nos dados guardados)
"""
import hashlib
import sys
from pathlib import Path

import psycopg

from chunk import load_chunks
from conversations import load_conversations
from semantic import embed, pieces

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS pieces (
    hash      text NOT NULL,           -- impressão digital do chunk: mudou o texto, mudou o hash
    part      int NOT NULL,            -- 0, 1, 2...: um chunk longo tem várias partes
    content   text NOT NULL,           -- título + parte, o que virou vetor
    embedding vector(384) NOT NULL,
    PRIMARY KEY (hash, part)
);
"""


def connect():
    env = Path(__file__).parent / ".env"
    password = env.read_text().split("MEMORY_DB_PASSWORD=")[1].split()[0]
    try:
        return psycopg.connect(host="127.0.0.1", port=5440, user="memory", dbname="memory",
                               password=password, connect_timeout=5)
    except psycopg.OperationalError as error:
        sys.exit(f"Banco fora do ar. Rode 'docker compose up -d' em {env.parent}\n{error}")


def fingerprint(chunk):
    return hashlib.sha256(f"{chunk['where']}\n{chunk['text']}".encode()).hexdigest()


def to_sql(vector):
    return "[" + ",".join(map(str, vector)) + "]"


def add(db, chunks, embed=embed):
    """Guarda as partes dos chunks que ainda não estão na tabela. Devolve quantos chunks."""
    current = {fingerprint(c): c for c in chunks}
    stored = {row[0] for row in db.execute("SELECT DISTINCT hash FROM pieces")}
    new = [h for h in current if h not in stored]
    if new:
        rows = [(h, part, text) for h in new for part, text in enumerate(pieces(current[h]))]
        vectors = embed(tuple(text for _, _, text in rows))
        with db.cursor() as cursor:
            cursor.executemany("INSERT INTO pieces VALUES (%s, %s, %s, %s::vector) ON CONFLICT DO NOTHING",
                               [(*row, to_sql(v)) for row, v in zip(rows, vectors)])
    return len(new)


def sync(db, chunks, embed=embed):
    """Deixa a tabela igual aos chunks: guarda os novos e apaga os que sumiram. Devolve (chunks novos, partes removidas)."""
    new = add(db, chunks, embed)
    old = db.execute("DELETE FROM pieces WHERE hash <> ALL(%s)", ([fingerprint(c) for c in chunks],)).rowcount
    return new, old


def update(chunks):
    with connect() as db:
        db.execute(SCHEMA)
        return sync(db, chunks)


def query(db, vector, chunks, top):
    """Procura só entre os chunks dados. <=> é a distância do cosseno: 0 = igual. Semelhança = 1 - distância.
    Vale a parte mais parecida (MIN), mas quem volta é o chunk inteiro."""
    by_hash = {fingerprint(c): c for c in chunks}
    rows = db.execute("SELECT 1 - MIN(embedding <=> %(v)s::vector) AS score, hash FROM pieces "
                      "WHERE hash = ANY(%(hashes)s) GROUP BY hash ORDER BY score DESC LIMIT %(top)s",
                      {"v": to_sql(vector), "top": top, "hashes": list(by_hash)})
    return [(score, by_hash[h], {}) for score, h in rows]


def search(question, chunks, top=3):
    """Mesma busca do semantic.py, com os vetores vindos do banco."""
    with connect() as db:
        db.execute(SCHEMA)
        add(db, chunks)
        return query(db, embed((question,))[0], chunks, top)


def test():
    calls = []

    def fake(texts):
        calls.append(len(texts))
        return [[1.0 if "gato" in t else 0.0, 1.0] + [0.0] * 382 for t in texts]

    cat, dog, new = ({"where": w, "text": t} for w, t in (("a", "gato"), ("b", "cão"), ("c", "sol")))
    with connect() as db:
        db.execute(SCHEMA)
        # a tabela temporária esconde a verdadeira e some no fim
        db.execute("CREATE TEMP TABLE pieces (hash text, part int, content text, embedding vector(384), PRIMARY KEY (hash, part))")
        assert sync(db, [cat, dog], fake) == (2, 0)
        assert sync(db, [cat, dog], fake) == (0, 0) and calls == [2]  # nada mudou, nada recalculado
        assert sync(db, [cat, new], fake) == (1, 1) and calls == [2, 1]
        result = query(db, fake(["gato"])[0], [cat, new], 1)
        assert result[0][1] == cat and abs(result[0][0] - 1) < 1e-6
        assert query(db, fake(["gato"])[0], [new], 5)[0][1] == new  # só procura entre os chunks dados
        long = {"where": "d", "text": "chuva " * 300 + "gato"}  # "gato" só aparece na última parte
        assert sync(db, [long, new], fake)[0] == 1
        parts = calls[-1]
        assert parts > 1
        result = query(db, fake(["gato"])[0], [long, new], 5)
        assert [r[1] for r in result] == [long, new]  # cada chunk volta uma vez só, inteiro
        assert sync(db, [new], fake) == (0, parts)  # some o chunk, somem todas as partes
        db.rollback()
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    else:
        added, removed = update(load_chunks() + load_conversations())
        print(f"{added} chunks novos, {removed} partes removidas")
