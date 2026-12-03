# Brief: plano do backend central (core-api)

Pedido original, guardado como referência para o plano em [core-api.md](core-api.md). Foi escrito antes da decisão de usar Django; o plano responde a cada seção. A menção ao Expo também é anterior: o app acabou em Kotlin Multiplatform (`sotaque-app`).

---

Quero um plano de implementação para o backend do Sotaque. Nesta
etapa, faça uma revisão do repositório e entregue o plano. Aguarde
minha revisão antes de editar arquivos, migrar dados ou fazer deploy.

## Contexto

O Sotaque é meu app de aprendizado de idiomas. Quero aprender usando
o próprio app. Ele tem inglês, francês, árabe, italiano e mandarim,
com conversação por voz, gramática, prática de escrita e revisão
espaçada estilo Anki.

O backend usa Python para os agentes. Quero uma fronteira clara entre
o núcleo do produto e a tutoria com Pydantic AI. Minha opção preferida
para o núcleo é Django + Django Ninja + django-allauth Headless +
Postgres. Para o deploy, considere Railway. Não quero usar Supabase.
O cliente mobile pode ser Expo. Confira a stack existente antes de
propor mudanças.

## Comece pelo que existe

Leia o AGENTS.md e siga os fluxos atuais de login, catálogo, lições,
conversação, progresso e revisão, na medida em que existirem. Cite
arquivos e funções relevantes. Identifique o que está implementado,
o que está em andamento e onde faltam informações.

Compare dois caminhos usando essa evidência:

1. Django + Ninja + allauth Headless, com login no próprio backend
   e Django Admin para cadastrar e revisar lições, traduções e cartões.
2. Manter FastAPI, caso o núcleo atual já esteja bem estabelecido.
   Considere Firebase Authentication como opção de login gerenciado.
   Nesse desenho, a API valida a identidade e os dados do produto
   continuam no Postgres.

Recomende um caminho. Explique o que seria reaproveitado, o que
precisaria migrar e qual ganho concreto do Django justificaria a
mudança. Escolha uma estratégia de login para o primeiro release.

## Desenhe a separação

- Núcleo do produto: identidade, acesso, conteúdo, sessões de estudo,
  tentativas, progresso, cartões e cálculo da próxima revisão.
- Tutoria: chamadas ao modelo, conversação, explicação, feedback e
  propostas de cartões, com entradas e saídas tipadas.
- Mostre um turno inteiro. O cliente envia a tentativa, o núcleo
  verifica a sessão e fornece ao tutor o contexto autorizado. O tutor
  retorna uma proposta. O núcleo valida e registra o resultado.
- Comece avaliando dois módulos no mesmo deploy. Indique o que
  justificaria separar a tutoria em um segundo serviço Python,
  especialmente para voz em tempo real. Descreva a fronteira que
  permitiria essa extração.

## Monte o plano por entregas pequenas

1. Identidade e catálogo. Defina o fluxo de login no celular e, se
   escolher Django, o mínimo de conteúdo editável pelo admin.
2. Uma jornada vertical. Abrir uma lição existente, enviar uma tentativa
   por voz, receber feedback, salvar uma expressão e revisar o cartão.
   Escolha um idioma da base atual para validar a jornada ponta a ponta.
3. Casos de escrita e sincronização. Mostre onde entram a direção do
   texto árabe, caracteres chineses e pinyin, progresso por idioma e,
   se fizer parte do escopo atual, revisão offline.
4. Deploy no Railway. Descreva serviços, configuração do Postgres,
   variáveis de ambiente, migração como etapa do deploy, health check
   e arquivos estáticos do admin, se houver. Se já houver usuários
   ou progresso, descreva migração e rollback preservando esses dados.

Em cada entrega, indique o objetivo visível no app, os arquivos
relevantes, as dependências, os riscos e como verificar que funciona.
Se uma fase puder usar o fluxo atual, proponha esse caminho primeiro.

## Como quero o plano e o código

Proponha PRs por fluxo de ponta a ponta. Use nomes explícitos, funções
com responsabilidades claras e linhas em branco entre etapas diferentes.
Mantenha a lógica de cada funcionalidade perto de onde é usada.
Justifique qualquer nova camada, fila, serviço ou dependência pelo
problema concreto que resolve. Preserve o comportamento existente
durante os refactors e aponte mudanças de comportamento à parte.

Entregue: diagnóstico do estado atual, stack recomendada com motivos,
fronteira entre núcleo e tutoria, fases com critérios de aceite e o
escopo exato do primeiro PR. Marque como hipótese tudo que você não
conseguiu confirmar no repositório.
