// GeekIpegaBridge.dylib — helper injetado no GeekGamer patchado.
//
// O que faz, tudo em runtime (sem tocar no Dart AOT nem na UI do app):
//   1. Popup "modificado" na abertura do app, some sozinho em 5s.
//   2. Forca o scan BLE a varrer TODOS os perifericos (ignora o filtro
//      de servico que o Geek passa), para o PG-9116 aparecer no scan.
//   3. Apresenta o servico proprietario 91990001 do PG-9116 como se
//      fosse o servico 1812 (HID) que o Geek (patch v4) procura —
//      assim a descoberta pos-conexao encontra as caracteristicas
//      91990002 (Write) / 91990003 (Notify) sob o servico esperado.
//   4. Loga no Console ([GeekIpega]) cada periferico descoberto e cada
//      servico descoberto, para diagnosticar no device.
//
// Evidencia (nRF Connect do Gabriel, 2026-12-05): o PG-9116 anuncia SO
// o HID 1812; os servicos proprietarios sao 91990001 (02 Write, 03
// Notify, 04 Write) e 93990001. FEE0/FFC0 nao existem neste modo.
//
// Compilar (runner macOS, Xcode): ver dylib/build-dylib.sh.
// Injetar: insert_dylib --inplace @rpath/GeekIpegaBridge.dylib Runner.
// A IPA sai sem assinatura; o ESign assina app + dylib juntos.

#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <CoreBluetooth/CoreBluetooth.h>
#import <objc/runtime.h>

#define GEEK_TAG @"[GeekIpega]"

// ---------- Popup "modificado" (some sozinho em 5s) ----------

static int gPopupTries = 0;

static void GeekShowModifiedPopup(void) {
    dispatch_async(dispatch_get_main_queue(), ^{
        UIWindow *window = nil;
        for (UIScene *scene in [UIApplication sharedApplication].connectedScenes) {
            if ([scene isKindOfClass:[UIWindowScene class]]) {
                for (UIWindow *w in ((UIWindowScene *)scene).windows) {
                    if (w.isKeyWindow) { window = w; break; }
                }
            }
            if (window) break;
        }
        if (!window) window = [UIApplication sharedApplication].keyWindow;
        UIViewController *root = window.rootViewController;
        if (!root) {
            if (gPopupTries++ < 15) {
                dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(1 * NSEC_PER_SEC)),
                               dispatch_get_main_queue(), ^{ GeekShowModifiedPopup(); });
            }
            return;
        }
        while (root.presentedViewController) root = root.presentedViewController;
        UIAlertController *alert = [UIAlertController
            alertControllerWithTitle:@"modificado"
            message:@"GeekGamer + iPEGA PG-9116 — build modificado"
            preferredStyle:UIAlertControllerStyleAlert];
        [root presentViewController:alert animated:YES completion:nil];
        NSLog(@"%@ popup modificado apresentado", GEEK_TAG);
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(5 * NSEC_PER_SEC)),
                       dispatch_get_main_queue(), ^{
            [alert dismissViewControllerAnimated:YES completion:nil];
            NSLog(@"%@ popup modificado dispensado apos 5s", GEEK_TAG);
        });
    });
}

// ---------- Swizzle helper ----------

static void GeekSwizzle(Class cls, SEL originalSEL, SEL swizzledSEL) {
    Method original = class_getInstanceMethod(cls, originalSEL);
    Method swizzled = class_getInstanceMethod(cls, swizzledSEL);
    if (!original || !swizzled) {
        NSLog(@"%@ swizzle falhou: %@ %@", GEEK_TAG, cls, NSStringFromSelector(originalSEL));
        return;
    }
    BOOL added = class_addMethod(cls, originalSEL, method_getImplementation(swizzled),
                                 method_getTypeEncoding(swizzled));
    if (added) {
        class_replaceMethod(cls, swizzledSEL, method_getImplementation(original),
                            method_getTypeEncoding(original));
    } else {
        method_exchangeImplementations(original, swizzled);
    }
}

// ---------- 1. Scan BLE sem filtro de servico ----------

@interface CBCentralManager (GeekIpega)
- (void)geek_scanForPeripheralsWithServices:(NSArray<CBUUID *> *)serviceUUIDs
                                    options:(NSDictionary<NSString *, id> *)options;
@end

@implementation CBCentralManager (GeekIpega)
- (void)geek_scanForPeripheralsWithServices:(NSArray<CBUUID *> *)serviceUUIDs
                                    options:(NSDictionary<NSString *, id> *)options {
    NSLog(@"%@ scan forcado: services %@ -> nil (varrer todos)", GEEK_TAG, serviceUUIDs);
    [self geek_scanForPeripheralsWithServices:nil options:options];
}
@end

// ---------- 2. Servico 91990001 apresentado como 1812 ----------

@interface CBService (GeekIpega)
- (CBUUID *)geek_serviceUUID;
@end

@implementation CBService (GeekIpega)
- (CBUUID *)geek_serviceUUID {
    CBUUID *orig = [self geek_serviceUUID];
    if ([[orig.UUIDString lowercaseString]
            isEqualToString:@"91990001-1111-6666-8888-0123456789ab"]) {
        NSLog(@"%@ servico 91990001 apresentado como 1812", GEEK_TAG);
        return [CBUUID UUIDWithString:@"00001812-0000-1000-8000-00805F9B34FB"];
    }
    return orig;
}
@end

// ---------- 3. Log do plugin FlutterBluePlus (diagnostico) ----------

@interface NSObject (GeekIpegaPluginLog)
- (void)geek_centralManager:(CBCentralManager *)central
      didDiscoverPeripheral:(CBPeripheral *)peripheral
          advertisementData:(NSDictionary<NSString *, id> *)advertisementData
                       RSSI:(NSNumber *)RSSI;
- (void)geek_peripheral:(CBPeripheral *)peripheral
    didDiscoverServices:(NSError *)error;
@end

@implementation NSObject (GeekIpegaPluginLog)
- (void)geek_centralManager:(CBCentralManager *)central
      didDiscoverPeripheral:(CBPeripheral *)peripheral
          advertisementData:(NSDictionary<NSString *, id> *)advertisementData
                       RSSI:(NSNumber *)RSSI {
    NSLog(@"%@ descoberto: %@ adv=%@", GEEK_TAG, peripheral.name, advertisementData);
    [self geek_centralManager:central
        didDiscoverPeripheral:peripheral
            advertisementData:advertisementData
                         RSSI:RSSI];
}
- (void)geek_peripheral:(CBPeripheral *)peripheral
    didDiscoverServices:(NSError *)error {
    NSLog(@"%@ servicos de %@: %@", GEEK_TAG, peripheral.name, peripheral.services);
    [self geek_peripheral:peripheral didDiscoverServices:error];
}
@end

// ---------- Init (constructor da dylib) ----------

__attribute__((constructor))
static void GeekIpegaInit(void) {
    NSLog(@"%@ bridge carregada", GEEK_TAG);
    GeekSwizzle([CBCentralManager class],
                @selector(scanForPeripheralsWithServices:options:),
                @selector(geek_scanForPeripheralsWithServices:options:));
    GeekSwizzle([CBService class],
                @selector(UUID),
                @selector(geek_serviceUUID));
    Class plugin = NSClassFromString(@"FlutterBluePlusPlugin");
    if (plugin) {
        GeekSwizzle(plugin,
                    @selector(centralManager:didDiscoverPeripheral:advertisementData:RSSI:),
                    @selector(geek_centralManager:didDiscoverPeripheral:advertisementData:RSSI:));
        GeekSwizzle(plugin,
                    @selector(peripheral:didDiscoverServices:),
                    @selector(geek_peripheral:didDiscoverServices:));
        NSLog(@"%@ plugin FlutterBluePlus encontrado, log ativado", GEEK_TAG);
    } else {
        NSLog(@"%@ plugin FlutterBluePlus NAO encontrado (log de scan off)", GEEK_TAG);
    }
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(1 * NSEC_PER_SEC)),
                   dispatch_get_main_queue(), ^{ GeekShowModifiedPopup(); });
}
