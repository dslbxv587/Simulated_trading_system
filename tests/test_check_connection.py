"""Offline tests for the paper-account checks. No Gateway is needed."""

import pytest

from check_connection import AccountCheckError, connect_paper

PAPER = "DU0000001"


class FakeIB:
    def __init__(self, accounts=(), connect_error=None):
        self.accounts = list(accounts)
        self.connect_error = connect_error
        self.connect_kwargs = None
        self.disconnected = False

    def connect(self, host, port, **kwargs):
        self.connect_kwargs = kwargs
        if self.connect_error:
            raise self.connect_error

    def managedAccounts(self):
        return self.accounts

    def disconnect(self):
        self.disconnected = True


@pytest.mark.parametrize("configured", [None, "", "  ", "DU", "U0000001"])
def test_invalid_config_prevents_connection(configured):
    ib = FakeIB([PAPER])
    with pytest.raises(AccountCheckError):
        connect_paper(ib, "127.0.0.1", 4002, configured)
    assert ib.connect_kwargs is None


@pytest.mark.parametrize(
    "accounts",
    [[], ["U0000001"], [PAPER, "U0000001"], ["DU0000002"]],
    ids=["empty", "non-paper", "mixed", "mismatched"],
)
def test_bad_gateway_accounts_disconnect(accounts):
    ib = FakeIB(accounts)
    with pytest.raises(AccountCheckError) as caught:
        connect_paper(ib, "127.0.0.1", 4002, PAPER)
    assert ib.disconnected
    assert "0000" not in str(caught.value)


def test_connection_error_disconnects():
    ib = FakeIB(connect_error=ConnectionError("refused"))
    with pytest.raises(ConnectionError):
        connect_paper(ib, "127.0.0.1", 4002, PAPER)
    assert ib.disconnected


def test_valid_account_connects_read_only():
    ib = FakeIB([PAPER])
    assert connect_paper(ib, "127.0.0.1", 4002, PAPER) == PAPER
    assert ib.connect_kwargs["readonly"] is True
    assert not ib.disconnected
