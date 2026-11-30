# Laporan persiapan project dan environment

Tanggal pemeriksaan: 30 November 2026. Lingkup: Tahap 1 menurut permintaan
pengguna, yaitu persiapan; berbeda dari penomoran tahap implementasi pada skill.
Pengguna mengonfirmasi kedua board belum tersambung dan meminta lanjut offline.

## Sumber dan struktur awal

Skill proyek dibaca dari `.agents/skills/thermal-response-rts/SKILL.md`.
AGENTS.md fisik tidak ditemukan pada root proyek maupun rantai folder induk
yang diperiksa; instruksi global dari percakapan diterapkan, lalu AGENTS.md
proyek dibuat sebagai pedoman ringkas.

PDF `Petunjuk UAS Instrumentasi Waktu Nyata.pdf` diperiksa melalui ekstraksi
teks serta render halaman 1 dan 4. Halaman 1 mensyaratkan dua ESP32 dengan dua
CPU, task dengan shared variable, pengujian determinisme dengan osiloskop,
perbandingan RTS/Non-RTS dan laporan. Topik 11 pada halaman 4 menetapkan
MAX6675/termokopel K, FreeRTOS, Zephyr, UART, dT/dt, estimasi konstanta waktu,
grafik step, keyboard simpan log dan mouse untuk garis rise time.

Gambar `Rangkaian Respon Termal Termokopel.jpeg` diperiksa secara visual:
VCC MAX6675 ke 3V3, SCK GPIO18, CS GPIO5, SO GPIO19; UART GPIO17 TX ke
GPIO16 RX secara silang; common GND dan dua koneksi USB. Gambar tidak memuat
identitas model board, label SoC maupun GPIO timing. Mapping belum disahkan
untuk hardware; GPIO4 pada skill adalah usulan tambahan, bukan isi gambar.

Folder utama sudah tersedia tetapi belum berisi firmware/GUI. Ditambahkan
subfolder firmware, data raw/processed/synthetic, config dan scripts.
Tidak dibuat `.ino`, `main.c`, `config.h`, overlay, `prj.conf`, CMakeLists atau
modul GUI yang mengasumsikan board. Sumber PDF/gambar tidak diubah.

## Inventaris Windows

| Komponen | Versi/bukti | Status |
|---|---|---|
| OS | Windows 11, build 26300 | Terdeteksi |
| Python proyek | 3.12.5, `.venv` | Terverifikasi |
| Python lain | 3.15 tercantum pada `py -0p` | Tidak digunakan |
| Arduino IDE | 2.3.10 dari package.json | Terpasang; GUI IDE tidak diuji |
| Arduino CLI bundled | 1.5.1 | Perintah versi/core list berhasil |
| Arduino ESP32 Core | 3.3.12 | `core list` dan folder paket sesuai |
| Arduino AVR Core | 1.8.8 | Ada; tidak digunakan proyek |
| FreeRTOS | V10.5.1 dari `tskKERNEL_VERSION_NUMBER` pada paket esp32-libs 3.3.12 | Tersedia bersama core; belum build firmware |
| Compiler Arduino Xtensa | GCC 14.2.0, esp-14.2.0_20260121 | `--version` berhasil |
| Esptool Arduino | 5.3.1 | Perintah versi berhasil |
| Git | 2.54.0.windows.1 | Terverifikasi |
| CMake | 4.4.4 | Terverifikasi |
| Ninja | 1.13.2 | Terverifikasi |
| DTC | 1.6.1 | Terverifikasi |
| gperf | 3.1 | Terverifikasi |
| West | 1.5.0 | Global dan venv Zephyr terpasang |
| VS Code | 1.105.1 x64 | CLI versi berhasil |
| 7-Zip | 26.06 x64 | Perintah informasi berhasil |

Arduino CLI berada di instalasi Arduino IDE, belum di PATH; tidak perlu
memasang ulang. FreeRTOS tidak perlu diinstal sebagai library Arduino terpisah.
Library MAX6675 belum dipasang karena pilihan driver termasuk tahap firmware.

WSL Ubuntu tersedia tetapi bukan jalur utama: Python 3.14.4, CMake 4.2.3,
Ninja tidak ditemukan pada PATH. Tidak mengubah konfigurasi WSL.

## Environment Python PC

| Dependency | Versi terpasang |
|---|---|
| pyserial | 3.5 |
| PyQt6 | 6.12.1 |
| pyqtgraph | 0.14.0 |
| numpy | 2.5.5 |
| pytest | 9.2.0 |

Seluruh dependency berada di `.venv`; versi transitif direkam pada
`requirements-lock.txt`. Nilai QT_VERSION_STR yang dilaporkan binding adalah
6.12.0; runtime aktual `qVersion()` adalah 6.12.1. SciPy/pandas belum diperlukan;
NumPy cukup untuk persiapan analisis.
Tool pembacaan PDF dipisahkan dari dependency aplikasi.

Hasil pemeriksaan aktual:

- `pip check`: lulus, tidak ada dependency rusak.
- Import PyQt6/PyQtGraph/NumPy/pyserial: lulus.
- Pembuatan plot dan grab gambar offscreen: lulus.
- Serial `loop://`, tulis/baca payload identik: lulus.
- Skrip `scripts/verify_environment.py`: exit 0 dan menghasilkan JSON lokal.

Hasil tersebut bukan pengujian GUI proyek, sensor, USB board, UART antarboard,
firmware, determinisme maupun respons termal. Tidak ada aplikasi yang dibuat.

## Identifikasi hardware

Enumerasi pyserial mendeteksi COM4 sampai COM13, seluruhnya berdeskripsi
Standard Serial over Bluetooth link. Tidak ada USB VID/PID pada daftar ini.
Tidak ada port yang ditetapkan sebagai ESP32 #1/#2. Tipe board, SoC, modul,
jumlah core, flash/PSRAM dan pinout belum terverifikasi.

Konfigurasi `config/hardware.example.json` menggunakan null dan
`hardware_verified: false`. Setelah perangkat tersedia, identifikasi satu
board per giliran, cocokkan label fisik dan USB VID/PID, lalu pastikan SoC
serta pinout sebelum menetapkan FQBN/target dan port. Tidak dilakukan reset,
erase atau flash pada pemeriksaan ini.

## Zephyr

Workspace dipisahkan dari OneDrive di direktori `zephyrproject` pada home
pengguna. Venv toolchain terpisah dari venv GUI. Source dipilih pada tag
v4.5.0; SDK_VERSION upstream menyatakan 1.0.1.

SDK minimal 1.0.1 dan toolchain GNU Xtensa ESP32 serta ESP32-S3 sudah diunduh
dari rilis resmi sdk-ng. SHA-256 ketiga arsip cocok dengan digest metadata
GitHub; ekstraksi berhasil dan paket SDK didaftarkan pada registry CMake user.
Kedua executable GCC melaporkan 14.3.0 dan lulus kompilasi fungsi C sederhana
menjadi object file. Ini bukan build aplikasi Zephyr maupun firmware proyek.
Pilihan dua toolchain merupakan persiapan offline, bukan penetapan board.

Dependency `requirements-base.txt` dari tag v4.5.0 dipasang dalam venv Zephyr;
`pip check` lulus. Versi lengkap direkam pada `docs/zephyr-python-lock.txt`.
Tidak mengubah PATH permanen ataupun execution policy. Skrip
`scripts/use_zephyr.ps1` memilih environment hanya pada proses PowerShell saat
ini dan menolak source/SDK yang belum lengkap.

Hasil akhir source/workspace:

- Zephyr tag `v4.5.0`, commit `41d10b59730406bbab4ca9f1fbbe9e96aafb4966`.
- Checkout terfilter/sparse untuk direktori pengembangan: arch, boards, cmake,
  drivers, dts, include, kernel, lib, misc, modules, scripts, share, snippets,
  soc, submanifests, subsys dan samples/hello_world. Dokumen dan suite pengujian
  upstream tidak diunduh seluruhnya. Source tidak dimodifikasi (`git status`
  bersih pada saat diperiksa).
- HAL Espressif checkout sesuai manifest:
  `cc81db00233af6020f2fea9fbb0d0098fb3d0d86`.
- Dependency HAL dipasang; esptool 5.7.0 pada venv Zephyr lulus perintah versi.
- `west boards` dan `west boards --all-targets` berhasil.
- `west zephyr-export` dan registrasi SDK CMake berhasil.
- `scripts/use_zephyr.ps1` diuji dari root proyek: West dapat menemukan workspace
  dan menampilkan katalog target.

Contoh target yang benar-benar tercantum pada katalog versi ini:

| Board katalog | Target procpu |
|---|---|
| ESP32-DevKitC | `esp32_devkitc/esp32/procpu` |
| ESP32-S3-DevKitC | `esp32s3_devkitc/esp32s3/procpu` |
| DOIT ESP32 DevKit V1 | `doit_esp32_devkit_v1/esp32/procpu` |

Ketiganya juga memiliki target appcpu. Informasi katalog bukan bukti bahwa
board pengguna termasuk salah satunya, atau bahwa aplikasi akan menggunakan
dua CPU. SMP/affinity perlu konfigurasi dan pengujian pada tahap firmware.

Hanya HAL yang relevan dipasang, bukan seluruh modul lintas vendor dalam
manifest. Binary blob radio Wi-Fi/Bluetooth belum diunduh; komunikasi proyek
direncanakan UART. Jika fitur radio atau konfigurasi target kelak memerlukannya,
ambil blob/modul yang sesuai sebelum build. Tidak ada build aplikasi Zephyr
yang diklaim lulus pada tahap ini.

Penggunaan ulang dari root proyek:

```powershell
. .\scripts\use_zephyr.ps1
west --version
west boards --all-targets --name '^(esp32_devkitc|esp32s3_devkitc|doit_esp32_devkit_v1)$'
python -m pip check
```

Perintah tersebut memilih Python venv Zephyr untuk terminal itu. Untuk
verifikasi PC, tetap panggil `.\.venv\Scripts\python.exe` secara eksplisit.

Acuan resmi: https://docs.zephyrproject.org/latest/develop/getting_started/index.html
dan source https://github.com/zephyrproject-rtos/zephyr/tree/v4.5.0.
Target dari katalog tidak berarti identitas board fisik sudah diketahui.

## Batas penyelesaian

Persiapan software offline selesai dengan batas verifikasi di atas. Struktur,
dependency PC, source RTOS, SDK dan compiler tersedia; uji dependency, Qt
offscreen, serial loopback, kompilasi object, dan katalog target lulus.

Tahap persiapan hardware tetap menunggu kedua board: identitas, dual-core,
port dan pin belum dapat disahkan. Build firmware, upload dan GUI berada di
luar tahap ini. Virtual oscilloscope belum mendapat persetujuan dosen sebagai
pengganti osiloskop; sequential baseline juga belum dinyatakan diterima.
