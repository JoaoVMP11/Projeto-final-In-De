# Projeto Final — Aplicações Conteinerizadas, Escaláveis e Observáveis

Este repositório reúne as aplicações do trabalho final. Cada aplicação será
empacotada com **Docker**, preparada para escalar com **Kubernetes** e
monitorada com uma stack de **observabilidade**. O objetivo principal é configurar
as aplicações em um ambiente de microsserviços, usando de preferência imagens
do Docker Hub.

Cada aplicação fica em sua própria pasta, com README técnico próprio
(como executar, arquitetura, variáveis de ambiente e diagramas UML).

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
