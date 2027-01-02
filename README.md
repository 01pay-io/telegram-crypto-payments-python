[![Crypto payments for Telegram bots in Python by 01Pay](.github/banner.png)](https://01pay.io)

# Crypto payments for Telegram bots in Python

Take USDT, Bitcoin, Solana and other coins in a Telegram bot you already have. The library works with aiogram, python-telegram-bot and pyTelegramBotAPI. It has no update loop, no database and no dependencies, so it fits into your code instead of replacing it. Python 3.9+.

[Download](https://github.com/01pay-io/telegram-crypto-payments-python/releases/latest) · [API reference](https://app.01pay.io/docs) · [Create an account](https://app.01pay.io/?lang=en#register) · [01pay.io](https://01pay.io)

## Install

```bash
pip install "git+https://github.com/01pay-io/telegram-crypto-payments-python.git"
```

Or copy [`onepay_telegram.py`](onepay_telegram.py) next to your bot: it is one file.

## Try the example

[`example_aiogram.py`](example_aiogram.py) is a complete shop bot on aiogram 3: a `/buy` command, a payment button, a check and delivery.

```bash
pip install aiogram
BOT_TOKEN=… BOT_USERNAME=my_shop_bot ONEPAY_API_KEY=01p_test_… ONEPAY_URL=https://app.01pay.io python example_aiogram.py
```

## Use it in your bot

```python
import asyncio, os
from onepay_telegram import OnePayTelegram

pay = OnePayTelegram(os.environ["ONEPAY_API_KEY"], "https://app.01pay.io", bot_username="my_shop_bot")

# 1. Create an order and send order["url"] as a button
order = await asyncio.to_thread(pay.create, 9.99, description="Premium, 1 month")

# 2. The buyer comes back with /start <reference>. Ask the API before you deliver
if await asyncio.to_thread(pay.is_paid, order["id"]):
    ...

# 3. Deliver to buyers who paid and closed the browser
asyncio.create_task(pay.awatch(pending, on_paid))
```

## Prices in another currency

If your prices are not in dollars, send them as they are. 01Pay converts the price at the current rate when the order is opened, and the buyer sees your price and the exact amount in the coin.

```python
order = await asyncio.to_thread(pay.create, price_amount=1000, price_currency="CZK", description="Premium, 1 month")
```

## Test without money

Create a test key (`01p_test_…`) in the [dashboard](https://app.01pay.io), under **API keys**. It comes with its own webhook secret. Create a payment as usual, then finish it with one request, or with a button on the payment page:

```bash
curl -s https://app.01pay.io/v1/test/payments/chk_… \
  -H "Authorization: Bearer $ONEPAY_TEST_KEY" -H "Content-Type: application/json" \
  -d '{"result":"paid"}'
```

You get the same signed webhook as for a real payment. Before you launch, replace both the key and the secret with live ones.

## Three rules

- **The API key stays on your server.** Never in a browser, a mobile app or a public repository.
- **The buyer coming back is not proof of payment.** Ask the API.
- **Verify every webhook** against the raw body, before any JSON parsing. The function for it is in this library.

## Coins and minimum amounts

| Coin | Network | Invoices from |
|---|---|---|
| USDT, USDC | Polygon | $1 |
| USDT, USDC, BNB | BNB Smart Chain | $2 |
| USDT, USDC, SOL | Solana | $2 |
| USDC, ETH | Base | $1 / $2 |
| USDT | TRON (TRC-20) | $10 |
| BTC | Bitcoin Lightning | $1 |
| BTC | Bitcoin | $20 |
| LTC, DOGE, BCH, DASH | own networks | $5 |
| ETH | Ethereum | $20 |

The [full list](https://01pay.io/accept/) has more than 30 coins on 24 networks. `GET /v1/coins` returns the ones that are available now.

## FAQ

### Is the return to the bot proof of payment?

No. The `/start` payload is visible in the buyer's address bar. `is_paid()` asks the API.

### Do I need a public server for webhooks?

No. `watch()` and `awatch()` check your pending orders. If you have a server, `verify_webhook()` checks signed notifications.

### Can I give access to a paid channel?

Yes: create a one-time invite link with the Bot API in your delivery code. There is a [step-by-step article](https://01pay.io/blog/telegram-bot-crypto-payments/).

### How much does 01Pay cost?

The library is free. The fee is 0.4% of each credited payment, with no monthly cost. See [pricing](https://01pay.io/pricing/).

## Help

Bugs and ideas: open an issue, without API keys and customer data. Your account or a payment: [support@01pay.io](mailto:support@01pay.io). Vulnerabilities: see [SECURITY.md](SECURITY.md).

## More from 01Pay

- Shops: [WooCommerce](https://github.com/01pay-io/woocommerce-crypto-payment-gateway) · [PrestaShop](https://github.com/01pay-io/prestashop-crypto-payment-gateway) · [Magento 2](https://github.com/01pay-io/magento-2-crypto-payment-gateway) · [OpenCart](https://github.com/01pay-io/opencart-crypto-payment-gateway) · [Easy Digital Downloads](https://github.com/01pay-io/easy-digital-downloads-crypto-payment-gateway) · [Paid Memberships Pro](https://github.com/01pay-io/paid-memberships-pro-crypto-payment-gateway)
- Hosting billing: [WHMCS](https://github.com/01pay-io/whmcs-crypto-payment-gateway) · [Blesta](https://github.com/01pay-io/blesta-crypto-payment-gateway) · [WISECP](https://github.com/01pay-io/wisecp-crypto-payment-gateway) · [FOSSBilling](https://github.com/01pay-io/fossbilling-crypto-payment-gateway) · [Paymenter](https://github.com/01pay-io/paymenter-crypto-payment-gateway)
- Forums and game servers: [XenForo](https://github.com/01pay-io/xenforo-crypto-payment-gateway) · [Invision Community](https://github.com/01pay-io/invision-community-crypto-payment-gateway) · [Azuriom](https://github.com/01pay-io/azuriom-crypto-payment-gateway)
- SDKs: [Node.js and TypeScript](https://github.com/01pay-io/crypto-payment-gateway-nodejs) · [Python](https://github.com/01pay-io/crypto-payment-gateway-python) · [PHP](https://github.com/01pay-io/crypto-payment-gateway-php) · [Laravel](https://github.com/01pay-io/crypto-payment-gateway-laravel) · [Go](https://github.com/01pay-io/crypto-payment-gateway-go) · [C# and .NET](https://github.com/01pay-io/crypto-payment-gateway-dotnet) · [Java and Kotlin](https://github.com/01pay-io/crypto-payment-gateway-java) · [Ruby](https://github.com/01pay-io/crypto-payment-gateway-ruby)
- Telegram bots: [Node.js](https://github.com/01pay-io/telegram-crypto-payments-nodejs)
- [MCP server for AI agents](https://github.com/01pay-io/crypto-payments-mcp-server) · [Postman collection](https://github.com/01pay-io/crypto-payment-api-postman)

## License

[MIT](LICENSE). Made by [01Pay](https://01pay.io).
