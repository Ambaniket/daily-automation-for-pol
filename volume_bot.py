# TESTNET ONLY. Saare USDT markets par buy -> sell.
import os, time, uuid, asyncio
from decimal import Decimal, ROUND_DOWN
from polyester import AsyncPolyester, POLYESTER_TESTNET_ENVIRONMENT, PolyesterApiError
from polyester.models import OrderId

USE = Decimal("0.99")       # USDT balance ka 99%
MIN_LEG = Decimal("10")     # isse kam par bot ruk jayega
TARGET = Decimal("50000")   # sab markets ka total
DURATION = 900


def to_decimal(x):
    if hasattr(x, "as_decimal"):
        return x.as_decimal()
    return Decimal(str(x)) / Decimal(10**18)


async def find_usdt_id(client):
    config = await client.market_data.get_spot_config()
    for a in config.assets:
        if a.asset == "USDT":
            return int(a.ledger_id)
    raise RuntimeError("Spot config mein USDT nahi mila")


async def usdt_balance(client, usdt_id):
    rows = (await client.balances.list()).balances
    return next((to_decimal(r.available) for r in rows
                 if int(r.asset_id) == usdt_id), Decimal("0"))


async def trade(client, symbol, side, **size):
    created = await client.orders.create(
        symbol=symbol, side=side, order_type="market", tif="ioc",
        max_slippage_bps=100,
        client_order_id="vol-" + uuid.uuid4().hex[:24], **size)
    order = (await client.orders.wait_for_order_trades_complete(
        key=OrderId(created.order_id), timeout=20.0)).order
    if order is None:
        raise RuntimeError(f"{symbol}: order verify nahi hua, app check karo")
    if order.avg_price is None:
        return None, Decimal("0")
    return order.cum_qty, order.cum_qty.as_decimal() * order.avg_price


async def main():
    async with AsyncPolyester(
        environment=POLYESTER_TESTNET_ENVIRONMENT,
        api_key_id=os.environ["POLYESTER_API_KEY_ID"].strip(),
        api_private_key=os.environ["POLYESTER_API_PRIVATE_KEY"].strip(),
        default_account_id=os.environ["POLYESTER_ACCOUNT_ID"].strip(),
    ) as client:
        await client.wait_for_catalogs()
        usdt_id = await find_usdt_id(client)
        overview = await client.market_overview.list(limit=100)
        markets = [m.symbol for m in overview.markets if m.symbol.endswith("-USDT")]
        print("Markets:", markets)

        volume, i, start = Decimal("0"), 0, time.monotonic()
        while markets and volume < TARGET and time.monotonic() - start < DURATION:
            symbol = markets[i % len(markets)]

            balance = await usdt_balance(client, usdt_id)
            leg = (balance * USE).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            limits = client.catalogs.order_limits_for_symbol(symbol)
            if limits and limits.max_market_notional_quote:
                leg = min(leg, Decimal(limits.max_market_notional_quote))
            if leg < MIN_LEG:
                print("USDT balance/limit kam hai:", leg)
                break
            print(f"{symbol} | Balance: {balance:.2f} | Order: {leg}")

            try:
                bought, value = await trade(client, symbol, "buy", max_quote_debit=str(leg))
            except PolyesterApiError as e:
                print(symbol, "skip:", e)
                markets.remove(symbol)
                continue
            if bought is None:
                print(symbol, "skip: fill nahi hua")
                markets.remove(symbol)
                continue
            volume += value

            # Sell fail hua to bot ruk jayega
            qty = client.catalogs.floor_quantity_for_symbol(symbol, bought)
            _, value = await trade(client, symbol, "sell", qty=qty)
            volume += value
            i += 1
            print(f"{symbol} | Volume: ~${volume:.0f}")
            await asyncio.sleep(25)

        print(f"DONE: ~${volume:.0f}")


if __name__ == "__main__":
    asyncio.run(main())
