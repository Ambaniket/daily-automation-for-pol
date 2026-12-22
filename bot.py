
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
        budget = "10"

        run_id = os.environ.get("GITHUB_RUN_ID", "manual")
        attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
        client_order_id = f"usdc-buy-{run_id}-{attempt}"

        print("SDK initialized.")
        print("Pair:", symbol)
        print("Maximum BUY budget:", budget, "USDT")

        # CHECK EXISTING OPEN ORDERS
        print("\n========== OPEN ORDER CHECK ==========")

        open_orders = await client.orders.list_open(
            symbols=[symbol],
            limit=100,
        )

        if open_orders.orders:
            print("Existing open orders found.")
            print("Aborting to avoid duplicate trading.")
            for order in open_orders.orders:
                print(order.order_id, order.status)
            return

        print("No existing open orders.")

        # BUY PREVIEW
        print("\n========== BUY PREVIEW ==========")

        preview = await client.orders.preview(
            symbol=symbol,
            side="buy",
            order_type="market",
            tif="ioc",
            max_quote_debit=budget,
        )

        print("PREVIEW:", repr(preview))

        if not preview.admissible:
            print("BUY NOT ADMISSIBLE. No order submitted.")
            print("REJECTION:", repr(preview.rejection))
            return

        print("BUY PREVIEW PASSED.")

        # SUBMIT ONE BUY ORDER
        print("\n========== SUBMITTING BUY ORDER ==========")

        result = await client.orders.create(
            symbol=symbol,
            side="buy",
            order_type="market",
            tif="ioc",
            max_quote_debit=budget,
            client_order_id=client_order_id,
        )

        print("CREATE STATUS:", result.status)
        print("ORDER ID:", result.order_id)
        print("CLIENT ORDER ID:", client_order_id)

        if not result.order_id:
            print("No order ID returned. Do not submit another order blindly.")
            return

        # VERIFY ACTUAL ORDER AND FILLS
        print("\n========== VERIFYING EXECUTION ==========")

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
                    print("EXECUTION QUANTITY:", order.cum_qty.as_decimal())

                if str(order.status).lower() == "filled":
                    print("BUY ORDER FULLY FILLED.")
                elif str(order.status).lower() == "canceled":
                    print("BUY ORDER ENDED. Check partial fills.")
                elif str(order.status).lower() == "rejected":
                    print("BUY ORDER REJECTED.")
                else:
                    print("Check order status before proceeding.")

        except Exception as error:
            print("EXECUTION VERIFICATION ERROR:")
            print(type(error).__name__, str(error))
            print("Do not resubmit blindly. Reconcile this order first.")

        print("\n========== BUY TEST COMPLETE ==========")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("TEST FAILED:", type(error).__name__, str(error))
        raise
