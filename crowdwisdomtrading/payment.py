"""x402 payment session: a requests.Session that pays any 402 it meets, like ai-hedge-fund's wallet.py.

The private key never leaves this process and is never logged; errors are re-raised as PaymentFailed
with the key stripped from the message.
"""
from __future__ import annotations

from typing import Any

import requests

BASE_MAINNET = "eip155:8453"
BASE_SEPOLIA = "eip155:84532"

# The x402 client refuses any single payment over $1. One of our calls costs more: the whole day of predictions
# ($10.00). Only that address on our own API gets a higher limit; every other call keeps the $1 limit.
OWN_API = "https://api.crowdwisdomtrading.com"
HIGHER_LIMITS = {"/x402/setups/today": "$10"}
MAYBE_PAID = (
    "the connection broke after the payment was sent, so you may have been charged. "
    "Check your wallet before you try again"
)


class PaymentFailed(requests.RequestException):
    """The x402 payment could not be made (no funds, facilitator down, wrong network)."""


def _scrub(text: str, secret: str) -> str:
    if not secret:
        return text
    out = text.replace(secret, "<redacted>")
    bare = secret[2:] if secret.lower().startswith("0x") else secret
    return out.replace(bare, "<redacted>") if bare else out


def payment_session(
    wallet_key: str, network: str = BASE_MAINNET, *, timeout: float = 60.0, base_url: str | None = None
) -> requests.Session:
    """requests.Session that pays x402 402s. The paying adapter is mounted only on `base_url` (when given) and
    redirects are off, so a 3xx to a third-party 402 can never be paid by accident. Needs crowdwisdomtrading[x402]."""
    try:
        from eth_account import Account
        from x402 import x402ClientSync
        from x402.http.clients.requests import PaymentError, x402HTTPAdapter
        from x402.mechanisms.evm import EthAccountSigner
        from x402.mechanisms.evm.exact import ExactEvmScheme
    except ImportError as exc:  # pragma: no cover - exercised only without the extra
        raise ImportError("x402 payments need: pip install 'crowdwisdomtrading[x402]'") from exc

    def new_client(limit: str | None = None) -> Any:
        client = x402ClientSync()
        client.register(network, ExactEvmScheme(EthAccountSigner(Account.from_key(wallet_key))))
        if limit and hasattr(client, "set_spend_controls"):  # older x402 versions have no limit at all
            client.set_spend_controls({"max_amount_per_payment": limit})
        return client

    class _Adapter(x402HTTPAdapter):
        def send(self, request: Any, **kwargs: Any) -> Any:  # type: ignore[override]
            try:
                return super().send(request, **kwargs)
            except PaymentError as exc:
                # x402 wraps a network error only after it has signed: the server may already have taken the money.
                if isinstance(exc.__cause__, requests.RequestException):
                    raise PaymentFailed(f"{MAYBE_PAID} ({type(exc.__cause__).__name__})") from None
                raise PaymentFailed(_scrub(str(exc), wallet_key)) from None
            except Exception as exc:
                raise PaymentFailed(f"{type(exc).__name__}: {_scrub(str(exc), wallet_key)}") from None

    session = requests.Session()
    adapter = _Adapter(new_client())
    if base_url:
        base = base_url.rstrip("/")
        session.mount(base, adapter)
        if base == OWN_API:
            for path, limit in HIGHER_LIMITS.items():  # requests uses the longest matching address
                session.mount(base + path, _Adapter(new_client(limit)))
    else:
        session.mount("https://", adapter)
        session.mount("http://", adapter)
    session.request = _with_defaults(session.request, timeout)  # type: ignore[method-assign]
    return session


def _with_defaults(request_fn: Any, timeout: float) -> Any:
    def wrapped(method: str, url: str, **kwargs: Any) -> Any:
        kwargs.setdefault("timeout", timeout)
        kwargs.setdefault("allow_redirects", False)
        return request_fn(method, url, **kwargs)

    return wrapped


def decode_receipt(response: requests.Response) -> dict[str, Any] | None:
    """The PAYMENT-RESPONSE receipt (tx hash, payer, network) or None when the call was not paid."""
    header = response.headers.get("PAYMENT-RESPONSE")
    if not header:
        return None
    try:
        from x402.http import decode_payment_response_header

        settled = decode_payment_response_header(header)
    except Exception:
        return None
    return {
        "success": settled.success,
        "transaction": settled.transaction,
        "network": settled.network,
        "payer": settled.payer,
        "amount": settled.amount,
    }
