# Notas de estudo

## Banco de dados

### Índice
Estrutura que acelera consultas, como o índice de um livro. Em troca, deixa a escrita um pouco mais lenta.

### Transação
Conjunto de operações que acontece por inteiro ou não acontece.

### Migration
Arquivo versionado que altera a estrutura do banco. Nunca edite uma que já rodou: crie outra.

## Web

### Cache
Cópia temporária de um resultado para não calcular de novo. O difícil é saber quando jogar fora.

### Idempotência
Repetir a mesma operação não muda o resultado. Evita cobrar o cliente duas vezes.

### CORS
Regra do navegador que controla quais sites podem chamar a sua API.

## Docker

### Imagem e container
A imagem é a receita; o container é o bolo pronto, em execução.

### Volume
Pasta que sobrevive quando o container é removido. Sem ele, os dados do banco se perdem.
