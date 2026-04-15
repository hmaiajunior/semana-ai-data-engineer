# Dia 2 — Infraestrutura ShopAgent

## O que foi feito

### 1. Docker — reaproveitado do Dia 1
Nenhum novo serviço Docker foi necessário. Postgres e Qdrant já estavam rodando.

### 2. Instalação das dependências Python
```bash
pip install -r src/day2/requirements.txt
pip install fastembed   # dependência indireta ausente no requirements.txt
pip install mcp         # SDK do protocolo MCP
pip install mcp-server-postgresql  # servidor MCP para Postgres
```

Pacotes principais: `llama-index-core`, `llama-index-vector-stores-qdrant`,
`llama-index-embeddings-fastembed`, `qdrant-client`, `anthropic`, `pydantic`, `psycopg2-binary`.

### 3. Pipeline de ingestão RAG (`src/day2/ingest_reviews.py`)
Script criado para:
1. Ler os 500 arquivos `reviews*.json` de `gen/data/reviews/`
2. Gerar embeddings com FastEmbed `BAAI/bge-base-en-v1.5` — **100% local, sem API key**
3. Indexar os vetores na collection `shopagent_reviews` no Qdrant

```python
Settings.embed_model = FastEmbedEmbedding(model_name="BAAI/bge-base-en-v1.5")
Settings.llm = None  # sem LLM na ingestão

documents = load_reviews(REVIEWS_DIR)   # 500 reviews
vector_store = QdrantVectorStore(client=client, collection_name=COLLECTION_NAME)
storage_context = StorageContext.from_defaults(vector_store=vector_store)
VectorStoreIndex.from_documents(documents, storage_context=storage_context)
```

### 4. Configuração dos MCPs (`.mcp.json`)
Arquivo criado na raiz do projeto conectando Claude Code aos dois stores:

```json
{
  "mcpServers": {
    "postgres": {
      "type": "stdio",
      "command": "/home/henrique/.pyenv/versions/3.12.1/bin/mcp-server-postgresql",
      "env": {
        "PG_HOST": "localhost", "PG_PORT": "5432",
        "PG_USER": "shopagent", "PG_PASSWORD": "shopagent",
        "PG_DATABASE": "shopagent"
      }
    },
    "qdrant": {
      "type": "stdio",
      "command": "/home/henrique/.pyenv/versions/3.12.1/bin/uvx",
      "args": ["mcp-server-qdrant"],
      "env": {
        "QDRANT_URL": "http://localhost:6333",
        "COLLECTION_NAME": "shopagent_reviews"
      }
    }
  }
}
```

---

## Principais dificuldades

### `fastembed` ausente no requirements.txt
- **Causa:** `llama-index-embeddings-fastembed` lista `fastembed` como dependência opcional, não obrigatória. O `requirements.txt` do projeto não declarava o pacote diretamente.
- **Erro:** `ModuleNotFoundError: No module named 'fastembed'`
- **Correção:** `pip install fastembed` separadamente

### `vectors_count` inexistente na versão atual do qdrant-client
- **Causa:** Atributo renomeado/removido em versões recentes do `qdrant-client`. O script usava `info.vectors_count` na etapa de verificação.
- **Erro:** `AttributeError: 'CollectionInfo' object has no attribute 'vectors_count'`
- **Correção:** Substituído por `client.count(COLLECTION_NAME).count`
- **Observação:** A ingestão já havia concluído com sucesso — era apenas a linha de verificação que falhava.

### Node.js ausente — MCP Postgres sem servidor oficial
- **Causa:** O servidor MCP oficial para Postgres (`@modelcontextprotocol/server-postgres`) é um pacote npm e requer Node.js, que não estava instalado na máquina.
- **Solução:** Usado `mcp-server-postgresql` (Python puro, via pip). O servidor lê as credenciais via variáveis de ambiente (`PG_HOST`, `PG_PORT`, `PG_USER`, `PG_PASSWORD`, `PG_DATABASE`).

### `mcp-server-postgres` (pip) era pacote placeholder
- **Causa:** Existe um pacote chamado `mcp-server-postgres` no PyPI que contém apenas uma função `hello()` — não é um servidor MCP funcional.
- **Erro:** Sem erro explícito — o pacote simplesmente não fornecia executáveis.
- **Correção:** Usado `mcp-server-postgresql` (com "l" no final), que é o pacote correto e funcional.

### `mcp-server-postgresql` falha sem variáveis de ambiente
- **Causa:** O servidor valida as configurações via Pydantic na inicialização e encerra imediatamente se as variáveis `PG_*` não estiverem no ambiente.
- **Erro:** `ValidationError: 5 validation errors for PostgresSettings — PG_HOST Field required`
- **Correção:** As variáveis são passadas via campo `env` dentro do `.mcp.json`, injetadas pelo Claude Code ao iniciar o processo.

---

## Situação final

| Store | Status | Detalhe |
|-------|--------|---------|
| Postgres (The Ledger) | Pronto | 500 customers / 200 products / 5.000 orders |
| Qdrant (The Memory) | Pronto | 500 reviews indexadas na collection `shopagent_reviews` |
| MCP Postgres | Configurado | `mcp-server-postgresql` via `.mcp.json` |
| MCP Qdrant | Configurado | `mcp-server-qdrant` via uvx no `.mcp.json` |

### Como usar os MCPs
Reinicie o Claude Code para carregar o `.mcp.json`. Após isso, consultas híbridas funcionam diretamente:

```
"Qual o faturamento por estado?"
  → MCP Postgres executa SQL → resultado exato

"Quais clientes reclamam de entrega?"
  → MCP Qdrant busca semanticamente → reviews relevantes
```

### Observação importante
A chave `ANTHROPIC_API_KEY` **não foi necessária** para o Dia 2. Os embeddings são gerados localmente via FastEmbed, e as queries nos stores são diretas. O Claude Code gerencia sua própria autenticação com a Anthropic independentemente.
