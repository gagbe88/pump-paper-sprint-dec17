# pump-paper-sprint-dec17

Entry for the make.fun contest **Pump.fun 6H Paper Sprint (Dec 17): Free Entry, Top 10 Paid**, slug
`u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123`.

The bot keeps a short per slot history for every coin the replay shows: its real SOL reserves, its
trade count and its buy against sell flow. It buys about 0.03 SOL of a coin only when the reserves
have risen over three separate slots, buyers outnumber sellers over the recent window and the coin
already holds at least 5 SOL of real reserves, so a single spike or a thin new coin is not enough.
Entries are spaced by a cooldown so the six hour window sees a steady stream of round trips rather
than a burst. A held coin is sold whole at plus 30 percent, on a fall back from a plus 15 percent
peak, at minus 10 percent, when it has stopped making progress, or when it has been held too long,
and every order keeps its slippage tight so a fill that would land far from the price the decision
was made at is refused instead of taken. A run spends at most 120 entries, which bounds the fee
drag on a long window without touching a six hour one. Every order is checked against the per mint
size cap, the open position cap, pending orders, completed curves and free cash. On the kit's dev
window the bot completes 104 round trips over 102 coins with a 2.9 percent maximum drawdown, which
clears the guardrails of 20 coins and 50 percent drawdown, and it loses about 0.24 SOL to the 2.5
percent curve fee and the price impact, because after the replay's two slot latency the momentum
signals in that window carry almost no forward edge. The vendor directory holds the kit's shim
unchanged.

[![make.fun contest](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123)
[![contest rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123/gagbe88/pump-paper-sprint-dec17/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123)
[![contest reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123/gagbe88/pump-paper-sprint-dec17/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-dec-17-87d6f123)
