"""Selective early momentum with fast recycling on a pump.fun paper replay.

The bot keeps a short per slot history for every coin the replay shows: its real SOL
reserves, its trade count and its buy against sell flow. It buys about 0.03 SOL of a coin
only when the reserves have risen over several separate slots, buyers outnumber sellers
over the recent window and the coin already holds enough real reserves that a 0.03 SOL
order stays a small part of the curve, so a single spike or a thin new coin is not enough.
Entries are spaced in time so the six hour window sees a steady stream of round trips
rather than a burst that pays fees on every coin at once.

A held coin is sold whole when it reaches plus 30 percent, when it falls back 8 percent
from a peak of at least plus 15 percent, when it loses 10 percent, when it has stopped
making progress, or when it has been held too long, and every order keeps its slippage
tight so a fill far from the price the decision was made at is refused rather than taken.
The run also spends at most 120 entries in total, so a long window cannot turn into an
endless stream of round trips paying the curve fee. Every order is checked against the per
mint size cap, the open position cap, pending orders, completed curves and free cash.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402  (after the sys.path line: -P leaves the script directory off sys.path)

SOL = makefun_bot.LAMPORTS_PER_SOL

STAKE_LAMPORTS = 3 * SOL // 100
MIN_ENTRY_LAMPORTS = SOL // 80
MAX_SLIPPAGE_BPS = 300

TAKE_PROFIT = 1.30
TRAIL_ARM = 1.15
TRAIL_GIVEBACK = 0.92
STOP_LOSS = 0.90

MIN_TRADES = 6
MIN_RESERVE_LAMPORTS = 5 * SOL
HISTORY = 12
RISE_SLOTS = 3
MIN_GROWTH = 1.05
NET_BUY_WINDOW = 6
MAX_AGE_SLOTS = 7200
MAX_HOLD_SLOTS = 1800
STAGNANT_SLOTS = 240
ENTRY_COOLDOWN = 450
MAX_ENTRIES = 120
SCAN_LIMIT = 600


class Coin:
    __slots__ = ("created", "trades", "hist", "entered", "peak", "bought", "last_slot")

    def __init__(self, slot):
        self.created = slot
        self.trades = 0
        self.hist = []
        self.entered = -1
        self.peak = 0.0
        self.bought = False
        self.last_slot = slot


coins = {}
order = []
head = 0
last_entry = -10**9
held = {}
entries = 0


def coin_for(mint, slot):
    c = coins.get(mint)
    if c is None:
        c = Coin(slot)
        coins[mint] = c
        order.append(mint)
    return c


def sell_value(state, mint, tokens):
    curve = state.curves.get(mint)
    if curve is None or tokens <= 0:
        return 0
    vt = curve.virtual_token_reserves
    if vt <= 0:
        return 0
    return curve.virtual_quote_reserves * tokens // (vt + tokens)


def traction(coin, slot, reserve):
    hist = coin.hist
    if coin.trades < MIN_TRADES or len(hist) < RISE_SLOTS:
        return False
    if reserve < MIN_RESERVE_LAMPORTS:
        return False
    if slot - coin.created > MAX_AGE_SLOTS:
        return False
    prev = hist[-RISE_SLOTS][1]
    for i in range(RISE_SLOTS - 1, 0, -1):
        cur = hist[-i][1]
        if cur <= prev:
            return False
        prev = cur
    if hist[-1][1] < hist[-RISE_SLOTS][1] * MIN_GROWTH:
        return False
    if hist[-1][1] < reserve:
        return False
    buys = 0
    sells = 0
    for entry in hist[-NET_BUY_WINDOW:]:
        buys += entry[2]
        sells += entry[3]
    return buys > sells and buys >= 2


def on_batch(state, batch):
    global head, last_entry, entries
    slot = batch["slot"]
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    orders = []
    busy = set()
    for p in state.pending.values():
        busy.add(p.order["mint"])

    for e in batch["events"]:
        mint = e["mint"]
        kind = e["event"]
        if kind == "CreateEvent":
            c = coin_for(mint, e["slot"])
            c.created = e["slot"]
            continue
        c = coins.get(mint)
        if kind == "CompleteEvent":
            if c is not None:
                c.trades = -1
            continue
        if c is None:
            c = coin_for(mint, e["slot"])
        eslot = e["slot"]
        hist = c.hist
        if hist and hist[-1][0] == eslot:
            entry = hist[-1]
            entry[1] = int(e["real_sol_reserves"])
            if e["is_buy"]:
                entry[2] += 1
            else:
                entry[3] += 1
        else:
            hist.append([eslot, int(e["real_sol_reserves"]),
                         1 if e["is_buy"] else 0, 0 if e["is_buy"] else 1])
            if len(hist) > HISTORY:
                del hist[0]
        c.trades += 1
        c.last_slot = eslot

    for mint, holding in state.positions.items():
        if mint in busy:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        cost = holding.cost_lamports
        if cost <= 0:
            continue
        h = held.get(mint)
        if h is None:
            h = [slot, 1.0]
            held[mint] = h
        ratio = sell_value(state, mint, holding.token_amount) / cost
        if ratio > h[1]:
            h[1] = ratio
        age = slot - h[0]
        exit_now = False
        if ratio >= TAKE_PROFIT:
            exit_now = True
        elif h[1] >= TRAIL_ARM and ratio <= h[1] * TRAIL_GIVEBACK:
            exit_now = True
        elif ratio <= STOP_LOSS:
            exit_now = True
        elif age > MAX_HOLD_SLOTS:
            exit_now = True
        elif age > STAGNANT_SLOTS and ratio < 1.02:
            exit_now = True
        if exit_now:
            orders.append({"side": "sell", "mint": mint, "token_amount": holding.token_amount,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            busy.add(mint)

    free = state.free_cash_lamports()
    slots_left = caps["max_open_positions"] - state.committed_position_count()
    if slots_left > 0 and entries < MAX_ENTRIES and slot - last_entry >= ENTRY_COOLDOWN:
        while head < len(order):
            old = coins.get(order[head])
            if old is None:
                head += 1
                continue
            if old.last_slot >= slot - MAX_AGE_SLOTS:
                break
            del coins[order[head]]
            head += 1
        best = None
        best_reserve = -1
        scanned = 0
        idx = len(order) - 1
        while idx >= 0 and scanned < SCAN_LIMIT:
            scanned += 1
            mint = order[idx]
            idx -= 1
            c = coins.get(mint)
            if c is None or c.bought or c.trades < MIN_TRADES or mint in busy or mint in state.positions:
                continue
            curve = state.curves.get(mint)
            if curve is None or curve.complete:
                continue
            reserve = curve.real_quote_reserves
            if reserve < MIN_RESERVE_LAMPORTS or reserve <= best_reserve:
                continue
            if not traction(c, slot, reserve):
                continue
            best = mint
            best_reserve = reserve
        if best is not None and len(orders) < caps["max_orders_per_batch"]:
            cap = state.max_buy_lamports(best)
            amount = cap if cap < STAKE_LAMPORTS else STAKE_LAMPORTS
            if amount >= MIN_ENTRY_LAMPORTS and free >= amount + tx:
                orders.append({"side": "buy", "mint": best, "quote_lamports": amount,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})
                coins[best].bought = True
                held[best] = [slot, 1.0]
                last_entry = slot
                entries += 1
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
