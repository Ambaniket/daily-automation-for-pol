print("\n========== ASSET BALANCES ==========")

assets = config.get("assets", [])

print("ASSET METADATA RECORDS:", len(assets))

assets_by_id = {
    int(asset["ledgerId"]): asset
    for asset in assets
    if asset.get("ledgerId") is not None
}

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
