# Kontrak GUI berdasarkan firmware aktual

Audit 30 November 2026: seluruh sketch `firmware/esp32_freertos/ESP32_FreeRTOS/ESP32_FreeRTOS.ino`, `firmware/esp32_zephyr/src/main.c`, konfigurasi CMake, `prj.conf`, dan overlay dibaca. Firmware tidak diubah atau di-flash pada tahap GUI.

## Telemetry

Encoding ASCII, delimiter koma, newline, 115200 baud 8N1. Protokol yang berjalan belum memiliki versi, checksum, run ID, release timestamp, atau deadline. Parser GUI membatasi panjang frame 512 byte, menolak field tambahan dan angka di luar kontrak. Teks boot/debug tetap disimpan dalam raw serial.

| Paket | Field dan satuan asli | Clock |
|---|---|---|
| DATA1 | seq, time_ms, temp_mC, period_ms | millis ESP32 #1, setelah pembacaan sensor |
| DATA2 | seq, time_ms, temp_mC, derivative, tau_ms, rise_time_ms, period_ms | time_ms disalin dari ESP32 #1 |
| TRACE | 1, ACQ/TX, seq, start_us, end_us | esp_timer_get_time ESP32 #1 |
| TRACE2 (source repo) | PROC, seq, start_ms, duration_us | start: uptime Zephyr; durasi: selisih cycle counter lokal |
| TRACE2 (varian raw COM16) | PROC, seq, start_ms, duration_us, period_ms | Sama; periode opsional divalidasi 250/500 ms |
| S (antarboard, bukan input USB GUI) | seq, time_ms, temp_mC, period_ms | sumber ESP32 #1 |

Suhu, derivative, dan waktu dikonversi ke °C, °C/s, dan s. `derivative` asli m°C/s, boleh negatif termasuk -1 (berarti -0,001 °C/s). Sentinel -1 hanya suhu, tau dan rise time; GUI menampilkannya sebagai N/A. Sensor invalid pada firmware Zephyr menghasilkan `ERROR,THERMOCOUPLE`, tanpa DATA2 maupun TRACE2. Karena itu gap DATA2 tidak selalu berarti kehilangan transport UART.

Sequence uint32; timestamp sampel dan uptime Zephyr uint32 ms. Reset sequence/clock dideteksi secara heuristik; tanpa run ID, reboot, reorder, dan wrap tidak selalu bisa dibedakan. Riwayat reorder dipertahankan 2048 sequence; gap lama tidak dikoreksi oleh paket yang datang di luar jendela itu. Reconnect membuang parsial frame, tidak menggabungkannya dengan koneksi berikutnya. Pasangan antarboard harus memiliki sequence, source time, suhu, dan periode sama. Ini sinkronisasi **identitas sampel**, bukan sinkronisasi clock eksekusi.

Ada ketidaksesuaian antara source Zephyr di folder project (TRACE2 lima field) dan raw COM16 aktual yang juga memuat TRACE2 enam field dengan `period_ms`. Parser menerima kedua bentuk; bentuk enam field harus memakai 250 atau 500 ms. Raw terbaru juga mencatat baris TRACE2 salah jumlah field dan satu baris angka invalid selain satu overflow. Penyebab dan versi firmware yang menghasilkan variasi tersebut belum dibuktikan; tidak ada perubahan firmware.

## Akuisisi, pengolahan, dan batas analisis

- FreeRTOS: acquisition prioritas 3/core 1, communication prioritas 2/core 0; mutex dan semaphore slot/data melindungi shared snapshot. Waktu TX mencakup `Serial2.flush()`. ACQ diukur termasuk pemrosesan mode sampling, bukan waktu konversi internal MAX6675.
- Periode 500/250 ms dipilih dari perubahan ≥0,75 °C; mode fast dipertahankan 10 s setelah perubahan terakhir. `period_ms` sampel i mengatur interval menuju sampel i+1. UI membedakan periode target ini dari Δt terukur antartimestamp sampel berurutan; frekuensi diturunkan dari Δt aktual. Jika sequence memiliki gap atau waktu tidak naik, Δt dan frekuensi terbaru menjadi N/A. Jitter analisis menggunakan target periode sampel sebelumnya.
- Zephyr: receiver prioritas 2, main processing prioritas 3, mutex dan semaphore. `uart_poll_in` diselingi sleep 1 ms saat kosong. Build lokal `esp32_devkitc/esp32/procpu` memiliki `CONFIG_MP_MAX_NUM_CPUS=1` dan SMP tidak aktif; chip dual-core tidak membuktikan firmware menggunakan kedua CPU.
- Zephyr mengambil rata-rata delapan pembacaan awal tanpa pemeriksaan kestabilan, menetapkan **Tf = 40 °C**, mendeteksi perubahan 1 °C, dan memilih timestamp sebelumnya sebagai onset. Angka tau/rise perangkat ditampilkan sebagai estimasi belum tervalidasi. Firmware tidak mengecualikan seluruh gap dari derivative/crossing. GUI Python menghitung ulang dengan pemeriksaan kontiguitas, tidak menimpa nilai perangkat.
- Python memerlukan T0, Tf, onset eksplisit dan konfirmasi pengguna. Crossing heating/cooling memakai interpolasi pasangan valid berurutan. Belum ada fitting model atau pembuktian plateau otomatis. Verifikasi input oleh operator tetap diperlukan. Nilai bukan bukti konstanta intrinsik sensor.
- Scope menggunakan panel waktu lokal terpisah. TRACE2 start memiliki resolusi 1 ms; durasi berasal dari cycle counter dan dikonversi ke µs. Interval di antara pulsa teramati tidak diasumsikan sebagai idle terukur. Trigger rising/falling merupakan pemilihan awal/akhir event perangkat; single capture menyimpan pre-buffer yang tersedia dan menunggu event sumber melewati akhir jendela post-trigger.
- Elapsed execution mencakup kemungkinan preemption. Deadline miss, release latency dan latency lintas board N/A karena telemetry tidak memadai. Packet throughput memakai durasi host, diberi label host, dan tidak digunakan untuk timing eksekusi.
- Loss adalah gap sequence teramati, bukan pengukuran independen UART. Loss selama disconnect juga dapat masuk gap. Baseline sequential tidak tersedia, sehingga semua kolomnya N/A.

## Penyimpanan dan antarmuka

Raw byte serial ditulis dari worker thread, sebelum parsing. Parsed CSV ditulis incremental, termasuk status sequence, epoch lokal, timestamp host dan semua field SI. Host timestamp hanya metadata penerimaan. GUI mempertahankan maksimum 6000 sampel per board, 12000 trace analisis, 4000 event scope per board, 2048 pasangan pending, dan 4096 baris antrean worker. Statistik GUI berlaku pada buffer yang masih ada. Raw disk tetap mencatat seluruh byte; overflow antrean UI dihitung terpisah.

Pause menghentikan refresh grafik termal, bukan logging atau firmware. Start/resume melanjutkan tampilan; tidak memerintahkan reset perangkat. Reset session menutup log lama, membersihkan state tampilan dan membuat log baru. Menyambungkan port dapat menimbulkan reset oleh driver USB walaupun DTR/RTS sudah disetel false; boot log pada uji aktual menunjukkan reset terjadi.

Referensi API yang diperiksa: [PySerial 3.5](https://pyserial.readthedocs.io/en/latest/pyserial_api.html), [PyQtGraph InfiniteLine](https://pyqtgraph.readthedocs.io/en/latest/api_reference/graphicsItems/infiniteline.html). API juga diuji dengan versi dependency lokal. Petunjuk UAS halaman 1 dan 4 serta gambar wiring di `docs/` diperiksa; virtual scope tetap bukan pengganti resmi osiloskop fisik.
