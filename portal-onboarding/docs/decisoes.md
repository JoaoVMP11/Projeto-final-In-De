# Registro de decisões

Decisões de projeto relevantes, no formato *contexto → decisão → consequência*.

## D1 — Django Templates + HTMX em vez de SPA

- **Contexto:** o foco do trabalho é DevOps. Node.js não está instalado no
  ambiente de desenvolvimento.
- **Decisão:** renderizar tudo no servidor com templates Django, usando
  Bootstrap 5 e HTMX via CDN.
- **Consequência:**
  - uma única imagem para o serviço web;
  - menos código;
  - interações dinâmicas (upload, concluir tarefa) sem recarregar a página.

## D2 — SQLite + Celery eager no desenvolvimento

- **Contexto:** o desenvolvimento local roda sem Docker, e instalar
  PostgreSQL e Redis no Windows seria trabalhoso.
- **Decisão:** SQLite e `CELERY_TASK_ALWAYS_EAGER=True` por padrão. Toda a
  configuração vem de variáveis de ambiente (`django-environ`).
- **Consequência:**
  - a troca para Postgres e Redis nos contêineres não exige mudanças de código;
  - o comando `verificar_lembretes` substitui o beat localmente.

## D3 — Assinatura eletrônica simples interna

- **Contexto:** integrar com DocuSign, Clicksign e similares exige conta,
  chaves e webhooks.
- **Decisão:** a assinatura combina o nome digitado com uma caixa de aceite, e
  registra uma trilha de auditoria: IP, user-agent, data/hora e o SHA-256 do
  texto assinado.
- **Consequência:**
  - sem dependências externas;
  - o contrato e a assinatura ficam imutáveis;
  - a integridade pode ser conferida por hash (`eh_valida`).

## D4 — Tarefas copiam os dados do item do modelo

- **Contexto:** o prestador edita modelos de checklist com frequência.
- **Decisão:** ao criar o onboarding, cada item vira uma `Tarefa` com os
  dados copiados. O contrato é renderizado nesse mesmo momento.
- **Consequência:**
  - editar um modelo não altera onboardings em andamento;
  - itens já usados ficam protegidos contra exclusão (`PROTECT`).

## D5 — Um e-mail de lembrete por cliente e por regra

- **Contexto:** um e-mail por tarefa geraria spam.
- **Decisão:**
  - as tarefas-alvo de cada regra são agrupadas por cliente;
  - cada cliente recebe um único e-mail listando as suas tarefas;
  - um `LembreteEnviado` é registrado por tarefa, com restrição única
    `(regra, tarefa, numero_envio)`.
- **Consequência:**
  - envio idempotente mesmo com várias réplicas do worker;
  - histórico completo para o painel;
  - limites de reenvio por regra (`max_envios`, `intervalo_reenvio_dias`).

## D6 — Placeholders de contrato com lista fechada

- **Contexto:** o texto do contrato é escrito pelo prestador. Renderizá-lo com
  o motor de templates do Django permitiria navegar por objetos relacionados,
  como `{{cliente.usuario.password}}`.
- **Decisão:** substituir apenas as chaves listadas em `PLACEHOLDERS`.
- **Consequência:** nenhum dado além dos previstos aparece no contrato.

## D7 — Apps `painel` e `portal` separados do domínio

- **Contexto:** as duas interfaces têm regras de acesso diferentes.
- **Decisão:** cada interface tem um app próprio, sem models, que usa os
  services dos apps de domínio.
- **Consequência:** as regras de negócio não dependem da interface e podem ser
  reaproveitadas por uma API REST no futuro.
