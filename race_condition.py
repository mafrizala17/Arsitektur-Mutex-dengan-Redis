import threading
import time
import random

# ─── Konfigurasi ────────────────────────────────────────────
TOTAL_TIKET    = 100   # stok awal tiket
TOTAL_REQUEST  = 500   # jumlah pembeli konkuren

# ─── State Global (sengaja tidak dilindungi) ─────────────────
sisa_tiket   = TOTAL_TIKET
tiket_terjual = 0
pembeli_sukses = []   # (user_id, tiket_ke)
lock_log = threading.Lock()   # hanya untuk logging yang aman

# ─── Statistik ──────────────────────────────────────────────
stats = {
    "sukses": 0,
    "gagal_habis": 0,
    "anomali_negatif": 0,
}


def beli_tiket(user_id: int):
    global sisa_tiket, tiket_terjual

    stok_sekarang = sisa_tiket

    # Simulasikan latency jaringan / DB (memperbesar peluang race)
    time.sleep(random.uniform(0.0001, 0.001))

    # ── CHECK ────────────────────────────────────────────────
    if stok_sekarang > 0:
        # ── WRITE (tidak aman, bisa ditulis banyak thread bersamaan) ──
        sisa_tiket    -= 1          # ← CRITICAL SECTION (tanpa perlindungan!)
        tiket_ke       = tiket_terjual + 1
        tiket_terjual += 1

        with lock_log:
            pembeli_sukses.append((user_id, tiket_ke))
            stats["sukses"] += 1

            # Deteksi anomali
            if sisa_tiket < 0:
                stats["anomali_negatif"] += 1
    else:
        with lock_log:
            stats["gagal_habis"] += 1


def jalankan_simulasi():
    print("=" * 60)
    print("   TAHAP 1 — RACE CONDITION (TANPA LOCKING)")
    print("=" * 60)
    print(f"  Stok Tiket Awal : {TOTAL_TIKET}")
    print(f"  Jumlah Request  : {TOTAL_REQUEST} pembeli konkuren")
    print("-" * 60)

    threads = [
        threading.Thread(target=beli_tiket, args=(i,), daemon=True)
        for i in range(TOTAL_REQUEST)
    ]

    t0 = time.perf_counter()

    # Lepaskan semua thread hampir bersamaan (memperbesar race window)
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    elapsed = time.perf_counter() - t0

    # ── Tampilkan Hasil ──────────────────────────────────────
    print(f"\n  ✅  Transaksi sukses      : {stats['sukses']}")
    print(f"  ❌  Gagal (stok habis)    : {stats['gagal_habis']}")
    print(f"  ⚠️   Sisa tiket akhir      : {sisa_tiket}  "
          f"{'← ANOMALI NEGATIF!' if sisa_tiket < 0 else ''}")
    print(f"  🔢  tiket_terjual counter : {tiket_terjual}")
    print(f"  ⏱️   Waktu eksekusi        : {elapsed:.4f} detik")
    print()

    # Cek konsistensi
    jumlah_pemilik = len(pembeli_sukses)
    tiket_unik     = len({t[1] for t in pembeli_sukses})
    duplikat       = jumlah_pemilik - tiket_unik

    print("── Analisis Konsistensi ─────────────────────────────")
    print(f"  Total transaksi terekam  : {jumlah_pemilik}")
    print(f"  Tiket ID unik            : {tiket_unik}")
    print(f"  Tiket ID duplikat        : {duplikat}  "
          f"{'← OVERBOOKED!' if duplikat > 0 else ''}")
    print(f"  Tiket terjual > stok?    : "
          f"{'YA ← RACE CONDITION TERDETEKSI! 🚨' if stats['sukses'] > TOTAL_TIKET else 'Tidak (belum terdeteksi pada run ini)'}")
    print(f"  Anomali sisa negatif     : {stats['anomali_negatif']} kali")

    print("\n── Kesimpulan ───────────────────────────────────────")
    if stats["sukses"] > TOTAL_TIKET or sisa_tiket < 0 or duplikat > 0:
        print("  ❌ DATA TIDAK KONSISTEN — Race Condition terbukti!")
        print("     Tanpa locking, beberapa thread membaca stok yang sama,")
        print("     lalu keduanya mengurangi → tiket dijual melebihi stok.")
    else:
        print("  ⚠️  Race condition tidak tampak pada run ini.")
        print("     Coba tingkatkan TOTAL_REQUEST atau ulangi beberapa kali.")

    print("=" * 60)
    return elapsed


if __name__ == "__main__":
    jalankan_simulasi()
