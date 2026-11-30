
#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/sys/printk.h>

#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

#define TIMING_PIN 4

#define STACK_SIZE 4096
#define RX_PRIORITY 2

#define BASELINE_SAMPLES 8
#define STEP_THRESHOLD_MC 1000

// Suhu akhir referensi 40 C
#define FINAL_TEMP_MC 40000

static const struct device *uart_dev =
    DEVICE_DT_GET(DT_NODELABEL(uart2));

static const struct device *gpio_dev =
    DEVICE_DT_GET(DT_NODELABEL(gpio0));

// SHARED VARIABLE
typedef struct {

    unsigned int seq;
    unsigned int time_ms;
    int temp_mC;
    unsigned int period_ms;

} SensorData;

static SensorData sharedData;

K_MUTEX_DEFINE(data_mutex);

K_SEM_DEFINE(data_ready, 0, 1);
K_SEM_DEFINE(slot_free, 1, 1);

K_THREAD_STACK_DEFINE(rx_stack, STACK_SIZE);

static struct k_thread rx_thread;

// VARIABEL ANALISIS
static int previousTemp = 0;
static uint32_t previousTime = 0;
static uint32_t previousSeq = 0;

static bool previousValid = false;

static int64_t baselineSum = 0;
static int baselineCount = 0;

static int initialTemp = 0;
static int targetTemp = 0;

static uint32_t stepStart = 0;

static bool stepDetected = false;

static int tauMs = -1;
static int t10Ms = -1;
static int t90Ms = -1;

static void reset_analysis(void)
{
    previousValid = false;

    baselineSum = 0;
    baselineCount = 0;

    stepDetected = false;

    tauMs = -1;
    t10Ms = -1;
    t90Ms = -1;
}

// INTERPOLASI WAKTU CROSSING
static int crossing_time(
    int target,
    int temperature,
    uint32_t timestamp,
    int amplitude)
{
    if (!previousValid || !stepDetected) {
        return -1;
    }

    int delta = temperature - previousTemp;

    if (delta == 0) {
        return -1;
    }

    bool crossing;

    if (amplitude > 0) {

        crossing =
            previousTemp <= target &&
            temperature >= target;

    } else {

        crossing =
            previousTemp >= target &&
            temperature <= target;
    }

    if (!crossing) {
        return -1;
    }

    uint32_t dt = timestamp - previousTime;

    int64_t offset =
        (int64_t)(target - previousTemp)
        * dt / delta;

    uint32_t crossingTime =
        previousTime + (uint32_t)offset;

    return (int)(crossingTime - stepStart);
}

// PENERIMAAN DATA UART
static bool receive_packet(SensorData *data)
{
    static char buffer[80];

    static size_t index = 0;
    static bool overflow = false;

    unsigned char c;

    while (uart_poll_in(uart_dev, &c) == 0) {

        if (c == '\r') {
            continue;
        }

        if (c == '\n') {

            buffer[index] = '\0';

            int parsed = 0;
            char extra;

            if (!overflow) {

                parsed = sscanf(
                    buffer,
                    "S,%u,%u,%d,%u%c",
                    &data->seq,
                    &data->time_ms,
                    &data->temp_mC,
                    &data->period_ms,
                    &extra
                );
            }

            index = 0;
            overflow = false;

            if (parsed == 4 &&
                data->temp_mC >= -1 &&
                data->temp_mC <= 1023750 &&
                (data->period_ms == 250 ||
                 data->period_ms == 500)) {

                return true;
            }

        } else if (!overflow) {

            if (index < sizeof(buffer) - 1) {

                buffer[index++] = (char)c;

            } else {

                overflow = true;
            }
        }
    }

    return false;
}

// THREAD 1: UART RECEIVER
static void thread_receive(
    void *a, void *b, void *c)
{
    SensorData data;

    while (true) {

        if (receive_packet(&data)) {

            k_sem_take(&slot_free, K_FOREVER);

            k_mutex_lock(&data_mutex, K_FOREVER);

            sharedData = data;

            k_mutex_unlock(&data_mutex);

            k_sem_give(&data_ready);

        } else {

            k_sleep(K_MSEC(1));
        }
    }
}

// THREAD 2: PENGOLAHAN SUHU
static void process_temperature(SensorData data)
{
    uint32_t startCycle = k_cycle_get_32();

    uint32_t startMs = k_uptime_get_32();

    gpio_pin_set(gpio_dev, TIMING_PIN, 1);

    // Reset jika ESP32 pertama restart
    if (previousValid &&
        data.seq < previousSeq) {

        reset_analysis();
    }

    previousSeq = data.seq;

    if (data.temp_mC < 0) {

        reset_analysis();

        gpio_pin_set(gpio_dev, TIMING_PIN, 0);

        printk("ERROR,THERMOCOUPLE\n");

        return;
    }

    int temperature = data.temp_mC;

    int derivative = 0;

    // PERHITUNGAN dT/dt
    if (previousValid) {

        uint32_t dt =
            data.time_ms - previousTime;

        if (dt > 0) {

            derivative = (int)(
                ((int64_t)temperature -
                 previousTemp) * 1000 / dt
            );
        }
    }

    // PENENTUAN SUHU AWAL
    if (baselineCount < BASELINE_SAMPLES) {

        baselineSum += temperature;
        baselineCount++;

        initialTemp =
            (int)(baselineSum / baselineCount);

    } else {

        int amplitude =
            FINAL_TEMP_MC - initialTemp;

        // DETEKSI STEP
        if (!stepDetected && previousValid &&
            abs(amplitude) >= 2000) {

            int change =
                temperature - initialTemp;

            bool rising =
                amplitude > 0 &&
                change >= STEP_THRESHOLD_MC;

            bool falling =
                amplitude < 0 &&
                change <= -STEP_THRESHOLD_MC;

            if (rising || falling) {

                stepDetected = true;

                stepStart = previousTime;

                targetTemp =
                    initialTemp +
                    amplitude * 632 / 1000;
            }
        }

        // KONSTANTA WAKTU
        if (stepDetected && tauMs < 0) {

            tauMs = crossing_time(
                targetTemp,
                temperature,
                data.time_ms,
                amplitude
            );
        }

        // RISE TIME 10 PERSEN
        if (stepDetected && t10Ms < 0) {

            t10Ms = crossing_time(
                initialTemp + amplitude / 10,
                temperature,
                data.time_ms,
                amplitude
            );
        }

        // RISE TIME 90 PERSEN
        if (stepDetected && t90Ms < 0) {

            t90Ms = crossing_time(
                initialTemp + amplitude * 9 / 10,
                temperature,
                data.time_ms,
                amplitude
            );
        }
    }

    int riseTimeMs = -1;

    if (t10Ms >= 0 && t90Ms >= t10Ms) {

        riseTimeMs = t90Ms - t10Ms;
    }

    previousTemp = temperature;
    previousTime = data.time_ms;
    previousValid = true;

    gpio_pin_set(gpio_dev, TIMING_PIN, 0);

    uint32_t endCycle = k_cycle_get_32();

    uint32_t elapsedCycle =
        endCycle - startCycle;

    uint32_t durationUs =
        k_cyc_to_us_floor32(elapsedCycle);

    // OUTPUT DATA TERMAL
    printk(
        "DATA2,%u,%u,%d,%d,%d,%d,%u\n",
        data.seq,
        data.time_ms,
        temperature,
        derivative,
        tauMs,
        riseTimeMs,
        data.period_ms
    );

    // OUTPUT VIRTUAL OSCILLOSCOPE
    printk(
        "TRACE2,PROC,%u,%u,%u\n",
        data.seq,
        startMs,
        durationUs
    );
}

int main(void)
{
    if (!device_is_ready(uart_dev) ||
        !device_is_ready(gpio_dev)) {

        printk("ERROR: Device not ready\n");

        return -1;
    }

    if (gpio_pin_configure(
        gpio_dev,
        TIMING_PIN,
        GPIO_OUTPUT_INACTIVE) != 0) {

        printk("ERROR: GPIO configuration\n");

        return -1;
    }

    printk("ESP32 2 - Zephyr RTOS\n");
    printk("Thermal Response Analyzer\n");
    printk("Waiting for UART data...\n");

    k_thread_create(
        &rx_thread,
        rx_stack,
        K_THREAD_STACK_SIZEOF(rx_stack),
        thread_receive,
        NULL, NULL, NULL,
        RX_PRIORITY,
        0,
        K_NO_WAIT
    );

    // Main thread menjadi thread pengolahan
    while (true) {

        SensorData data;

        k_sem_take(&data_ready, K_FOREVER);

        k_mutex_lock(&data_mutex, K_FOREVER);

        data = sharedData;

        k_mutex_unlock(&data_mutex);

        k_sem_give(&slot_free);

        process_temperature(data);
    }

    return 0;
}
