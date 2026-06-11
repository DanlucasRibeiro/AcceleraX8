/**
 * R200 RFID demonstration
 * Copyright (c) 2023 Alastair Aitchison, Playful Technology
 */

// INCLUDES
#define LED_VERDE 25
#define LED_AMARELO 27
#define LED_VERMELHO 26

bool corridaIniciada = false;

String comando = "";

#include "R200.h"

// GLOBALS
unsigned long lastResetTime = 0;
R200 rfid;

void setup() {

  pinMode(LED_VERDE, OUTPUT);
  pinMode(LED_AMARELO, OUTPUT);
  pinMode(LED_VERMELHO, OUTPUT);
  // Intitialise Serial connection (for debugging)
  Serial.begin(115200);

  Serial.println(__FILE__ __DATE__);

  rfid.begin(&Serial2, 115200, 16, 17);

  // Get info
  rfid.dumpModuleInfo();
}

void loop() {
  if (corridaIniciada) {

    rfid.loop();

    // Periodically re-send the read command
    if (millis() - lastResetTime > 1) {
      //  digitalWrite(LED_BUILTIN, HIGH);
      rfid.poll();
      //rfid.dumpUIDToSerial();
      //rfid.getModuleInfo();
      //  digitalWrite(LED_BUILTIN, LOW);
      lastResetTime = millis();
    }
  }

  if (Serial.available()) {

    comando = Serial.readStringUntil('\n');
    comando.trim();

    if (comando.equalsIgnoreCase("iniciar")) {
      Serial.println("Semaforo iniciado.");
      executarSemaforo();
    }
  }
}

void executarSemaforo() {

  // vermelho
  digitalWrite(LED_VERDE, HIGH);
  digitalWrite(LED_AMARELO, LOW);
  digitalWrite(LED_VERMELHO, LOW);
  delay(2000);

  // Amarelo
  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_AMARELO, HIGH);
  digitalWrite(LED_VERMELHO, LOW);
  delay(2000);

  // verde
  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_AMARELO, LOW);
  digitalWrite(LED_VERMELHO, HIGH);
  delay(1500);
  corridaIniciada = true;
}

void apagarTodos() {
  digitalWrite(LED_VERDE, LOW);
  digitalWrite(LED_AMARELO, LOW);
  digitalWrite(LED_VERMELHO, LOW);
}