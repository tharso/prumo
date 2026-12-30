# Prumo

Prumo é um sistema de organização pessoal com um compromisso central: **nada se perde**.

Este repositório é o **canal público do produto**, sob licença MIT. O desenvolvimento acontece em outro repositório; cada versão chega aqui num commit único.

## O que tem aqui

- `nucleo/` — núcleo em Python 3, só biblioteca padrão (piso 3.10), com a suíte de testes
- `skills/` — skills de agente no padrão aberto (agentskills.io)
- `hooks/`, `bin/`, `.claude-plugin/` — ativação por sessão e empacotamento do plugin

## Instalar

Requisito: Python 3.10 ou mais recente acessível como `python3` no `PATH`. Com um Python antigo, a sessão ainda abre e apresenta uma mensagem legível com a correção.

No Claude Code:

```sh
claude plugin marketplace add tharso/prumo
claude plugin install prumo@prumo
```

No Codex:

```sh
codex plugin marketplace add tharso/prumo
codex plugin add prumo@prumo
```

Quando o workspace ativo está em condições de uso, o hook de abertura do plugin só injeta o estado em sessões abertas na pasta do workspace ou em uma subpasta. Em outras pastas, não injeta nada. A injeção inclui as contagens da Inbox e da Pauta e as manchetes do regime “à vista”. Ela fecha com uma instrução para o agente apresentar esse estado na primeira resposta.

No Codex, hooks de plugin só rodam depois de receber confiança. O pedido aparece ao abrir `codex` no terminal (`Hooks need review`): na primeira vez e de novo depois de atualizar o plugin. Sem a confiança, o Prumo não entra na abertura das sessões e nada na conversa avisa — nem no app do Codex, nem em execução não interativa, onde o hook aparece como pulado ou `Failed`. Quem usa o app do Codex também concede a confiança pelo terminal. Confiar o hook não leva o estado do workspace para outras pastas.

No Claude Code, marketplaces de terceiros vêm com atualização automática desligada. Depois de instalar, abra `/plugin`, entre em **Marketplaces**, selecione `prumo` e ligue o auto-update.

## Vindo do NeoPrumo

A ordem importa: tire o NeoPrumo antes de migrar. Com os dois instalados, o NeoPrumo antigo deixa de reconhecer o workspace já migrado e sugere um reparo que não se aplica.

No Claude Code:

```sh
claude plugin uninstall neoprumo@neoprumo
claude plugin marketplace remove neoprumo
claude plugin marketplace add tharso/prumo
claude plugin install prumo@prumo
```

No Codex:

```sh
codex plugin remove neoprumo@neoprumo
codex plugin marketplace remove neoprumo
codex plugin marketplace add tharso/prumo
codex plugin add prumo@prumo
```

Depois, abra uma sessão nova. O Prumo reconhece o workspace da fase NeoPrumo e mostra o comando da migração. Peça ao agente para executar. A migração troca o nome da pasta de marca do workspace e não apaga nada.

## Vindo do Prumo 5

O Prumo novo é outro produto. Ele não lê nem altera a pasta do Prumo 5. Para começar no novo, crie o workspace em outra pasta.

Se você tinha o Prumo 5 instalado e atualiza o plugin no Claude Code, a atualização traz o Prumo novo no lugar do 5. No Codex, a atualização do marketplace falha com um aviso de nome diferente e o Prumo 5 continua instalado.

Para continuar no Prumo 5, use a linha `v5`.

No Claude Code:

```sh
claude plugin marketplace remove prumo-marketplace
claude plugin marketplace add https://github.com/tharso/prumo.git#v5
claude plugin install prumo@prumo-marketplace
```

No Codex:

```sh
codex plugin marketplace remove prumo-marketplace
codex plugin marketplace add https://github.com/tharso/prumo.git --ref v5
codex plugin add prumo@prumo-marketplace
```

Se o seu marketplace se chama `prumo` (instalação nova), use esse nome no primeiro comando.

## Conferir atualizações manualmente

No Claude Code:

```sh
claude plugin update prumo@prumo
```

No Codex, são dois passos — atualizar o catálogo e reinstalar o plugin:

```sh
codex plugin marketplace upgrade prumo
codex plugin add prumo@prumo
```

Depois de atualizar no Codex, abra `codex` no terminal e confie o hook de novo quando aparecer `Hooks need review`. Até lá, o Prumo fica fora da abertura das sessões do Codex.

## Os gestos

O Prumo se organiza em oito gestos que você pode pedir em linguagem comum:

- `briefing` — apresenta o panorama do dia e o que pede atenção.
- `fim` — fecha o dia pelo diário com o que realmente aconteceu.
- `captura` — guarda na Inbox algo que você quer lembrar, sem mudar suas palavras.
- `despacho` — ajuda a decidir o destino de cada item da Inbox.
- `pauta` — muda a situação ou o prazo de uma pendência.
- `acervo` — abre e garimpa o que ficou guardado.
- `assunto` — reúne e cuida da memória de um tema ou projeto.
- `sessao` — abre a conversa mostrando o estado atual e o que pede atenção.

## Testes

```sh
uv run --with pytest --with pytest-cov --python 3.13 -- pytest nucleo/tests -q
uv run --with pytest --with pytest-cov --python 3.10 -- pytest nucleo/tests -q
```

## Licença

MIT — ver [LICENSE](LICENSE).
