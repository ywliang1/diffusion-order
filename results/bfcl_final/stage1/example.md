# Stage 1 development example

These are new BFCL-schema/simulator-state-derived fixtures, not native benchmark questions. The two conditions share the gold call.

## Two-hop

```text
Complete the provided place_order call. Buy 1 share of the SAME stock as historical order 63091, at its CURRENT quoted price. Use only the snapshots below. Historical order prices and stock volumes are not current prices. A joined record, when present, already contains the current price. No explanation.
Signature: place_order(order_type: str, symbol: str, price: float, amount: int).
Historical order records:
{"order_id":13215,"symbol":"AAPL","historical_price":252.61}
{"order_id":63091,"symbol":"QUAS","historical_price":904.16}
{"order_id":48645,"symbol":"NVDA","historical_price":788.32}
{"order_id":42623,"symbol":"MSFT","historical_price":902.73}
Current stock-price records:
{"symbol":"MSFT","price":664.48}
{"symbol":"QUAS","price":287.62}
{"symbol":"AAPL","price":105.39}
{"symbol":"NVDA","price":862.35}
```

## One-hop control

```text
Complete the provided place_order call. Buy 1 share of the SAME stock as historical order 63091, at its CURRENT quoted price. Use only the snapshots below. Historical order prices and stock volumes are not current prices. A joined record, when present, already contains the current price. No explanation.
Signature: place_order(order_type: str, symbol: str, price: float, amount: int).
Joined order/current-quote records:
{"order_id":13215,"symbol":"AAPL","current_price":105.39}
{"order_id":63091,"symbol":"QUAS","current_price":287.62}
{"order_id":48645,"symbol":"NVDA","current_price":862.35}
{"order_id":42623,"symbol":"MSFT","current_price":664.48}
Stock-volume records (not prices):
{"symbol":"MSFT","volume":568.97}
{"symbol":"QUAS","volume":187.37}
{"symbol":"AAPL","volume":292.15}
{"symbol":"NVDA","volume":144.63}
```

## Shared masked output scaffold

```text
place_order(order_type="Buy", symbol="<mask><mask>", price=<mask><mask><mask><mask><mask><mask>, amount=1)
```

## Gold output

```python
place_order(order_type="Buy", symbol="QUAS", price=287.62, amount=1)
```

The two-hop path is target order ID → stock symbol → current price. The one-hop joined record supplies symbol and current price together. Gold output above is not a model prediction. Any completed model smoke outputs are linked in [the Stage 1 report](report.md).
