"""Offline: no account, no network."""
import hashlib, hmac, json, os, sys, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from onepay_telegram import OnePayError, OnePayTelegram

verify_webhook = OnePayTelegram.verify_webhook
KEY, SECRET, BASE = "01p_test_" + "x" * 40, "test-secret-not-real", "https://pay.example.com"
BODY = json.dumps({"id": "evt_1", "type": "invoice.paid", "data": {"order_id": "tg_abc"}}).encode()


def sign(ts, body=BODY):
    mac = hmac.new(SECRET.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return {"X-01Pay-Timestamp": str(ts), "X-01Pay-Event-Id": "evt_1", "X-01Pay-Signature": "v1=" + mac}


class Tests(unittest.TestCase):
    def test_webhook(self):
        now = int(time.time())
        self.assertEqual(verify_webhook(BODY, sign(now), SECRET)["type"], "invoice.paid")
        for body, headers in ((BODY + b" ", sign(now)), (BODY, sign(now - 900)), (BODY, {**sign(now), "X-01Pay-Event-Id": "evt_2"}), (BODY, {})):
            with self.assertRaises(OnePayError):
                verify_webhook(body, headers, SECRET)

    def test_start(self):
        pay = OnePayTelegram(KEY, BASE, bot_username="shop_bot")
        self.assertEqual(pay.reference_from_start("abc123"), "abc123")
        self.assertIsNone(pay.reference_from_start("../evil"))


if __name__ == "__main__":
    unittest.main()
