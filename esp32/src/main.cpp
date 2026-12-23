// ZwiftFan: switches 3 relays (one per tap of a fan winding) from BLE commands.
//
// Commands (single byte, ASCII '0'..'3' or raw 0x00..0x03):
//   0 = all relays open (fan off), 1/2/3 = relay 1/2/3 closed (low .. high speed).
// Only one relay is ever closed. Anything else is ignored.
// Failsafe: all relays open on BLE disconnect and after COMMAND_TIMEOUT_MS without a command.

#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>

#include "config.h"

static const int NUM_RELAYS = 3;

// Written by BLE callbacks (other task), consumed in loop().
static volatile int8_t g_incoming = -1;       // last valid command not yet processed, -1 = none
static volatile bool g_disconnected = false;  // client dropped: fan off and re-advertise

static BLECharacteristic *g_char = nullptr;

// State owned by loop().
static int g_want = 0;               // requested level 0..3
static int g_closed = 0;             // relay currently closed: 0 = none, 1..3
static uint32_t g_openedAt = 0;      // when the last relay was opened (or boot)
static uint32_t g_lastCmdAt = 0;     // when the last valid command arrived

static void relayWrite(int index, bool on) {
  digitalWrite(RELAY_PINS[index], (on == RELAY_ACTIVE_LOW) ? LOW : HIGH);
}

static void publishLevel() {
  uint8_t level = (uint8_t)g_closed;
  g_char->setValue(&level, 1);
}

// Returns the level for a command byte, or -1 if it is not a valid command.
static int8_t parseCommand(uint8_t b) {
  if (b >= '0' && b <= '3') return (int8_t)(b - '0');
  if (b <= 3) return (int8_t)b;
  return -1;
}

class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { Serial.println("BLE client connected"); }
  void onDisconnect(BLEServer *) override {
    Serial.println("BLE client disconnected");
    g_disconnected = true;
  }
};

class CommandCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *c) override {
    std::string v = c->getValue();
    if (v.size() != 1) {
      Serial.printf("ignored write of %u bytes\n", (unsigned)v.size());
      return;
    }
    int8_t level = parseCommand((uint8_t)v[0]);
    if (level < 0) {
      Serial.printf("ignored value 0x%02X\n", (uint8_t)v[0]);
      return;
    }
    g_incoming = level;
  }
};

void setup() {
  Serial.begin(115200);

  // Relays: drive the "off" level first, then enable the outputs (no glitch at boot).
  for (int i = 0; i < NUM_RELAYS; i++) {
    relayWrite(i, false);
    pinMode(RELAY_PINS[i], OUTPUT);
    relayWrite(i, false);
  }
  g_openedAt = millis();
  g_lastCmdAt = millis();

  BLEDevice::init(BLE_DEVICE_NAME);
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());
  BLEService *service = server->createService(BLE_SERVICE_UUID);
  g_char = service->createCharacteristic(
      BLE_CHARACTERISTIC_UUID,
      BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR |
          BLECharacteristic::PROPERTY_READ);
  g_char->setCallbacks(new CommandCallbacks());
  publishLevel();
  service->start();

  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
  Serial.println("ZwiftFan ready, advertising");
}

void loop() {
  uint32_t now = millis();

  if (g_disconnected) {
    g_disconnected = false;
    g_want = 0;
    g_incoming = -1;
    BLEDevice::startAdvertising();
  }

  int8_t cmd = g_incoming;
  if (cmd >= 0) {
    g_incoming = -1;
    g_want = cmd;
    g_lastCmdAt = now;
  }

  // Failsafe: commands stopped arriving.
  if (g_want != 0 && now - g_lastCmdAt > COMMAND_TIMEOUT_MS) {
    Serial.println("command timeout: fan off");
    g_want = 0;
  }

  // Break-before-make switching.
  if (g_closed != 0 && g_closed != g_want) {
    relayWrite(g_closed - 1, false);
    g_closed = 0;
    g_openedAt = now;
    publishLevel();
    Serial.println("relays open");
  }
  if (g_closed == 0 && g_want != 0 && now - g_openedAt >= SWITCH_GAP_MS) {
    relayWrite(g_want - 1, true);
    g_closed = g_want;
    publishLevel();
    Serial.printf("relay %d closed\n", g_closed);
  }

  delay(5);
}
