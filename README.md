# GeekGamer + iPEGA PG-9116

GeekGamer original (`com.geekwon.geekgamer` v1.0.71, Flutter) patchado para
reconhecer o **iPEGA PG-9116 Super Converter** como se fosse um equipamento
compatível da Geek (família `ZJ-*`).

## O que foi patchado (mínimo, só strings no Dart AOT)

Base: `Geekgamer.ipa` original da release `Zamp007/ios-re-agent` v1.0,
SHA-256 `fd796d0707f8252dbbfeb7cc2750ad0836b5425d9c89bc2cc7fd2537fd0e1068`.

Arquivo alterado: **só** `Payload/Runner.app/Frameworks/App.framework/App`
(binário Dart AOT). Todo o resto é byte-idêntico ao original — verificado
por diff por arquivo (só o App difere, mesmo tamanho, exatamente 18 bytes
diferentes). `Info.plist` não precisou mudar: o Geek **já tem**
`UIApplicationSupportsIndirectInputEvents = true` (MinOS 13.0, 36 chaves).

| # | Offset no App | Original | Patchado | Por quê |
|---|---|---|---|---|
| 1 | `0xe28860` | `0000ae40-0000-1000-8000-00805f9b34fb` | `0000fee0-0000-1000-8000-00805f9b34fb` | Serviço BLE do scan/descoberta: AE40 → FEE0 (Shooting) |
| 2 | `0xede9e0` | `0000ae41-...` | `0000fee1-...` | Característica AE41 → FEE1 |
| 3 | `0xcc4ba0` | `0000ae42-...` | `0000fee2-...` | Característica AE42 → FEE2 |
| 4 | `0xd022e0` | `ZJ-[A-Z0-9]+` | `(ZJ-|Shoot+)` | Filtro de nome: aceita `ZJ-*` **e** `ShootingPlus V3 i` |

Detalhes e evidência completa (offsets, segmentos, por que FEE1/FEE2 e não
FFC1/FFC2, por que o AE40 do Runner **não** foi patchado): ver
`patch.py` (docstring) e a seção 13 de `ANALISE_GEEK.md` no projeto
original.

## Por que isso deve funcionar

- O PG-9116, em modo iOS (Left Ctrl + 2), se apresenta como BLE HID e
  anuncia o serviço FEE0 com o nome `ShootingPlus V3 i` — o mesmo
  protocolo do ShootingPlus.
- O Geek filtra o scan por serviço (AE40) e por nome (`ZJ-...`). Com o
  patch, o scan passa a procurar FEE0 e o filtro de nome aceita
  `ShootingPlus...`, então o PG-9116 aparece na lista como compatível.
- O hardware em Direct Play entrega teclas + ponteiro como HID padrão;
  o app já trata `RawKeyboard`/`MouseRegion` e já tem a chave de
  `IndirectInputEvents` — nada disso precisou mudar.

## O que NÃO foi patchado (de propósito)

- `Payload/Runner.app/Runner` também contém `0000ae40-...` uma vez
  (`@0xa7800`, `__TEXT.__cstring`, junto do GeekOTASDK). É o serviço
  da OTA, não do scan — patchar quebraria a OTA dos `ZJ-*`. Intacto.
- Nomes individuais `ZJ-MB05`, `ZJ-GP05` etc.: detecção de tipo de
  dispositivo. Intactos — o PG-9116 conecta como tipo genérico.
- Lista de dispositivos do servidor (`api.gamewoot.com/deviceSupport/all`):
  serve configs/OTA, não o filtro BLE. Não patchada.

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

Saída verificada localmente: `Geekgamer-ipega.ipa`, 57 MB,
SHA-256 `a72a84e59b08f7725579f4f96a3303c473cee6f9130ffcbae99e6f939e490903`.
IPA sem assinatura — assinar com ESign (deixar "remover mobileprovision"
marcado, como nas outras entregas).

## Teste no device (o que decide se o patch funciona)

1. PG-9116 em modo iOS (Left Ctrl + 2), teclado/mouse USB ligados nele.
2. Abrir o Geek patchado → scan → o `ShootingPlus V3 i` (PG-9116) aparece
   na lista de dispositivos compatíveis e conecta.
3. Mouse move o ponteiro, teclas chegam e o mapping responde.

Se (2) falhar: próximo passo é trocar o regex para `ShootingPlus`
(também 12 chars, só PG-9116) ou, se o scan nem chega a listar,
investigar se o filtro é por `withServices` no plugin. Se conectar mas
o mapping não responder: trocar AE41/AE42 para FFC1/FFC2 (características
da família FFC0) e testar de novo. Se nada disso funcionar, a via é a
dylib helper no runner macOS (não implementada aqui — nesta VM Linux não
há `clang`/`swiftc`/`install_name_tool` para compilar/injetar).

## Limites honestos

- Papel exato de AE41/AE42 (write vs read/notify) **não confirmado** por
  decompilação do Dart AOT (métodos stripados); o patch assume a ordem
  AE40=serviço, AE41/AE42=características sob ele, e mapeia para
  FEE0/FEE1/FEE2 na mesma estrutura.
- O regex `(ZJ-|Shoot+)` assume uso via `hasMatch` (sem `^`/`$` no
  padrão armazenado). Só o teste no device prova.
- A palavra antes de cada string no snapshot parece um hash em cache;
  a igualdade e o parse de Guid/RegExp no Dart são por bytes, então o
  impacto esperado é nulo — mas só o device prova.
