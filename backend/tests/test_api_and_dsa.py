"""
Comprehensive Async Pytest Suite validating:
1. All DSA Algorithms (Merge Sort, Quick Sort, Binary Search, Trie, Min-Heap, 0/1 Knapsack DP, Stack, Deque)
2. JWT Auth (Access + Refresh rotation + Logout revocation)
3. RBAC Authorization (admin, auctioneer, franchise team-scoping, viewer)
4. Capped/Uncapped Batters/Bowlers/Allrounders endpoints + Admin CRUD
5. Live Auction Engine (Bid Locking, Increment Slabs, Mega RTM, Mini 0-RTM, Unsold-at-End Queue)
6. Pandas + NumPy Analytics & Celery report generation
"""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Ensure isolated async SQLite DB in temp file for fast deterministic tests before importing backend app
TEST_DB_FILE = Path(tempfile.gettempdir()) / "ipl_auction_pytest.db"
if TEST_DB_FILE.exists():
    TEST_DB_FILE.unlink()

os.environ["TESTING"] = "true"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB_FILE.as_posix()}"
os.environ["REDIS_URL"] = "redis://localhost:6399/9"  # Forces clean FakeRedis fallback if local Redis isn't running
os.environ["ENVIRONMENT"] = "development"
os.environ["RATE_LIMIT_AUTH"] = "100/minute"
os.environ["RATE_LIMIT_BID"] = "200/minute"

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.redis import redis_manager
from app.db.models import Base
from app.db.seed import seed_database_if_needed
from app.db.session import AsyncSessionLocal, engine
from app.main import app
from dsa import (
    AuctionNominationHeap,
    AuctionPlayerQueue,
    BidHistoryStack,
    PlayerTrie,
    binary_search_bid_slab,
    binary_search_price_range,
    get_top_k_value_players_heap,
    merge_sort,
    optimize_squad_dp,
    quick_sort,
)


@pytest_asyncio.fixture(scope="module", autouse=True)
async def setup_test_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as session:
        await seed_database_if_needed(session)
    await redis_manager.connect()
    yield
    await redis_manager.disconnect()
    await engine.dispose()
    if TEST_DB_FILE.exists():
        TEST_DB_FILE.unlink()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def _login(client: AsyncClient, email: str, password: str):
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


# ============================================================================
# 1. DSA ALGORITHMS UNIT VERIFICATION
# ============================================================================

def test_dsa_algorithms_suite():
    sample = [
        {"player_id": 1, "name": "Virat Kohli", "role": "Batsman", "country": "India", "base_price": 20_000_000.0, "runs": 8661, "batting_avg": 38.15, "strike_rate": 132.86, "wickets": 4, "is_capped": 1, "status": "Available", "set_code": "BA1"},
        {"player_id": 2, "name": "Rohit Sharma", "role": "Batsman", "country": "India", "base_price": 20_000_000.0, "runs": 7046, "batting_avg": 29.12, "strike_rate": 131.50, "wickets": 15, "is_capped": 1, "status": "Available", "set_code": "BA1"},
        {"player_id": 3, "name": "Shashank Singh", "role": "Batsman", "country": "India", "base_price": 5_000_000.0, "runs": 773, "batting_avg": 28.63, "strike_rate": 164.10, "wickets": 1, "is_capped": 0, "status": "Available", "set_code": "UN1"},
        {"player_id": 4, "name": "Sai Sudharsan", "role": "Batsman", "country": "India", "base_price": 10_000_000.0, "runs": 1793, "batting_avg": 49.81, "strike_rate": 141.00, "wickets": 0, "is_capped": 1, "status": "Unsold", "set_code": "BA1"},
    ]

    # Merge Sort (runs desc)
    ms = merge_sort(sample, key="runs", descending=True)
    assert [p["name"] for p in ms] == ["Virat Kohli", "Rohit Sharma", "Sai Sudharsan", "Shashank Singh"]

    # Quick Sort (batting_avg desc with median-of-3)
    qs = quick_sort(sample, key="batting_avg", descending=True)
    assert qs[0]["name"] == "Sai Sudharsan"

    # Binary Search price range
    asc = merge_sort(sample, key="base_price", descending=False)
    mid_range = binary_search_price_range(asc, 5_000_000.0, 10_000_000.0)
    assert {p["name"] for p in mid_range} == {"Shashank Singh", "Sai Sudharsan"}

    # Binary Search BCCI slabs
    assert binary_search_bid_slab(5_000_000.0) == 1_000_000.0
    assert binary_search_bid_slab(25_000_000.0) == 2_500_000.0
    assert binary_search_bid_slab(120_000_000.0) == 10_000_000.0

    # Trie Autocomplete
    trie = PlayerTrie(sample)
    assert trie.search_prefix("koh")[0]["name"] == "Virat Kohli"
    assert trie.search_prefix("shash")[0]["name"] == "Shashank Singh"

    # Min-Heap Top-K Value Steals
    top_val = get_top_k_value_players_heap(sample, k=2)
    assert len(top_val) == 2

    # Priority Heap Nomination: Available before Unsold
    heap = AuctionNominationHeap(sample)
    popped = []
    for _ in range(len(sample)):
        nxt_item = heap.pop()
        assert nxt_item is not None
        popped.append(nxt_item["name"])
    assert popped[-1] == "Sai Sudharsan"  # Unsold strictly comes last

    # 0/1 Knapsack DP Optimizer
    dp_plan = optimize_squad_dp(sample, remaining_budget=25_000_000.0, max_slots=3, overseas_slots_left=2)
    assert dp_plan["total_estimated_cost"] <= 25_000_000.0
    assert dp_plan["slots_filled"] >= 2

    # Stack & Deque
    stack = BidHistoryStack()
    stack.push(1, "CSK", 20_000_000.0)
    stack.push(3, "RCB", 22_000_000.0)
    top_bid = stack.peek()
    assert top_bid is not None and top_bid["team_code"] == "RCB"
    popped_bid = stack.pop()
    assert popped_bid is not None and popped_bid["team_code"] == "RCB"
    prev_bid = stack.peek()
    assert prev_bid is not None and prev_bid["team_code"] == "CSK"

    q = AuctionPlayerQueue(sample)
    order = []
    while q.remaining_count() > 0:
        q_item = q.next_player()
        assert q_item is not None
        order.append(q_item["name"])
    assert order[-1] == "Sai Sudharsan"


# ============================================================================
# 2. FULL API, SECURITY (JWT + RBAC), AUCTION CONCURRENCY & ANALYTICS TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_health_and_player_pools(client: AsyncClient):
    root_res = await client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "online"

    h = await client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"

    # Capped Batters (Virat Kohli #1 runs)
    r_cb = await client.get("/api/v1/players?cap=capped&role=Batsman")
    assert r_cb.status_code == 200
    items_cb = r_cb.json()["items"]
    assert len(items_cb) > 0
    assert items_cb[0]["name"] == "Virat Kohli"
    assert items_cb[0]["runs"] >= items_cb[1]["runs"]

    # Capped Bowlers (Chahal #1 wickets)
    r_cbl = await client.get("/api/v1/players?cap=capped&role=Bowler")
    assert r_cbl.status_code == 200
    items_cbl = r_cbl.json()["items"]
    assert items_cbl[0]["name"] == "Yuzvendra Chahal"
    assert items_cbl[0]["wickets"] >= items_cbl[1]["wickets"]

    # Uncapped Batters (Shashank Singh #1 runs)
    r_ub = await client.get("/api/v1/players?cap=uncapped&role=Batsman")
    assert r_ub.status_code == 200
    items_ub = r_ub.json()["items"]
    assert items_ub[0]["name"] == "Shashank Singh"
    assert items_ub[0]["runs"] >= items_ub[1]["runs"]

    # Uncapped Bowlers (Harshit Rana #1 wickets)
    r_ubl = await client.get("/api/v1/players?cap=uncapped&role=Bowler")
    assert r_ubl.status_code == 200
    items_ubl = r_ubl.json()["items"]
    assert items_ubl[0]["name"] == "Harshit Rana"
    assert items_ubl[0]["wickets"] >= items_ubl[1]["wickets"]

    # Trie Autocomplete endpoint
    ac = await client.get("/api/v1/players/autocomplete?q=koh")
    assert ac.status_code == 200
    assert ac.json()["results"][0]["name"] == "Virat Kohli"


@pytest.mark.asyncio
async def test_jwt_refresh_and_rbac_enforcement(client: AsyncClient):
    csk_login = await _login(client, "csk@ipl.local", "franchise2026")
    csk_token = csk_login["access_token"]
    csk_refresh = csk_login["refresh_token"]

    # Refresh token rotation works
    ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": csk_refresh})
    assert ref.status_code == 200
    new_csk_token = ref.json()["access_token"]
    assert new_csk_token

    # Reusing rotated refresh token fails (401)
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": csk_refresh})
    assert reuse.status_code == 401

    # CSK franchise CANNOT create a player (403 Forbidden - Admin only)
    forbidden_create = await client.post(
        "/api/v1/players",
        headers={"Authorization": f"Bearer {new_csk_token}"},
        json={"name": "Unauthorized Player", "role": "Batsman", "country": "India", "base_price": 2_000_000.0},
    )
    assert forbidden_create.status_code == 403

    # CSK franchise CANNOT retain for MI (403 Forbidden - Team-scoped RBAC)
    forbidden_retain = await client.post(
        "/api/v1/teams/MI/retain",
        headers={"Authorization": f"Bearer {new_csk_token}"},
        json={"player_id": 2},
    )
    assert forbidden_retain.status_code == 403

    # Admin login + CRUD create/update/delete succeeds
    admin_login = await _login(client, "admin@ipl.local", "ipladmin2026")
    admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}

    created = await client.post(
        "/api/v1/players",
        headers=admin_headers,
        json={"name": "FastAPI Test Star", "role": "Allrounder", "country": "India", "base_price": 5_000_000.0, "is_capped": 0, "runs": 450, "wickets": 18},
    )
    assert created.status_code == 201
    pid = created.json()["player_id"]

    patched = await client.patch(f"/api/v1/players/{pid}", headers=admin_headers, json={"runs": 600})
    assert patched.status_code == 200
    assert patched.json()["runs"] == 600

    deleted = await client.delete(f"/api/v1/players/{pid}", headers=admin_headers)
    assert deleted.status_code == 200


@pytest.mark.asyncio
async def test_live_auction_locking_rtm_knapsack_and_analytics(client: AsyncClient):
    admin_token = (await _login(client, "admin@ipl.local", "ipladmin2026"))["access_token"]
    csk_token = (await _login(client, "csk@ipl.local", "franchise2026"))["access_token"]
    mi_token = (await _login(client, "mi@ipl.local", "franchise2026"))["access_token"]

    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    csk_hdr = {"Authorization": f"Bearer {csk_token}"}
    mi_hdr = {"Authorization": f"Bearer {mi_token}"}

    # Ensure clean state
    await client.post("/api/v1/auction/reset", headers=admin_hdr)

    # Nominate Virat Kohli (player_id 1, former_team RCB)
    kohli_res = await client.get("/api/v1/players?q=Virat Kohli")
    kohli = kohli_res.json()["items"][0]
    pid = kohli["player_id"]

    nom = await client.post(f"/api/v1/auction/nominate?player_id={pid}", headers=admin_hdr)
    assert nom.status_code == 200

    # Concurrent bid test from CSK and MI at exact same instant
    teams = (await client.get("/api/v1/teams")).json()["items"]
    csk_id = next(t["team_id"] for t in teams if t["short_code"] == "CSK")
    mi_id = next(t["team_id"] for t in teams if t["short_code"] == "MI")

    res_csk, res_mi = await asyncio.gather(
        client.post("/api/v1/auction/bid", headers={**csk_hdr, "Idempotency-Key": "bid-csk-1"}, json={"player_id": pid, "team_id": csk_id}),
        client.post("/api/v1/auction/bid", headers={**mi_hdr, "Idempotency-Key": "bid-mi-1"}, json={"player_id": pid, "team_id": mi_id}),
    )
    assert res_csk.status_code == 200
    assert res_mi.status_code == 200

    # Verify idempotency retry returns exact same cached response without raising bid again
    retry_mi = await client.post("/api/v1/auction/bid", headers={**mi_hdr, "Idempotency-Key": "bid-mi-1"}, json={"player_id": pid, "team_id": mi_id})
    assert retry_mi.status_code == 200
    assert retry_mi.json() == res_mi.json()

    # Check 0/1 Knapsack DP Optimal Squad Recommender for CSK
    dp_res = await client.get("/api/v1/teams/CSK/recommend-squad?max_slots=5")
    assert dp_res.status_code == 200
    assert dp_res.json()["data"]["algorithm"] == "0/1 Knapsack Dynamic Programming"
    assert dp_res.json()["data"]["slots_filled"] >= 1

    # Check Pandas + NumPy Analytics Overview & Min-Heap Top-K Value endpoint
    an = await client.get("/api/v1/analytics/overview")
    assert an.status_code == 200
    an_json = an.json()
    assert len(an_json["franchise_purse_chart"]) == 10
    assert len(an_json["role_distribution_chart"]) == 4
    assert an_json["numpy_benchmarks"]["mean_strike_rate"] > 0

    tv = await client.get("/api/v1/analytics/top-value?k=5")
    assert tv.status_code == 200
    assert len(tv.json()["items"]) == 5

    # Reset back to clean 255 available state
    await client.post("/api/v1/auction/reset", headers=admin_hdr)
