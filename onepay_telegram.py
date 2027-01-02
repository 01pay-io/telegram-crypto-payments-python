"""01Pay crypto payments for an existing Telegram bot (aiogram, python-telegram-bot, pyTelegramBotAPI).

A library, not a bot: no update loop, no /start handler, no database.

    pay = OnePayTelegram(api_key=os.environ["ONEPAY_API_KEY"], base_url="https://app.01pay.io", bot_username="my_shop_bot")
    order = pay.create(9.99, description="Premium, 1 month")
    # order["url"]        the 01Pay page — put it on a URL button
    # order["reference"]  your key for this order (comes back in /start) — store it
    # order["id"]         the checkout id

The /start return is NOT proof of payment — is_paid() asks the API. Buyers close
the browser — run watch() (or its async twin awatch()) over your pending orders.
Standard library only; Python 3.9+.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Awaitable, Callable, Dict, Iterable, Mapping, Optional

PAID = {"paid", "overpaid"}
DEAD = {"expired", "underpaid_closed", "late"}
_KEY_RE = re.compile(r"^(?:01p|cg)_(live|test)_[A-Za-z0-9_-]{40}$")
_CHK_RE = re.compile(r"^chk_[A-Za-z0-9]{20}$")
_REF_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class OnePayError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        raise OnePayError("redirects are not followed")


class OnePayTelegram:
    def __init__(self, api_key: str, base_url: str, bot_username: str = "", timeout: float = 20.0):
        if not _KEY_RE.match(api_key or ""):
            raise ValueError("api_key must be a 01Pay key: 01p_live_…")
        u = urllib.parse.urlsplit(base_url)
        local = u.hostname in ("localhost", "127.0.0.1", "::1")
        if u.scheme != "https" and not (local and u.scheme == "http"):
            raise ValueError("base_url must be https://")
        self._key, self._base, self._timeout = api_key, f"{u.scheme}://{u.netloc}", timeout
        self.bot_username = bot_username.lstrip("@")
        self._opener = urllib.request.build_opener(_NoRedirect())

    def create(self, amount_usd: Optional[float] = None, reference: Optional[str] = None, description: Optional[str] = None,
               coins: Optional[list] = None, return_to_bot: bool = True, *,
               price_amount: Optional[float] = None, price_currency: Optional[str] = None) -> Dict[str, Any]:
        """Open an order: amount_usd, or price_amount with price_currency (1000, "CZK"). The buyer picks the coin on the 01Pay page."""
        own = price_amount is not None or price_currency is not None
        if own == (amount_usd is not None) or (own and (price_amount is None or not price_currency)):
            raise ValueError("Send amount_usd, or price_amount with price_currency")
        ref = reference or secrets.token_urlsafe(15).replace("-", "").replace("_", "")[:20]
        if not _REF_RE.match(ref):
            raise ValueError("reference: at most 64 characters of A-Za-z0-9_- (it travels in a /start link)")
        body: Dict[str, Any] = {"order_id": f"tg_{ref}"}
        body.update({"price_amount": price_amount, "price_currency": price_currency} if own else {"amount_usd": amount_usd})
        if description:
            body["description"] = description
        if coins:
            body["coins"] = coins
        if return_to_bot:
            if not self.bot_username:
                raise ValueError("bot_username is required to bring the buyer back to the bot")
            body["success_url"] = f"https://t.me/{self.bot_username}?start={ref}"
            body["cancel_url"] = f"https://t.me/{self.bot_username}"
        c = self._call("POST", "/v1/checkouts", body)
        return {"id": c["id"], "url": c["pay_url"], "reference": ref, "status": c["status"], "amount_usd": c["amount_usd"]}

    def status(self, checkout_id: str) -> str:
        if not _CHK_RE.match(str(checkout_id)):
            raise ValueError("not a checkout id")
        return str(self._call("GET", f"/v1/checkouts/{checkout_id}")["status"])

    def is_paid(self, checkout_id: str) -> bool:
        """The only trustworthy answer. Never deliver on the /start link alone."""
        return self.status(checkout_id) in PAID

    @staticmethod
    def reference_from_start(payload: Optional[str]) -> Optional[str]:
        t = (payload or "").strip()
        return t if _REF_RE.match(t) else None

    def watch(self, pending: Callable[[], Iterable[str]], on_paid: Callable[[str], Any],
              on_dead: Optional[Callable[[str], Any]] = None, interval: float = 20.0) -> threading.Event:
        """Sweep pending orders in a background thread. Set the returned Event to stop.
        `pending` must read storage that survives a restart."""
        stop = threading.Event()

        def loop():
            while not stop.is_set():
                try:
                    for cid in list(pending()):
                        try:
                            s = self.status(cid)
                            if s in PAID:
                                on_paid(cid)
                            elif s in DEAD and on_dead:
                                on_dead(cid)
                        except Exception as e:  # next order, not next sweep
                            print("01pay: sweep error:", e)
                except Exception as e:
                    print("01pay: sweep error:", e)
                stop.wait(interval)

        threading.Thread(target=loop, daemon=True).start()
        return stop

    async def awatch(self, pending: Callable[[], Awaitable[Iterable[str]]], on_paid: Callable[[str], Awaitable[Any]],
                     on_dead: Optional[Callable[[str], Awaitable[Any]]] = None, interval: float = 20.0) -> None:
        """The same sweep for asyncio bots (aiogram, python-telegram-bot): asyncio.create_task(pay.awatch(...))."""
        while True:
            try:
                for cid in list(await pending()):
                    try:
                        s = await asyncio.to_thread(self.status, cid)
                        if s in PAID:
                            await on_paid(cid)
                        elif s in DEAD and on_dead:
                            await on_dead(cid)
                    except Exception as e:
                        print("01pay: sweep error:", e)
            except Exception as e:
                print("01pay: sweep error:", e)
            await asyncio.sleep(interval)

    @staticmethod
    def verify_webhook(raw_body: bytes, headers: Mapping[str, str], secret: str, tolerance: int = 300) -> Dict[str, Any]:
        """Verify a webhook (raw body bytes!) and return the event with `reference` and `paid` added."""
        if not secret:
            raise OnePayError("webhook: the secret is empty")
        low = {k.lower(): v for k, v in headers.items()}
        ts, sig = str(low.get("x-01pay-timestamp", "")), str(low.get("x-01pay-signature", ""))
        if not re.fullmatch(r"\d{9,12}", ts) or not sig.startswith("v1="):
            raise OnePayError("webhook: missing signature headers")
        if abs(time.time() - int(ts)) > tolerance:
            raise OnePayError("webhook: too old")
        want = "v1=" + hmac.new(secret.encode(), ts.encode() + b"." + raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(want, sig):
            raise OnePayError("webhook: bad signature")
        ev = json.loads(raw_body)
        if ev.get("id") != low.get("x-01pay-event-id"):
            raise OnePayError("webhook: event id mismatch")
        order = str((ev.get("data") or {}).get("order_id", ""))
        ev["reference"] = order[3:] if order.startswith("tg_") else None
        ev["paid"] = ev.get("type") == "invoice.paid"
        return ev

    def _call(self, method: str, path: str, body: Any = None) -> Dict[str, Any]:
        data = None if body is None else json.dumps(body).encode()
        h = {"Authorization": f"Bearer {self._key}", "Accept": "application/json", "User-Agent": "01pay-telegram-py/1.0"}
        if data is not None:
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(self._base + path, data=data, method=method, headers=h)
        try:
            with self._opener.open(req, timeout=self._timeout) as r:
                status, raw = r.status, r.read(1_048_577)
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read(1_048_577)
        except OnePayError:
            raise
        except Exception as e:
            raise OnePayError(f"01Pay API unreachable: {e}") from None
        if len(raw) > 1_048_576:
            raise OnePayError("response too large", status)
        try:
            out = json.loads(raw or b"{}")
        except ValueError:
            raise OnePayError("response is not JSON", status) from None
        if status >= 400:
            raise OnePayError(str(out.get("message") or f"HTTP {status}"), status)
        return out
