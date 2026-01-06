# WhatsApp MCP

[![Status](https://img.shields.io/badge/status-active-success?style=flat-square)](https://github.com/baku01/whatsapp-mcp)
[![Python](https://img.shields.io/badge/python-3.11+-blue?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Go](https://img.shields.io/badge/go-1.24+-00ADD8?style=flat-square&logo=go&logoColor=white)](https://go.dev/)
[![Licenca](https://img.shields.io/badge/licenca-MIT-green?style=flat-square)](LICENSE)

Servidor MCP para integrar WhatsApp a assistentes de IA. O projeto combina uma bridge local em Go (responsavel pela sessao do WhatsApp e sincronizacao) com um servidor MCP em Python (responsavel por expor ferramentas, recursos e prompts para o cliente MCP).

## O que voce ganha

- Pesquisa e recuperacao de mensagens, chats e contatos direto do seu banco local
- Envio de mensagens, arquivos e notas de voz via WhatsApp
- Cache local em SQLite para consultas rapidas e historico persistente
- Transporte MCP via stdio (padrao), SSE ou streamable HTTP

## Arquitetura

```
Cliente MCP (Claude/Cursor/etc)
         |
         v
Servidor MCP (Python)
         |
    +----+----+
    |         |
Banco SQLite  Bridge WhatsApp (Go)
               |
               v
         Servidores WhatsApp
```

## Requisitos

- Go 1.24+
- Python 3.11+
- uv (recomendado) ou pip
- FFmpeg (necessario para notas de voz)

## Comece rapido

### 1) Suba a bridge do WhatsApp (Go)

```bash
git clone https://github.com/baku01/whatsapp-mcp.git
cd whatsapp-mcp/whatsapp-bridge

go mod download
go run main.go
```

Na primeira execucao, um QR sera exibido no terminal. Escaneie com o aplicativo do WhatsApp (Menu > Aparelhos conectados > Conectar um aparelho). Mantenha este processo em execucao.

### 2) Conecte o servidor MCP (Python)

#### Opcao A: stdio (recomendado)

Adicione ao seu `mcp.json` ou `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "whatsapp": {
      "command": "uv",
      "args": [
        "--directory",
        "/ABS/PATH/whatsapp-mcp/whatsapp-mcp-server",
        "run",
        "main.py"
      ]
    }
  }
}
```

#### Opcao B: SSE (HTTP)

```bash
cd whatsapp-mcp/whatsapp-mcp-server
uv run main.py --transport sse --host 0.0.0.0 --port 8000
```

O servidor expoe:
- `GET /sse` para conexao de eventos
- `POST /messages/` para mensagens MCP

Exemplo de configuracao do cliente:

```json
{
  "mcpServers": {
    "whatsapp-sse": {
      "type": "sse",
      "url": "http://localhost:8000/sse"
    }
  }
}
```

#### Opcao C: streamable HTTP

```bash
cd whatsapp-mcp/whatsapp-mcp-server
uv run main.py --transport streamable-http --host 0.0.0.0 --port 8000
```

Exemplo de configuracao do cliente:

```json
{
  "mcpServers": {
    "whatsapp-http": {
      "type": "streamable-http",
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

## Configuracao

### Bridge (Go)

| Variavel | Padrao | Descricao |
| --- | --- | --- |
| `SERVER_HOST` | `0.0.0.0` | Host do servidor HTTP da bridge |
| `SERVER_PORT` | `8080` | Porta do servidor HTTP da bridge |
| `STORE_DIR` | `store` | Diretorio de dados locais |
| `MESSAGES_DB` | `file:store/messages.db?_foreign_keys=on` | DSN do banco de mensagens |
| `WHATSAPP_DB` | `file:store/whatsapp.db?_foreign_keys=on` | DSN do banco da sessao WhatsApp |
| `LOG_LEVEL` | `INFO` | Nivel de log |
| `LOG_QUIET` | `false` | Reduz logs da bridge |
| `QR_TIMEOUT_SECONDS` | `180` | Tempo limite para escanear o QR |

### Servidor MCP (Python)

| Variavel | Padrao | Descricao |
| --- | --- | --- |
| `WHATSAPP_API_BASE_URL` | `http://localhost:8080/api` | Base URL da bridge |
| `STORE_DIR` | `../whatsapp-bridge/store` | Diretorio padrao do banco local |
| `LOG_LEVEL` | `INFO` | Nivel de log |

## Ferramentas MCP

| Ferramenta | Descricao |
| --- | --- |
| `search_contacts` | Busca contatos por nome ou numero |
| `list_messages` | Lista mensagens com filtros e contexto opcional |
| `list_chats` | Lista conversas com ordenacao e ultima mensagem |
| `get_chat` | Retorna metadados de um chat por JID |
| `get_direct_chat_by_contact` | Encontra chat direto a partir do numero |
| `get_contact_chats` | Lista chats associados a um contato |
| `get_message_context` | Recupera mensagens ao redor de um ID |
| `send_message` | Envia mensagem de texto |
| `send_file` | Envia arquivo local com MIME detectado |
| `send_audio_message` | Converte e envia audio como nota de voz (FFmpeg) |
| `download_media` | Baixa midia da conversa para o disco |

### Recursos MCP

- `whatsapp://chats` - lista de chats
- `whatsapp://chat/{jid}` - detalhes de um chat

### Prompts MCP

- `summarize_chat` - sumariza as ultimas 50 mensagens (argumento `chat_jid`)

## Aviso de seguranca

Este projeto expoe mensagens privadas a modelos de linguagem. Existe risco real de **injecao de prompt**, que pode levar a vazamento de dados ou acoes nao autorizadas.

Mitigacoes recomendadas:

- **Armazenamento local**: dados ficam no SQLite local
- **Confirmacao explicita**: o cliente MCP deve pedir aprovacao antes de executar ferramentas
- **Auditoria**: revise argumentos das ferramentas antes de autorizar

## Solucao de problemas

- **Primeira sincronizacao lenta**: o WhatsApp pode levar alguns minutos para baixar chats e midias.
- **Windows + CGO**: `go-sqlite3` exige compilador C. Instale o MSYS2 e rode com `CGO_ENABLED=1`.
- **Bridge nao conecta**: verifique se o QR ainda esta valido e se `SERVER_PORT` nao esta em uso.

## Testes

```bash
cd whatsapp-mcp/whatsapp-mcp-server
uv run pytest
```

## Licenca

MIT. Veja `LICENSE`.
