
import os
import asyncio
import hashlib
from decimal import Decimal

from polyester import (
    AsyncPolyester,
    POLYESTER_TESTNET_ENVIRONMENT,
)
from polyester.models import OrderId


MAX_ORDER_QUOTE = Decimal("10")
MAX_POSITION_QUOTE = Decimal("25")
MAX_TRADES_PER_RUN = 1
TIMEFRAME = "5m"
MAX_SLIPPAGE_BPS = 100


def calculate_ema(values, period):
    multiplier = Decimal("2") / Decimal(period + 1)
    result = [values[0]]

    for price in values[1:]:
        next_value = (
            price * multiplier
            + result[-1] * (Decimal("1") - multiplier)
        )
        result.append(next_value)

    return result


def get_signal(candles):
    closed = [
        candle for candle in candles
        if getattr(candle, "is_closed", True) is not False
    ]

    closed.sort(key=lambda candle: int(candle.ts_sec))

    if len(closed) < 25:
        return None, None

    prices = [Decimal(str(c.close)) for c in closed]

    fast = calculate_ema(prices, 9)
    slow = calculate_ema(prices, 21)

    previous_fast = fast[-2]
    current_fast = fast[-1]
    previous_slow = slow[-2]
    current_slow = slow[-1]

    if previous_fast <= previous_slow and current_fast > current_slow:
        return "buy", closed[-1]

    if previous_fast >= previous_slow and current_fast < current_slow:
        return "sell", closed[-1]

    return None, closed[-1]


async def main():
    print("========== POLYESTER EMA AUTO BOT ==========")
    print("Connecting to Polyester Testnet...")

    client = AsyncPolyester(
        environment=POLYESTER_TESTNET_ENVIRONMENT,
        api_key_id=os.environ["POLYESTER_API_KEY_ID"],
        api_private_key=os.environ["POLYESTER_API_PRIVATE_KEY"],
        default_account_id=os.environ["POLYESTER_ACCOUNT_ID"],
    )

    async with client:
        await client.wait_for_catalogs()

        print("SDK initialized.")

        # MARKET DISCOVERY
        spot_config = await client.market_data.get_spot_config()
        config = spot_config.raw

        pairs = [
            pair for pair in config.get("pairs", [])
            if pair.get("status") == "PAIR_STATUS_ENABLED"
        ]

        print("Enabled markets:", len(pairs))

        # ASSET MAPPING
        assets_by_id = {}

        for asset in config.get("assets", []):
            ledger_id = asset.get("ledgerId")

            if ledger_id is not None:
                assets_by_id[int(ledger_id)] = asset

        # BALANCE CHECK
        balance_result = await client.balances.list()

        available = {}

        for balance in balance_result.balances:
            asset = assets_by_id.get(int(balance.asset_id), {})
            symbol = asset.get("asset")

            if symbol:
                available[symbol] = (
                    Decimal(int(balance.available))
                    / Decimal(10**18)
                )

        print("\n========== AVAILABLE BALANCES ==========")

        for symbol in ("USDT", "USDC", "BTC"):
            print(symbol, available.get(symbol, Decimal("0")))

        # OPEN ORDER CHECK
        open_result = await client.orders.list_open(limit=100)

        open_symbols = {
            getattr(order, "symbol", None)
            for order in open_result.orders
        }

        print("\nExisting open order markets:", open_symbols)

        trades_placed = 0

        # SCAN MARKETS
        print("\n========== EMA MARKET SCAN ==========")

        for pair in pairs:
            if trades_placed >= MAX_TRADES_PER_RUN:
                print("Maximum trades per run reached.")
                break

            symbol = pair.get("symbol")

            if not symbol:
                continue

            parts = symbol.split("-")

            if len(parts) != 2:
                continue

            base_asset, quote_asset = parts

            # First version supports USDT and USDC quote markets.
            if quote_asset not in ("USDT", "USDC"):
                print(symbol, "| SKIPPED: Unsupported quote asset")
                continue

            if symbol in open_symbols:
                print(symbol, "| SKIPPED: Existing open order")
                continue

            try:
                candle_result = await client.market_data.get_candles(
                    symbol=symbol,
                    timeframe=TIMEFRAME,
                    limit=60,
                )

                signal, latest_candle = get_signal(
                    candle_result.candles
                )

                if latest_candle is None:
                    print(symbol, "| SKIPPED: Insufficient candles")
                    continue

                last_price = Decimal(str(latest_candle.close))
                candle_time = int(latest_candle.ts_sec)

                if signal is None:
                    print(symbol, "| No crossover signal")
                    continue

                print(
                    symbol,
                    "| SIGNAL:", signal.upper(),
                    "| Price:", last_price,
                    "| Candle:", candle_time,
                )

                base_balance = available.get(
                    base_asset, Decimal("0")
                )

                quote_balance = available.get(
                    quote_asset, Decimal("0")
                )

                position_value = base_balance * last_price

                # BUY LOGIC
                if signal == "buy":

                    if quote_balance < MAX_ORDER_QUOTE:
                        print(symbol, "| BUY skipped: Insufficient quote balance")
                        continue

                    if (
                        position_value + MAX_ORDER_QUOTE
                        > MAX_POSITION_QUOTE
                    ):
                        print(symbol, "| BUY skipped: Position limit")
                        continue

                    preview = await client.orders.preview(
                        symbol=symbol,
                        side="buy",
                        order_type="market",
                        tif="ioc",
                        max_quote_debit=str(MAX_ORDER_QUOTE),
                        max_slippage_bps=MAX_SLIPPAGE_BPS,
                    )

                    if not preview.admissible:
                        print(
                            symbol,
                            "| BUY preview rejected:",
                            repr(preview.rejection),
                        )
                        continue

                    side = "buy"

                    order_args = {
                        "symbol": symbol,
                        "side": side,
                        "order_type": "market",
                        "tif": "ioc",
                        "max_quote_debit": str(MAX_ORDER_QUOTE),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }

                # SELL LOGIC
                else:

                    if position_value < MAX_ORDER_QUOTE:
                        print(symbol, "| SELL skipped: Small position")
                        continue

                    preview = await client.orders.preview(
                        symbol=symbol,
                        side="sell",
                        order_type="market",
                        tif="ioc",
                        quote_proceeds=str(MAX_ORDER_QUOTE),
                        max_slippage_bps=MAX_SLIPPAGE_BPS,
                    )

                    if not preview.admissible:
                        print(
                            symbol,
                            "| SELL preview rejected:",
                            repr(preview.rejection),
                        )
                        continue

                    required_qty = Decimal(
                        str(preview.resolved_base_qty.as_decimal())
                    )

                    if required_qty > base_balance:
                        print(symbol, "| SELL skipped: Insufficient base balance")
                        continue

                    side = "sell"

                    order_args = {
                        "symbol": symbol,
                        "side": side,
                        "order_type": "market",
                        "tif": "ioc",
                        "quote_proceeds": str(MAX_ORDER_QUOTE),
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }

                # STABLE ORDER ID FOR THIS SIGNAL
                identity = (
                    f"{symbol}|{side}|{TIMEFRAME}|{candle_time}"
                )

                digest = hashlib.sha256(
                    identity.encode()
                ).hexdigest()[:24]

                client_order_id = f"ema-{digest}"

                print("\n========== ORDER SUBMISSION ==========")
                print("Market:", symbol)
                print("Side:", side)
                print("Client Order ID:", client_order_id)

                order_args["client_order_id"] = client_order_id

                result = await client.orders.create(**order_args)

                print("CREATE STATUS:", result.status)
                print("ORDER ID:", result.order_id)

                if not result.order_id:
                    print("No order ID. Reconcile before retrying.")
                    break

                trades_placed += 1

                # VERIFY EXECUTION
                print("\n========== EXECUTION VERIFICATION ==========")

                try:
                    details = (
                        await client.orders.wait_for_order_trades_complete(
                            key=OrderId(result.order_id),
                            timeout=20.0,
                        )
                    )

                    order = details.order

                    if order is not None:
                        print("FINAL STATUS:", order.status)
                        print("CUMULATIVE QUANTITY:", order.cum_qty)
                        print("RECORDED TRADES:", len(details.trades))

                        if order.cum_qty is not None:
                            print(
                                "EXECUTED BASE QUANTITY:",
                                order.cum_qty.as_decimal(),
                            )

                except Exception as error:
                    print("VERIFICATION ERROR:", type(error).__name__, str(error))
                    print("Do not blindly resubmit this order.")

                # One order per run.
                break

            except Exception as error:
                print(
                    symbol,
                    "| MARKET ERROR:",
                    type(error).__name__,
                    str(error),
                )
                continue

        print("\n========== BOT RUN SUMMARY ==========")
        print("Markets scanned:", len(pairs))
        print("Orders submitted:", trades_placed)
        print("Bot execution completed.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("BOT FAILED:", type(error).__name__, str(error))
        raise
