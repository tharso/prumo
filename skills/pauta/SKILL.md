---
name: pauta
description: Muda regime ou prazo e conduz a remoção recuperável de uma entrada existente da Pauta. Também permite concluir e reabrir tarefas.
---

# Pauta

Use para pôr uma pendência à vista, fazê-la dormir, deixá-la em espera, devolvê-la ao normal ou ajustar seu prazo. Execute somente pelo núcleo: `bin/prumo regime <trecho> [a-vista|dormindo|em-espera|normal]`; no plugin, prefixe com `${CLAUDE_PLUGIN_ROOT}/`.

Para dormir, acrescente `--ate AAAA-MM-DD`. Para criar ou trocar prazo, use `--vence AAAA-MM-DD`; para removê-lo, `--sem-prazo`. O regime omitido preserva o atual. Se mais de uma manchete casar, mostre as candidatas e repita com a origem qualificada devolvida pelo núcleo, por exemplo `--origem "inbox 2026-08-05-101500"`. Nunca escolha sozinho nem edite `Pauta.md` na mão.

O núcleo só recebe data civil em `AAAA-MM-DD`. Traduza expressões como “sexta” ou “até setembro”, mostre a data completa e espere a confirmação do dono antes de executar.

Se o resultado pretendido vencer antes de acordar, pare e explique a consequência: o prazo cobrará na abertura mesmo com o item dormindo. Só depois de uma confirmação específica repita com `--confirmado`. Não use a flag fora dessa contradição.

Apresente a mensagem, os problemas, as ações e as candidatas devolvidas. Para mudar regime, prazo ou mandar ao lixo uma entrada concluída, peça ao dono que a reabra pelo gesto reabrir ou escolha outra.

Para concluir, execute direto `bin/prumo pauta "<trecho>" concluir`: sem data, vale hoje. Para uma data informada, acrescente `--em AAAA-MM-DD`. Para reabrir, execute direto `bin/prumo pauta "<trecho>" reabrir`: desfaz a conclusão e retira sua data. São gestos reversíveis. No plugin, use o mesmo prefixo.

Concluir com data passada guarda a data na Pauta, mas não leva essa conclusão a diário nenhum: não há diário retroativo.

A regra de datas em palavras vale também para `--em`. Se faltar origem, peça um trecho mais específico.

Para jogar uma entrada aberta no lixo recuperável, repita o que sairá da Pauta, peça um “sim” explícito e só então execute `bin/prumo pauta "<trecho>" lixo`; escolher o verbo não é confirmação. No plugin, use o mesmo prefixo. Nunca edite `Pauta.md` na mão. Apresente a mensagem, os problemas e as candidatas do núcleo; em ambiguidade, use `--origem` apenas com a escolha do dono.
