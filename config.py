import os

# TON Testnet (switch to mainnet later)
TON_RPC_URL = "https://testnet.toncenter.com/api/v2/jsonRPC"
TON_API_URL = "https://testnet.toncenter.com/api/v2/"
TON_EXPLORER = "https://testnet.tonscan.org"

# Free API key (optional, increases limits)
TON_API_KEY = os.getenv("TON_API_KEY", "")  # Get free at toncenter.com

# App deposit wallet (TBA - generate or use burner for test)
# APP_WALLET_ADDRESS = "EQ..." 

# Price oracle
COINGECKO_TON_RUB = "https://api.coingecko.com/api/v3/simple/price?ids=the-open-network&vs_currencies=rub"

# Min deposit TON
MIN_DEPOSIT_TON = 0.01

# Confirmations needed
CONFIRMATIONS = 5

# Site custodial wallet (testnet)
SITE_TON_ADDRESS = "EQD3hN5KCLKS9m87uJNiUENQruCbJoq6tERXsYJ7Qb6YV9L5"  # Generated testnet v4R2
SITE_TON_MNEMONICS = "word1 word2 ... word24"  # Replace with real mnemonics from tonweb
SITE_TON_PRIVATE_KEY = "hex_private_key_here"  # From tonweb

