"""Run locally from repository root. Generates a NEW test-only wallet, never prints its private key."""
from pathlib import Path
import os
from dotenv import load_dotenv
from solders.keypair import Keypair

root=Path(__file__).resolve().parent
path=root/'.env'
load_dotenv(path)
old=os.getenv('SOLANA_ISSUER_KEYPAIR')
if old:
    wallet=Keypair.from_json(old)
else:
    wallet=Keypair()
    # The original .gitignore excludes .env; check that before running this script.
    with path.open('a', encoding='utf-8') as file:
        file.write('\nSOLANA_ISSUER_KEYPAIR='+wallet.to_json()+'\n')
print('Public Devnet issuer address:', wallet.pubkey())
print('Private key is in local environment/.env only. Never commit it or fund with real SOL.')
