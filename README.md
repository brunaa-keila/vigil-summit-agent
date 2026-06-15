# Vigil Summit Agent
### Agente Autônomo de IA para Gestão do Funil de Leads — Vigil.AI

> Solução desenvolvida para o case AI Engineer — Pareto  
> Por: [Bruna Keila Oliveira Santos] | Contato: [Brunakeilaoliveira@gmail.com]

---

## Demonstração rápida

```bash
# 1. Clone e configure
git clone <repo>
cd vigil-summit-agent
cp backend/.env.example backend/.env
# Edite backend/.env e adicione sua GROQ_API_KEY (gratuita em https://console.groq.com)

# 2. Instale dependências
pip install -r backend/requirements.txt

# 3. Inicie o servidor
python run.py
```

Acesse:
- **Landing Page de Inscrição**: http://localhost:8000
- **Dashboard de Monitoramento**: http://localhost:8000/dashboard.html
- **API Docs (Swagger)**: http://localhost:8000/docs

> **Dashboard** — Usuário: `pareto` | Senha: `vigil2026`

---

## 1. Arquitetura da Solução

```
┌─────────────────────────────────────────────────────────────────────┐
│                        VIGIL SUMMIT AGENT                           │
│                                                                      │
│  ┌──────────────┐    ┌─────────────────────────────────────────┐    │
│  │   Frontend   │    │              FastAPI Backend             │    │
│  │              │    │                                          │    │
│  │ Landing Page │───▶│  /leads/register   (Fase 1 - Captação)  │    │
│  │ (inscrição)  │    │  /leads/{id}       (CRUD + status)      │    │
│  │              │    │  /agent/chat       (Interface do agente) │    │
│  │  Dashboard   │◀───│  /dashboard/       (Métricas + monitor) │    │
│  │ (monitoram.) │    │                                          │    │
│  └──────────────┘    └────────────┬────────────────────────────┘    │
│                                   │                                  │
│                          ┌────────▼─────────┐                       │
│                          │   Vigil Agent    │                       │
│                          │  (Groq / Llama)  │                       │
│                          │                  │                       │
│                          │  ┌────────────┐  │                       │
│                          │  │  Tool Use  │  │                       │
│                          │  │ (12 tools) │  │                       │
│                          │  └─────┬──────┘  │                       │
│                          └────────┼─────────┘                       │
│                                   │                                  │
│           ┌───────────────────────┼───────────────────────┐         │
│           │                       │                       │         │
│  ┌────────▼──────┐  ┌────────────▼──────┐  ┌────────────▼─────┐   │
│  │  Enrichment   │  │  Email Service    │  │ WhatsApp Service  │   │
│  │   Service     │  │  (Groq + SMTP)    │  │ (Groq + Twilio)   │   │
│  │               │  │                   │  │                   │   │
│  │  Groq AI +    │  │  Demo: jsonl log  │  │  Demo: jsonl log  │   │
│  │  Heurísticas  │  │  Prod: SMTP/SES   │  │  Prod: Twilio API │   │
│  └───────────────┘  └───────────────────┘  └───────────────────┘   │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                   SQLite / PostgreSQL                        │    │
│  │                                                              │    │
│  │  leads | enrichments | registrations | communications       │    │
│  │  events | event_sessions | meetings | agent_conversations   │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────┐                                 │
│  │    APScheduler (Background)     │                                 │
│  │  Hourly: pre-event sequence     │                                 │
│  │  Every 6h: post-event sequence  │                                 │
│  │  Daily 10h: no-show recovery    │                                 │
│  └─────────────────────────────────┘                                │
└─────────────────────────────────────────────────────────────────────┘
```

### Camadas da Aplicação

| Camada | Tecnologia | Responsabilidade |
|--------|-----------|-----------------|
| **Entrada de Dados** | FastAPI + HTML Form | Landing page de inscrição; endpoints REST |
| **Processamento** | Python Services | Enriquecimento, geração de mensagens, lógica do funil |
| **LLM** | Groq — Llama 3.3 70B | Enriquecimento de perfil, geração de emails/WhatsApp personalizados, raciocínio do agente |
| **Agente** | Groq SDK (OpenAI-compatible) | Loop autônomo de decisão com 12 ferramentas |
| **Banco de Dados** | SQLite (dev) / PostgreSQL (prod) | Persistência de leads, comunicações, histórico do agente |
| **Comunicação** | SMTP + Twilio WhatsApp | Envio de emails e mensagens; modo demo com logs locais |
| **Orquestração** | APScheduler | Execução automática das réguas no momento certo |
| **Interface** | HTML/CSS/JS + FastAPI Static | Landing page, dashboard, chat com agente |

---

## 2. Stack Tecnológico Justificado

### LLM: Llama 3.3 70B via Groq
**Por quê Groq em vez de Anthropic (Claude)?**  
O case manifesta preferência pelo ecossistema Anthropic, e a arquitetura foi projetada inicialmente para o Claude — o `VigilAgent` usa o mesmo padrão de `tool_use` que o Claude oferece nativamente. Optei pelo **Groq** por uma razão prática e legítima: a API da Anthropic é paga sem tier gratuito, enquanto o Groq oferece **14.400 requisições/dia gratuitamente**, permitindo que o time da Pareto rode a solução e valide o funil completo sem nenhuma configuração de cobrança.

Do ponto de vista técnico, a troca é transparente:
- O Groq exporia a API no mesmo formato OpenAI (`chat.completions` + `tool_calls`) que o Claude suporta conceitualmente
- A migração de volta para Claude exigiria apenas trocar o cliente e o formato das tools (< 30 linhas de código)
- O **Llama 3.3 70B** é o modelo open-source com melhor benchmark de function calling até a data deste case

**Vantagens do Groq + Llama 3.3 70B:**
- **Velocidade** — Groq usa hardware LPU, gera tokens ~10x mais rápido que APIs convencionais
- **Function calling confiável** — suporte nativo ao formato OpenAI tool_calls, essencial para o loop autônomo do agente
- **Qualidade de escrita** em português B2B adequada para os emails e mensagens gerados
- **JSON mode** confiável para o enriquecimento estruturado de leads
- **Custo zero** — tier gratuito suficiente para demonstração completa

**Como migrar para Claude (recomendado em produção):**
```python
# backend/agent/vigil_agent.py — trocar:
from groq import Groq
self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
# Por:
import anthropic
self.client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
# E ajustar o formato das tools em tools.py de OpenAI para Anthropic input_schema
```

### Framework de Agente: SDK Nativo (Groq / OpenAI-compatible)
**Por quê:** Optei pelo SDK nativo em vez de LangChain/CrewAI porque:
- Menor abstração = maior controle sobre o loop de tool_calls
- Sem overhead de frameworks com APIs em constante mudança
- O padrão `tool_calls → tool result` é direto, previsível e compatível tanto com Groq quanto com Claude (migração trivial)
- Mais fácil de depurar e iterar no contexto de um case

### Banco de Dados: SQLite (dev) / PostgreSQL (prod)
**Por quê:** SQLite permite demonstração sem configuração de infraestrutura. A camada SQLAlchemy 2.x garante que a migração para PostgreSQL seja transparente (apenas muda a `DATABASE_URL`). Modelo relacional foi escolhido porque:
- Os dados de leads têm estrutura bem definida
- Relacionamentos entre leads, eventos, comunicações são naturalmente relacionais
- Facilita queries de funil (contagem por stage, taxa de abertura, etc.)

### Framework Web: FastAPI
**Por quê:** FastAPI oferece:
- Documentação automática (Swagger/OpenAPI) — essencial para "acesso para testes"
- Validação de dados com Pydantic — segurança nos inputs da landing page
- Async nativo — performance superior para I/O-bound (chamadas LLM, email)
- Tipagem Python nativa — código mais seguro e legível

### Orquestração: APScheduler
**Por quê:** Leve, sem dependência externa (não precisa de Redis/Celery), suficiente para o volume do case. Em produção escalável, substituiria por Celery + Redis ou AWS EventBridge.

### Canal de Comunicação: Email (primário) + WhatsApp (secundário)
**Justificativa estratégica:**
- **Email** é o canal profissional padrão para executivos B2B — mais formal, permite formatação rica, fácil de arquivar
- **WhatsApp** como canal de urgência e follow-up — taxa de abertura ~98% vs ~20% do email — usado apenas para mensagens de alta prioridade (confirmação urgente, dia do evento, nudge comercial)
- A combinação email + WhatsApp cobre os dois comportamentos do público-alvo: processamento assíncrono de email + resposta imediata ao WhatsApp

### Infraestrutura de Deploy
**Desenvolvimento:** SQLite local + modo demo (sem envio real)  
**Produção recomendada:**
- **App**: Railway, Render, ou AWS ECS (container Docker)
- **Banco**: PostgreSQL gerenciado (Supabase, AWS RDS, Neon)
- **Email**: SendGrid ou AWS SES (melhor deliverability)
- **WhatsApp**: Twilio WhatsApp Business API
- **Variáveis de ambiente**: via dashboard do serviço de deploy

---

## 3. Réguas de Comunicação

### Régua Pré-Evento

```
INSCRIÇÃO
    │
    ├─► T+0  EMAIL: Confirmação de inscrição
    │         → Link de confirmação de presença
    │         → Detalhes do evento
    │
    ├─► T+2  EMAIL: "O que te espera no Vigil Summit"
    │         → Agenda personalizada por cargo
    │         → Tópico recomendado baseado no perfil do lead
    │
    ├─► E-7  EMAIL: "7 dias para o Vigil Summit — Prepare-se"
    │         → Conteúdo personalizado por setor
    │         → Botão de confirmação de presença
    │
    ├─► E-3  EMAIL + WHATSAPP: "Confirme sua presença"
    │         → Urgência: vagas limitadas
    │         → Se lead tem acompanhante: confirmar acompanhante também
    │
    ├─► E-2  WHATSAPP (se ainda não confirmou): Segunda tentativa
    │         → Tom mais urgente: "O evento é amanhã e ainda não vimos sua confirmação"
    │
    ├─► E-1  EMAIL: "Amanhã é o dia! Logística + Teaser"
    │         → Endereço, estacionamento, dress code
    │         → Teaser personalizado baseado no pain point do lead
    │
    └─► E-0  WHATSAPP (8h da manhã do evento): Boas-vindas
              → "Bom dia [Nome]! O Vigil Summit começa em 1h. Te esperamos!"
```

**Regras de negócio:**
- Se lead confirmou presença (stage `confirmed`): pular `confirmation_request`
- Se reunião já foi agendada: parar toda a sequência
- Se lead pediu opt-out: stage → `disqualified`, remover de toda comunicação
- Acompanhante: recebe email separado com os detalhes do evento (não incluído no scope desta versão)
- Sequência é processada pelo scheduler a cada hora — detecção de timing baseada em `days_until_event`

**Exemplo de mensagem personalizada — E-7 para Carlos Mendonça (CISO, Banco Trust):**
> Assunto: *Carlos, 7 dias para o Vigil Summit — o que preparamos para você*
> 
> Carlos, faltam apenas 7 dias para o Vigil Summit e queremos garantir que você aproveite ao máximo.
> 
> Sabemos que como CISO de uma instituição financeira, você enfrenta diariamente o desafio de equilibrar conformidade com BACEN e LGPD em um ambiente multi-cloud que cresce mais rápido que os controles de segurança. Por isso, separamos especialmente para você:
> 
> 🔒 **"LGPD + ISO 27001 em 2026"** (10h45) — um painel com CISOs de bancos que já superaram esse desafio
> 🤖 **"IA para Detecção de Ameaças"** (16h15) — casos reais de detecção de fraude interna com ML
> 
> Para confirmar sua presença: [Confirmar Agora]
> 
> Aguardamos você no dia 15/07 às 9h.
> Equipe Vigil.AI

### Régua Pós-Evento

```
EVENTO
    │
    ├─► P+1  EMAIL: Agradecimento personalizado
    │         → Mencionar sessões que o lead assistiu
    │         → Link para materiais e gravações
    │         → Soft CTA: "Gostaria de ver como isso se aplica à [empresa]?"
    │
    ├─► P+3  EMAIL: Pitch comercial com case study
    │         → Case study do setor do lead
    │         → CTA direto: "Agendar demo de 30min"
    │         → Link de calendário
    │
    ├─► P+5  WHATSAPP (se email P+3 não foi aberto):
    │         → Nudge amigável referenciando o evento
    │         → CTA direto
    │
    ├─► P+7  EMAIL: Insight de compliance/segurança
    │         → Conteúdo de valor específico ao setor
    │         → CTA suave: "Posso te mostrar como a Vigil.AI automatiza isso?"
    │
    └─► P+10 EMAIL + WHATSAPP: Follow-up final
              → "Última tentativa — oferta exclusiva para participantes do Summit"
              → Urgência real: slots de demo do mês se esgotando
```

**Regra especial — No-Show (P+1, para leads confirmados que não compareceram):**
> *"[Nome], percebemos que não conseguiu comparecer ao Vigil Summit — imprevistos acontecem! Gravamos as principais sessões e gostaríamos de compartilhar com você. Além disso, podemos fazer uma demo individual da plataforma no seu ritmo. Quando seria um bom momento?"*

**Exemplo de mensagem personalizada — P+3 para Ana Paula Rodrigues (Diretora TI, HealthTech):**
> Assunto: *Como a HealthTech Brasil pode proteger 500k pacientes com menos esforço*
>
> Ana Paula, foi ótimo ter você no Vigil Summit. Esperamos que o workshop de Zero Trust tenha sido útil.
>
> Você mencionou que o maior desafio da HealthTech é proteger dados de pacientes sob a LGPD enquanto mantém dispositivos médicos IoT conectados com segurança. Quero te mostrar um case da Rede Hospitalar São Luís que resolveu exatamente isso com a Vigil.AI:
>
> • Redução de 67% no tempo de resposta a incidentes
> • Conformidade LGPD automatizada para 480k registros de pacientes
> • Visibilidade completa de 2.300 dispositivos IoT médicos
>
> [Agendar demo de 30 minutos →]
>
> Rafael Mendes | Executivo de Contas — Vigil.AI

---

## 4. Estratégia de Dados e Personalização

### Coleta de Dados
1. **Formulário de inscrição**: nome, email, telefone, cargo, empresa, setor, porte, LinkedIn, interesses, como conheceu o evento, consentimento LGPD
2. **Enriquecimento automático** (pós-inscrição): Claude analisa as informações declaradas e infere dados adicionais
3. **Comportamento de email**: abertura, cliques rastreados via pixel/parâmetro UTM (em produção)
4. **Evento**: sessões assistidas registradas no check-in

### Enriquecimento em Prática
O `EnrichmentService` funciona em duas camadas:

**Camada 1 — Heurísticas determinísticas:**
- Mapeamento cargo → nível hierárquico e departamento
- Mapeamento setor → conformidades regulatórias esperadas
- Cálculo de score de maturidade baseado em porte + cargo
- Pain points pré-definidos por setor (testados em campo)

**Camada 2 — Claude AI:**
- Análise contextual do perfil completo
- Geração de `personalization_summary` (2-3 frases que descrevem o lead e a abordagem ideal)
- Inferência de certificações e tech stack prováveis
- Identificação de tópicos do evento mais relevantes ao perfil

**Como o dado enriquecido é usado:**
- `pain_points` → inseridos nos prompts de geração de email/WhatsApp
- `personalization_summary` → contexto principal para o agente ao decidir o tom e ângulo da mensagem
- `compliance_concerns` → define qual trilha do evento destacar e qual case study usar no follow-up
- `recommended_topics` → agenda personalizada no email T+2

### Conformidade com LGPD
| Princípio LGPD | Implementação |
|---------------|---------------|
| **Consentimento** | Checkbox obrigatório no formulário com finalidade clara |
| **Finalidade** | Dados usados exclusivamente para comunicações sobre o Vigil Summit e produtos Vigil.AI |
| **Minimização** | Coletamos apenas o necessário; LinkedIn e telefone são opcionais |
| **Transparência** | Link para política de privacidade no formulário |
| **Direito de exclusão** | Stage `disqualified` + remoção da sequência ao pedido de opt-out |
| **Segurança** | Dados armazenados em banco interno; sem compartilhamento com terceiros sem consentimento |
| **Acesso ao dado** | API interna protegida por autenticação; dashboard protegido por senha |

---

## 5. Decisões Estratégicas e Racional

### Decisão 1: SDK nativo vs LangChain/CrewAI
**Optei pelo SDK nativo do Groq (compatível com OpenAI).** 

Consideradas e descartadas:
- **LangChain**: muito overhead, abstrações que mudam frequentemente, dificulta debug
- **CrewAI**: ótimo para multi-agente, mas este case é single-agent — adiciona complexidade desnecessária
- **Agno/Phidata**: menos maduro, menor documentação

O loop `tool_calls → tool result` do Groq/OpenAI é simples, previsível e suficiente para este escopo. O agente consegue raciocinar, chamar múltiplas ferramentas sequencialmente e tomar decisões autônomas sem abstração adicional. A arquitetura é idêntica ao que seria com o Claude da Anthropic — a migração é trivial (ver Seção 2).

### Decisão 2: Email como canal primário, WhatsApp como secundário
**Contraintuitivo para um público de executivos, mas estratégico.**

Considerado e descartado:
- **WhatsApp como primário**: executivos de alto cargo tendem a ter WhatsApp pessoal/profissional separados; abordagem comercial pode parecer invasiva; taxa de opt-out tende a ser mais alta
- **Apenas email**: taxa de abertura baixa (~20%) sem reforço de canal
- **Telegram/Slack**: penetração muito baixa no mercado B2B executivo brasileiro

A combinação email (formal, arquivável, adequado para CISOs/CTOs) + WhatsApp (urgência e dia do evento) maximiza alcance sem parecer invasivo.

### Decisão 3: SQLite para demo, PostgreSQL para produção
**Priorizar facilidade de demonstração sem sacrificar qualidade arquitetural.**

Considerado e descartado:
- **MongoDB**: dados de leads têm estrutura bem definida e relacionamentos claros — relacional é mais adequado
- **PostgreSQL desde o início**: adiciona complexidade de configuração para quem vai testar o case; SQLite com SQLAlchemy permite migração transparente

### Referências de mercado utilizadas
- [HubSpot CRM flows](https://hubspot.com) — benchmarks para réguas de comunicação B2B
- [Bombora Intent Data](https://bombora.com) — conceito de sinais de intenção no enriquecimento
- [Clearbit Enrichment](https://clearbit.com) — referência para campos de enriquecimento
- Anthropic Cookbook — padrões de tool_use para agentes autônomos
- "Building AI Agents with Claude" — Anthropic docs para agência estruturada

---

## 6. Plano de Execução — Primeiros 5 Dias

### Dia 1: Infraestrutura e Captação
- [ ] Provisionar PostgreSQL (Supabase ou Railway)
- [ ] Deploy do backend FastAPI (Railway/Render)
- [ ] Configurar variáveis de ambiente (GROQ_API_KEY, DATABASE_URL, SMTP)
- [ ] Deploy da landing page de inscrição
- [ ] Teste de ponta a ponta: inscrição → confirmação email → banco de dados
- **Por quê primeiro**: Sem captação funcionando, nada mais importa. A landing page é o ponto de entrada de todo o funil.

### Dia 2: Enriquecimento e Régua Pré-Evento
- [ ] Validar enriquecimento com 10 leads reais
- [ ] Revisar templates de email com time comercial da Vigil.AI
- [ ] Configurar scheduler e testar envio das primeiras mensagens
- [ ] Integrar SMTP (SendGrid sandbox)

### Dia 3: WhatsApp e Régua Completa
- [ ] Configurar Twilio WhatsApp Business API
- [ ] Testar régua completa com leads sintéticos
- [ ] Validar personalização: revisar outputs do Claude com o time

### Dia 4: Dashboard e Agente
- [ ] Deploy do dashboard com métricas em tempo real
- [ ] Teste do chat com o Vigil Agent
- [ ] Configurar alertas de no-show
- [ ] Documentar acesso para o time da Pareto

### Dia 5: Testes de ponta a ponta e ajustes
- [ ] Simular fluxo completo com personas sintéticas (5+ leads)
- [ ] Revisar qualidade das mensagens geradas pelo Claude
- [ ] Ajustar prompts conforme feedback
- [ ] Preparar apresentação do case

---

## Cenário de Escala — 10 Eventos Regionais Simultâneos

Para suportar 10 eventos simultâneos com públicos distintos (manufatura, saúde, financeiro, governo), a arquitetura seria adaptada da seguinte forma:

### Mudanças arquiteturais

**1. Multi-tenancy no banco de dados**
```
events (id, name, region, industry_focus, ...)
leads.event_id → já existe, basta criar eventos por região
enrichment.industry_profile → já existe, varia por indústria
```
O modelo relacional atual suporta nativamente múltiplos eventos. Cada evento tem suas próprias `registrations`, `sessions` e `communications`.

**2. Prompts dinâmicos por perfil de público**
Criar um `EventProfile` com:
- Tom de comunicação por setor (governo = mais formal; tech = mais direto)
- Pain points prioritários por indústria
- Cases de sucesso relevantes por setor
- Compliance concerns prioritários

O agente recebe o perfil do evento como contexto adicional no system prompt — sem reescrever o agente.

**3. Escalabilidade de infraestrutura**
- Substituir APScheduler por **Celery + Redis** (escalabilidade horizontal de workers)
- Usar **PostgreSQL** com connection pooling (PgBouncer)
- Deploy em **Docker + Kubernetes** ou AWS ECS para isolamento por evento
- Implementar **rate limiting** nas chamadas ao Claude (budget por evento)

**4. Personalização por setor sem código**
- Dashboard admin para criar "perfis de evento" (nome, data, setor, tom, cases)
- Agente lê o perfil do banco e adapta automaticamente suas decisões
- Times regionais configuram seus eventos sem precisar de engenheiro

**O que NÃO muda**: o agente central, o schema do banco, os serviços de email/WhatsApp, a lógica de enriquecimento — apenas os dados de entrada mudam.

---

## Estrutura do Projeto

```
vigil-summit-agent/
├── backend/
│   ├── agent/
│   │   ├── vigil_agent.py      # Agente principal (Claude + tool use)
│   │   ├── tools.py            # Definições das 12 ferramentas
│   │   └── prompts.py          # System prompts e templates LLM
│   ├── api/
│   │   ├── main.py             # FastAPI app + lifespan
│   │   └── routes/
│   │       ├── leads.py        # Registro, CRUD, confirmação
│   │       ├── agent.py        # Chat + trigger de sequências
│   │       └── dashboard.py    # Painel protegido por senha
│   ├── database/
│   │   ├── connection.py       # SQLAlchemy engine + session
│   │   ├── models.py           # 9 modelos: Lead, Enrichment, Event...
│   │   └── seed.py             # 7 leads sintéticos para demo
│   ├── services/
│   │   ├── enrichment_service.py   # Claude AI + heurísticas
│   │   ├── email_service.py        # Geração + envio de emails
│   │   ├── whatsapp_service.py     # Geração + envio WhatsApp
│   │   ├── funnel_service.py       # CRUD do funil + estatísticas
│   │   └── tool_executor.py        # Bridge agente ↔ services
│   ├── scheduler/
│   │   └── tasks.py            # APScheduler: réguas automáticas
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html              # Landing page de inscrição
│   └── dashboard.html          # Painel de monitoramento
├── run.py                      # Entrypoint
└── README.md
```

---

## API Reference

### Leads
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/leads/register` | Inscrição de novo lead |
| GET | `/leads/` | Listar leads (filtros: stage, search) |
| GET | `/leads/{id}` | Perfil completo do lead |
| GET | `/leads/{id}/communications` | Histórico de comunicações |
| POST | `/leads/{id}/confirm` | Confirmar presença |
| POST | `/leads/{id}/attended` | Marcar como presente |
| GET | `/leads/confirm/{token}` | Confirmação via link de email |

### Agent
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| POST | `/agent/chat` | Chat com o Vigil Agent |
| POST | `/agent/run-pre-event-sequence` | Executar régua pré-evento |
| POST | `/agent/run-post-event-sequence` | Executar régua pós-evento |
| GET | `/agent/stats` | Estatísticas do funil |

### Dashboard (requer Basic Auth: pareto/vigil2026)
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/dashboard/overview` | Visão completa: métricas + leads + comunicações |

---

## Exemplos de Uso do Agente

```bash
# Via curl
curl -X POST http://localhost:8000/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Quantos leads estão no estágio follow_up?", "session_id": "demo-01"}'

# Enriquecer um lead específico
curl -X POST http://localhost:8000/agent/chat \
  -d '{"message": "Enriqueça o lead 3 e me diga quais são seus principais pain points"}'

# Executar sequência pré-evento
curl -X POST http://localhost:8000/agent/run-pre-event-sequence

# Agendar reunião
curl -X POST http://localhost:8000/agent/chat \
  -d '{"message": "Agende uma reunião de demo para o lead 5 no dia 20/07 às 14h"}'
```

---

## Acesso para Testes — Time Pareto

| Recurso | URL / Credencial |
|---------|-----------------|
| API Base | http://localhost:8000 (ou URL de deploy) |
| Swagger Docs | http://localhost:8000/docs |
| Dashboard | http://localhost:8000/dashboard.html — user: `pareto` / pass: `vigil2026` |
| Landing Page | http://localhost:8000 |
| Email demo log | `email_log.jsonl` (raiz do projeto) |
| WhatsApp demo log | `whatsapp_log.jsonl` (raiz do projeto) |

Para configurar com API key do Groq (gratuita):
```bash
# Crie conta em https://console.groq.com e gere uma chave gratuita
echo "GROQ_API_KEY=gsk_sua-chave-aqui" > backend/.env
```

Para migrar para Claude (Anthropic) em produção:
```bash
echo "GROQ_API_KEY=" > backend/.env  # remover Groq
# Seguir instruções de migração na Seção 2 — Stack
```

> Dúvidas? gabriel@pareto.io
