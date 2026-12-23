"""Read-only check of the IBKR paper Gateway. Never submits orders."""

import math
import os
import sys

from dotenv import load_dotenv
from ib_async import IB, StartupFetch, Stock

PAPER_PREFIX = "DU"
CLIENT_ID = 1
QUOTE_TIMEOUT_SECONDS = 15
MARKET_DATA_TYPES = {1: "live", 2: "frozen", 3: "delayed", 4: "delayed-frozen"}


class AccountCheckError(RuntimeError):
    """The configured or connected account is not the expected paper account."""


def require_paper_config(account):
    """Validate the configured account before any connection is made."""
    account = (account or "").strip()
    if not account.startswith(PAPER_PREFIX) or account == PAPER_PREFIX:
        raise AccountCheckError("IB_ACCOUNT must be a paper account ID starting with DU.")
    return account


def verify_accounts(expected, accounts):
    """Validate the accounts reported by the Gateway without revealing them."""
    if not accounts:
        raise AccountCheckError("The Gateway reported no accounts.")
    if any(not account.startswith(PAPER_PREFIX) for account in accounts):
        raise AccountCheckError("The Gateway reported a non-paper account.")
    if expected not in accounts:
        raise AccountCheckError("The Gateway account does not match IB_ACCOUNT.")


def connect_paper(ib, host, port, account, readonly=True):
    """Connect and return only if the paper account is verified.

    `readonly` limits what ib_async requests at startup. It does not block orders.
    """
    account = require_paper_config(account)
    try:
        # Fetch nothing at startup, so no account data is read before the check.
        ib.connect(
            host, port, clientId=CLIENT_ID, readonly=readonly, fetchFields=StartupFetch(0)
        )
        verify_accounts(account, ib.managedAccounts())
    except BaseException:
        ib.disconnect()
        raise
    return account


def read_net_liquidation(ib, account):
    for item in ib.accountSummary(account):
        if item.tag == "NetLiquidation":
            return float(item.value), item.currency
    raise RuntimeError("The Gateway returned no net liquidation value.")


def is_price(value):
    return value is not None and math.isfinite(value) and value > 0


def spy_contract(ib):
    contract = Stock("SPY", "SMART", "USD", primaryExchange="ARCA")
    if not all(ib.qualifyContracts(contract)):
        raise RuntimeError("The SPY contract could not be resolved.")
    return contract


def read_spy_quote(ib):
    """Return (price, field, data type, time); uses delayed data if not subscribed."""
    contract = spy_contract(ib)
    ib.reqMarketDataType(3)
    ticker = ib.reqMktData(contract)
    try:
        for _ in range(QUOTE_TIMEOUT_SECONDS):
            ib.sleep(1)
            if is_price(ticker.last):
                break
        for field in ("last", "close"):
            price = getattr(ticker, field)
            if is_price(price):
                data_type = MARKET_DATA_TYPES.get(ticker.marketDataType, "unknown")
                return price, field, data_type, ticker.time
    finally:
        ib.cancelMktData(contract)
    raise RuntimeError("No SPY price arrived before the timeout.")


def main():
    load_dotenv()
    ib = IB()
    try:
        account = connect_paper(
            ib,
            os.environ["IB_HOST"],
            int(os.environ["IB_PORT"]),
            os.environ.get("IB_ACCOUNT"),
        )
        print("Paper account verified: DU***")
        value, currency = read_net_liquidation(ib, account)
        print(f"Net liquidation: {value:,.2f} {currency}")
        price, field, data_type, received = read_spy_quote(ib)
        print(f"SPY {field}: {price:.2f} ({data_type}, received {received:%Y-%m-%d %H:%M:%S %Z})")
    except AccountCheckError as error:
        print(f"Account check failed: {error}", file=sys.stderr)
        return 1
    finally:
        ib.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
