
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
        print("Checking latest account balances...")

        # MARKET CONFIGURATION
        spot_config = await client.market_data.get_spot_config()
        config = spot_config.raw

        assets = config.get("assets", [])

        assets_by_id = {}

        for asset in assets:
            ledger_id = asset.get("ledgerId")

            if ledger_id is not None:
                assets_by_id[int(ledger_id)] = asset

        # FETCH LATEST BALANCES
        result = await client.balances.list()

        print("\n========== BALANCE VERIFICATION ==========")
        print("Authentication: SUCCESS")
        print("Balance records:", len(result.balances))

        usdc_balance = None
        usdt_balance = None

        for balance in result.balances:
            asset = assets_by_id.get(int(balance.asset_id), {})
            symbol = asset.get("asset", "Unknown")

            if symbol not in ("USDC", "USDT"):
                continue

            # Raw ledger balance uses 18 decimal places.
            trading = int(balance.trading) / 10**18
            available = int(balance.available) / 10**18
            reserved = int(balance.reserved) / 10**18

            print(f"\nAsset: {symbol}")
            print(f"Trading balance: {trading:.8f}")
            print(f"Available balance: {available:.8f}")
            print(f"Reserved balance: {reserved:.8f}")

            if symbol == "USDC":
                usdc_balance = available

            elif symbol == "USDT":
                usdt_balance = available

        print("\n========== BUY TEST BALANCE SUMMARY ==========")

        if usdc_balance is not None:
            print(f"Available USDC: {usdc_balance:.8f}")
        else:
            print("USDC balance record not found.")

        if usdt_balance is not None:
            print(f"Available USDT: {usdt_balance:.8f}")
        else:
            print("USDT balance record not found.")

        print("\nBalance verification completed.")
        print("No orders submitted.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print("TEST FAILED:", type(error).__name__, str(error))
        raise
