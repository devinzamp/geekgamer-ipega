#!/bin/sh
# Compila GeekIpegaBridge.dylib para iOS arm64 no runner macOS.
# Uso: sh dylib/build-dylib.sh
# Saida: GeekIpegaBridge.dylib (no diretorio corrente)
set -eu
SDK=$(xcrun --sdk iphoneos --show-sdk-path)
xcrun --sdk iphoneos clang -arch arm64 \
  -mios-version-min=13.0 \
  -isysroot "$SDK" \
  -dynamiclib -fobjc-arc \
  -framework Foundation -framework UIKit -framework CoreBluetooth \
  -install_name @rpath/GeekIpegaBridge.dylib \
  -o GeekIpegaBridge.dylib \
  dylib/GeekIpegaBridge.m
echo "dylib compilada:"
file GeekIpegaBridge.dylib
otool -L GeekIpegaBridge.dylib
