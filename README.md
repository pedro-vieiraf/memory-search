# memory-search

RAG pequeno sobre as minhas notas em Markdown (`~/Documents/diary` e `~/Documents/ai-studies`), feito para estudo com ajuda de IA.

| Arquivo | Etapa |
|---|---|
| `chunk.py` | Divide as notas em pedaços, um por título, e corta em partes os que não cabem no modelo |
| `conversations.py` | Transforma os históricos do Claude Code em chunks e esconde senhas, tokens, e-mails, CPF e telefone |
| `search.py` | Busca por palavra (BM25) |
| `semantic.py` | Busca por significado (embeddings locais) |
| `hybrid.py` | Junta as duas pela posição (RRF) |
| `store.py` | Guarda os vetores no PostgreSQL com pgvector, um por parte, e calcula só o que mudou |
| `ask.py` | Responde com o Claude, usando só os pedaços achados |
| `evaluate.py` | Mede a busca com perguntas de resposta conhecida |
| `examples/` | Notas inventadas e as perguntas usadas na medição |

## Instalar

Requer Python 3.13 (o `fastembed` ainda não instala no 3.15) e, para o `ask.py`, Docker e o Claude Code.

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt

# banco dos vetores, só neste computador
echo "MEMORY_DB_PASSWORD=$(openssl rand -hex 16)" > .env
docker compose up -d --wait
```

O modelo de embeddings (cerca de 220 MB) é baixado no primeiro uso.

## Usar

```bash
.venv/bin/python ask.py "sua pergunta"
.venv/bin/python hybrid.py --compare   # compara as três buscas nas notas de exemplo
```

Para usar as suas notas, mude `FOLDERS` em `chunk.py`.

A busca roda no PC. O `ask.py` envia à Anthropic os 5 pedaços achados nas notas e os 5 das conversas.

As conversas (`~/.claude/projects`) são buscadas à parte: juntas com as notas, elas são tantas que empurram o diário para baixo. O filtro de dados sensíveis só reconhece formatos conhecidos; uma senha solta no meio de uma frase passa.

## Resultado

O modelo de embeddings lê só 128 tokens e ignora o resto sem avisar. Por isso, um pedaço longo vira várias partes, cada uma com o seu vetor. A busca usa a parte mais parecida, mas devolve o pedaço inteiro.

Nas 12 perguntas de exemplo, quantas têm a resposta entre os 5 primeiros pedaços:

| Busca | Mesmas palavras da nota | Outras palavras |
|---|---|---|
| Por palavra | 6 de 6 | 3 de 6 |
| Por significado | 6 de 6 | 5 de 6 |
| Híbrida | 6 de 6 | 5 de 6 |

São poucas perguntas: mostram a tendência, não provam qual busca é melhor. Um erro conhecido é "desperdício de água de madrugada", que não acha a nota sobre a bomba ligada a noite inteira.
