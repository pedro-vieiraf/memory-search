"""Transforma os históricos do Claude Code em chunks, sem senhas nem dados pessoais.

Uso: python3 conversations.py          conta os chunks e o que foi escondido
     python3 conversations.py --test
"""
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path.home() / ".claude" / "projects"
SIZE = 500  # na medição, vários trechos curtos acharam mais do que poucos longos com o mesmo total de texto
# avisos automáticos do Claude Code, que não são fala de ninguém
AUTOMATIC = ("<task-notification", "<command-", "<local-command", "[Request interrupted", "Base directory for this skill")

# shortcut: só esconde formatos conhecidos; uma senha solta no meio de uma frase passa
SECRETS = {
    "chave privada": r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
    "token": r"\b(?:sk-|gh[pousr]_|github_pat_|glpat-|xox[abprs]-|AKIA|AIza|ntn_|secret_)[\w-]{12,}|\beyJ[\w-]+\.[\w-]+\.[\w-]*",
    "senha em URL": r"(?<=://)[^\s/:@]+:[^\s/@]+(?=@)",
    "senha": r"(?i)(?<![a-z])(?:[\w-]*(?:password|passwd|secret|token|api[_-]?key)|senha)[\"'`*]*\s*[=:]\s*[\"'`*]*[^\s\"'`*,;|]{4,}",
    "e-mail": r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b",
    "CPF": r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",
    "telefone": r"(?<![\w.])(?:\+?55\s?)?\(?\d{2}\)?\s?9\d{4}[-\s]?\d{4}(?![\w.])",
}


def redact(text, found=None):
    for name, pattern in SECRETS.items():
        text, count = re.subn(pattern, f"[{name} removido]", text, flags=re.S)
        if found is not None:
            found[name] += count
    return text


def read(line):
    """Devolve (uuid, quem, data, texto) ou None se a linha não é fala."""
    try:
        row = json.loads(line)
    except ValueError:
        return None  # a sessão aberta pode ter a última linha incompleta
    if row.get("type") not in ("user", "assistant") or row.get("isMeta") or row.get("isCompactSummary"):
        return None
    content = row["message"]["content"]
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    text = "\n".join(b["text"] for b in content if b["type"] == "text")
    # texto colado costuma ser log ou documento de fora: é ruído e pode ter dados sensíveis
    text = re.sub(r"<(system-reminder|pasted_content)\b.*?</\1>", "", text, flags=re.S).strip()
    if not text or text.startswith(AUTOMATIC):
        return None
    when = datetime.fromisoformat(row["timestamp"]).astimezone()
    return row["uuid"], row["type"], f"{when:%Y-%m-%d %H:%M}", text


def split(turns, found=None):
    """Junta cada pergunta com a resposta dela e corta em chunks de até SIZE caracteres."""
    chunks, where, lines = [], None, []

    def save():
        if where and "".join(lines).strip():
            chunks.append({"where": where, "text": "\n".join(lines).strip()})
        lines.clear()

    for _, who, when, text in turns:
        text = redact(text, found)
        if who == "user":
            save()
            where = f"conversa {when} > {' '.join(text.split())[:80]}"
        for line in (("Usuário: " if who == "user" else "Claude: ") + text).splitlines():
            if sum(map(len, lines)) + len(line) > SIZE:
                save()
            lines.append(line)
    save()
    return chunks


def before_last_question(turns):
    """Na conversa aberta, a pergunta de agora ainda não tem resposta e seria sempre a mais parecida."""
    asked = [i for i, turn in enumerate(turns) if turn[1] == "user"]
    return turns[:asked[-1]] if asked else turns


def load_conversations(root=ROOT, found=None):
    seen, chunks = set(), []
    for path in sorted(root.glob("*/*.jsonl")):
        with path.open(encoding="utf-8") as lines:
            # uma sessão retomada repete mensagens da anterior
            turns = [t for t in map(read, lines) if t and t[0] not in seen]
        seen.update(t[0] for t in turns)
        if path.stem == os.environ.get("CLAUDE_CODE_SESSION_ID"):
            turns = before_last_question(turns)
        chunks += split(turns, found)
    return chunks


def test():
    hidden = ["ghp_" + "a1" * 12, "DB_PASSWORD=abc12345", "senha: `abc12345`", '"api_key": "abc12345"', "x@y.com.br",
              "postgres://eu:abc12345@host/db", "123.456.789-00", "(11) 91234-5678",
              "-----BEGIN PRIVATE KEY-----\nabc12345\n-----END PRIVATE KEY-----"]
    for text in hidden:
        clean = redact(text)
        assert "removido]" in clean and "abc12345" not in clean, clean
    for text in ("a senha fica no .env", "2026-12-26 17:56", "1500 tokens: ok", "http://127.0.0.1:5440"):
        assert redact(text) == text, redact(text)

    def row(**kw):
        return json.dumps({"type": "user", "uuid": "1", "timestamp": "2026-01-10T12:00:00Z",
                           "message": {"content": "oi<system-reminder>x</system-reminder>"}} | kw)
    assert read(row())[3] == "oi"
    assert read(row(isCompactSummary=True)) is read(row(isMeta=True)) is read('{"incompleta') is None
    assert read(row(message={"content": [{"type": "tool_result", "content": "segredo"}]})) is None
    assert read(row(message={"content": "<task-notification> x"})) is None

    chunks = split([("1", "user", "d1", "por quê?"), ("2", "assistant", "d1", "a" * 400 + "\n" + "b" * 400), ("3", "user", "d2", "e?")])
    assert [c["where"] for c in chunks] == ["conversa d1 > por quê?"] * 2 + ["conversa d2 > e?"]
    assert chunks[0]["text"].startswith("Usuário: por quê?\nClaude: aaa")
    talk = [("1", "user", "d", "a"), ("2", "assistant", "d", "b"), ("3", "user", "d", "c"), ("4", "assistant", "d", "vou buscar")]
    assert before_last_question(talk) == talk[:2]
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    else:
        found = Counter()
        chunks = load_conversations(found=found)
        print(f"{len(chunks)} chunks, {sum(len(c['text']) for c in chunks)} caracteres\nescondidos: {dict(found)}")
