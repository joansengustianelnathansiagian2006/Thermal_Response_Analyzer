
#include <Arduino.h>
#include <max6675.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/semphr.h>
#include <math.h>

// KONFIGURASI PIN
#define TC_SCK 18
#define TC_CS   5
#define TC_SO  19

#define UART_TX 17
#define UART_RX 16
#define TIMING_PIN 4

#define BAUD_RATE 115200

// KONFIGURASI SAMPLING
#define NORMAL_MS 500
#define FAST_MS 250
#define FAST_DURATION_MS 10000
#define CHANGE_THRESHOLD 0.75f

MAX6675 thermocouple(TC_SCK, TC_CS, TC_SO);

// SHARED VARIABLE
struct SensorData {
  uint32_t seq;
  uint32_t time_ms;
  int32_t temp_mC;
  uint32_t period_ms;
  int64_t start_us;
  int64_t end_us;
};

SensorData sharedData;

SemaphoreHandle_t dataMutex;
SemaphoreHandle_t dataReady;
SemaphoreHandle_t slotFree;

// VARIABEL AKUISISI
uint32_t sequence = 0;
uint32_t lastChange = 0;

bool fastMode = false;
float previousTemp = NAN;

// TASK 1: AKUISISI SUHU
void TaskAcquisition(void *parameter) {

  while (true) {

    xSemaphoreTake(slotFree, portMAX_DELAY);

    TickType_t release = xTaskGetTickCount();

    SensorData data;

    data.seq = sequence++;
    data.start_us = esp_timer_get_time();

    digitalWrite(TIMING_PIN, HIGH);

    float temperature = thermocouple.readCelsius();

    uint32_t now = millis();

    if (isfinite(temperature)) {

      if (isfinite(previousTemp)) {

        if (fabsf(temperature - previousTemp)
            >= CHANGE_THRESHOLD) {

          fastMode = true;
          lastChange = now;
        }
      }

      previousTemp = temperature;

      data.temp_mC =
        (int32_t)lroundf(temperature * 1000.0f);

    } else {

      data.temp_mC = -1;
      previousTemp = NAN;
    }

    if (fastMode &&
        (now - lastChange >= FAST_DURATION_MS)) {

      fastMode = false;
    }

    data.time_ms = now;

    data.period_ms =
      fastMode ? FAST_MS : NORMAL_MS;

    digitalWrite(TIMING_PIN, LOW);

    data.end_us = esp_timer_get_time();

    // Simpan shared variable
    xSemaphoreTake(dataMutex, portMAX_DELAY);

    sharedData = data;

    xSemaphoreGive(dataMutex);

    // Notifikasi task komunikasi
    xSemaphoreGive(dataReady);

    // Periodic scheduling
    TickType_t period =
      pdMS_TO_TICKS(data.period_ms);

    if ((xTaskGetTickCount() - release) >= period) {

      // Hindari catch-up sampling
      vTaskDelay(period);

    } else {

      vTaskDelayUntil(&release, period);
    }
  }
}

// TASK 2: KOMUNIKASI
void TaskCommunication(void *parameter) {

  SensorData data;

  while (true) {

    xSemaphoreTake(dataReady, portMAX_DELAY);

    xSemaphoreTake(dataMutex, portMAX_DELAY);

    data = sharedData;

    xSemaphoreGive(dataMutex);
    xSemaphoreGive(slotFree);

    int64_t txStart = esp_timer_get_time();

    // Pengiriman paket ke ESP32 #2
    Serial2.printf(
      "S,%lu,%lu,%ld,%lu\n",
      (unsigned long)data.seq,
      (unsigned long)data.time_ms,
      (long)data.temp_mC,
      (unsigned long)data.period_ms
    );

    Serial2.flush();

    int64_t txEnd = esp_timer_get_time();

    // Data timing untuk virtual oscilloscope
    Serial.printf(
      "TRACE,1,ACQ,%lu,%lld,%lld\n",
      (unsigned long)data.seq,
      (long long)data.start_us,
      (long long)data.end_us
    );

    Serial.printf(
      "TRACE,1,TX,%lu,%lld,%lld\n",
      (unsigned long)data.seq,
      (long long)txStart,
      (long long)txEnd
    );

    // Data sensor untuk GUI
    Serial.printf(
      "DATA1,%lu,%lu,%ld,%lu\n",
      (unsigned long)data.seq,
      (unsigned long)data.time_ms,
      (long)data.temp_mC,
      (unsigned long)data.period_ms
    );
  }
}

void setup() {

  Serial.begin(BAUD_RATE);

  Serial2.begin(
    BAUD_RATE,
    SERIAL_8N1,
    UART_RX,
    UART_TX
  );

  pinMode(TIMING_PIN, OUTPUT);
  digitalWrite(TIMING_PIN, LOW);

  Serial.println("ESP32 1 - FreeRTOS");
  Serial.println("Initializing system...");

  // Tunggu konversi pertama MAX6675
  delay(500);

  dataMutex = xSemaphoreCreateMutex();
  dataReady = xSemaphoreCreateBinary();
  slotFree = xSemaphoreCreateBinary();

  if (!dataMutex || !dataReady || !slotFree) {

    Serial.println("ERROR: Semaphore creation");

    while (true) {
      delay(1000);
    }
  }

  xSemaphoreGive(slotFree);

  BaseType_t task1 = xTaskCreatePinnedToCore(
    TaskAcquisition,
    "Acquisition",
    4096,
    NULL,
    3,
    NULL,
    1
  );

  BaseType_t task2 = xTaskCreatePinnedToCore(
    TaskCommunication,
    "Communication",
    4096,
    NULL,
    2,
    NULL,
    0
  );

  if (task1 != pdPASS || task2 != pdPASS) {

    Serial.println("ERROR: Task creation");

    while (true) {
      delay(1000);
    }
  }

  Serial.println("FreeRTOS ready");
}

void loop() {
  vTaskDelay(pdMS_TO_TICKS(1000));
}
