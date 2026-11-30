# Thermal Response Analyzer

Proyek UAS Instrumentasi Waktu Nyata, Kelompok 3, Topik 11.
GUI desktop tiga tab sudah diimplementasikan. Firmware existing dipertahankan.
Tahap GUI diotorisasi melalui instruksi pengguna 30 November 2026; batas tahap
persiapan pada AGENTS.md lama tidak membatasi permintaan pengembangan GUI ini.

## Menjalankan GUI

Dari direktori utama proyek, gunakan environment lokal:

```powershell
python gui/main.py
```

Jika environment sudah aktif, entry point adalah `python gui/main.py`.
Demo terpisah: `.\.venv\Scripts\python.exe gui\main.py --demo`.
Demo diberi label SYNTHETIC dan seluruh lognya masuk `data/synthetic/`.

1. Tutup Serial Monitor/miniterm yang memegang port. Pilih COM15 untuk FreeRTOS
   dan COM16 untuk Zephyr, lalu Connect masing-masing. Scan ports memperbarui daftar;
   port juga dapat diketik manual. Baudrate tetap 115200 sesuai firmware.
2. Thermal Response: Start/resume dan Pause plot hanya mengatur tampilan,
   sementara raw logging terus berjalan. Reset session membuat sesi baru tanpa
   menghapus sesi lama. Ctrl+S atau Save CSV mengekspor seluruh parsed log sesi.
3. Masukkan T0, Tf dan onset dalam waktu sampel ESP32 #1, lalu konfirmasi bahwa
   ketiganya terverifikasi. Sebelum itu tau Python N/A. Garis t10/t90 manual
   memberi Δt setelah keduanya digeser; Reset markers mengembalikan Δt ke N/A.
4. Grafik Thermal Response, scope dan timing mengikuti data terbaru saat
   Auto-scroll aktif. Geser/zoom dengan mouse untuk mematikan Auto-scroll dan
   menjelajah data tanpa grafik kembali tertarik ke ujung terbaru.
5. Virtual Oscilloscope: pilih ACQ/TX untuk CH1, PROC pada CH2; pilih sumber dan
   tepi trigger. Pulsa merekonstruksi durasi task, bukan bentuk tegangan; timebase
   awal 0,5 ms/div membuat durasi eksekusi lebih mudah terlihat. Run/Stop/Single,
   cursor A/B, pan/zoom, dan Reset view tersedia.
   Kedua panel memakai clock masing-masing, bukan referensi waktu tersinkron.
6. RTS Performance: pilih task dan periode 500/250 ms. Statistik berlaku pada
   buffer aktif. Export analysis CSV menyimpan tabel ke `results/` secara default.
   Baseline sequential, deadline miss dan latency lintas board tetap N/A.

Estimasi firmware Zephyr menggunakan Tf tetap 40 °C dan onset otomatis;
angka tersebut selalu diberi label belum tervalidasi, terpisah dari kalkulasi Python.
Detail protokol, unit, buffer, sampling dan batas metodologi: [docs/gui_protocol.md](docs/gui_protocol.md).

## Data dan pengujian GUI

- `data/raw/<session>/board1.serial`, `board2.serial`: byte serial asli, termasuk boot/error.
- `data/raw/<session>/metadata.json`: konfigurasi, port dan parameter analisis tersimpan.
- `data/processed/<session>.csv`: telemetry terurai, unit SI, status sequence, epoch dan waktu host.
- `data/synthetic/raw/`, `data/synthetic/processed/`, `data/synthetic/results/`: khusus sintetis.
- `results/gui_live_validation.json`, `results/gui_live_tab*.png`: bukti pengujian aktual.

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m pip check
# Membuka kedua COM, pause/resume, disconnect/reconnect COM16; durasi sekitar 35 s:
.\.venv\Scripts\python.exe scripts\validate_gui_live.py
```

26 pengujian offline terakhir lulus. Validasi COM aktual terbaru menerima
93 DATA1, 89 DATA2, 275 trace dan 89 pasangan sampel. Audit raw tidak menemukan
frame malformed atau overflow; terdapat empat gap DATA2 saat COM16 sengaja
diputus dua detik. Raw dipertahankan; ini bukan klaim transport bebas error.
Detail, termasuk perbedaan varian TRACE2 antar sesi, ada di `docs/progress_gui.md`.
Sambungan GPIO17 → GPIO16 dan GND sudah dikonfirmasi pengguna; pengukuran
elektrik independen dan eksperimen transien terkontrol belum dilakukan.
Hasil dan keterbatasan rinci: [docs/progress_gui.md](docs/progress_gui.md).

## Environment PC

Gunakan Python 3.12 dan virtual environment lokal. Tidak perlu mengubah execution policy.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts\verify_environment.py
```

`gui/requirements.txt` memuat dependency runtime; `requirements-dev.txt`
menambahkan pytest; `requirements-lock.txt` mencatat seluruh versi hasil instalasi.
SciPy/pandas tidak diperlukan oleh GUI ini.
Verifikasi ini hanya menguji Qt offscreen, NumPy dan serial loopback software.
Hasil lokal berada di `results/environment.local.json` (diabaikan Git).

## Hardware

Informasi pengguna: kedua board ESP32-D0WD-V3 dual-core 240 MHz/flash 4 MB,
FreeRTOS COM15, Zephyr COM16, MAX6675 pada ESP32 #1, UART GPIO17 → GPIO16.
Port USB CP210x terdeteksi. Build Zephyr lokal menonaktifkan SMP dan memakai satu
CPU; jangan menyamakan kemampuan chip dual-core dengan penggunaan dua CPU firmware.
Template `config/hardware.example.json` tetap dipertahankan sebagai template.

## Struktur

- `firmware/esp32_freertos/ESP32_FreeRTOS/`: sketch FreeRTOS existing.
- `firmware/esp32_zephyr/`: aplikasi Zephyr existing.
- `gui/`: entry point, dashboard, scope, serial worker, parser, analisis, logger dan theme.
- `tests/`: pengujian parser, konversi, thermal, timing, GUI dan serial tiruan.
- `docs/`: dokumentasi dan gambar wiring; PDF petunjuk UAS asli tetap lokal dan tidak diunggah ke repository publik.
- `data/raw/`, `data/processed/`, `data/synthetic/`: pemisahan data eksperimen dan sintetis.
- `results/`: hasil pemeriksaan dan analisis.

Status rinci dan keterbatasan: `docs/persiapan_environment.md`.

## Environment Zephyr

Workspace/toolchain berada di `zephyrproject` pada home pengguna, terpisah
dari environment GUI. Firmware saat ini memakai Zephyr 4.5.0 dan build target
`esp32_devkitc/esp32/procpu`; pemeriksaan GUI tidak membangun atau flash firmware.

```powershell
. .\scripts\use_zephyr.ps1
west --version
west boards --all-targets --name '^(esp32_devkitc|esp32s3_devkitc|doit_esp32_devkit_v1)$'
```

Virtual oscilloscope merekonstruksi timing firmware dan belum merupakan pengganti
osiloskop wajib UAS. Baseline sequential dan eksperimen transien terkontrol belum
divalidasi pada tahap GUI ini.
