
import os
import asyncio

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

        spot_config = await client.market_data.get_spot_config()
        config = spot_config.raw
        pairs = config.get("pairs", [])

        print("\n========== MARKET DISCOVERY ==========")
        print("TOTAL MARKETS:", len(pairs))

        enabled_pairs = []

        for pair in pairs:
            if pair.get("status") == "PAIR_STATUS_ENABLED":
                enabled_pairs.append(pair)

            print(
                pair.get("symbol", pair.get("pair", "Unknown")),
                "| Status:", pair.get("status"),
                "| Min Qty:", pair.get("minQtyBase"),
                "| Min Notional:", pair.get("minNotionalQuote"),
                "| Step:", pair.get("stepSize"),
                "| Tick:", pair.get("tickSize"),
            )

        print("\nENABLED MARKETS:", len(enabled_pairs))

        print("\n========== BALANCE CHECK ==========")

        result = await client.balances.list()

        print("AUTHENTICATION SUCCESSFUL")
        print("Balance records:", len(result.balances))

        print("\n========== ASSET BALANCES ==========")

        for balance in result.balances:
            print(balance)

        print("\n========== TEST COMPLETE ==========")
        print("Market discovery successful.")
        print("Balance reading successful.")
        print("No orders placed.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("TEST FAILED:", type(error).__name__)
        print("Check API credentials, permissions and SDK.")
        raise
