import ast

with open("app.py", "r", encoding="utf-8") as f:
    src = f.read()

# 1. Expand TAPE_ROTATION_POOL and use a shuffled session ring (`tape_ring_order` + `tape_ring_pos`)
#    so every cycle advances through completely different stocks and wraps around smoothly.
old_pool = '''TAPE_ROTATION_POOL = [
    "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AMD", "AVGO", "NFLX", "ORCL", "CRM",
    "PLTR", "COIN", "CRWD", "PANW", "SNOW", "ARM", "MU", "INTC", "QCOM", "TXN",
    "GS", "BAC", "MS", "V", "MA", "PYPL", "BLK", "SCHW", "UNH", "LLY",
    "JNJ", "ABBV", "PFE", "COST", "WMT", "HD", "NKE", "MCD", "SBUX", "DIS",
    "UBER", "ABNB", "XOM", "CVX", "CAT", "BA", "GE", "QQQ", "IWM", "DIA",
    "TLT", "GLD", "SLV", "SMCI", "SOFI", "RIVN", "F", "GM", "LOW", "TGT",
]'''

new_pool = '''TAPE_ROTATION_POOL = [
    "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AMD", "AVGO", "NFLX", "ORCL", "CRM",
    "PLTR", "COIN", "CRWD", "PANW", "SNOW", "ARM", "MU", "INTC", "QCOM", "TXN",
    "GS", "BAC", "MS", "V", "MA", "PYPL", "BLK", "SCHW", "UNH", "LLY",
    "JNJ", "ABBV", "PFE", "COST", "WMT", "HD", "NKE", "MCD", "SBUX", "DIS",
    "UBER", "ABNB", "XOM", "CVX", "CAT", "BA", "GE", "QQQ", "IWM", "DIA",
    "TLT", "GLD", "SLV", "SMCI", "SOFI", "RIVN", "F", "GM", "LOW", "TGT",
    "WDC", "PSX", "TRGP", "ANET", "WYNN", "CRH", "ECHO", "TTWO", "JBL", "BIP",
]'''

assert old_pool in src, "old_pool not found"
src = src.replace(old_pool, new_pool, 1)

old_ring_logic = '''TAPE_BATCH_SIZE = 10


def get_tape_batch(cycle_idx: int, count: int = TAPE_BATCH_SIZE) -> list:
    """Return a distinct slice of stocks for `cycle_idx`, cycling through the full pool."""
    pool = TAPE_ROTATION_POOL
    if not pool:
        return []
    n = len(pool)
    start = ((cycle_idx - 1) * count) % n
    if start + count <= n:
        return pool[start : start + count]
    wrapped = (start + count) - n
    return pool[start:] + pool[:wrapped]


if "tape_rotation_num" not in st.session_state:
    st.session_state.tape_rotation_num = 1
if "tape_extra_tickers" not in st.session_state:
    st.session_state.tape_extra_tickers = get_tape_batch(st.session_state.tape_rotation_num, TAPE_BATCH_SIZE)
if "tape_last_rotate_ts" not in st.session_state:
    st.session_state.tape_last_rotate_ts = time.time()


def rotate_tape_now():
    st.session_state.tape_rotation_num += 1
    st.session_state.tape_extra_tickers = get_tape_batch(st.session_state.tape_rotation_num, TAPE_BATCH_SIZE)
    st.session_state.tape_last_rotate_ts = time.time()'''

new_ring_logic = '''TAPE_BATCH_SIZE = 10
TAPE_CYCLE_SECONDS = 10.0


def _build_shuffled_ring(seed: int) -> list:
    rng = random.Random(seed)
    order = list(TAPE_ROTATION_POOL)
    rng.shuffle(order)
    return order


def get_tape_batch(cycle_idx: int = 1, count: int = TAPE_BATCH_SIZE) -> list:
    """Return a distinct batch of stocks from a shuffled cycle ring, reshuffling on wrap-around."""
    ring = st.session_state.get("tape_ring_order")
    if not ring:
        ring = _build_shuffled_ring(101)
        st.session_state.tape_ring_order = ring
    pos = int(st.session_state.get("tape_ring_pos", 0))
    n = len(ring)
    if n == 0:
        return []
    if pos + count <= n:
        batch = ring[pos : pos + count]
        next_pos = pos + count
    else:
        batch = ring[pos:]
        next_ring = _build_shuffled_ring(int(st.session_state.get("tape_rotation_num", 1)) * 997 + 13)
        st.session_state.tape_ring_order = next_ring
        rem = count - len(batch)
        # Avoid repeating tickers already in `batch` on the wrap-around slice
        extra = [t for t in next_ring if t not in batch][:rem]
        batch = batch + extra
        next_pos = rem
    st.session_state.tape_next_pos = next_pos % max(1, len(st.session_state.tape_ring_order))
    return batch


if "tape_rotation_num" not in st.session_state:
    st.session_state.tape_rotation_num = 1
if "tape_ring_order" not in st.session_state:
    st.session_state.tape_ring_order = _build_shuffled_ring(101)
if "tape_ring_pos" not in st.session_state:
    st.session_state.tape_ring_pos = 0
if "tape_next_pos" not in st.session_state:
    st.session_state.tape_next_pos = 0
if "tape_extra_tickers" not in st.session_state:
    st.session_state.tape_extra_tickers = get_tape_batch(1, TAPE_BATCH_SIZE)
if "tape_last_rotate_ts" not in st.session_state:
    st.session_state.tape_last_rotate_ts = time.time()


def rotate_tape_now():
    st.session_state.tape_rotation_num += 1
    st.session_state.tape_ring_pos = int(st.session_state.get("tape_next_pos", 0))
    st.session_state.tape_extra_tickers = get_tape_batch(st.session_state.tape_rotation_num, TAPE_BATCH_SIZE)
    st.session_state.tape_last_rotate_ts = time.time()'''

assert old_ring_logic in src, "old_ring_logic not found"
src = src.replace(old_ring_logic, new_ring_logic, 1)

src = src.replace(
    "    if now_ts - st.session_state.tape_last_rotate_ts >= 11.5:",
    "    if now_ts - st.session_state.tape_last_rotate_ts >= (TAPE_CYCLE_SECONDS - 0.4):",
    1,
)

ast.parse(src)
with open("app.py", "w", encoding="utf-8") as f:
    f.write(src)

print("Successfully updated batch circling with fresh shuffled rings! Lines:", len(src.splitlines()))