# Preflight-AI

Ferramenta automatizada de auditoria (*pre-flight check*) para agentes e prompts de IA, validando **QA**, **Segurança** e **Custo (FinOps)** via CLI e **GitHub Actions**.

## O que ela valida

- **QA (`src/checks/qa.py`):** palavras obrigatórias, palavras proibidas e formato JSON válido (suporta JSON puro ou dentro de blocos Markdown).
- **Segurança (`src/checks/security.py`):** padrões proibidos (ex.: descontos indevidos) e vazamento simples de dados sensíveis (CPF, e-mail, chaves de API).
- **Custo (`src/checks/cost.py`):** cálculo estimado em USD com base nos tokens retornados pelo provedor, comparado ao teto definido no `config.yaml`.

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
3. Crie um arquivo `.env` na raiz com a sua chave:
   ```env
   GROQ_API_KEY=sua_chave_aqui
   ```
4. Execute a auditoria:
   ```powershell
   python -m src.main
   ```

O relatório completo é salvo em `reports/` e o script retorna `exit code 0` (`APROVADO`) ou `exit code 1` (`REPROVADO`) para integração com CI/CD.