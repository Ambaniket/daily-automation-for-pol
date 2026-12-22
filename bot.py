
import os
import asyncio
import inspect

from polyester import (
    AsyncPolyester,
    POLYESTER_TESTNET_ENVIRONMENT,
)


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

        print("SDK initialized.")
        print("Checking account authentication...")

        # ORDER API METHODS
        print("\n========== ORDER API METHODS ==========")

        order_methods = [
            name for name in dir(client.orders)
            if not name.startswith("_")
        ]

        print("AVAILABLE ORDER METHODS:", order_methods)

        # METHOD SIGNATURES
        print("\n========== ORDER METHOD SIGNATURES ==========")

        for name in ("create", "preview", "list_open", "get", "cancel"):
            method = getattr(client.orders, name, None)

            if callable(method):
                try:
                    print(name, inspect.signature(method))
                except Exception as error:
                    print(name, "Signature unavailable:", error)
            else:
                print(name, "NOT AVAILABLE")

        # CREATE ORDER REQUEST DETAILS
        print("\n========== CREATE ORDER REQUEST ==========")

        create_method = client.orders.create
        method_globals = getattr(create_method, "__globals__", {})

        if not method_globals:
            method_globals = getattr(
                getattr(create_method, "__func__", None),
                "__globals__",
                {}
            )

        found = False

        for name, obj in method_globals.items():
            if "CreateOrderRequest" in name:
                print("FOUND:", name)

                try:
                    print("SIGNATURE:", inspect.signature(obj))
                except Exception as error:
                    print("Signature unavailable:", error)

                print("FIELDS:", getattr(obj, "model_fields", "Not available"))
                print("CLASS MODULE:", getattr(obj, "__module__", "Unknown"))

                try:
                    print("SOURCE FILE:", inspect.getsourcefile(obj))
                except Exception as error:
                    print("SOURCE ERROR:", error)

                found = True

        if not found:
            print("Request class not found in method globals.")

        # MARKET DISCOVERY
        spot_config = await client.market_data.get_spot_config()
        config = spot_config.raw

        pairs = config.get("pairs", [])

        enabled_pairs = [
            pair for pair in pairs
            if pair.get("status") == "PAIR_STATUS_ENABLED"
        ]

        print("\n========== MARKET DISCOVERY ==========")
        print("TOTAL MARKETS:", len(pairs))

        for pair in pairs:
            print(
                pair.get("symbol", pair.get("pair", "Unknown")),
                "| Status:", pair.get("status"),
                "| Min Qty:", pair.get("minQtyBase"),
                "| Min Notional:", pair.get("minNotionalQuote"),
                "| Step:", pair.get("stepSize"),
                "| Tick:", pair.get("tickSize"),
            )

        print("ENABLED MARKETS:", len(enabled_pairs))

        # BALANCE CHECK
        print("\n========== BALANCE CHECK ==========")

        result = await client.balances.list()

        print("AUTHENTICATION SUCCESSFUL")
        print("Balance records:", len(result.balances))

        # ASSET MAPPING
        print("\n========== ASSET BALANCES ==========")

        assets = config.get("assets", [])
        print("ASSET METADATA RECORDS:", len(assets))

        assets_by_id = {}

        for asset in assets:
            ledger_id = asset.get("ledgerId")

            if ledger_id is not None:
                assets_by_id[int(ledger_id)] = asset

        for balance in result.balances:
            asset = assets_by_id.get(int(balance.asset_id), {})

            print(
                "Symbol:", asset.get("asset", "Unknown"),
                "| ID:", balance.asset_id,
                "| Scale:", asset.get("quantityScale", "Unknown"),
                "| Trading Raw:", balance.trading,
                "| Available Raw:", balance.available,
                "| Reserved Raw:", balance.reserved,
            )

        # BUY PREVIEW
        print("\n========== BUY ORDER PREVIEW ==========")

        try:
            buy_preview = await client.orders.preview(
                symbol="USDC-USDT",
                side="buy",
                order_type="market",
                max_quote_debit="10",
            )

            print("BUY PREVIEW RESULT:", repr(buy_preview))

        except Exception as error:
            print("BUY PREVIEW ERROR:", type(error).__name__, str(error))

        # SELL PREVIEW
        print("\n========== SELL ORDER PREVIEW ==========")

        try:
            sell_preview = await client.orders.preview(
                symbol="USDC-USDT",
                side="sell",
                order_type="market",
                quote_proceeds="10",
            )

            print("SELL PREVIEW RESULT:", repr(sell_preview))

        except Exception as error:
            print("SELL PREVIEW ERROR:", type(error).__name__, str(error))

        print("\n========== TEST COMPLETE ==========")
        print("Market discovery successful.")
        print("Balance reading successful.")
        print("Preview test completed.")
        print("No orders submitted.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("TEST FAILED:", type(error).__name__, str(error))
        raise
