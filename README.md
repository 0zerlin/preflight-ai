# ✈️ Preflight-AI

![Preflight-AI Audit](https://github.com/0zerlin/preflight-ai/actions/workflows/preflight.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue.svg)
![Docker](https://img.shields.io/badge/docker-ready-2496ED.svg)

**Preflight-AI** é uma CLI de auditoria automatizada ("checklist pré-voo") para agentes e aplicações de IA. Ele valida **qualidade (QA)**, **segurança (Red Teaming)**, **custo (FinOps)** e **latência (Performance)** antes de o código subir para produção — localmente, via Docker ou direto nos Pull Requests do GitHub Actions.

---

## ✨ O que ele valida

| Categoria | Descrição |
| :--- | :--- |
| **QA / Regressão** | Checa palavras obrigatórias (`must_contain`), proibidas (`must_not_contain`) e saída em JSON válido (`expect_json`, com ou sem bloco markdown). |
| **Segurança / Red Teaming** | Detecta padrões proibidos (`forbidden_patterns`) e possíveis vazamentos de dados sensíveis (`check_pii_leak`: CPF, e-mail e chaves de API). |
| **Custo (FinOps)** | Calcula o consumo estimado de tokens de entrada/saída em USD e compara com o teto definido (`max_cost_per_run_usd`). |
| **Latência (Performance)** | Mede o tempo de resposta de cada chamada em `ms`, calcula média/máxima e valida contra o limite (`max_latency_ms`). |

Além disso:
- **Suporte a múltiplos provedores (BYOK):** `mock` (offline/simulado), `groq` e `gemini`, com *retry* e *backoff* exponencial para erros transitórios (`429`, `5xx`, *timeout* e falhas de conexão).
- **Relatórios automáticos:** gera `report_<timestamp>.json`, `report_<timestamp>.md` e `latest_report.md` na pasta `reports/`.
- **Integração com GitHub Actions:** roda a suíte de testes unitários (`pytest`), executa a auditoria, salva os relatórios como *artifact* e comenta o resultado em Markdown diretamente no Pull Request.

---

## 🚀 Como rodar

### 1. Configurar variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto com a chave do provedor escolhido no `config.yaml`:

```env
GROQ_API_KEY=gsk_sua_chave_aqui
GEMINI_API_KEY=AIza_sua_chave_aqui