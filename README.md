# GeekGamer + iPEGA PG-9116

GeekGamer original (`com.geekwon.geekgamer` v1.0.71, Flutter) patchado para
reconhecer o **iPEGA PG-9116 Super Converter** como se fosse um equipamento
compatível da Geek (família `ZJ-*`).

## O que foi patchado (mínimo, só strings no Dart AOT)

Base: `Geekgamer.ipa` original da release `Zamp007/ios-re-agent` v1.0,
SHA-256 `fd796d0707f8252dbbfeb7cc2750ad0836b5425d9c89bc2cc7fd2537fd0e1068`.

Arquivo alterado: **só** `Payload/Runner.app/Frameworks/App.framework/App`
(binário Dart AOT). Todo o resto é byte-idêntico ao original — verificado
por diff por arquivo (só o App difere, mesmo tamanho, exatamente 24 bytes
diferentes na v2). `Info.plist` não precisou mudar: o Geek **já tem**
`UIApplicationSupportsIndirectInputEvents = true` (MinOS 13.0, 36 chaves).

| # | Offset no App | Original | Patchado | Por quê |
|---|---|---|---|---|
| 1 | `0xe28860` | `0000ae40-0000-1000-8000-00805f9b34fb` | `0000fee0-0000-1000-8000-00805f9b34fb` | Serviço BLE do scan/descoberta: AE40 → FEE0 (Shooting) |
| 2 | `0xede9e0` | `0000ae41-...` | `0000fee1-...` | Característica AE41 → FEE1 |
| 3 | `0xcc4ba0` | `0000ae42-...` | `0000fee2-...` | Característica AE42 → FEE2 |
| 4 | `0xd022e0` | `ZJ-[A-Z0-9]+` | `(ZJ-|PG-911)` | Filtro de nome: aceita `ZJ-*` **e** `PG-9116` (prefixo `PG-911`, 12 chars) |
| 5 | `0xda8c00` | `ZJ-MB05` | `PG-9116` | **Spoof de modelo:** o PG-9116 passa a ser identificado como um ZJ-MB05 (o conversor mouse/teclado da Geek) e ganha a config/mapping do MB05. O asset `ZJ-MB05.svg` não foi patchado. |

**v2 (2026-12-05 22:59 -03):** a v1 usava regex `(ZJ-|Shoot+)` esperando o
nome BLE `ShootingPlus V3 i`, mas o teste no device mostrou que o PG-9116,
no modo que o Gabriel usou, se apresenta ao iOS como `PG-9116` (Central
de Controle mostra Bluetooth `PG-9116`) e o scan do Geek não listou nada.
A v2 casa o nome real `PG-9116` no regex e, além disso, faz o Geek
entender o PG-9116 como se fosse um modelo dele — o **ZJ-MB05**, o
conversor mouse/teclado da Geek (o equivalente ao PG-9116). O modelo da
foto do Gabriel, o Gamwing Qi Bing AX360M (Geekgamer 5.0), é mais novo e
não existe no binário local (só na lista do servidor), então o MB05 é o
modelo local que o PG-9116 assume.

Detalhes e evidência completa (offsets, segmentos, por que FEE1/FEE2 e não
FFC1/FFC2, por que o AE40 do Runner **não** foi patchado): ver
`patch.py` (docstring) e a seção 13 de `ANALISE_GEEK.md` no projeto
original.

## Por que isso deve funcionar

- O PG-9116, em modo iOS (Left Ctrl + 2), se apresenta como BLE HID e
  anuncia o serviço FEE0. No modo que o Gabriel usou, o nome que o iOS
  mostra é `PG-9116` — a v2 casa esse nome e identifica o aparelho como
  um ZJ-MB05, o conversor mouse/teclado da Geek.
- O Geek filtra o scan por serviço (AE40) e por nome (`ZJ-...`). Com o
  patch, o scan passa a procurar FEE0 e o filtro de nome aceita
  `PG-9116`, então o PG-9116 aparece na lista como compatível — e como
  um MB05, com a config/mapping dele.
- O hardware em Direct Play entrega teclas + ponteiro como HID padrão;
  o app já trata `RawKeyboard`/`MouseRegion` e já tem a chave de
  `IndirectInputEvents` — nada disso precisou mudar.

## O que NÃO foi patchado (de propósito)

- `Payload/Runner.app/Runner` também contém `0000ae40-...` uma vez
  (`@0xa7800`, `__TEXT.__cstring`, junto do GeekOTASDK). É o serviço
  da OTA, não do scan — patchar quebraria a OTA dos `ZJ-*`. Intacto.
- Nome `ZJ-MB05` no asset `assets/images/roc/ZJ-MB05.svg`: é o ícone do
  MB05, não a detecção de modelo. Intacto — só a string de comparação
  de modelo (`@0xda8c00`) virou `PG-9116`.
- Lista de dispositivos do servidor (`api.gamewoot.com/deviceSupport/all`):
  serve configs/OTA, não o filtro BLE. Não patchada — o PG-9116 assume
  o slot do MB05 localmente.

## Gerar a IPA

```sh
# Baixa o original e verifica o SHA, aplica o patch, verifica e empacota.
# O workflow .github/workflows/build-ipa-geek-ipega.yml faz exatamente isso.
curl -L -o Geekgamer.ipa \
  https://github.com/Zamp007/ios-re-agent/releases/download/v1.0/Geekgamer.ipa
python3 patch.py --input Geekgamer.ipa --output Geekgamer-ipega.ipa \
  --expected-sha256 fd796d0707f8252dbbfeb7cc2750ad0836b5425d9c89bc2cc7fd2537fd0e1068
unzip -t Geekgamer-ipega.ipa
```

Saída verificada localmente (v2): `Geekgamer-ipega.ipa`, 57 MB,
SHA-256 `e9fb870993ca9a69e018e1465273c1954956f8156144e3d392bf8cb591173567`.
IPA sem assinatura — assinar com ESign (deixar "remover mobileprovision"
marcado, como nas outras entregas).

## v5 — dylib helper + popup "modificado" (2026-12-05 23:24 -03)

A v4 também não listou. A v5 tenta modificar **tudo** que faz o Geek
reconhecer o PG-9116 como aparelho legítimo e conectar, com uma dylib
injetada no Runner (build no runner macOS, Xcode):

- **Popup "modificado"** na abertura do app, some sozinho em 5s
  (UIAlertController na dylib, sem tocar na UI do app).
- **Scan BLE sem filtro de serviço:** a dylib faz o
  `scanForPeripheralsWithServices:` varrer todos os periféricos, para o
  PG-9116 aparecer no scan independente do filtro do Geek.
- **Serviço 91990001 apresentado como 1812:** a dylib faz o getter
  `CBService.UUID` devolver 1812 para o serviço 91990001, para a
  descoberta pós-conexão encontrar as características 91990002/91990003
  sob o serviço que o Geek (patch v4) procura.
- **Log `[GeekIpega]` no Console** do iPhone: cada periférico e serviço
  descoberto, para diagnosticar onde para.

Arquivos: `dylib/GeekIpegaBridge.m`, `dylib/build-dylib.sh`,
workflow `.github/workflows/build-ipa-geek-ipega-dylib.yml` (macos-26).
A dylib é a via para o popup em **todo** app modificado daqui pra
frente — o mesmo padrão serve pro ShootingPlus.

## Teste no device (o que decide se o patch funciona)

**Antes de abrir o Geek:** em Ajustes > Bluetooth, esquecer o `PG-9116`
(o vídeo mostrou ele já conectado ao iOS como HID — um HID já pareado
pode parar de anunciar BLE, e aí o scan do Geek nunca o vê). Depois
colocar o PG-9116 em modo iOS (Left Ctrl + 2) com o LED piscando
(emparelhamento) e só então tocar em "Pesquisar dispositivos" no Geek.

1. PG-9116 em modo iOS (Left Ctrl + 2), teclado/mouse USB ligados nele.
2. Abrir o Geek patchado → scan → o `PG-9116` aparece na lista de
   dispositivos compatíveis — como um ZJ-MB05 — e conecta.
3. Mouse move o ponteiro, teclas chegam e o mapping responde.

Se (2) falhar: o PG-9116 pode estar anunciando a família FFC0 e não a
FEE0 — próximo passo é trocar AE40/AE41/AE42 para FFC0/FFC1/FFC2
(`f000ffc0-0451-4000-b000-000000000000`, 36 chars). Se conectar mas
o mapping não responder: trocar AE41/AE42 para FFC1/FFC2 e testar de
novo. Se nada disso funcionar, a via é a dylib helper no runner macOS
(não implementada aqui — nesta VM Linux não há `clang`/`swiftc`/
`install_name_tool` para compilar/injetar).

## Limites honestos

- Papel exato de AE41/AE42 (write vs read/notify) **não confirmado** por
  decompilação do Dart AOT (métodos stripados); o patch assume a ordem
  AE40=serviço, AE41/AE42=características sob ele, e mapeia para
  FEE0/FEE1/FEE2 na mesma estrutura.
- O regex `(ZJ-|PG-911)` assume uso via `hasMatch` (sem `^`/`$` no
  padrão armazenado). Só o teste no device prova.
- O spoof MB05 faz o PG-9116 herdar a config do MB05; um ZJ-MB05 real
  deixa de casar essa uma string de comparação (o asset dele continua).
- A palavra antes de cada string no snapshot parece um hash em cache;
  a igualdade e o parse de Guid/RegExp no Dart são por bytes, então o
  impacto esperado é nulo — mas só o device prova.
