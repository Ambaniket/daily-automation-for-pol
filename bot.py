
import os
import asyncio

from polyester import (
    AsyncPolyester,
    POLYESTER_TESTNET_ENVIRONMENT,
)
from polyester.models import OrderId


async def main():
    print("Connecting to Polyester Testnet...")

    client = AsyncPolyester(
        environment=POLYESTER_TESTNET_ENVIRONMENT,
        api_key_id=os.environ["POLYESTER_API_KEY_ID"],
        api_private_key=os.environ["POLYESTER_API_PRIVATE_KEY"],
        default_account_id=os.environ["POLYESTER_ACCOUNT_ID"],
    )

    async with client:
        await client.wait_for_catalogs()

        symbol = "USDC-USDT"
        sell_qty = "9.975545"
        client_order_id = "usdc-sell-close-ord_4BuXaemAGcR"

        print("SDK initialized.")
        print("Pair:", symbol)
        print("SELL quantity:", sell_qty, "USDC")

        # CHECK EXISTING OPEN ORDERS
        print("\n========== OPEN ORDER CHECK ==========")

        open_orders = await client.orders.list_open(
            symbols=[symbol],
            limit=100,
        )

        if open_orders.orders:
            print("Existing open orders found. Aborting.")
            for order in open_orders.orders:
                print(order.order_id, order.status)
            return

        print("No existing open orders.")

        # CHECK CURRENT BALANCE
        print("\n========== BALANCE CHECK ==========")

        balances = await client.balances.list()
        config = (await client.market_data.get_spot_config()).raw

        assets_by_id = {
            int(asset["ledgerId"]): asset
            for asset in config.get("assets", [])
            if asset.get("ledgerId") is not None
        }

        usdc_available = None

        for balance in balances.balances:
            asset = assets_by_id.get(int(balance.asset_id), {})

            if asset.get("asset") == "USDC":
                usdc_available = int(balance.available) / 10**18
                break

        print("Available USDC:", usdc_available)

        if usdc_available is None or usdc_available < float(sell_qty):
            print("Insufficient USDC. No order submitted.")
            return

        # SELL PREVIEW
        print("\n========== SELL PREVIEW ==========")

        preview = await client.orders.preview(
            symbol=symbol,
            side="sell",
            order_type="market",
            tif="ioc",
            qty=sell_qty,
        )

        print("SELL PREVIEW:", repr(preview))

        if not preview.admissible:
            print("SELL NOT ADMISSIBLE. No order submitted.")
            print("REJECTION:", repr(preview.rejection))
            return

        print("SELL PREVIEW PASSED.")

        # SUBMIT SELL ORDER
        print("\n========== SUBMITTING SELL ORDER ==========")

        result = await client.orders.create(
            symbol=symbol,
            side="sell",
            order_type="market",
            tif="ioc",
            qty=sell_qty,
            client_order_id=client_order_id,
        )

        print("CREATE STATUS:", result.status)
        print("ORDER ID:", result.order_id)
        print("CLIENT ORDER ID:", client_order_id)

        if not result.order_id:
            print("No order ID returned. Reconcile before retrying.")
            return

        # VERIFY EXECUTION
        print("\n========== VERIFYING SELL EXECUTION ==========")

        try:
            details = await client.orders.wait_for_order_trades_complete(
                key=OrderId(result.order_id),
                timeout=20.0,
            )

            order = details.order

            if order is not None:
                print("FINAL ORDER STATUS:", order.status)
                print("CUMULATIVE BASE QUANTITY:", order.cum_qty)
                print("RECORDED TRADES:", len(details.trades))

                if order.cum_qty is not None:
                    print(
                        "EXECUTION QUANTITY:",
                        order.cum_qty.as_decimal()
                    )

                if str(order.status).lower() == "filled":
                    print("SELL ORDER FULLY FILLED.")
                elif str(order.status).lower() == "canceled":
                    print("SELL ORDER CANCELED. Check partial fills.")
                elif str(order.status).lower() == "rejected":
                    print("SELL ORDER REJECTED.")
                else:
                    print("Check order status before proceeding.")

        except Exception as error:
            print("EXECUTION VERIFICATION ERROR:")
            print(type(error).__name__, str(error))
            print("Do not resubmit blindly. Reconcile this order first.")

        print("\n========== SELL TEST COMPLETE ==========")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("TEST FAILED:", type(error).__name__, str(error))
        raise
