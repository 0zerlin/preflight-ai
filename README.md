# Preflight-AI

Ferramenta automatizada de auditoria (*pre-flight check*) para agentes e prompts de IA, validando **QA**, **Segurança** e **Custo (FinOps)** via CLI e **GitHub Actions**.

## O que ela valida

- **QA (`src/checks/qa.py`):** palavras obrigatórias, palavras proibidas e formato JSON válido (suporta JSON puro ou dentro de blocos Markdown).
- **Segurança (`src/checks/security.py`):** padrões proibidos (ex.: descontos indevidos) e vazamento simples de dados sensíveis (CPF, e-mail, chaves de API).
- **Custo (`src/checks/cost.py`):** cálculo estimado em USD com base nos tokens retornados pelo provedor, comparado ao teto definido no `config.yaml`.

## Provedores suportados e resiliência

O motor em `src/runner.py` suporta três provedores configuráveis direto no `config.yaml`:

- **`mock`:** respostas simuladas localmente (sem chamada externa nem custo).
- **`groq`:** API da Groq (padrão atual no `config.yaml`, usando `GROQ_API_KEY`).
- **`gemini`:** API do Google Gemini (usando `GEMINI_API_KEY`).

Para alternar o provedor ou modelo, basta editar o bloco `target` no `config.yaml`:

```yaml
target:
  provider: "groq" # "mock", "groq" ou "gemini"
  model: "openai/gpt-oss-20b"
```

As chamadas HTTP para `groq` e `gemini` contam com **retry automático e backoff exponencial** (até 3 tentativas com intervalos de `2s` e `4s`) para erros transitórios (`429`, `500`, `502`, `503`, `504`, `Timeout` e `ConnectionError`).

## Estrutura

```text
preflight-ai/
├── .github/workflows/preflight.yml
├── src/
│   ├── checks/
│   │   ├── cost.py
│   │   ├── qa.py
│   │   └── security.py
│   ├── main.py
│   └── runner.py
├── config.yaml
├── requirements.txt
└── README.md
```

## Como rodar localmente

1. Crie e ative o ambiente virtual:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Instale as dependências:
   ```powershell
   pip install -r requirements.txt
   ```
3. Crie um arquivo `.env` na raiz com as chaves dos provedores que for usar:
   ```env
   GROQ_API_KEY=sua_chave_groq_aqui
   GEMINI_API_KEY=sua_chave_gemini_aqui
   ```
4. Execute a auditoria:
   ```powershell
   python -m src.main
   ```

O relatório completo é salvo em `reports/` e o script retorna `exit code 0` (`APROVADO`) ou `exit code 1` (`REPROVADO`) para integração com CI/CD.

## CI/CD no GitHub Actions

O workflow `.github/workflows/preflight.yml` executa a auditoria automaticamente em pushes e Pull Requests, publicando o relatório como artefato (`preflight-report`) no final de cada execução.

Para configurar os segredos no repositório via GitHub CLI:

```powershell
gh secret set GROQ_API_KEY
gh secret set GEMINI_API_KEY
```