#!/usr/bin/env python3
"""Patch GeekGamer original so it recognises the iPEGA PG-9116 Super Converter
as if it were one of Geek's own (ZJ-*) devices.

Base: Geekgamer.ipa (com.geekwon.geekgamer v1.0.71, Flutter, SDK iphoneos26.5,
MinOS 13.0), SHA-256 fd796d0707f8252dbbfeb7cc2750ad0836b5425d9c89bc2cc7fd2537fd0e1068.
Target device: iPEGA PG-9116 Super Converter -- BLE HID, advertises as
"ShootingPlus V3 i" (iOS mode: Left Ctrl + 2), services FEE0/FFC0
(ShootingPlus protocol), NOT Geek's AE40 / ZJ-* names.

Where the filter lives (REA/strings evidence, see ANALISE_GEEK.md + section 13):
  * Dart AOT binary: Payload/Runner.app/Frameworks/App.framework/App
    (18.451.584 bytes, SHA-256 f9de2502793c8d381a93e0c85d66a14cf12891caf913e98ff913aeca3eb80449)
  * BLE service/characteristic GUIDs, one occurrence each, in __TEXT.__const:
        0000ae40-... @ 0xe28860  (service)
        0000ae41-... @ 0xede9e0  (characteristic)
        0000ae42-... @ 0xcc4ba0  (characteristic)
    Full form: 0000aeXX-0000-1000-8000-00805f9b34fb (standard Bluetooth SIG base
    UUID -- the SAME base the Shooting FEE0 family uses:
    0000FEE0/FEE1/FEE2-0000-1000-8000-00805F9B34FB). The FFC0 family
    (F000FFC0-0451-4000-B000-...) uses a TI base instead and is NOT used here.
  * Device-name filter, one occurrence, in __TEXT.__const:
        ZJ-[A-Z0-9]+ @ 0xd022e0  (12 chars, Dart RegExp used to match
    scan-result device names; ZJ-MB05, ZJ-GP05, ZJ-MB06/07, ZJ-AB05...).
  * Server-side supported-device list (https://api.gamewoot.com/deviceSupport/all,
    DeviceSupportModel) is NOT patched -- it serves configs/OTA, not the BLE
    scan filter. The PG-9116 will therefore connect as a generic/unknown
    device type; mapping/HID still works through the BLE path below.

Patches v4 -- ALL same-length, in App.framework/App ONLY:
  1. 0000ae40-... -> 00001812-...   (scan: AE40 -> HID 1812, o servico
     ANUNCIADO pelo PG-9116; e o que o scan filtra)
  2. 0000ae41-... -> 91990002-1111-6666-8888-0123456789ab (Write)
  3. 0000ae42-... -> 91990003-1111-6666-8888-0123456789ab (Notify)
     Servico proprietario real do PG-9116: 91990001-... (caracteristicas
     91990002 Write, 91990003 Notify, 91990004 Write). O 93990001-... e
     o segundo servico proprietario. FEE0/FEE1/FEE2 (v1/v2) e FFC0
     (v3) NAO sao anunciados nem expostos por este PG-9116 neste modo.
  4. ZJ-[A-Z0-9]+ -> (ZJ-|Shoot+)   (12 chars, same length) [PATCH v1]
     RegExp alternation: matches names containing "ZJ-" (Geek hardware keeps
     working) OR "Shoot" ("ShootingPlus V3 i" contains it). Assumes the
     pattern is used via hasMatch (unanchored, the idiomatic Dart use for a
     pattern stored without ^/$). If the device test shows the PG-9116 still
     not listed, the next iteration is the pattern "ShootingPlus" (also
     12 chars, PG-9116 only) or investigating the scan filter further.

PATCH v4 (2026-12-05 23:12 -03, nRF Connect do Gabriel — DECISIVO):
  O vídeo do nRF Connect mostra o PG-9116 (neste modo) de verdade:
  - Nome: PG-9116, Connectable: Yes, Device Type: nRF5DFU, DFU: Yes
  - ÚNICO serviço anunciado (ADVERTISED SERVICE): Human Interface
    Device (1812). NENHUM FEE0, FFC0, AE40 ou 9199 no advertisement.
  - Serviços descobertos após conectar: Generic Access (1800),
    Generic Attribute (1801), Device Information (180A, Manufacturer
    "SWSemiconductor", Firmware 1.00.00), Legacy DFU Service
    (00001530-1212-EFDE-1523-785FEABCD123), e DOIS serviços
    proprietários:
      91990001-1111-6666-8888-0123456789AB: 91990002 (Write, Write
        Without Response), 91990003 (Notify), 91990004 (Write)
      93990001-1111-6666-8888-0123456789AB: 93990002 (Write, Write
        Without Response), 93990003 (Notify), 93990004 (Write)
  Conclusão: v1/v2 (FEE0) e v3 (FFC0) NUNCA poderiam listar o PG-9116,
  porque o scan do Geek filtra por serviço anunciado — e o único
  serviço anunciado é o HID 1812. O protocolo proprietário dele é o
  9199 (o 9399 é o segundo serviço, provavelmente do outro canal).
  A v4 patcha assim (todos 36 chars, mesmo tamanho):
  1. AE40 -> 00001812-0000-1000-8000-00805f9b34fb (o serviço ANUNCIADO,
     para o scan encontrar o PG-9116)
  2. AE41 -> 91990002-1111-6666-8888-0123456789ab (Write — comando)
  3. AE42 -> 91990003-1111-6666-8888-0123456789ab (Notify — entrada)
  Regex (ZJ-|PG-911) e spoof MB05 (ZJ-MB05 -> PG-9116) mantidos.
  Risco aberto: o Geek usa a MESMA string AE40 para o filtro de scan
  e para a descoberta de serviço após conectar. Com AE40=1812, o scan
  acha o aparelho, mas a descoberta pós-conexão pode procurar as
  características 91990002/91990003 DENTRO do serviço 1812 (onde elas
  não estão — estão sob o 9199). Se o Geek busca características por
  UUID em TODOS os serviços (os nomes geekReadCandidateUUID /
  geekWriteCandidateUUID sugerem busca por candidatos), funciona. Se
  listar mas não conectar, esse é o próximo diagnóstico — e a via é
  a dylib no runner macOS interceptando a descoberta.
  Gabriel's video: iOS Control Center shows Bluetooth "PG-9116" and the
  Geek "Adicionar dispositivo" scan finds nothing. The PG-9116 in the mode
  he used advertises/connects as "PG-9116" -- NOT "ShootingPlus V3 i" --
  so v1's regex "(ZJ-|Shoot+)" never matched it. The Geek's own hardware
  in his photo is the Gamwing Qi Bing AX360M (Geekgamer 5.0, Shenzhen
  Yirunzhida) -- a newer model that is NOT in the local binary at all
  (no "AX360"/"QiBing" string in App); its config comes from the server
  deviceSupport list. The local converter model that matches the PG-9116's
  function (mouse/keyboard converter) is ZJ-MB05, so v2 spoofs PG-9116
  AS a ZJ-MB05:
  4b. Regex @ 0xd022e0: "ZJ-[A-Z0-9]+" -> "(ZJ-|PG-911)" (12 chars)
      Matches "ZJ-" (Geek hardware keeps working) OR "PG-911" (substring
      of "PG-9116", the iPEGA's real BLE/classic name, as iOS shows it).
      "(ZJ-|PG-9116)" would be 13 chars -- one too many -- so the
      12-char form matches the "PG-911" prefix instead.
  5.  Model name @ 0xda8c00: "ZJ-MB05" -> "PG-9116" (7 chars, same length)
      The standalone Dart string at 0xda8c00 is the model-name comparison
      (get:_isMB05 etc.); a device named "PG-9116" is now identified as
      an MB05 and gets the MB05 config/mapping. The SECOND "ZJ-MB05"
      occurrence (@ 0xf120d2, inside "assets/images/roc/ZJ-MB05.svg") is
      an asset path and is DELIBERATELY NOT patched -- the MB05 icon
      asset keeps its name. Trade-off: a real ZJ-MB05 no longer matches
      this one comparison string (its asset still loads); the PG-9116
      takes the MB05 slot in this build.
  FEE0/FEE1/FEE2 patches (1-3) are kept: the PG-9116's Shooting protocol
  services are FEE0/FEE1/FEE2. If v2 still does not list the device,
  the next fallback is the FFC0 family (f000ffc0-0451-4000-b000-...,
  36 chars, same length as the AE40 string) and/or checking whether
  the PG-9116 was already paired/connected to iOS as classic HID
  (Control Center showed it connected) -- a paired HID device may stop
  advertising BLE, so the Geek scan never sees it. Device-test
  procedure for v2: Settings > Bluetooth > forget "PG-9116", put the
  PG-9116 in iOS mode (Left Ctrl + 2) with the LED blinking (pairing),
  then tap "Pesquisar dispositivos" in the Geek.

  NOT patched, deliberately:
  * Payload/Runner.app/Runner also contains "0000ae40-..." once (@0xa7800,
    __TEXT.__cstring, next to "didDiscoverWriteCharacteristic" and the
    GeekOTASDK/OTAViewController.swift strings). That copy belongs to the
    Geek OTA SDK, not to the Dart scan filter -- patching it would break OTA
    for ZJ-* devices. Leave it.
  * Info.plist: Geek ALREADY has UIApplicationSupportsIndirectInputEvents=true
    (MinOS 13.0, 36 keys, no SceneManifest). No plist change is needed.
  * Individual ZJ-* device names (ZJ-MB05 etc.): device-type detection only;
    patching them would break MB05/GP05 identification. Leave them.

Dart AOT string safety: all four patched strings sit in __TEXT.__const
(rodata, not code), with the same byte length before and after, so the
Dart string object headers (length field) and the file size are unchanged.
Residual risk (documented, device test decides): the word before each
string looks like a cached hash; Dart equality/Guid-parsing/RegExp are
byte-based, so a stale hash is expected to be harmless, but only the
device test proves the patched binary behaves.

Repack rules (ESign lessons from Ultima Zona v2.2 / ShootingPlus):
  - Payload/Runner.app/ at the top of the zip (a valid IPA needs it).
  - Info.plist (original bytes, already XML) as the 3rd entry
    (Payload/, Payload/Runner.app/, Payload/Runner.app/Info.plist).
  - ZIP_STORED (same as the original), all other entries in original order,
    with original ZipInfo (timestamps / attributes) preserved.
  - Only Payload/Runner.app/Frameworks/App.framework/App differs in
    content; every other file is byte-identical to the original.

Usage:
  python3 patch.py --input Geekgamer.ipa --output Geekgamer-ipega.ipa \\
      [--expected-sha256 fd796d0707f8252dbbfeb7cc2750ad0836b5425d9c89bc2cc7fd2537fd0e1068]
"""
import argparse
import hashlib
import sys
import zipfile

APP_PATH = "Payload/Runner.app/Frameworks/App.framework/App"
PLIST_PATH = "Payload/Runner.app/Info.plist"

# (file offset, original bytes, replacement bytes) -- all same length.
# Unique strings (exactly 1 occurrence each in App).
PATCHES = [
    (0xE28860, b"0000ae40-0000-1000-8000-00805f9b34fb",
     b"00001812-0000-1000-8000-00805f9b34fb"),
    (0xEDE9E0, b"0000ae41-0000-1000-8000-00805f9b34fb",
     b"91990002-1111-6666-8888-0123456789ab"),
    (0xCC4BA0, b"0000ae42-0000-1000-8000-00805f9b34fb",
     b"91990003-1111-6666-8888-0123456789ab"),
    (0xD022E0, b"ZJ-[A-Z0-9]+",
     b"(ZJ-|PG-911)"),
]

# Offset-only patch: "ZJ-MB05" occurs twice in App (model name @ 0xda8c00
# and asset path "assets/images/roc/ZJ-MB05.svg" @ 0xf120d2). Only the
# model-name occurrence is patched; the asset path must stay intact.
MODEL_PATCH = (0xDA8C00, b"ZJ-MB05", b"PG-9116")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def patch_app(data):
    if data[:4] != b"\xcf\xfa\xed\xfe":
        raise SystemExit("ERRO: App nao e Mach-O arm64 (magic inesperado)")
    original_size = len(data)
    patched = bytearray(data)
    for offset, old, new in PATCHES:
        assert len(old) == len(new), (old, new)
        if patched[offset:offset + len(old)] != old:
            raise SystemExit(
                f"ERRO: bytes originais nao conferem em {hex(offset)}: "
                f"esperado {old!r}, encontrado {bytes(patched[offset:offset + len(old)])!r}")
        if data.count(old) != 1:
            raise SystemExit(
                f"ERRO: {old!r} ocorre {data.count(old)} vezes no App "
                f"(esperado exatamente 1)")
        if data.count(new) != 0:
            raise SystemExit(
                f"ERRO: {new!r} ja existe no App antes do patch")
        patched[offset:offset + len(new)] = new
        print(f"  patch {hex(offset)}: {old.decode()} -> {new.decode()}")
    # Model spoof: offset-only (see MODEL_PATCH comment above).
    moff, mold, mnew = MODEL_PATCH
    assert len(mold) == len(mnew), (mold, mnew)
    if patched[moff:moff + len(mold)] != mold:
        raise SystemExit(
            f"ERRO: bytes originais nao conferem em {hex(moff)}: "
            f"esperado {mold!r}, encontrado {bytes(patched[moff:moff + len(mold)])!r}")
    patched[moff:moff + len(mnew)] = mnew
    print(f"  patch {hex(moff)}: {mold.decode()} -> {mnew.decode()} (modelo MB05)")
    assert len(patched) == original_size, "tamanho do App mudou!"
    # Verify after: unique originals gone, replacements present exactly once.
    for _, old, new in PATCHES:
        if bytes(patched).count(old) != 0:
            raise SystemExit(f"ERRO: {old!r} ainda presente apos o patch")
        if bytes(patched).count(new) != 1:
            raise SystemExit(
                f"ERRO: {new!r} ocorre {bytes(patched).count(new)} vezes apos o patch")
    # Model spoof (offset-only): bytes at the model-name offset are the new
    # name, and the MB05 asset path is untouched.
    moff, mold, mnew = MODEL_PATCH
    if bytes(patched)[moff:moff + len(mnew)] != mnew:
        raise SystemExit(f"ERRO: modelo em {hex(moff)} nao patchado")
    if b"assets/images/roc/ZJ-MB05.svg" not in bytes(patched):
        raise SystemExit("ERRO: asset ZJ-MB05.svg foi alterado (nao devia)")
    if bytes(patched).count(b"PG-9116") != 1:
        raise SystemExit(
            f"ERRO: PG-9116 ocorre {bytes(patched).count(b'PG-9116')} vezes "
            f"(esperado 1: modelo MB05; o regex casa o prefixo PG-911)")
    return bytes(patched)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--expected-sha256", default=None)
    args = ap.parse_args()

    if args.expected_sha256:
        got = sha256_file(args.input)
        if got.lower() != args.expected_sha256.lower():
            print(f"ERRO: SHA-256 da IPA original nao confere: {got} != {args.expected_sha256}",
                  file=sys.stderr)
            return 2
        print(f"SHA-256 original OK: {got}")

    with zipfile.ZipFile(args.input) as zin:
        infos = zin.infolist()
        names = [i.filename for i in infos]
        for required in (APP_PATH, PLIST_PATH):
            if required not in names:
                print(f"ERRO: {required} nao encontrado na IPA", file=sys.stderr)
                return 2
        contents = {i.filename: zin.read(i.filename) for i in infos}

    print("Aplicando patches em App.framework/App:")
    new_app = patch_app(contents[APP_PATH])
    contents[APP_PATH] = new_app
    print(f"App patchado: {len(new_app)} bytes (tamanho inalterado)")

    # Ordered entries: dirs, Info.plist 3rd, then everything else in original order.
    first = ["Payload/", "Payload/Runner.app/", PLIST_PATH]
    ordered = [n for n in first if n in names]
    ordered += [n for n in names if n not in first]
    by_name = {i.filename: i for i in infos}

    with zipfile.ZipFile(args.output, "w", compression=zipfile.ZIP_STORED) as zout:
        for name in ordered:
            info = by_name[name]
            zout.writestr(info, contents[name])

    print(f"IPA escrita: {args.output}")
    print(f"SHA-256: {sha256_file(args.output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
