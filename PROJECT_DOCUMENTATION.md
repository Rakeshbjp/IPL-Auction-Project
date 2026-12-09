# 🏏 TATA IPL 2026 AUCTION SIMULATION & ANALYTICS SYSTEM
## Enterprise Technical & Architectural Documentation (v2.0)

---

## 1. EXECUTIVE OVERVIEW

The **TATA IPL 2026 Auction Simulation & Analytics System** is a production-grade, full-stack web platform modeling the official Indian Premier League (IPL) Player Auction across **255 real cricket players** and **10 franchises** (`CSK`, `MI`, `RCB`, `KKR`, `RR`, `SRH`, `GT`, `LSG`, `DC`, `PBKS`).

### Core Architecture Upgrade
* **Decoupled Modern UI**: Rebuilt on **Next.js (App Router)**, **React 19**, **TypeScript**, **Tailwind CSS**, and **Recharts** visualizations.
* **High-Concurrency Async API**: Powered by **Python 3.12**, **FastAPI (Async)**, **Gunicorn + Uvicorn workers**, and **Pydantic v2** strict validation.
* **Enterprise Persistence & Pooling**: **Supabase PostgreSQL** (`xglcxxcluntkwfsuhfqx.supabase.co`) via **Async SQLAlchemy 2.0 (`asyncpg`)**, **PgBouncer** (`statement_cache_size=0`), and **Alembic** versioned migrations.
* **Caching, Locks & Real-Time Pub/Sub**: **Redis** handles hot player pool caching, distributed bid locks (`SET NX PX`), rate-limiting counters, idempotency deduplication, and multi-worker WebSocket broadcasting (`/ws/v1/auction`).
* **Background Processing & Data Science**: **Celery + Redis** offloads async franchise audit generation and CSV ingestion pipelines built on **Pandas + NumPy**.
* **Zero-Trust Security**: **JWT (Access + Rotating Refresh)** authentication, **RBAC** (`admin`, `auctioneer`, `franchise`, `viewer`), **SlowAPI Rate Limiting**, strict **CORS**, and **HTTPS/TLS + HSTS** via Nginx (`infra/nginx/nginx.conf`).

---

## 2. ARCHITECTURE DIAGRAM

```
                     +------------------------------------------+
                     |          Nginx Reverse Proxy             |
                     |    HTTPS/TLS 1.3 + HSTS + WSS Upgrade    |
                     +--------------------+---------------------+
                                          |
                 +------------------------+------------------------+
                 |                                                 |
                 v                                                 v
+---------------------------------+             +--------------------------------------+
|    Next.js 15 App Router UI     |  REST / WS  |   FastAPI + Gunicorn/Uvicorn Workers |
|  React • TypeScript • Tailwind  |<----------->|  Pydantic v2 • JWT • RBAC • SlowAPI  |
|        Recharts Analytics       |             |        DSA Engine (8 Modules)        |
+---------------------------------+             +------------------+-------------------+
                                                                   |
                        +------------------------------------------+---------------------+
                        |                                          |                     |
                        v                                          v                     v
         +------------------------------+          +------------------------+  +---------------------+
         |  Supabase PostgreSQL +       |          |         Redis          |  |  Celery Workers     |
         |  PgBouncer + Asyncpg         |          |  Cache + Bid Locks +   |  |  Pandas + NumPy     |
         |  SQLAlchemy 2.0 + Alembic    |          |  Pub/Sub WebSockets    |  |  Audit & CSV ETL    |
         +------------------------------+          +------------------------+  +---------------------+
```

---

## 3. PRODUCTION API SPECIFICATION (`/api/v1` & `/ws/v1`)

### Authentication (`/api/v1/auth`)
* `POST /api/v1/auth/login` — Rate-limited login issuing 15-min Access JWT & 7-day HttpOnly Refresh Token.
* `POST /api/v1/auth/refresh` — Refresh token rotation with JTI revocation tracking in PostgreSQL & Redis.
* `POST /api/v1/auth/logout` — Revokes active Access + Refresh JTIs immediately.
* `GET /api/v1/auth/me` — Returns authenticated user profile & RBAC franchise bindings.

### Players & DSA Pools (`/api/v1/players`)
* `GET /api/v1/players` — Supports `cap=all|capped|uncapped`, `role=Batsman|Bowler|Allrounder|Wicketkeeper`, `min_price`/`max_price` (Binary Search), `sort`, `order`, `algo=merge_sort|quick_sort`, and pagination. Batters default to Runs ↓; Bowlers default to Wickets ↓.
* `GET /api/v1/players/autocomplete` — $O(L)$ Trie prefix search.
* `GET /api/v1/players/{id}` — $O(1)$ Hash Map indexed lookup + career stats.
* `POST`, `PATCH`, `DELETE /api/v1/players` — Admin-only RBAC CRUD with automatic Redis cache invalidation.

### Franchises & Strategy (`/api/v1/teams`)
* `GET /api/v1/teams` — All 10 franchises, purses (`₹120 Cr` cap), squad counts (`18–25`), overseas counts (`max 8`), and RTM cards.
* `GET /api/v1/teams/{code}/dossier` — Retained players, auction purchases, available retention targets.
* `POST /api/v1/teams/{code}/retain` & `release` — Atomic team-scoped RBAC purse & retention mutations.
* `GET /api/v1/teams/{code}/recommend-squad` — Solves **0/1 Knapsack Dynamic Programming** across remaining purse, open slots, and overseas limits.

### Live Auction Engine (`/api/v1/auction` & `WS /ws/v1/auction`)
* `GET /api/v1/auction/state` — Persistent `AuctionState` + Priority Queue nomination + LIFO Bid History Stack.
* `PATCH /api/v1/auction/mode` — Switch between `mega` (`RTM = 6 - retentions`) and `mini` (`0 RTM`) across all workers.
* `POST /api/v1/auction/bid` — Enforces team-scoped RBAC, `Idempotency-Key` deduplication, Redis distributed lock (`SET NX PX`), Binary Search increment slabs, and squad/purse bounds.
* `POST /api/v1/auction/hammer` — Knockdown `SOLD` / `UNSOLD` (unsold players rotate strictly to end-of-auction round) or triggers `RTM_CHALLENGE`.
* `POST /api/v1/auction/rtm` — Former franchise RTM decision handler.
* `WS /ws/v1/auction` — Broadcasts `BID_PLACED`, `RTM_CHALLENGE`, `PLAYER_SOLD`, `PLAYER_UNSOLD`, `MODE_CHANGED`, `PURSE_UPDATED`.

### Analytics & Background Jobs (`/api/v1/analytics`)
* `GET /api/v1/analytics/overview` — Pandas + NumPy aggregated Recharts datasets (Franchise Purse Bar Chart, Capped vs Uncapped Role Breakdown, Strike Rate P90 Benchmarks).
* `GET /api/v1/analytics/top-value` — Binary Min-Heap ($O(n \log k)$) Top-K Value Steals.
* `POST /api/v1/analytics/jobs/audit/{code}` — Triggers Celery + Pandas async franchise audit export.

---

## 4. COMPLETE DATA STRUCTURES & ALGORITHMS SUITE (`dsa/`)

| Data Structure / Algorithm | Implementation File | Time Complexity | Real Feature Usage |
|---|---|---|---|
| **Merge Sort** | [`dsa/merge_sort.py`](file:///d:/IPL%20Auction%20Project/dsa/merge_sort.py) | $O(n \log n)$ Worst-Case | Stable sorting of Batters (Runs ↓), Bowlers (Wickets ↓), Base Price Tiers |
| **Quick Sort (Median-of-3)** | [`dsa/quick_sort.py`](file:///d:/IPL%20Auction%20Project/dsa/quick_sort.py) | $O(n \log n)$ Average | High-speed partitioning for Batting Average & Strike Rate rankings |
| **Binary Search** | [`dsa/search.py`](file:///d:/IPL%20Auction%20Project/dsa/search.py) | $O(\log n)$ | Price bracket range lookup & BCCI bid increment slab selection |
| **Trie (Prefix Tree)** | [`dsa/trie.py`](file:///d:/IPL%20Auction%20Project/dsa/trie.py) | $O(L)$ prefix lookup | Token-indexed instant player autocomplete |
| **Binary Min-Heap & PQ** | [`dsa/heap_pq.py`](file:///d:/IPL%20Auction%20Project/dsa/heap_pq.py) | $O(n \log k)$ | Top-K Value Picks & Set/Round nomination ordering |
| **0/1 Knapsack DP** | [`dsa/knapsack_dp.py`](file:///d:/IPL%20Auction%20Project/dsa/knapsack_dp.py) | $O(N \cdot S \cdot W)$ | Franchise optimal squad signing recommender under ₹ Purse & OS limits |
| **Stack (LIFO) & Deque (FIFO)** | [`dsa/structures.py`](file:///d:/IPL%20Auction%20Project/dsa/structures.py) | $O(1)$ push/pop | Redis-backed Bid History Stack & Unsold-at-End presentation queue |
| **Hash Map (`dict`)** | [`dsa/search.py`](file:///d:/IPL%20Auction%20Project/dsa/search.py) | $O(1)$ lookup | Player ID index & duplicate/idempotency prevention |

---

## 5. VERIFICATION RESULTS
* **Backend (`pytest backend/tests/test_api_and_dsa.py -v`)**: Verified DSA unit algorithms, JWT Refresh rotation & RBAC boundaries, Capped/Uncapped separated Batters/Bowlers endpoints, concurrent `asyncio.gather` bid locking, 0/1 Knapsack solver, and Pandas + NumPy analytics.
* **Frontend (`npx tsc --noEmit && npm run build`)**: Zero TypeScript or Next.js production build errors across all App Router pages.
* **Database Migrations (`alembic upgrade head`)**: Verified PostgreSQL DDL generation & schema migration support compatible with PgBouncer (`statement_cache_size=0`).
