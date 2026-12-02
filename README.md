# Projeto Final — Aplicações Conteinerizadas, Escaláveis e Observáveis

O trabalho final é composto por duas aplicações. Cada uma é empacotada com
**Docker**, preparada para escalar com **Kubernetes** e monitorada com uma stack
de **observabilidade**. O objetivo principal é configurar as aplicações em um
ambiente de microsserviços, usando de preferência imagens do Docker Hub.

| Projeto | Repositório |
|---|---|
| Portal de Onboarding para Clientes de Serviços | este repositório, pasta [`portal-onboarding/`](portal-onboarding/) |
| BrandPulse: SaaS para monitoramento de marca pessoal | [Joaooh/monitoramento-marca-devops](https://github.com/Joaooh/monitoramento-marca-devops) |

Cada aplicação tem um README técnico próprio (como executar, arquitetura,
variáveis de ambiente e diagramas UML).

## Integrantes

- André Yuri Alves Silva
- Gabriel Soares Segatto
- João Gabriel de Moura Torres
- João Vitor Mendes Peres
- Leonardo Cespedes Paes Huard
- Nicolas Klaczko Hogan

## Projetos

### 1. Portal de Onboarding para Clientes de Serviços

📁 [`portal-onboarding/`](portal-onboarding/)

Freelancers e agências perdem horas coletando informações, contratos e detalhes
de projeto de novos clientes, geralmente por trocas de e-mail desorganizadas.
Isso atrasa o início dos trabalhos e aumenta o risco de erros. O portal
centraliza o onboarding:

- **Hub com a identidade visual da empresa:** o cliente acessa um portal com o
  logo e as cores do prestador, onde envia arquivos, preenche formulários e
  assina contratos.
- **Checklist de tarefas por tipo de serviço:** um passo a passo claro, gerado a
  partir de modelos que o prestador define para cada serviço que oferece.
- **Lembretes automáticos:** e-mails disparados por prazo próximo, prazo vencido
  ou inatividade do cliente, sem acompanhamento manual.

**Tecnologias:** Python 3.13, Django 5, Celery, HTMX e Bootstrap 5. No ambiente
conteinerizado: PostgreSQL, Redis, Mailpit; observabilidade com
Prometheus, Grafana e Loki.

**Infraestrutura:** Docker, Docker Compose e Kubernetes (Kustomize, HPA, Ingress),
com pipeline de CI no GitHub Actions. Veja os passos em
[Docker Compose](portal-onboarding/README.md#executando-com-docker-compose) e
[Kubernetes](portal-onboarding/README.md#executando-no-kubernetes).

#### Motivos da escolha

- **Dor real e bem definida:** a coleta manual de informações de clientes é um
  problema comum e caro para freelancers e agências.
- **Potencial de lucro médio a alto:** o modelo se encaixa em SaaS por
  assinatura, cobrado por prestador ou por número de clientes ativos.
- **Domínio que se divide naturalmente em serviços:** o sistema precisa de um
  servidor web, workers para tarefas assíncronas, um agendador para os
  lembretes, banco de dados, fila de mensagens, envio de e-mail e armazenamento
  de arquivos. É um cenário realista para praticar a configuração de um ambiente
  de microsserviços.
- **Escalabilidade e observabilidade com sentido prático:** a carga do portal
  (acessos web) e a dos lembretes (processamento em background) variam de forma
  independente, o que justifica escalar cada serviço separadamente e monitorar
  métricas de negócio, como tarefas atrasadas e lembretes enviados.

### 2. BrandPulse: SaaS para monitoramento de marca pessoal

🔗 [github.com/Joaooh/monitoramento-marca-devops](https://github.com/Joaooh/monitoramento-marca-devops)

Fundadores, freelancers e criadores de conteúdo dependem da própria reputação,
mas raramente sabem onde estão sendo citados fora das redes sociais mais
óbvias. O BrandPulse monitora a marca pessoal:

- **Rastreamento de menções:** busca citações em feeds RSS/Atom reais (blogs,
  podcasts, newsletters e portais de notícias).
- **Análise de sentimento:** classifica cada menção como positiva, neutra ou
  negativa, com pontuação e categoria, sem depender de APIs pagas.
- **Sugestões de resposta:** gera modelos prontos de mensagem direta, e-mail e
  orientação de PR para cada menção.

**Tecnologias:** Python 3.12 e FastAPI, com quatro microsserviços
(`gateway-dashboard`, `collector-service`, `sentiment-service` e
`response-service`) e PostgreSQL.

**Infraestrutura:** Docker, Docker Compose e Kubernetes (Kustomize, HPA no
serviço de sentimento, Ingress).

#### Motivos da escolha

- **Problema real:** ferramentas como o Google Alerts deixam passar menções em
  podcasts, newsletters e blogs menores.
- **Encaixe natural em microsserviços:** coleta, análise e sugestões são
  responsabilidades independentes. Isso permite demonstrar isolamento de
  falhas, comunicação por DNS interno e escalonamento seletivo.
- **Demonstração confiável:** todo o código é Python, as imagens base vêm do
  Docker Hub (`python:3.12-slim` e `postgres:16-alpine`) e nada depende de
  chaves de API externas.
