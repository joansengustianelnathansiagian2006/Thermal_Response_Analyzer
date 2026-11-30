---
name: thermal-response-rts
description: "Gunakan untuk mengembangkan, membangun, menguji, dan mendokumentasikan proyek UAS Instrumentasi Waktu Nyata Kelompok 3 Topik 11: termokopel tipe K/MAX6675, dua ESP32 (FreeRTOS dan Zephyr), UART, GUI Python, virtual oscilloscope, serta analisis determinisme RTS vs sequential."
---

# Thermal Response Analyzer — Dual ESP32 Real-Time Instrumentation

## 1. Tujuan dan sumber kebenaran

Bangun sistem instrumentasi waktu nyata untuk mengukur respons transien termal termokopel, menghitung laju perubahan suhu dan mengestimasi konstanta waktu, serta membandingkan performa penjadwalan sistem. Gunakan hardware fisik sebagai jalur pengujian utama; tidak bergantung pada simulasi Proteus.

Baca `AGENTS.md` yang berlaku dan inspeksi repository sebelum mengubah file. Gunakan dokumen berikut sebagai acuan utama apabila tersedia:

- `Petunjuk UAS Instrumentasi Waktu Nyata(1).pdf`, halaman 1 (persyaratan umum) dan halaman 4, topik 11 Kelompok 3.
- `Rangkaian Respon Termal Termokopel.jpeg` (skematik wiring fisik terbaru).

Jika nama atau lokasi berubah, cari berdasarkan isi/nama; jangan mengganti sumber dengan asumsi. Jika ditemukan konflik antara gambar, program lama dan hardware, laporkan dan selesaikan pin mapping sebelum upload. Jangan ubah persyaratan UAS tanpa persetujuan. Ketentuan PDF dan keputusan teknis yang diusulkan dibedakan di bawah.

### Persyaratan dari PDF (wajib)

- Dua ESP32 dengan dua CPU; ESP32 #1 FreeRTOS, ESP32 #2 Zephyr RTOS.
- Termokopel tipe K dan modul MAX6675; sampling suhu dipercepat ketika terjadi perubahan drastis.
- Komunikasi UART antar-ESP32.
- Akuisisi dan pengolahan sensor; minimal dua task/thread dengan shared variable pada masing-masing ESP32.
- Algoritma RTS; kalkulasi dT/dt dan estimasi konstanta waktu (τ) pada ESP32 #2.
- GUI PC grafik respons step; keyboard menyimpan log, mouse menyeret garis rise time.
- Pengujian determinisme menggunakan osiloskop, perbandingan RTS dan Non-RTS, diagram sistem/flowchart, analisis dan lesson learned.

### Keputusan implementasi proyek (dapat dikonfigurasi)

- Arduino IDE/Arduino CLI untuk FreeRTOS; Zephyr SDK + West untuk Zephyr; Python + PyQt6 + PyQtGraph untuk GUI.
- UART 115200 bps, 8N1, tanpa flow control; paket data bertipe, versioned dan memiliki sequence ID serta timestamp.
- Virtual oscilloscope berbasis timestamp yang benar-benar dicatat pada firmware sebagai alternatif ketika osiloskop fisik tidak tersedia. **Belum merupakan pengganti resmi persyaratan osiloskop; minta persetujuan dosen.** USB logic analyzer + PulseView adalah opsi pengukuran eksternal sinyal digital.
- Proteus hanya untuk skematik/ilustrasi, karena model ESP32-S3 MicroPython sebelumnya mengalami crash. MicroPython bukan pengganti firmware FreeRTOS/Zephyr yang diwajibkan.

## 2. Arsitektur dan wiring

```text
Termokopel K -> MAX6675 -> SPI -> ESP32 #1 (FreeRTOS)
                                    | UART antarpapan
                                    v
                              ESP32 #2 (Zephyr)
                                    | USB serial
                                    v
                              Python Thermal GUI
ESP32 #1 USB serial -> timing/log CH1 -> GUI
ESP32 #2 USB serial -> data termal + timing/log CH2 -> GUI
GPIO timing #1/#2 -> pengukuran eksternal opsional / sinkronisasi
```

Periksa label board fisik, SoC, jenis modul, pinout, USB bridge/native USB dan ketersediaan dual-core sebelum menentukan target. Jangan mengasumsikan ESP32 fisik sama dengan model ESP32-S3 di Proteus. GPIO pada gambar terbaru mengikuti konfigurasi ESP32 klasik yang diusulkan, bukan pin mapping universal.

| Sinyal | Gambar terbaru (ESP32 klasik) | Aturan verifikasi |
|---|---|---|
| MAX6675 VCC/GND | 3V3/GND ESP32 #1 | Catu 3,3 V sesuai modul, common GND |
| Termokopel | T+ ke +, T- ke - | Periksa polaritas, isolasi, dan rangkaian modul |
| MAX6675 SCK | #1 GPIO18 | Validasi pin output |
| MAX6675 CS | #1 GPIO5 | Periksa strapping pin saat boot |
| MAX6675 SO | #1 GPIO19 | Jika S3 native USB, gunakan pin bebas yang terverifikasi, mis. GPIO13; update skema dan firmware |
| UART TX #1 -> RX #2 | GPIO17 -> GPIO16 | Periksa konflik PSRAM/flash pada masing-masing modul |
| UART TX #2 -> RX #1 | GPIO17 -> GPIO16 | Jalur balik untuk ACK/sync bila diperlukan; jangan menghubungkan TX ke TX |
| Timing CH1/CH2 | GPIO4 pada masing-masing board | Usulan penambahan untuk pengukuran; verifikasi pin bebas |
| Ground | GND ketiga perangkat terhubung | Wajib untuk UART dan pengukuran digital |
| USB ke laptop | Satu kabel data per ESP32 | Identifikasi COM secara independen; jangan menyatukan dua output 3V3/5V |

Untuk ESP32-S3, GPIO19/20 dipakai native USB. Untuk beberapa ESP32 klasik, GPIO16/17 mungkin dipakai PSRAM. Jangan menetapkan pin alternatif sebelum memeriksa board. Gunakan konfigurasi pin terpusat untuk setiap target; sinkronkan sketch, device tree Zephyr, wiring, dan README. Pastikan MAX6675 diberi waktu konversi ketika CS HIGH. Gunakan rangkaian tegangan rendah, jangan menggunakan pemanas terbuka, air mendidih atau sumber listrik berbahaya. Pengujian media suhu dilakukan di laboratorium dengan pendamping dan elektronik tetap kering.

## 3. Struktur repository

Pertahankan struktur yang sudah ada bila setara. Jika mulai dari awal, gunakan:

```text
project/
├── AGENTS.md
├── .agents/skills/thermal-response-rts/SKILL.md
├── README.md
├── firmware/
│   ├── freertos/ESP32_FreeRTOS/ESP32_FreeRTOS.ino
│   ├── freertos/ESP32_FreeRTOS/config.h
│   └── zephyr/
│       ├── CMakeLists.txt
│       ├── prj.conf
│       ├── boards/                   # overlay sesuai board, atau app.overlay
│       └── src/main.c
├── gui/
│   ├── main.py
│   ├── serial_handler.py
│   ├── protocol.py
│   ├── thermal_analysis.py
│   ├── virtual_scope.py
│   ├── performance_analysis.py
│   ├── dashboard.py
│   ├── logger.py
│   └── requirements.txt
├── tests/                         # parsing, timing, termal, replay
├── docs/                          # sumber PDF, wiring, diagram, prosedur
├── data/                          # raw, processed, synthetic terpisah
└── results/                       # tabel, plot, laporan pengujian
```

Hindari duplikasi konfigurasi, dependensi yang tidak diperlukan, dan file besar hasil build dalam Git. Simpan data raw secara utuh; jangan commit kredensial, isi port pribadi, atau path absolut komputer pengguna.

## 4. Persiapan software dan build

1. Inventarisasi versi Arduino IDE/Core, board yang terpasang, Python, VS Code, Git, CMake, Ninja, West, Zephyr dan SDK. Gunakan lingkungan yang ada bila kompatibel; catat versi aktual dan hasil pemeriksaan.
2. ESP32 #1: Arduino ESP32 Core sudah menyediakan FreeRTOS, HardwareSerial dan SPI. Gunakan driver MAX6675 yang diverifikasi atau implementasi pembacaan frame sesuai datasheet; jangan mewajibkan library eksternal jika tidak dibutuhkan.
3. ESP32 #2: siapkan Zephyr workspace/SDK melalui dokumentasi resmi. Jalankan `west boards` untuk memastikan target board dual-core yang tepat; periksa overlay, pilihan console, UART antarboard dan dukungan timer. Jangan hardcode nama target versi tertentu tanpa verifikasi.
4. GUI: gunakan virtual environment lokal. Contoh Windows PowerShell:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r gui\requirements.txt
   .\.venv\Scripts\python.exe gui\main.py
   ```

   Dependensi inti: `pyserial`, `PyQt6`, `pyqtgraph`, `numpy`. Tambahkan `scipy` untuk fitting dan `pandas` hanya jika diperlukan; `pytest` untuk pengujian. Catat versi yang benar-benar diuji. Jangan ubah execution policy sistem atau menginstal driver yang tidak terpercaya.
5. Build masing-masing firmware dengan target yang sesuai. Untuk Zephyr gunakan `west build -b <target-terverifikasi> -p always <folder-aplikasi>`; `west flash` hanya setelah board/port dikonfirmasi. Arduino IDE: pilih board dan port benar, Verify, kemudian upload. Hentikan GUI/Serial Monitor yang sedang memegang COM port sebelum upload.
6. Jangan memformat flash, menghapus data, melakukan flash ke perangkat yang tidak dikenal, atau menyatakan build/flash berhasil tanpa hasil perintah/pengamatan aktual. Jika hardware tidak terhubung, lakukan build, test/replay offline dan sebutkan batasannya.

## 5. Firmware ESP32 #1 — FreeRTOS

### Task dan sinkronisasi

- Task Acquisition: pembacaan MAX6675, validasi sensor, sequence ID, timestamp monotonic dan adaptive sampling.
- Task Communication: mengambil snapshot shared variable dan mengirim paket melalui UART ke ESP32 #2; keluarkan telemetry timing ke laptop secara terpisah.
- Shared data: `sequence`, `run_id`, `temperature`, `sample_timestamp_us`, `valid`, `sampling_mode`, `target_period_us`. Lindungi snapshot dengan mutex; semaphore/notification untuk data siap. Jika paket harus dipertahankan, gunakan buffer/queue bounded dan deteksi overflow; jangan menghilangkan data diam-diam dengan binary semaphore.
- Gunakan fixed-priority preemptive scheduling dan periodic release (`vTaskDelayUntil`/mekanisme setara yang sesuai versi); definisikan deadline dan prioritas. Hindari busy wait, logging serial dalam critical section, deadlock dan akses shared data tanpa proteksi.
- Jika board mendukung dua core, dokumentasikan affinity dan alasan pemilihannya. Jangan menyatakan tugas benar-benar tersebar pada dua CPU tanpa verifikasi.

### Sensor dan adaptive sampling

- MAX6675: resolusi nominal 0,25 °C; konversi maksimum sekitar 220 ms. Periode 250 ms adalah batas awal konservatif, bukan sampling kHz.
- Usulan: normal 500 ms (2 Hz), cepat 250 ms (4 Hz), threshold awal 0,75 °C antarsampel, kembali normal setelah stabil selama 10 s. Jadikan konfigurasi; dokumentasikan bahwa threshold antar-sampel bergantung periode. Bila diperlukan gunakan threshold laju perubahan (°C/s) dengan hysteresis.
- Periksa open thermocouple, data di luar jangkauan, dan status valid. Jangan mengubah data invalid menjadi 0 °C. Tunggu konversi awal; pastikan CS HIGH cukup lama untuk konversi selanjutnya; catat timestamp pembacaan serta keterbatasan waktu konversi sensor.
- Hindari backlog dan interval konversi terlalu pendek jika deadline terlewat atau mode berubah. Catat pergantian periode dan target periode tiap interval.

### Telemetry timing

Gunakan `esp_timer_get_time()` (mikrodetik monotonic). Catat release/start/end pada titik yang konsisten, termasuk `seq`, target periode, deadline, status task. GPIO4 HIGH saat task mulai, LOW ketika selesai (bila pin terverifikasi). Simpan event timing dalam buffer bounded lalu kirim di luar bagian yang diukur. Catat overhead instrumentasi dan drop counter.

## 6. Firmware ESP32 #2 — Zephyr RTOS

- Gunakan Zephyr yang sebenarnya (C), bukan sketch `.ino` yang mengganti RTOS dengan FreeRTOS atau MicroPython.
- Thread Reception: terima UART non-blocking/interrupt-driven sesuai driver, parsing frame, validasi, sequence check dan penyimpanan shared variable.
- Thread Processing: menunggu event/semaphore, membaca snapshot aman, menghitung dT/dt, mendeteksi step, mengestimasi τ dan bila memungkinkan rise time, lalu keluarkan data ke PC. Pilih prioritas dan periode yang sesuai. Dokumentasikan prioritas numerik Zephyr (angka lebih kecil berarti prioritas lebih tinggi untuk thread preemptive) dan konfigurasi SMP/affinity yang diuji.
- Gunakan `k_mutex`, `k_sem` dan buffer/queue bounded untuk mencegah race serta kehilangan paket. Bedakan UART inter-board dari console USB; atur pinctrl, chosen console dan UART melalui overlay yang sesuai versi/board.
- Gunakan `k_cycle_get_64()` dan `k_cyc_to_us_floor64()` bila didukung target; jika tidak, gunakan timer monotonic terverifikasi dengan resolusi yang dicatat. Ukur start/end, release, deadline, GPIO4 dan drop counter. Catat keterbatasan konversi siklus dan clock.
- Reset state dengan aman ketika run_id berubah, perangkat reboot, paket rusak, sensor invalid atau timestamp tidak naik. Jangan membagi dengan nol atau menghubungkan data melintasi gap seolah-olah tidak ada sampel hilang.

## 7. Kontrak komunikasi dan data

Gunakan satu spesifikasi untuk kedua firmware dan parser Python. Definisikan secara eksplisit versi protokol, unit, encoding, delimiter, panjang maksimum, validasi dan timeout. Contoh format CSV newline-delimited (rancangan awal, bukan output terukur):

```text
S,1,run_id,seq,sample_us,temp_c,valid,mode,target_period_us
R,1,run_id,seq,sample_us,temp_c,rate_c_s,tau_s,rise_s,valid,mode
E,1,run_id,board_id,task_id,seq,release_us,start_us,end_us,deadline_us,target_period_us
H,1,run_id,board_id,firmware_version,clock_id,mode
```

- `S` = sensor antarboard; `R` = hasil analisis dari #2; `E` = event timing dari masing-masing board; `H` = metadata sesi. Angka `1` = versi protokol.
- Semua timestamp integer 64-bit (µs) pada clock asal; suhu °C, rate °C/s, τ/rise time s. Nilai belum tersedia dikirim sebagai `NA` (bukan angka nol); valid/status harus eksplisit. Deadline adalah timestamp absolut lokal. Tentukan representasi run_id yang konsisten dan asal clock pada header.
- Sequence ID harus diteruskan dari #1 ke #2. Deteksi duplicate, out-of-order, gap, reset dan invalid frame. Terapkan CRC bila perlu, dokumentasikan metode dan test vector; jangan menganggap newline saja memberi integritas data.
- Sediakan parser partial reads, beberapa frame sekaligus, timeout, buffer max, resync, reconnect, serta statistik error/drop. Pisahkan debug text dari telemetry dan hindari dua parser membaca port yang sama.
- Log raw, parsed, metadata, status valid, clock domain, mode, versi firmware, board, baudrate, konfigurasi periode, threshold dan kondisi eksperimen.

## 8. Algoritma pengolahan termal

1. Hitung dT/dt dengan finite difference `(T[n]-T[n-1]) / dt_s` memakai timestamp sampel dari #1, bukan timestamp kedatangan paket di laptop. Abaikan dt <= 0; beri tanda gap pada sampel hilang.
2. Tentukan T0 dari baseline yang stabil (usulan minimal 8 sampel normal), dan Tf dari plateau akhir yang terukur atau target referensi yang diketahui. Jangan menetapkan 100 °C sebagai default eksperimen fisik. Jelaskan jika Tf memakai target asumsi. Lakukan pengujian pada rentang aman dan sesuai sensor.
3. Model orde pertama `T(t)=T0+(Tf-T0)*(1-exp(-(t-t0)/tau))` untuk t >= t0. Deteksi onset step dengan marker eksperimen atau threshold; catat bahwa threshold onset memberi ketidakpastian waktu.
4. Ambang `T_tau=T0+0.63212*(Tf-T0)`. Estimasi waktu crossing dengan interpolasi linear antara dua sampel valid yang mengapit target, untuk heating maupun cooling. `tau=t_cross-t0`. Bila Tf belum diketahui, buffer data bounded dan hitung ulang setelah plateau; tampilkan estimasi sementara dengan label yang jelas. Jangan menampilkan τ valid jika crossing belum tersedia atau step tidak valid.
5. Rise time `t90-t10`, dengan 10% dan 90% dari total perubahan; untuk model ideal, `rise≈2.1972*tau`. Handle arah cooling. Marker manual terpisah dari hasil otomatis. Jangan memaksa hubungan model ideal pada data nyata.
6. GUI boleh memvalidasi ulang dengan SciPy curve fitting (opsional), tetapi perhitungan utama dT/dt dan τ tetap harus dilakukan pada ESP32 #2. Laporkan residual/RMSE dan batas model bila fitting digunakan.
7. Catat resolusi suhu, konversi sensor, interval sampling, kondisi media dan ketidakpastian onset. Jangan mengklaim konstanta waktu intrinsik sensor jika data hanya menampilkan respons gabungan sensor, konverter dan media uji.

## 9. GUI Python — Thermal Response Analyzer

Buat satu aplikasi desktop modular dengan PyQt6/PyQtGraph, tiga tab utama, tema yang konsisten, layout responsif dan kontrol yang benar-benar berfungsi. Tidak perlu web server. Gunakan serial worker (QThread/signals atau mekanisme setara), bounded buffer/ring buffer, update plot throttled agar UI tidak freeze. Simpan seluruh data valid untuk logging; decimation hanya untuk tampilan.

### Tab 1 — Thermal Response

- Pemilihan COM port #1 dan #2, baudrate, connect/disconnect, reconnect, indikator status tiap perangkat, mode RTS/sequential dan mode sampling.
- Grafik utama T terhadap waktu, grafik dT/dt terhadap waktu (sumbu waktu sinkron), zoom/pan, auto-range dan pause tampilan.
- Indikator suhu aktual, dT/dt, T0/Tf, τ, rise time, frekuensi sampling, sequence dan sensor valid/error.
- Marker otomatis onset, t10, t63.2, t90; dua garis vertikal `InfiniteLine(movable=True)` untuk pengukuran rise time manual. Drag dengan mouse, snap opsional, tampilkan Δt dan label manual vs otomatis. Sediakan reset marker.
- Start/stop/reset sesi, Ctrl+S untuk simpan CSV (sesuai ketentuan keyboard), pemilihan lokasi file, export grafik PNG dan ringkasan parameter. Jangan membuang log saat pause plot.

### Tab 2 — Virtual Oscilloscope (lengkap)

Tujuan: memperlihatkan timeline task nyata dari event timestamp firmware, bukan menampilkan sinyal listrik yang tidak diukur.

- CH1 = acquisition ESP32 #1; CH2 = processing ESP32 #2. Tambahkan trace communication/reception bila telemetry tersedia. Gunakan level digital 0/1, bukan volt, untuk mode software.
- Bentuk pulsa rekonstruksi: HIGH dari `start_us` ke `end_us`, LOW di luar interval yang diketahui. Tandai interval dengan data hilang sebagai unknown/gap; jangan mengarang pulsa. Gunakan step plot/segmen digital.
- Pilihan channel ON/OFF, warna channel konsisten, timebase (µs/ms/s per div), horizontal scroll/zoom, offset waktu, auto-scroll, single capture, run/pause, clear/reset dan export CSV/PNG.
- Trigger event: rising/falling berdasarkan event tercatat, sumber channel, posisi trigger, pre/post-trigger buffer dan mode auto/normal/single jika dapat diterapkan. Jelaskan ini trigger software, bukan analog trigger hardware.
- Cursor waktu A/B yang bisa diseret: Δt, lebar pulsa, periode, frekuensi dan duty cycle bila relevan. Tampilkan mean/min/max/std, jitter, jumlah event valid, jumlah gap/drop dan resolusi timer.
- Mode tampilan RTS atau sequential; replay data asli dan mode demo sintetis yang jelas berlabel. Jangan overlay dua domain waktu seolah-olah sinkron. Untuk clocks independen, gunakan panel/axis terpisah per-board atau waktu relatif per-run dengan label tidak tersinkron.
- Label permanen `Software timing trace — reconstructed from firmware timestamps`. Jangan menampilkan angka tegangan, noise, ringing, overshoot atau rise time listrik yang tidak diukur. Jangan menganggap grafik ini membuktikan level GPIO fisik.

### Tab 3 — RTS Performance Analysis

- Pilih dataset/run/mode; filter board, task, sampling normal/fast dan rentang waktu. Bandingkan kondisi yang setara.
- Grafik distribusi execution time, time-series periode/jitter, deadline miss, packet loss, latency bila valid, ringkasan statistik min/max/mean/median/std/p95/p99 dan jumlah sampel.
- Tampilkan nilai baseline dan RTS berdampingan, satuan, metode pengukuran dan catatan kualitas data. Jangan membuat kesimpulan RTS selalu unggul; laporkan hasil pengukuran aktual.
- Ekspor tabel hasil dan metadata ke CSV, grafik PNG, laporan ringkas; jangan menimpa data raw.

## 10. Virtual oscilloscope: pengukuran, sinkronisasi, dan keterbatasan

Hitung statistik dari timestamp asli per-board, bukan dari waktu kedatangan paket USB atau jarak piksel plot. Definisikan metrik secara konsisten:

| Metrik | Definisi |
|---|---|
| Execution elapsed time | `end_us - start_us` (termasuk waktu preemption jika terjadi) |
| Period | `start[i] - start[i-1]` pada task/clock yang sama |
| Period error | `period_actual - target_period` untuk interval yang tepat |
| Jitter | Laporkan std dan maksimum absolut period error; nyatakan definisi |
| Release latency | `start_us - release_us` jika release tercatat |
| Deadline miss | `end_us > deadline_us`; hitung missed/total job yang dirilis, catat job tidak selesai |
| Packet loss | Jumlah seq hilang unik dibagi jumlah paket yang diharapkan pada run, pisahkan invalid/duplicate/reorder |
| End-to-end latency | `processing_end - acquisition_start` hanya pada timebase yang sama atau sinkronisasi tervalidasi |

Jangan menyebut elapsed time sebagai CPU execution time murni bila preemption belum dipisahkan. Pisahkan periode 250 ms dan 500 ms. Catat pengaruh timer/logging, resolusi, interrupt, dan beban komunikasi. Laporkan jumlah sampel; p99 bukan jaminan worst-case.

### Metode tanpa hardware tambahan

- Default: ukur masing-masing board dengan clock lokal. Bisa menghitung period, execution, jitter, deadline miss dan loss tanpa menyinkronkan dua clock. Untuk latency antarboard, tampilkan `N/A — clocks unsynchronized` bila belum ada referensi bersama.
- Opsi UART round-trip: gunakan ACK dengan sequence dan timestamp asal pada board #1, ukur RTT pada clock #1. Jangan membagi RTT dengan dua dan mengklaim one-way latency yang pasti. Bila melakukan offset/drift estimation dengan pertukaran timestamp, ukur ketidakpastian, ulangi sinkronisasi, dan label hasil sebagai estimasi.
- Opsi satu kabel GPIO tambahan: bila pin bebas telah diverifikasi, kirim marker awal akuisisi #1 ke input #2 (common GND, level 3,3 V). Catat edge menggunakan fasilitas interrupt/capture yang didukung #2 dan pasangkan dengan seq; hitung interval edge hingga processing end pada clock #2. Jelaskan delay propagasi, ISR/capture latency dan ketidakpastian pairing. Jangan menyebutnya pengukuran eksternal independen.
- Jika hanya memiliki dua USB, gunakan dua port untuk telemetry; waktu host hanya untuk metadata/logging dan pengamatan keterlambatan UI.

### Opsi validasi eksternal

- Jika tersedia, gunakan osiloskop fisik atau USB logic analyzer yang kompatibel 3,3 V dan software PulseView. CH1 GPIO timing #1, CH2 GPIO timing #2, CH3 UART TX #1 opsional, common GND. Gunakan sampling rate yang memadai dan catat resolusi perangkat. Logic analyzer mengukur logika digital, bukan karakteristik analog osiloskop.
- Bandingkan lebar pulsa/periode hasil eksternal dengan trace firmware. Simpan data/capture asli. Jangan mengklaim validasi eksternal jika alat tidak tersedia.
- Karena PDF menyebut osiloskop secara eksplisit, konfirmasi penerimaan metode virtual/logic analyzer dengan dosen sebelum menjadikannya bukti pengganti. Jika belum diterima, status persyaratan osiloskop tetap belum terpenuhi.

## 11. Perbandingan RTS dan Non-RTS

Sediakan mode yang dapat dipilih saat build atau runtime dengan konfigurasi terdokumentasi:

- `RTS`: task/thread terpisah, prioritas, periodic scheduling dan event-driven processing, shared variable terlindungi.
- `SEQUENTIAL`: satu alur aplikasi akuisisi/kirim atau terima/olah, tanpa multitasking aplikasi khusus. Kernel Arduino ESP32/Zephyr masih berjalan; label sebagai **sequential baseline di atas RTOS**, bukan bare-metal Non-RTS. Jika dosen memerlukan bare-metal sebenarnya, jadikan pekerjaan terpisah dan verifikasi toolchain/driver yang mendukung.

Gunakan board, sensor, baudrate, frekuensi CPU, metode logging, jumlah sampel, stimulus dan workload yang sama. Untuk uji timing gunakan periode tetap terlebih dahulu, lalu uji adaptive sampling terpisah. Bandingkan idle dan workload yang identik jika diperlukan. Tentukan deadline (misalnya periode release berikutnya, atau deadline end-to-end yang disepakati) sebelum eksperimen. Hindari deadline yang dipilih setelah melihat data untuk memperbaiki kesimpulan.

Lakukan beberapa run berulang; usulan awal ≥3 run per kondisi dan ≥100 sampel valid per run timing jika layak. Simpan metadata kondisi, unit, durasi, jumlah job yang dirilis, tidak selesai, dan sampel invalid. Angka ini merupakan rancangan awal, bukan batas wajib PDF. Jangan mengubah/fabrikasi data agar RTS terlihat lebih baik.

## 12. Urutan eksekusi dan pengujian bertahap

Kerjakan hanya tahap yang diminta pengguna; jika diminta implementasi penuh, ikuti urutan berikut. Sebelum edit, periksa kondisi repo dan buat perubahan minimal yang terintegrasi. Setelah edit, jalankan pengujian yang tersedia.

| Tahap | Pekerjaan | Kriteria penerimaan |
|---|---|---|
| 0 | Inventaris board, sumber dan toolchain | Target/port/pin terverifikasi; gap dicatat |
| 1 | MAX6675 + ESP32 #1 | Pembacaan suhu valid, error sensor terdeteksi, konversi tidak dilanggar |
| 2 | FreeRTOS | Dua task, shared data aman, period/timing dan adaptive sampling berfungsi |
| 3 | Zephyr hello/console | Build dan upload ke target yang benar; console berfungsi |
| 4 | UART | Paket valid diterima, seq diteruskan; split/corrupt/duplicate/gap ditangani |
| 5 | Zephyr thermal processing | Dua thread; dT/dt, τ, heating/cooling, reset/invalid ditangani |
| 6 | GUI offline/replay | Tiga tab, grafik, marker draggable, Ctrl+S, log/eksport berfungsi dengan data test |
| 7 | GUI live | COM #1/#2, telemetry real-time, reconnect, tidak freeze |
| 8 | Virtual scope | Pulsa dari event nyata, timebase/cursor/trigger, statistik benar, gap/clock domain eksplisit |
| 9 | RTS vs sequential | Kondisi sebanding, metrik dan metadata tersedia, deadline miss/drop tercatat |
| 10 | Eksperimen termal | Baseline, onset dan plateau terukur; τ/rise time dilaporkan dengan keterbatasan |
| 11 | Validasi/dokumentasi | Data raw, grafik, wiring final, hasil build/test, analisis dan lesson learned |

Pengujian minimum software: parser (fragmented/multiple frames, invalid, buffer overflow, reboot, seq gap, reconnect), clock dan unit, derivative untuk ramp, τ untuk kurva orde pertama sintetis heating/cooling dengan noise/quantization, plateau tidak tercapai, dt <= 0, marker manual, metrics dengan dataset timing deterministik dan jitter buatan, deadline miss/loss, multi-port disconnect dan replay. Gunakan data sintetis hanya untuk validasi algoritma; folder dan label terpisah dari data eksperimen nyata. Uji GUI dengan replay sebelum menghubungkan hardware.

## 13. Hasil akhir dan dokumentasi

- Dua firmware lengkap dan dapat dibangun dengan instruksi yang dapat direproduksi, konfigurasi board/pin, mode RTS/sequential serta protokol bersama.
- Aplikasi GUI dengan Thermal Response, Virtual Oscilloscope dan RTS Performance Analysis; requirements dan cara menjalankan.
- Skematik final termasuk pin timing/common ground, diagram blok, flowchart task/thread, penjelasan mutex/semaphore, sensor, UART dan algoritma RTS.
- Data raw CSV masing-masing run, data processed, metadata dan grafik T(t), dT/dt, τ, rise time serta timing trace dan tabel statistik.
- Analisis model termal, keterbatasan MAX6675, ketidakpastian, hasil RTS vs sequential, lesson learned manajemen variabel/memori, FreeRTOS dan Zephyr.
- Status bukti pengujian: `belum diuji`, `unit test`, `build terverifikasi`, `replay sintetis`, `pengujian hardware`, `validasi eksternal` sesuai bukti. Jangan mencampur kategori.
- Catat persetujuan atau belum adanya persetujuan dosen untuk virtual oscilloscope dan sequential baseline; jangan menyatakan semua syarat UAS telah terpenuhi tanpa bukti.

## 14. Aturan kerja Codex

- Prioritaskan instruksi proyek yang berlaku, ketepatan teknis, keselamatan, kompatibilitas board, dan keterlacakan eksperimen. Jangan membuat fitur di luar lingkup jika belum diperlukan.
- Inspeksi file/kode yang ada; gunakan kembali fungsi dan konfigurasi yang benar. Jangan menimpa pekerjaan pengguna atau menghapus data. Tampilkan keputusan penting, hasil pengujian dan blocker.
- Lakukan implementasi, bukan hanya memberi tutorial, bila pengguna meminta eksekusi dan akses tersedia. Jangan mengklaim telah membuka IDE lokal, menginstal dependency, mengunggah firmware, atau melakukan pengukuran yang belum benar-benar dilakukan.
- Jika tidak ada hardware atau toolchain, lanjutkan bagian yang bisa diuji offline, berikan perintah yang dapat direproduksi dan tandai batasnya. Jangan mengarang COM port atau hasil eksperimen.
- Jaga respons ringkas: file yang diubah, cara build/run, hasil tes yang benar-benar diperoleh, dan langkah lanjutan yang diperlukan. Dokumentasi laporan dalam bahasa Indonesia formal dan alami; sitasi IEEE jika diminta, gunakan referensi yang telah diperiksa.

## 15. Referensi teknis resmi

Periksa versi yang sesuai dengan environment sebelum menggunakan API atau command. Referensi eksternal berikut melengkapi PDF, bukan mengganti persyaratannya.

- MAX6675 datasheet: https://www.analog.com/en/products/max6675.html
- Arduino ESP32 Core: https://docs.espressif.com/projects/arduino-esp32/en/latest/
- ESP Timer: https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/esp_timer.html
- Zephyr getting started: https://docs.zephyrproject.org/latest/develop/getting_started/index.html
- Zephyr documentation: https://docs.zephyrproject.org/latest/
- PySerial: https://pyserial.readthedocs.io/
- PyQtGraph InfiniteLine: https://pyqtgraph.readthedocs.io/en/latest/api_reference/graphicsItems/infiniteline.html
- PulseView: https://sigrok.org/wiki/PulseView

