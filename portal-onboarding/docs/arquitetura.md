# Arquitetura do Portal de Onboarding

Este documento descreve como a aplicação está organizada e como ela foi
preparada para rodar tanto localmente quanto em contêineres.

## Visão geral

![Diagrama de arquitetura (componentes UML)](diagramas/arquitetura.svg)

## Apps Django

| App | Responsabilidade | Principais arquivos |
|---|---|---|
| `contas` | Usuário com login por e-mail, organização (hub da marca), membros, cadastro de prestador e e-mails com a marca | `models.py`, `services.py`, `emails.py` |
| `clientes` | Clientes e convites (link mágico) | `services.py` (`convidar_cliente`, `aceitar_convite`), `tasks.py` |
| `onboarding` | Tipos de serviço, modelos de checklist, onboardings, tarefas e linha do tempo | `services.py` (`criar_onboarding`), `models.py` (`Tarefa.concluir`) |
| `documentos` | Uploads com validação e download protegido | `services.py`, `views.py` |
| `formularios` | Formulários dinâmicos e respostas | `models.py` (`gerar_form_django`), `services.py` |
| `contratos` | Modelos com placeholders, contrato gerado, assinatura com trilha de auditoria | `models.py` (`renderizar`, `assinar`) |
| `lembretes` | Regras, envio agrupado por cliente, idempotência | `models.py` (`tarefas_alvo`), `services.py`, `tasks.py` |
| `observabilidade` | Health checks, métricas de negócio, request-id nos logs | `views.py`, `metricas.py`, `middleware.py` |
| `painel` | Interface do prestador | `views.py`, `mixins.py`, `forms.py` |
| `portal` | Interface do cliente, com a marca | `views.py` |

### Camadas

- **Models:** dados e comportamento de uma única entidade, como
  `Tarefa.concluir()` e `Contrato.assinar()`.
- **Services (`services.py`):** regras que envolvem várias entidades, como
  criar um onboarding a partir de um modelo ou enviar lembretes. São chamados
  pelas views, pelas tasks e pelos comandos.
- **Tasks (`tasks.py`):** wrappers finos do Celery que chamam os services e
  recebem apenas IDs, nunca objetos.
- **Views:** validam a entrada, verificam permissões e chamam os services.

## Fluxo principal

1. O prestador se cadastra (`/cadastro/`), o que cria o `Usuario`, a
   `Organizacao` e o `MembroOrganizacao` com papel DONO.
2. O prestador configura tipos de serviço, modelos de checklist, formulários,
   modelos de contrato e regras de lembrete.
3. O prestador cadastra o cliente. Com isso:
   - um `Convite` é criado;
   - depois do commit, a task `enviar_email_convite` envia o link.
4. O prestador cria o onboarding:
   - `criar_onboarding` copia cada item do modelo para uma `Tarefa`;
   - os prazos são calculados a partir da data de criação;
   - itens do tipo contrato já geram o `Contrato`, com o texto renderizado e o hash.
5. O cliente abre o link, cria a senha e entra no portal com a marca da
   organização.
6. O cliente percorre o checklist:
   - envia arquivos (HTMX);
   - responde o formulário;
   - assina o contrato;
   - marca as tarefas simples como concluídas.
7. Cada ação fica registrada em `RegistroAtividade`, e as ações do cliente
   atualizam `ultima_atividade_em`. Quando todas as tarefas obrigatórias estão
   concluídas, o onboarding passa a CONCLUIDO.
8. De hora em hora, o beat executa `verificar_pendencias`:
   - marca as tarefas vencidas como ATRASADA;
   - avalia as regras ativas;
   - agenda um e-mail por regra e por cliente.

## Segurança e isolamento (multi-tenant)

- **Isolamento no painel:**
  - `OrganizacaoQuerysetMixin` filtra todo queryset pela organização do usuário;
  - os formulários limitam as opções de chaves estrangeiras à mesma organização;
  - objetos de outra organização retornam **404**.
- **Isolamento no portal:** as consultas partem do `Cliente` do usuário logado,
  e o `slug` da URL precisa ser o da organização desse cliente.
- **Arquivos:**
  - o nome físico é um UUID;
  - o download passa por uma view que confere a permissão (`pode_acessar`).
- **Contratos:**
  - os placeholders são substituídos a partir de uma lista fechada;
  - o motor de templates do Django não é usado no texto do prestador, o que
    impede acesso a atributos arbitrários, como hashes de senha.
- **Assinatura:**
  - é imutável depois de criada;
  - o contrato assinado não pode ser alterado;
  - `eh_valida()` compara o hash.
- **Convites:**
  - token aleatório de 256 bits, com validade configurável;
  - uso único, garantido com `select_for_update`.

## Configuração por ambiente (12-factor)

| Preocupação | Local | Contêineres | Como trocar |
|---|---|---|---|
| Banco | SQLite | PostgreSQL (`postgres:16`) | `DATABASE_URL` |
| Fila de tarefas | Celery eager | Redis (`redis:7`) com worker e beat separados | `CELERY_BROKER_URL`, `CELERY_TASK_ALWAYS_EAGER=False` |
| Cache | memória local | Redis | `CACHE_URL` |
| E-mail | console | Mailpit (`axllent/mailpit`) | `EMAIL_URL=smtp://mailpit:1025` |
| Arquivos | `media/` | volume persistente | `USE_S3=True` + `AWS_*` para usar S3 |
| Estáticos | `runserver` | WhiteNoise (no próprio gunicorn) | `collectstatic` no build |
| Logs | texto | JSON no stdout (Loki) | `LOG_FORMAT=json` |

**Stateless:** nenhum estado fica no disco do processo web.
- As sessões ficam no banco.
- Os arquivos ficam no S3/MinIO.

Com isso, o serviço web pode rodar com várias réplicas.

**Tasks e concorrência:**
- As tasks são idempotentes. A restrição única de `LembreteEnviado` impede
  e-mails duplicados quando há várias réplicas do worker.
- O beat precisa rodar com **uma única réplica**.

**Probes:**
- `/health/live` não depende de serviços externos.
- `/health/ready` verifica o banco e o broker, e responde 503 se algum falhar.

## Observabilidade

- **Métricas** (`/metrics`, formato Prometheus):
  - métricas HTTP e de banco do `django-prometheus`;
  - métricas de negócio: `portal_onboardings{status}`,
    `portal_tarefas_atrasadas` e `portal_lembretes_enviados`.
- **Logs:**
  - cada requisição recebe um `X-Request-ID` (propagado ou gerado), incluído
    em todas as linhas de log e devolvido na resposta;
  - em JSON, os campos extras (ex.: `emails_agendados`) viram chaves pesquisáveis.
- **Celery:** `CELERY_WORKER_SEND_TASK_EVENTS` está ligado, o que permite
  exportar métricas das tasks.
