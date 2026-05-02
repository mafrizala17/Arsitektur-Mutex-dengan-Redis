import redis
import threading
import time
import uuid
import random

# ─── Konfigurasi Redis ───────────────────────────────────────
REDIS_HOST  = "localhost"
REDIS_PORT  = 6379
REDIS_DB    = 0

# ─── Key Redis ───────────────────────────────────────────────
KEY_TIKET       = "concert:sisa_tiket"
KEY_MUTEX       = "concert:mutex_lock"
KEY_LOG_TERJUAL = "concert:log_terjual"   # Redis List untuk audit log

# ─── Konfigurasi Simulasi ────────────────────────────────────
TOTAL_TIKET   = 100
TOTAL_REQUEST = 500
LOCK_TIMEOUT  = 5        # detik — auto-expire jika proses crash
LOCK_RETRY    = 20       # maks. percobaan acquire lock
LOCK_WAIT     = 0.05     # detik antar retry

# ─── Redis Client ─────────────────────────────────────────────
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB,
                decode_responses=True)

# ─── Thread-safe logging ──────────────────────────────────────
lock_log = threading.Lock()
stats = {"sukses": 0, "gagal_habis": 0, "gagal_lock": 0}


# ════════════════════════════════════════════════════════════════
#  DISTRIBUTED MUTEX  —  menggunakan Redis SET NX
# ════════════════════════════════════════════════════════════════

def acquire_lock(lock_key: str, owner_id: str, timeout: int = LOCK_TIMEOUT) -> bool:

    for _ in range(LOCK_RETRY):
        # SET NX EX — atomic operation di Redis
        result = r.set(lock_key, owner_id, nx=True, ex=timeout)
        if result:
            return True
        time.sleep(LOCK_WAIT + random.uniform(0, 0.01))  # jitter kecil
    return False


def release_lock(lock_key: str, owner_id: str) -> bool:

    lua_script = """
    if redis.call("GET", KEYS[1]) == ARGV[1] then
        return redis.call("DEL", KEYS[1])
    else
        return 0
    end
    """
    result = r.eval(lua_script, 1, lock_key, owner_id)
    return bool(result)


# ════════════════════════════════════════════════════════════════
#  PROSES PEMBELIAN TIKET  —  dengan Mutex
# ════════════════════════════════════════════════════════════════

def beli_tiket_aman(user_id: int):

    owner_id = str(uuid.uuid4())

    # ── P: Acquire Lock ────────────────────────────────────
    acquired = acquire_lock(KEY_MUTEX, owner_id)
    if not acquired:
        with lock_log:
            stats["gagal_lock"] += 1
        return

    try:
        # ══ CRITICAL SECTION START ════════════════════════
        stok = int(r.get(KEY_TIKET) or 0)

        # Simulasikan latency DB (sama seperti Tahap 1, tapi kini aman)
        time.sleep(random.uniform(0.0001, 0.001))

        if stok > 0:
            sisa = r.decr(KEY_TIKET)           # atomic decrement
            nomor_tiket = TOTAL_TIKET - sisa   # nomor urut tiket

            # Catat ke Redis List sebagai audit trail
            r.rpush(KEY_LOG_TERJUAL,
                    f"user:{user_id}|tiket:{nomor_tiket}|sisa:{sisa}")

            with lock_log:
                stats["sukses"] += 1
        else:
            with lock_log:
                stats["gagal_habis"] += 1
        # ══ CRITICAL SECTION END ══════════════════════════

    finally:
        # ── V: Release Lock (selalu dijalankan, bahkan jika error) ─
        release_lock(KEY_MUTEX, owner_id)


# ════════════════════════════════════════════════════════════════
#  VERIFIKASI KONSISTENSI  (Tahap 3)
# ════════════════════════════════════════════════════════════════

def verifikasi_konsistensi():

    print("\n── Verifikasi Konsistensi (Tahap 3) ─────────────────")

    sisa_akhir    = int(r.get(KEY_TIKET) or -999)
    log_entries   = r.lrange(KEY_LOG_TERJUAL, 0, -1)

    # Parse log
    tiket_ke_user = {}   # nomor_tiket → user_id
    duplikat = []

    for entry in log_entries:
        parts = dict(kv.split(":") for kv in entry.split("|"))
        uid   = parts.get("user")
        tiket = parts.get("tiket")

        if tiket in tiket_ke_user:
            duplikat.append((tiket, tiket_ke_user[tiket], uid))
        else:
            tiket_ke_user[tiket] = uid

    user_unik  = len({v for v in tiket_ke_user.values()})
    tiket_unik = len(tiket_ke_user)

    print(f"  Sisa tiket di Redis        : {sisa_akhir}  "
          f"{'← OK ✅' if sisa_akhir == 0 else '← ANOMALI ⚠️'}")
    print(f"  Total transaksi di log     : {len(log_entries)}")
    print(f"  Tiket ID unik              : {tiket_unik}")
    print(f"  Pembeli unik               : {user_unik}")
    print(f"  Tiket duplikat (overbooked): {len(duplikat)}  "
          f"{'← OK ✅' if not duplikat else '← OVERBOOKED ⚠️'}")

    if sisa_akhir == 0 and not duplikat and tiket_unik == TOTAL_TIKET:
        print("\n  ✅ DATA KONSISTEN — Mutex berhasil mencegah Race Condition!")
    else:
        print("\n  ❌ DATA TIDAK KONSISTEN — Periksa implementasi lock.")

    # Tampilkan 5 entri log pertama sebagai contoh
    print("\n  Contoh 5 entri audit log:")
    for e in log_entries[:5]:
        print(f"    {e}")


# ════════════════════════════════════════════════════════════════
#  MAIN RUNNER
# ════════════════════════════════════════════════════════════════

def reset_redis():
    r.set(KEY_TIKET, TOTAL_TIKET)
    r.delete(KEY_MUTEX)
    r.delete(KEY_LOG_TERJUAL)


def jalankan_simulasi():
    # ── Cek koneksi Redis ────────────────────────────────────
    try:
        r.ping()
    except redis.ConnectionError:
        print("❌ Tidak dapat terhubung ke Redis!")
        print(f"   Pastikan Redis berjalan di {REDIS_HOST}:{REDIS_PORT}")
        print("   Jalankan: redis-server  (atau: docker run -p 6379:6379 redis)")
        return None

    # ── Inisialisasi ─────────────────────────────────────────
    reset_redis()
    stats.update({"sukses": 0, "gagal_habis": 0, "gagal_lock": 0})

    print("=" * 60)
    print("   TAHAP 2 & 3 — MUTEX DENGAN REDIS DISTRIBUTED LOCK")
    print("=" * 60)
    print(f"  Stok Tiket Awal  : {TOTAL_TIKET}")
    print(f"  Jumlah Request   : {TOTAL_REQUEST} pembeli konkuren")
    print(f"  Lock Key         : {KEY_MUTEX}")
    print(f"  Lock Timeout     : {LOCK_TIMEOUT} detik")
    print(f"  Max Retry Lock   : {LOCK_RETRY} × {LOCK_WAIT}s")
    print("-" * 60)
    print("  Menjalankan simulasi…")

    threads = [
        threading.Thread(target=beli_tiket_aman, args=(i,), daemon=True)
        for i in range(TOTAL_REQUEST)
    ]

    t0 = time.perf_counter()

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    elapsed = time.perf_counter() - t0

    # ── Hasil ────────────────────────────────────────────────
    sisa_redis = int(r.get(KEY_TIKET) or -1)
    print(f"\n  ✅  Transaksi sukses      : {stats['sukses']}")
    print(f"  ❌  Gagal (stok habis)    : {stats['gagal_habis']}")
    print(f"  ⏳  Gagal dapat lock      : {stats['gagal_lock']}")
    print(f"  🗂️   Sisa tiket di Redis   : {sisa_redis}")
    print(f"  ⏱️   Waktu eksekusi        : {elapsed:.4f} detik")

    verifikasi_konsistensi()

    print("=" * 60)
    return elapsed


if __name__ == "__main__":
    jalankan_simulasi()
