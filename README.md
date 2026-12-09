# 🏏 TATA IPL 2026 Auction Simulation & Analytics Platform

Enterprise full-stack IPL Player Auction simulation, analytics, and bidding system with real-time WebSocket updates, distributed concurrency locking, RBAC security, and comprehensive Data Structures & Algorithms.

---

## 🛠️ Production Technology Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js (App Router), React 19, TypeScript, Tailwind CSS, Recharts |
| **Backend** | Python 3.12, FastAPI (Async), Gunicorn + Uvicorn workers, Pydantic v2 |
| **Database** | Supabase PostgreSQL (`xglcxxcluntkwfsuhfqx.supabase.co`), Async SQLAlchemy 2.0 (`asyncpg`), Alembic, PgBouncer (`statement_cache_size=0`) |
| **Cache & Locks** | Redis (`redis.asyncio`) — Pool caching, distributed `SET NX PX` bid locks, Pub/Sub fan-out |
| **Background Jobs & ETL** | Celery + Redis, Pandas + NumPy |
| **APIs** | Versioned REST (`/api/v1/*`) + Live WebSocket (`/ws/v1/auction`) |
| **Security** | JWT (Access + Rotating Refresh Tokens), RBAC (`admin`, `auctioneer`, `franchise`, `viewer`), SlowAPI Rate Limiting, CORS, HTTPS/TLS (Nginx + HSTS) |

---

## 🧠 Data Structures & Algorithms Implemented (`dsa/`)

Every algorithm in `dsa/` is actively wired into the FastAPI endpoints and Next.js UI:

1. **Merge Sort** ([`dsa/merge_sort.py`](file:///d:/IPL%20Auction%20Project/dsa/merge_sort.py)) — $O(n \log n)$ stable Divide & Conquer for Orange Cap (`runs`), Purple Cap (`wickets`), and Base Price tiers (`Capped` & `Uncapped` separated pools).
2. **Quick Sort (Median-of-3)** ([`dsa/quick_sort.py`](file:///d:/IPL%20Auction%20Project/dsa/quick_sort.py)) — $O(n \log n)$ pivot partitioning for Batting Average & Strike Rate rankings.
3. **Binary Search** ([`dsa/search.py`](file:///d:/IPL%20Auction%20Project/dsa/search.py)) — $O(\log n)$ budget bracket filtering (`binary_search_price_range`) and $O(\log S)$ official BCCI bid increment slab resolution (`binary_search_bid_slab`).
4. **Trie (Prefix Tree)** ([`dsa/trie.py`](file:///d:/IPL%20Auction%20Project/dsa/trie.py)) — $O(L)$ instant token autocomplete (`/api/v1/players/autocomplete?q=...`).
5. **Binary Min-Heap & Priority Queue** ([`dsa/heap_pq.py`](file:///d:/IPL%20Auction%20Project/dsa/heap_pq.py)) — $O(n \log k)$ Top-K Value Steals recommender (`/api/v1/analytics/top-value`) and auction presentation priority ordering (`AuctionNominationHeap`).
6. **0/1 Knapsack Dynamic Programming** ([`dsa/knapsack_dp.py`](file:///d:/IPL%20Auction%20Project/dsa/knapsack_dp.py)) — Purse-, slot-, and overseas-constrained optimal squad recommendation solver (`/api/v1/teams/{code}/recommend-squad`).
7. **Stack (LIFO) & Deque (FIFO)** ([`dsa/structures.py`](file:///d:/IPL%20Auction%20Project/dsa/structures.py)) — Live paddle bid history stack (stored in Redis) and Unsold-at-End FIFO rotation queue (`AuctionPlayerQueue`).
8. **Hash Map Indexing (`dict`)** ([`dsa/search.py`](file:///d:/IPL%20Auction%20Project/dsa/search.py)) — $O(1)$ ID index lookups.

---

## ⚙️ Connect Your Supabase PostgreSQL Database

Your `.env` already includes `SUPABASE_URL`. To run **Async SQLAlchemy + PgBouncer + Alembic** directly against your live Supabase PostgreSQL instance (`xglcxxcluntkwfsuhfqx.supabase.co`), copy `.env.example` keys into `.env` and fill in your **Supabase Database Password** from *Supabase Dashboard → Project Settings → Database → Connection string*:

```ini
DATABASE_URL=postgresql+asyncpg://postgres.xglcxxcluntkwfsuhfqx:YOUR_DB_PASSWORD@aws-0-ap-south-1.pooler.supabase.com:6543/postgres
DIRECT_DATABASE_URL=postgresql+asyncpg://postgres:YOUR_DB_PASSWORD@db.xglcxxcluntkwfsuhfqx.supabase.co:5432/postgres
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=your-256bit-random-secret
```

Then either:
- Run Alembic migrations against your live Supabase database:
```bash
cd backend
alembic upgrade head
```
- **OR** paste [`backend/supabase_upgrade.sql`](file:///d:/IPL%20Auction%20Project/backend/supabase_upgrade.sql) directly into **Supabase Dashboard → SQL Editor** (non-destructively adds `auction_state`, `users`, `refresh_tokens`, indexes, and sequence syncs while preserving all 255 existing players and 10 teams).

---

## 🚀 Running Locally

### 1. Backend API (FastAPI + Uvicorn)
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```
Open interactive Swagger docs at `http://127.0.0.1:8000/api/docs`.

### 2. Celery Background Worker (Optional locally; runs inline fallback if offline)
```bash
cd backend
celery -A app.workers.celery_app:celery_app worker --loglevel=info
```

### 3. Frontend UI (Next.js App Router + Tailwind + Recharts)
```bash
cd frontend
npm run dev
```
Open `http://localhost:3000`.

### 4. Production Stack via Docker Compose (Redis + Gunicorn/Uvicorn + Celery + Next.js + Nginx HTTPS)
```bash
docker compose -f infra/docker-compose.yml up --build
```

---

## 🔐 Demo RBAC Credentials
| Role | Email | Password | Permissions |
|---|---|---|---|
| **Admin** | `admin@ipl.local` | `ipladmin2026` | Player CRUD, Reset Auction, Mode Toggle, Retentions |
| **Auctioneer** | `auctioneer@ipl.local` | `auction2026` | Nominate, Hammer (`SOLD`/`UNSOLD`), Fast-Forward Sim |
| **Franchise** | `csk@ipl.local` .. `pbks@ipl.local` | `franchise2026` | Raise Paddle, RTM, Retain/Release (Own Team Only) |
| **Viewer** | `viewer@ipl.local` | `viewer2026` | Read-only Pools, Dossiers & WebSocket Live View |

---

## ✅ Automated Testing
```bash
python -m pytest backend/tests/test_api_and_dsa.py -v
cd frontend && npx tsc --noEmit && npm run build
```
