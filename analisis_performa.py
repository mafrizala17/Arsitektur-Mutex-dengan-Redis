import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import race_condition  as t1
import redis_mutex   as t2

TIKET  = 100
REQ    = 500

t1.TOTAL_TIKET   = TIKET
t1.TOTAL_REQUEST = REQ
t2.TOTAL_TIKET   = TIKET
t2.TOTAL_REQUEST = REQ


def analisis_overhead(waktu_tanpa: float, waktu_dengan: float):
    overhead_pct = ((waktu_dengan - waktu_tanpa) / waktu_tanpa) * 100
    print("\n" + "=" * 60)
    print("   TAHAP 4 — ANALISIS PERFORMA & OVERHEAD")
    print("=" * 60)
    print(f"\n  ⏱️  Tanpa Mutex (Race Condition) : {waktu_tanpa:.4f} detik")
    print(f"  ⏱️  Dengan Redis Mutex           : {waktu_dengan:.4f} detik")
    print(f"  📈  Overhead                     : +{overhead_pct:.1f}%")

    print("""
── Mengapa Ada Overhead? ────────────────────────────────────
  1. Network Round-Trip ke Redis
     Setiap acquire & release lock = 2 × network call ke Redis.
     Dengan 100 tiket & 500 thread, itu ratusan round-trip tambahan.

  2. Serialisasi (Antrian Thread)
     Tanpa lock: semua thread jalan paralel penuh (chaos).
     Dengan lock: thread antre — hanya 1 masuk Critical Section
     pada satu waktu → total waktu naik secara proporsional.

  3. Retry & Jitter
     Thread yang gagal acquire lock menunggu & mencoba ulang,
     menambah latensi total.

── Mengapa Overhead Ini Krusial? ───────────────────────────
  ✅  Integritas Data Terjaga
      Tanpa lock → tiket bisa "terjual" ke 2 orang sekaligus
      (double booking). Ini kerugian nyata — finansial & reputasi.

  ✅  Konsistensi di Sistem Terdistribusi
      Redis lock bekerja lintas proses & server. Satu aplikasi
      di Server A tidak akan bentrok dengan Server B.

  ✅  Recoverable jika Crash
      Lock dengan TTL (EX) otomatis lepas jika proses mati —
      sistem tidak deadlock selamanya.

  📌  Kesimpulan: Overhead ~{:.0f}% adalah harga yang sangat
      wajar untuk menghilangkan risiko oversell, fraud, dan
      ketidakkonsistenan data pada platform tiket high-traffic.
""".format(overhead_pct))
    print("=" * 60)


if __name__ == "__main__":
    print("\n🎟️  Concert Ticket Platform — Full Simulation\n")

    # ── Tahap 1 ─────────────────────────────────────────────
    # Reset global state Tahap 1
    t1.sisa_tiket    = t1.TOTAL_TIKET
    t1.tiket_terjual = 0
    t1.pembeli_sukses.clear()
    t1.stats.update({"sukses": 0, "gagal_habis": 0, "anomali_negatif": 0})
    waktu_tanpa = t1.jalankan_simulasi()

    print()

    # ── Tahap 2 & 3 ─────────────────────────────────────────
    waktu_dengan = t2.jalankan_simulasi()

    if waktu_tanpa and waktu_dengan:
        analisis_overhead(waktu_tanpa, waktu_dengan)
