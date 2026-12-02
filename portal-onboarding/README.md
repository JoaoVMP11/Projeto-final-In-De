# Portal de Onboarding para Clientes de Serviços

Portal em que freelancers e agências (**prestadores**) recebem novos
**clientes** de forma organizada:
- um hub com a identidade visual do prestador;
- checklist de tarefas por tipo de serviço;
- upload de arquivos;
- formulários;
- assinatura eletrônica de contratos;
- lembretes automáticos por e-mail.

## Sumário

- [Funcionalidades](#funcionalidades)
- [Demonstração](#demonstração)
- [Como executar localmente](#como-executar-localmente)
- [Executando com Docker Compose](#executando-com-docker-compose)
- [Executando no Kubernetes](#executando-no-kubernetes)
- [Arquitetura](#arquitetura)
- [Diagrama de arquitetura (UML)](#diagrama-de-arquitetura-uml)
- [Estrutura de pastas](#estrutura-de-pastas)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Testes e qualidade](#testes-e-qualidade)

## Funcionalidades

| Área | Descrição |
|---|---|
| **Hub com a marca** | Cada organização define logo e cores. O portal do cliente (`/portal/<slug>/`) e os e-mails usam essa identidade. |
| **Checklist** | Modelos de checklist por tipo de serviço geram as tarefas de cada onboarding, com prazos relativos à data de início. |
| **Arquivos** | O cliente envia arquivos por tarefa (HTMX, sem recarregar a página). Há validação de tamanho e extensão, e o download é restrito à organização e ao próprio cliente. |
| **Formulários** | Construtor de formulários dinâmicos com texto, número, data, e-mail e escolha única ou múltipla. Tem pré-visualização no painel. |
| **Contratos** | Modelos com placeholders (`{{cliente.nome}}`...). Assinatura eletrônica simples com trilha de auditoria: nome digitado, IP, user-agent, data/hora e hash SHA-256. |
| **Lembretes** | Regras por prazo próximo, prazo vencido ou inatividade do cliente. Cada cliente recebe um e-mail por regra listando as tarefas, com limite de reenvios e sem duplicação. |
| **Painel do prestador** | Dashboard com indicadores, onboardings em andamento, tarefas atrasadas e linha do tempo de atividades. |
| **Observabilidade** | `/health/live`, `/health/ready`, `/metrics` (Prometheus, com métricas de negócio) e logs em JSON com `X-Request-ID`. |

## Demonstração

Telas com os dados de demonstração criados pelo comando `popular_demo`
(organização fictícia **Estúdio Aurora**). Para ver ao vivo, siga
[Como executar localmente](#como-executar-localmente) e entre com os logins de
demonstração.

### Painel do prestador

O prestador acompanha os onboardings e configura serviços, formulários,
contratos, lembretes e a identidade visual do portal.

**Início:** indicadores, onboardings em andamento com o progresso de cada
um, tarefas atrasadas e atividades recentes.

![Painel — início](docs/capturas/01-painel-inicio.png)

| Onboardings | Clientes |
|---|---|
| ![Lista de onboardings com filtro por status](docs/capturas/02-painel-onboardings.png) | ![Lista de clientes com a situação do acesso ao portal](docs/capturas/03-painel-clientes.png) |
| Todos os onboardings, com filtro por status e progresso. | Clientes cadastrados e a situação do acesso ao portal (convite enviado ou ativo). |

| Serviços e checklists | Itens do checklist |
|---|---|
| ![Serviços e seus modelos de checklist](docs/capturas/04-painel-servicos.png) | ![Edição dos itens de um modelo de checklist](docs/capturas/05-painel-checklist.png) |
| Cada serviço tem um ou mais modelos de checklist. | Cada item define o tipo de etapa (arquivo, formulário, contrato ou tarefa simples), o prazo em dias e se é obrigatório. |

| Formulários | Editor de formulário |
|---|---|
| ![Lista de formulários](docs/capturas/06-painel-formularios.png) | ![Editor de campos com pré-visualização](docs/capturas/07-painel-formulario-editor.png) |
| Questionários usados como etapas do checklist. | Campos de vários tipos, com pré-visualização de como o cliente verá. |

| Modelo de contrato | Lembretes automáticos |
|---|---|
| ![Edição do modelo de contrato com placeholders](docs/capturas/08-painel-contrato.png) | ![Regras de lembrete e histórico de envios](docs/capturas/09-painel-lembretes.png) |
| Texto com placeholders, preenchidos com os dados do cliente quando o onboarding é criado. | Regras por prazo próximo, prazo vencido ou inatividade, e o histórico de envios. |

**Marca do portal:** nome, logo e cores aplicados ao portal do cliente e
aos e-mails.

![Marca do portal](docs/capturas/10-painel-marca.png)

### Portal do cliente

O cliente acessa o portal com a identidade visual do prestador e conclui as
etapas do checklist.

**Checklist:** etapas numeradas com prazo, situação e o progresso geral.

![Portal — checklist do onboarding](docs/capturas/11-portal-checklist.png)

| Assinatura do contrato | Formulário de briefing |
|---|---|
| ![Contrato com código de verificação e assinatura eletrônica](docs/capturas/12-portal-contrato.png) | ![Formulário de briefing preenchido pelo cliente](docs/capturas/13-portal-formulario.png) |
| Contrato preenchido com os dados do cliente, código de verificação (SHA-256) e assinatura eletrônica com aceite. | Formulário montado pelo prestador e respondido pelo cliente. |

## Como executar localmente

### Requisitos

| Requisito | Versão | Para quê | Como verificar |
|---|---|---|---|
| Python | 3.13 ou superior | executar a aplicação | `python --version` |
| Git | qualquer recente | clonar o repositório | `git --version` |

Não é preciso instalar PostgreSQL, Redis nem servidor de e-mail. No
desenvolvimento local a aplicação usa:
- **SQLite** como banco de dados;
- **Celery em modo síncrono**, sem broker;
- **e-mails impressos no terminal**.

> **Windows:** ao instalar o Python, marque a opção *"Add python.exe to PATH"*.
> Se o comando `python` não for encontrado, tente `py`.

### Passo a passo

**1. Clone o repositório e entre na pasta da aplicação**

```bash
git clone https://github.com/JoaoVMP11/Projeto-final-In-De.git
cd Projeto-final-In-De/portal-onboarding
```

**2. Crie o ambiente virtual (venv)**

O ambiente virtual isola as dependências do projeto das outras instalações do
Python na máquina. Ele é criado na pasta `.venv/`, que já está no `.gitignore`.

```bash
python -m venv .venv
```

**3. Ative o ambiente virtual**

O comando muda conforme o sistema e o terminal:

| Sistema / terminal | Comando |
|---|---|
| Windows — PowerShell | `.venv\Scripts\Activate.ps1` |
| Windows — Prompt de Comando (cmd) | `.venv\Scripts\activate.bat` |
| Windows — Git Bash | `source .venv/Scripts/activate` |
| Linux / macOS | `source .venv/bin/activate` |

Com o ambiente ativo, o terminal mostra `(.venv)` no início da linha. Repita
este passo sempre que abrir um novo terminal.

> **PowerShell bloqueou o script?** Se aparecer o erro *"a execução de scripts
> foi desabilitada neste sistema"*, rode uma vez o comando abaixo e tente ativar
> de novo:
>
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```

**4. Instale as dependências**

```bash
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

| Arquivo | Conteúdo |
|---|---|
| `requirements.txt` | dependências da aplicação: Django, Celery, django-environ, django-htmx, django-prometheus, WhiteNoise, django-storages, Pillow, gunicorn e outras |
| `requirements-dev.txt` | tudo acima, mais as ferramentas de desenvolvimento: pytest, pytest-django, factory-boy, coverage e ruff |

**5. Configure as variáveis de ambiente (opcional)**

No desenvolvimento, o arquivo `.env` é **opcional**: `config/settings/dev.py`
já define padrões seguros para uso local. Para personalizar algum valor,
copie o modelo e edite o `.env`:

```bash
cp .env.example .env        # Windows (cmd): copy .env.example .env
```

A lista completa está em [Variáveis de ambiente](#variáveis-de-ambiente).

**6. Crie o banco de dados**

```bash
python manage.py migrate
```

Esse comando cria o arquivo `db.sqlite3` com todas as tabelas.

**7. Carregue os dados de demonstração (recomendado)**

```bash
python manage.py popular_demo
```

O comando cria uma organização completa, com serviços, checklists, formulário
de briefing, contrato, regras de lembrete e clientes com onboardings em
andamento. Para apagar e recriar esses dados, use `--recriar`.

| Perfil | Login | Senha | Área |
|---|---|---|---|
| Prestador | `demo@portal.local` | `demo12345` | `/painel/` |
| Cliente | `cliente@portal.local` | `demo12345` | `/portal/aurora/` |

**8. (Opcional) Crie um administrador para o `/admin/`**

```bash
python manage.py createsuperuser
```

**9. Inicie o servidor**

```bash
python manage.py runserver
```

Acesse <http://localhost:8000> e entre com um dos logins acima. Para parar o
servidor, pressione `Ctrl+C`.

**10. (Opcional) Confira se está tudo certo**

```bash
pytest          # deve terminar com todos os testes passando
```

Com o servidor rodando, <http://localhost:8000/health/ready> deve responder
`{"status": "ok", ...}`.

Para sair do ambiente virtual, use `deactivate`.

### Problemas comuns

| Sintoma | Solução |
|---|---|
| `python` não é reconhecido | Use `py` no Windows ou reinstale o Python marcando *"Add python.exe to PATH"*. |
| `No module named django` | O ambiente virtual não está ativo. Ative-o (passo 3) e rode o comando de novo. |
| `no such table` ao abrir uma página | Faltou criar o banco: rode `python manage.py migrate`. |
| Porta 8000 ocupada | Use outra porta: `python manage.py runserver 8080`. |
| Login de demonstração não funciona | Rode `python manage.py popular_demo --recriar`. |

### Detalhes do ambiente local

- **E-mails:** são impressos no terminal do `runserver`. Por exemplo, o link de
  convite do cliente aparece ali.
- **Tarefas do Celery:** rodam de forma síncrona (modo *eager*), sem Redis.
- **Lembretes:** o Celery beat não roda localmente. Para verificar e enviar os
  lembretes manualmente:

  ```bash
  python manage.py verificar_lembretes
  ```

- **Admin do Django:** fica em `/admin/` e usa o superusuário criado no passo 8.

## Executando com Docker Compose

Sobe a aplicação completa em contêineres: web, worker, beat, PostgreSQL, Redis,
Mailpit e a stack de observabilidade (Prometheus, Loki, Promtail e Grafana).

### Requisitos

| Requisito | Versão | Como verificar |
|---|---|---|
| Docker | 24 ou superior | `docker --version` |
| Docker Compose | v2 | `docker compose version` |

### Passo a passo

```bash
cd portal-onboarding
docker compose up -d --build
docker compose exec web python manage.py popular_demo
```

O serviço `migrate` aplica as migrations antes de a aplicação iniciar, e os
arquivos enviados ficam no volume `media`. Os logins de demonstração são os mesmos da execução local.

| Serviço | URL | Credenciais |
|---|---|---|
| Portal | <http://localhost:8000> | logins de demonstração |
| Mailpit (e-mails enviados) | <http://localhost:8025> | — |
| Prometheus | <http://localhost:9090> | — |
| Grafana | <http://localhost:3000> | `admin` / `admin` |

No Grafana, o dashboard **Portal de Onboarding** já vem provisionado, com
métricas de negócio, métricas HTTP e os logs da aplicação vindos do Loki.

Os valores padrão podem ser trocados por um arquivo `.env` ao lado do
`docker-compose.yml`, com as variáveis `SECRET_KEY`, `POSTGRES_DB`,
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `GRAFANA_ADMIN_USER` e `GRAFANA_ADMIN_PASSWORD`.

### Comandos úteis

| Objetivo | Comando |
|---|---|
| Ver logs da aplicação | `docker compose logs -f web worker beat` |
| Escalar o worker | `docker compose up -d --scale worker=3` |
| Forçar a verificação de lembretes | `docker compose exec web python manage.py verificar_lembretes` |
| Criar administrador | `docker compose exec web python manage.py createsuperuser` |
| Parar tudo | `docker compose down` |
| Parar e apagar os volumes | `docker compose down -v` |

### Imagem

O `Dockerfile` usa build em dois estágios sobre `python:3.13-slim`: as
dependências são instaladas em um virtualenv no primeiro estágio, e a imagem final
roda como usuário não-root (`uid 10001`) com os estáticos já coletados
(`collectstatic`). O mesmo contêiner executa web (gunicorn), worker e beat,
mudando apenas o comando.

## Executando no Kubernetes

Os manifestos ficam em `k8s/` e são aplicados com Kustomize. Todos os recursos
são criados no namespace `portal`.

| Arquivo | Conteúdo |
|---|---|
| `configmap.yaml` / `secret.yaml` | Configuração e segredos (12-factor) |
| `postgres.yaml` | StatefulSet com volume persistente |
| `redis.yaml` | Broker e cache |
| `mailpit.yaml` | Servidor SMTP de testes com interface web |
| `migrate-job.yaml` | Job que aplica as migrations |
| `web.yaml` | Deployment (2 réplicas), Service, HPA, PodDisruptionBudget e volume de arquivos |
| `worker.yaml` | Deployment (2 réplicas) e HPA |
| `beat.yaml` | Deployment com **1 réplica** (agendador de lembretes) |
| `ingress.yaml` | Rotas `portal.local`, `mail.portal.local` e `grafana.portal.local` |
| `prometheus.yaml`, `loki.yaml`, `promtail.yaml`, `grafana.yaml` | Stack de observabilidade |
| `observabilidade/` | Configurações e dashboard usados pela stack |

### Requisitos

- Um cluster local, como Minikube, kind ou Docker Desktop, com `kubectl`.
- Ingress NGINX instalado. No Minikube: `minikube addons enable ingress`.
- metrics-server para o HPA funcionar. No Minikube: `minikube addons enable metrics-server`.

### Passo a passo

**1. Construa a imagem e disponibilize-a ao cluster**

```bash
cd portal-onboarding
docker build -t portal-onboarding:latest .
minikube image load portal-onboarding:latest
```

No kind, use `kind load docker-image portal-onboarding:latest`. No Docker
Desktop, o build já basta. Para usar o Docker Hub, publique a imagem e ajuste
`newName` e `newTag` em `k8s/kustomization.yaml`.

**2. Aplique os manifestos**

```bash
kubectl apply -k k8s
kubectl -n portal get pods -w
```

**3. Carregue os dados de demonstração**

```bash
kubectl -n portal exec deploy/portal-web -- python manage.py popular_demo
```

**4. Acesse**

Adicione ao arquivo `hosts` o IP do Ingress (no Minikube, `minikube ip`; no
Docker Desktop, `127.0.0.1`):

```
<IP> portal.local mail.portal.local grafana.portal.local
```

| Serviço | URL |
|---|---|
| Portal | <http://portal.local> |
| Mailpit | <http://mail.portal.local> |
| Grafana | <http://grafana.portal.local> |

Sem Ingress, use `kubectl -n portal port-forward svc/portal-web 8000:8000`
e acesse <http://localhost:8000>; nesse caso inclua `localhost:8000` em
`CSRF_TRUSTED_ORIGINS` como `http://localhost:8000` no `configmap.yaml`.

### Escalabilidade e resiliência

- **web e worker** escalam por CPU com HPA e podem ser escalados na mão:
  `kubectl -n portal scale deploy/portal-worker --replicas=4`.
- **beat** deve ter uma única réplica; a estratégia `Recreate` evita dois
  agendadores ao mesmo tempo.
- Os pods da aplicação esperam as migrations terminarem (`initContainer`) antes
  de iniciar.
- As probes usam `/health/live` e `/health/ready`, e o rollout é feito sem
  indisponibilidade (`maxUnavailable: 0`).
- Os arquivos enviados ficam em um volume persistente compartilhado pelas réplicas
  do web, o que funciona em cluster de um nó. Em vários nós, use um storage com
  `ReadWriteMany` ou um S3 (`USE_S3=True`).
- Os contêineres rodam sem root, sem escalada de privilégios e sem capabilities.

### Produção

Antes de usar fora de um ambiente de estudo, troque os valores de
`k8s/secret.yaml`, ajuste `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` e `SITE_URL`
para o domínio real, configure TLS no Ingress e mude `SESSION_COOKIE_SECURE` e
`CSRF_COOKIE_SECURE` para `"True"` no `configmap.yaml`.

## Integração contínua

O workflow `.github/workflows/ci.yml`, na raiz do repositório, roda lint e testes,
valida o `docker-compose.yml`, constrói a imagem e renderiza os manifestos do
Kubernetes a cada push e pull request.

## Arquitetura

Detalhes em [docs/arquitetura.md](docs/arquitetura.md); decisões de projeto em
[docs/decisoes.md](docs/decisoes.md).

- **Apps de domínio** (`apps/`): `contas`, `clientes`, `onboarding`,
  `documentos`, `formularios`, `contratos` e `lembretes`. Cada um tem `models`,
  `services` (regras de negócio), `admin` e, quando aplicável, `tasks` (Celery).
- **Interfaces:**
  - `painel`: área do prestador;
  - `portal`: área do cliente, com a marca da organização.

  As views são finas e chamam os services.
- **Observabilidade:** o app `observabilidade` reúne health checks, métricas e
  request-id.
- **Configuração 12-factor:** tudo via variáveis de ambiente, e a aplicação é
  stateless. Por isso pode rodar com várias réplicas.

Cada componente tem uma implementação para o desenvolvimento local e outra
para contêineres, trocadas por variáveis de ambiente:

| Componente | Desenvolvimento local | Contêineres |
|---|---|---|
| web | `runserver` | gunicorn (`python:3.13-slim`) |
| worker | Celery eager | `celery worker` |
| beat | `manage.py verificar_lembretes` | `celery beat` (1 réplica) |
| banco | SQLite | `postgres:16` |
| broker/cache | — | `redis:7` |
| e-mail | console | `axllent/mailpit` |
| arquivos | `media/` | volume `media` |

## Diagrama de arquitetura (UML)

O diagrama mostra como a aplicação é implantada no Kubernetes:

- Prestadores e clientes acessam o portal pelo **Ingress NGINX**, que também
  expõe o Grafana e o Mailpit.
- Uma única **imagem Docker** roda os quatro processos da aplicação: **web**
  (gunicorn), **worker** e **beat** (Celery) e o Job **migrate**. web e
  worker escalam por HPA, e o beat tem uma única réplica.
- O web enfileira tarefas no **Redis**, o beat agenda os lembretes e o worker
  as consome e envia os e-mails pelo **Mailpit**. Todos usam o **PostgreSQL**.
- O **Prometheus** coleta `/metrics` do web, o **Promtail** envia os logs
  JSON dos pods ao **Loki**, e o **Grafana** consulta os dois.

No Docker Compose sobem os mesmos serviços e a mesma imagem, sem Ingress
nem HPA.

![Diagrama de arquitetura](docs/diagramas/arquitetura.svg)

## Estrutura de pastas

```
portal-onboarding/
├── config/                 # settings (base/dev/test/prod), urls, celery, wsgi/asgi
├── apps/
│   ├── contas/             # usuário, organização (marca), cadastro, e-mails com a marca
│   ├── clientes/           # clientes e convites
│   ├── onboarding/         # serviços, checklists, onboardings, tarefas, popular_demo
│   ├── documentos/         # uploads e download protegido
│   ├── formularios/        # formulários dinâmicos e respostas
│   ├── contratos/          # modelos, contratos e assinaturas
│   ├── lembretes/          # regras, envio de lembretes, verificar_lembretes
│   ├── observabilidade/    # health checks, métricas, request-id
│   ├── painel/             # interface do prestador
│   └── portal/             # interface do cliente
├── templates/              # base, contas/, painel/, portal/, emails/
├── static/css/app.css      # estilos e variáveis CSS da marca
├── tests/                  # pytest (domínio, lembretes, views, permissões)
├── docs/                   # arquitetura, decisões, diagrama UML e capturas de tela
├── docker/observabilidade/ # Prometheus, Loki, Promtail e Grafana do Docker Compose
├── k8s/                    # manifestos Kubernetes (Kustomize)
├── Dockerfile
├── docker-compose.yml
└── Makefile
```

## Variáveis de ambiente

Veja todas em [.env.example](.env.example).

| Variável | Padrão (dev) | Descrição |
|---|---|---|
| `SECRET_KEY` | valor inseguro de dev | Chave secreta do Django (**obrigatória** em produção). |
| `DEBUG` | `True` (dev) | Modo de depuração. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Hosts permitidos. |
| `SITE_URL` | `http://localhost:8000` | URL pública, usada nos links dos e-mails. |
| `DATABASE_URL` | `sqlite:///db.sqlite3` | Banco (ex.: `postgres://user:senha@db:5432/portal`). |
| `CACHE_URL` | `locmemcache://` | Cache (ex.: `redis://redis:6379/1`). |
| `CELERY_BROKER_URL` | `memory://localhost/` | Broker do Celery (ex.: `redis://redis:6379/0`). |
| `CELERY_TASK_ALWAYS_EAGER` | `True` (dev) | Executa as tasks de forma síncrona, sem worker. |
| `EMAIL_URL` | `consolemail://` | Backend de e-mail (ex.: `smtp://mailpit:1025`). |
| `DEFAULT_FROM_EMAIL` | `nao-responda@portal.local` | Endereço remetente; o nome exibido é o da organização. |
| `USE_S3` | `False` | Guarda os uploads em S3/MinIO (`AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`). |
| `LOG_FORMAT` | `text` | `text` ou `json`. |
| `LOG_LEVEL` | `INFO` | Nível de log. |
| `CONVITE_VALIDADE_DIAS` | `7` | Validade do link de convite. |
| `UPLOAD_TAMANHO_MAXIMO_MB` | `20` | Tamanho máximo de upload. |

## Testes e qualidade

```bash
pytest                          # 66 testes: domínio, lembretes, views, permissões, observabilidade
coverage run -m pytest && coverage report
ruff check .                    # lint, incluindo docstrings obrigatórias (regras D)
ruff format --check .           # formatação
```

Os testes usam `config.settings.test` (SQLite em memória e e-mail em memória).
Eles cobrem:
- o fluxo completo do onboarding (do convite à conclusão);
- o isolamento entre organizações e entre clientes;
- a idempotência dos lembretes;
- a imutabilidade dos contratos assinados.
