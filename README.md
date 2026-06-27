# kenshi-mod-translator

Tradução de mods do **Kenshi** (`.mod`) em **Python puro, via linha de comando** — sem GUI, sem o Forgotten Construction Set, e amigável para automação por agentes de IA.

O formato `.mod` do Kenshi é binário (registros com campos `length-prefixed`). A ferramenta oficial de tradução (o FCS) é uma aplicação gráfica de Windows — o que impede pipelines automatizados e o uso por LLMs. Este projeto lê e reescreve o `.mod` diretamente, com **round-trip byte-exato garantido**, e expõe só o que é texto exibido ao jogador para tradução.

## Por que existe

Já existe a excelente [`nonniks/KenshiLib`](https://github.com/nonniks/KenshiLib) (C#/.NET), de onde a estrutura binária deste parser foi portada. Mas ela é C#, acoplada ao Windows/registro e a fluxos de GUI. Este projeto preenche um nicho diferente:

- **Python puro**, zero dependências, roda em qualquer SO.
- **CLI determinística** — encaixa em scripts, CI e orquestração de agentes.
- **Foco em tradução assistida por IA**: extrai → você (ou uma equipe de LLMs) traduz JSON → reaplica.

## Como funciona

```
.mod  ──extract──▶  strings.json [{loc, en}]
                         │
                    (traduzir: LLM / agentes / humano em Poedit)
                         ▼
                    strings.json [{loc, en, pt}]
.mod  ◀──apply────  injeta PT, preserva todo o resto byte a byte
```

Só viram texto traduzível: `Header.Description`, `record.name` e os valores de `record.string_fields`. Identificadores, referências, nomes de arquivo, instâncias e dados numéricos **nunca são tocados** — é o que garante que o mod não quebra.

## Uso

```bash
# 1. Confirme que o round-trip é fiel para o seu mod (sanidade)
python -m kmtrans.cli roundtrip "MeuMod.mod"

# 2. Extraia os textos
python -m kmtrans.cli extract "MeuMod.mod" strings.json

# 3. Traduza strings.json — adicione um campo "pt" em cada item.
#    Faça à mão, com uma API de tradução, ou com uma equipe de agentes LLM.

# 4. Reaplique e gere o .mod traduzido
python -m kmtrans.cli apply "MeuMod.mod" strings.json "MeuMod.pt.mod"
```

Formato do `strings.json`:

```json
[
  {"loc": "r9.sf.description", "en": "A rotating wooden pole...", "pt": "Um poste de madeira giratório..."}
]
```

### Tradução por agentes de IA

O `loc` é um localizador estável, então um agente pode receber um lote, traduzir e devolver `{loc, pt}` sem conhecer o binário. Regras recomendadas no prompt do tradutor:

- Preservar marcadores de troca de palavra do engine: `/HIS/`, `/PLAYER/`, `/INSULT/`, etc.
- Preservar BBCode (`[h1]...[/h1]`), quebras de linha, números e URLs.
- Devolver idêntico quando a string for id/enum técnico.
- Usar um glossário para consistência (ver `examples/glossary-ptbr.md`).

## Formato `.mod` (resumo)

Tipos primitivos: `int32`/`float32` little-endian; `bool` = 1 byte; `string` = `int32` (tamanho) + bytes UTF-8; `dict<T>` = `int32` (contagem) + pares (string, T).

Header (FileType 16): `FileType, ModVersion, Author, Description, Dependencies, References, UnknownInt, RecordCount`. FileType 17 também suportado. Cada `Record`: contadores, id, name, stringId, e dicionários tipados (bool/float/long/vec3/vec4/string/filename), `ExtraDataFields` e `InstanceFields`. Detalhes completos em `kmtrans/kenshimod.py`.

## Aviso

Use em mods seus ou para tradução pessoal. Para **redistribuir** uma tradução, peça permissão ao autor original do mod. Esta ferramenta não contém conteúdo de terceiros.

## Créditos

- Estrutura binária portada de [`nonniks/KenshiLib`](https://github.com/nonniks/KenshiLib) (C#).
- Kenshi © Lo-Fi Games.

## Licença

MIT — veja [LICENSE](LICENSE).
