import os
from dotenv import load_dotenv
from ib_async import IB

load_dotenv()
ib = IB()
ib.connect(os.environ["IB_HOST"], int(os.environ["IB_PORT"]), clientId=1)
accounts = ib.managedAccounts()
print("Connected. Accounts:", accounts)
assert all(a.startswith("DU") for a in accounts), "Not a paper account!"
ib.disconnect()