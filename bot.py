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

        print("ALL SPOT MARKET CONFIG:")
        print(spot_config.raw)

        result = await client.balances.list()

        print("AUTHENTICATION SUCCESSFUL")
        print("Balance records:", len(result.balances))
        print("Balance read completed.")
        print("No orders placed.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("TEST FAILED:", type(error).__name__)
        print("Check API credentials, permissions and SDK.")
        raise
