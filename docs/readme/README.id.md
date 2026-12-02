# TouchDesigner Web UI

[Bahasa Inggris dan bahasa lain](../../README.md)

Buat antarmuka HTML untuk kios, instalasi, dan layar interaktif di TouchDesigner. Tulis halaman dengan HTML, CSS, dan JSON. Ekstensi bootstrap menyusun jaringan, Web Render TOP menampilkan halaman, dan WebSocket lokal meneruskan peristiwa tombol serta perubahan parameter.

## Mulai cepat

1. Klon atau unduh repositori dan pertahankan struktur foldernya.
2. Buka [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) di TouchDesigner dan cari COMP bootstrap. Untuk menambahkannya ke proyek yang sudah ada, ikuti [Panduan penyiapan](../../SETUP_GUIDE.md).
3. Pada **Settings → Project Path**, pilih folder repositori yang berisi `core/`, `pages/`, dan `td_python/`. Gunakan `/` pada jalurnya.
4. Tekan **Build** dan lihat gambar keluaran di `transitions_out`. Untuk mencoba tombol, aktifkan **Viewer Active** pada Container COMP yang berisi antarmuka, lalu klik di dalam penampilnya.

[Panduan pengoperasian (bahasa Inggris)](../OPERATING_GUIDE.md) · [Tutorial dasbor (bahasa Inggris)](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

Contoh berjalan dari `start_page` melalui `page_one` ke `end_page`. Integrasi memerlukan TouchDesigner dengan Web Render TOP dan Web Server DAT. Konfigurasi bawaan tidak membutuhkan kunci API.

## Menyesuaikan proyek

Edit `pages/<name>/index.html` beserta CSS-nya untuk tata letak, `content.json` untuk teks, posisi, dan terjemahan, serta `core/master.json` untuk tema dan pengaturan bersama. Nilai `data-td-id` pada HTML harus sesuai dengan kunci di `content.json`. Komponen yang dapat digunakan kembali ada di `core/components/` dan ekstensi ada di `td_python/`.

Untuk menambah halaman, buat folder berisi `index.html` dan `content.json`, lalu tekan **Rebuild**. Simpan proyek dan letakkan perubahan khusus di luar operator yang dibuat otomatis karena **Rebuild** akan menggantinya. Lihat [Panduan pengembang](../../DEVELOPER_GUIDE.md) untuk navigasi, efek, terjemahan, dan analitik.

## Pratinjau di peramban

Jika Python 3 sudah terpasang, jalankan perintah ini dari folder utama repositori.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Buka `http://127.0.0.1:8000/pages/start_page/` untuk melihat HTML dan JSON. Uji navigasi, transisi, sinkronisasi parameter, dan analitik CSV di TouchDesigner. WebSocket dirancang untuk digunakan pada komputer yang sama.

## Masukan dan lisensi

[Buat laporan di GitHub](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues) dan sertakan versi build TouchDesigner, sistem operasi, serta langkah mengulangi masalahnya.

Font [Inter](../../assets/fonts/Inter-OFL.txt) dan [Orbitron](../../assets/fonts/Orbitron-OFL.txt) disertakan dengan SIL Open Font License 1.1. Kode proyek saat ini belum memiliki lisensi umum.
