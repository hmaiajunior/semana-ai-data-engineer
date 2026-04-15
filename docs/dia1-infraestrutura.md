# Dia 1 — Infraestrutura ShopAgent

## O que foi feito

### 1. Análise do projeto
Repositório da Semana AI Data Engineer 2026. Arquitetura multi-agente com:
- **Postgres** (The Ledger) — dados estruturados: customers, products, orders
- **Qdrant** (The Memory) — dados semânticos: reviews via RAG
- **ShadowTraffic** — geração sintética de dados de e-commerce

### 2. Configuração de credenciais
- `gen/.env` — conexões Postgres e Qdrant
- `gen/license.env` — licença do ShadowTraffic (Free Trial, expira 2026-05-14)

### 3. Correções no `shadowtraffic.json`
Diversas incompatibilidades de API entre a config original e a versão 1.15.7 disponível no Docker Hub. Detalhes na seção de dificuldades.

### 4. Correções no `init.sql`
Removidas FK constraints das orders (`REFERENCES customers`, `REFERENCES products`) pois o ShadowTraffic não suporta lookup cross-generator na versão disponível.

### 5. Correções no `docker-compose.yml`
Versão do ShadowTraffic fixada em `shadowtraffic:1.15.7` para evitar breaking changes de versões futuras.

### 6. Criação do `gen/.gitignore`
Excluindo dados gerados e credenciais do controle de versão:
```
data/reviews/*.json
data/reviews/*.jsonl
.env
license.env
```

### 7. Geração dos dados
Dados gerados com sucesso ao subir o `docker compose up`:
- 500 customers → Postgres
- 200 products → Postgres
- 5000 orders → Postgres
- 500 reviews → filesystem (`gen/data/reviews/`)

---

## Principais dificuldades

### `tablePolicy: "truncate"` inválido
- **Causa:** API quebrada entre versões do ShadowTraffic
- **Correção:** Alterado para `"dropAndCreate"`

### `weightedOneOf` com choices primitivos
- **Causa:** Config original usava formato antigo (lista de strings + array `weights` separado)
- **Correção:** Novo formato exigido: `[{"value": "x", "weight": 0.5}, ...]`

### Campo `connection` ausente nos generators
- **Causa:** Quando há múltiplas conexões definidas, cada generator precisa declarar explicitamente qual usar
- **Correção:** Adicionado `"connection": "pg"` ou `"connection": "fs"` em cada generator

### `throttle` como inteiro
- **Causa:** Config original usava `"throttle": 100` (inteiro)
- **Correção:** API 1.15.7 exige objeto: `"throttle": {"ms": 100}`

### `fileConfigs.fileName` inválido
- **Causa:** Campo `fileName` foi renomeado/removido na versão 1.15.7
- **Correção:** Substituído por `format`, `multiFile` e `filePrefix`

### `multiFile: false` causava crash
- **Causa:** Bug interno: `Don't know how to create ISeq from: java.lang.Boolean`
- **Correção:** Usar `"multiFile": null` no lugar de `false`

### Generator `lookup` não funciona
- **Causa:** Cross-generator lookup (referenciar IDs gerados em outro generator) sem suporte na versão disponível
- **Correção:** Substituído por `{"_gen": "uuid"}` independente em `customer_id` e `product_id` das orders

### FK constraints no Postgres
- **Causa consequente:** Como `lookup` foi removido, as orders geram UUIDs aleatórios que não correspondem a customers/products reais
- **Correção:** Removidas as FK constraints `REFERENCES` do `init.sql` para que o Postgres aceite os dados

### Campo `name` ausente nos generators
- **Causa:** O scheduler do 1.15.7 usa o campo `name` para identificar generators nas stages; o campo `topic` sozinho não é suficiente
- **Correção:** Adicionado `"name"` em todos os generators além de `"topic"`

### Conflito de porta 5432
- **Causa:** Container `postgres` de sessão anterior ainda em execução
- **Correção:** `docker stop postgres` antes de subir o compose

---

## Situação final

- Infraestrutura rodando localmente (Postgres + Qdrant + ShadowTraffic)
- Dados gerados com sucesso

### Observação para o Dia 2
As reviews foram geradas como **500 arquivos individuais** (`reviews0.json`, `reviews1.json`, ..., `reviews499.json`) em vez de um único JSONL consolidado. Isso ocorre porque `multiFile: null` não desativa a geração multi-arquivo — apenas evita o crash.

Isso será endereçado na ingestão do **Dia 2** (LlamaIndex + Qdrant): o pipeline de ingestão deverá ler todos os arquivos do diretório `gen/data/reviews/` em vez de um único arquivo.
