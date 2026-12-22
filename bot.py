
import os
import sys

def main():
    print("Polyester Testnet Bot")
    print("--------------------")

    key_id = os.getenv("POLYESTER_API_KEY_ID")
    private_key = os.getenv("POLYESTER_API_PRIVATE_KEY")

    if not key_id or not private_key:
        print("API credentials not configured yet.")
        sys.exit(1)

    print("API credentials detected.")
    print("Ready for API connection testing.")
    print("No orders will be placed.")

if __name__ == "__main__":
    main()
  
