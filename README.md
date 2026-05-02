# 🎟️ Concert Ticket — Race Condition & Redis Mutex Demo

Simulasi platform e-commerce tiket konser dengan **High Concurrency**,
demonstrasi **Race Condition**, dan solusi **Distributed Mutex** via Redis.

---

## Struktur File

```
concert_ticket/
├── tahap1_race_condition.py     # Tahap 1 — Simulasi tanpa locking
├── tahap2_3_redis_mutex.py      # Tahap 2 & 3 — Redis Mutex + Verifikasi
├── tahap4_analisis_performa.py  # Tahap 4 — Perbandingan performa
└── requirements.txt
```

---

## Cara Menjalankan

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Jalankan Redis
```bash
# Opsi A — Redis lokal
redis-server

# Opsi B — Docker
docker run -d -p 6379:6379 redis:latest
```

### 3. Jalankan Per-Tahap

```bash
# Hanya Tahap 1 (Race Condition)
python tahap1_race_condition.py

# Hanya Tahap 2 & 3 (Mutex + Verifikasi)
python tahap2_3_redis_mutex.py

# Semua tahap sekaligus + Analisis Performa
python tahap4_analisis_performa.py
```

---

## Konsep Kunci

### Race Condition (Tahap 1)
```
Thread A: baca sisa=5 ──┐
Thread B: baca sisa=5 ──┼── BERSAMAAN
Thread A: sisa=5-1=4 ──┘
Thread B: sisa=5-1=4   ← seharusnya 3! OVERBOOKED!
```

### Mutex via Redis SET NX (Tahap 2)
```
P / Wait:
  SET concert:mutex_lock <uuid> NX EX 5
  → hanya 1 thread berhasil, sisanya retry

Critical Section:
  GET sisa_tiket → DECR sisa_tiket → LOG pemilik

V / Signal:
  DEL concert:mutex_lock  (hanya jika owner = uuid kita)
```

### Identifikasi Critical Section
Baris kode yang merupakan Critical Section (harus dilindungi):
```python
stok = int(r.get(KEY_TIKET))     # READ
if stok > 0:
    sisa = r.decr(KEY_TIKET)     # WRITE ← CS
    r.rpush(KEY_LOG_TERJUAL, …)  # WRITE ← CS
```

---

## Hasil yang Diharapkan

| Metrik                  | Tanpa Mutex        | Dengan Redis Mutex |
|-------------------------|--------------------|--------------------|
| Sisa tiket akhir        | Negatif / Acak     | Tepat 0            |
| Tiket dijual            | > stok (overbooked)| = stok             |
| Tiket duplikat          | Ada                | Tidak ada          |
| Data konsisten          | ❌                  | ✅                  |
| Kecepatan               | Lebih cepat        | Sedikit lebih lambat |
