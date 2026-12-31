# MiniBiz — Telegram Business Tools

MiniBiz is a Russian-language Telegram storefront built with Python, aiogram 3 and SQLite. It is designed as a reusable starter product for small businesses.

## Customer features

- Browse categories and product cards.
- Navigate products with previous/next buttons.
- Add products to a persistent cart, change quantities and remove items.
- Submit one order containing multiple cart items.
- Provide a customer name and phone number (typed or shared contact).
- View previous orders and their current status.
- Send a message to the business administrator.

## Administrator features

- Admin access restricted by Telegram numeric IDs in \`ADMIN_IDS\`.
- Manage categories and products from Telegram.
- Review new, accepted, rejected, completed and all orders.
- Browse order lists in pages of five.
- Open an order to view customer details and line items.
- Accept or reject new orders; complete accepted orders.
- Search orders with \`/find query\` by order number, Telegram ID, username, customer name or phone.
- Customer notifications when an order status changes.

## Requirements

- Python 3.10 or newer.
- A Telegram bot token from BotFather.
- One or more administrator Telegram numeric IDs.
- A host that can keep a Python process running and access Telegram.

Install and run:

\`\`\`bash
git clone https://github.com/cosmos634/-MiniBiz-Telegram-Business-Tools.git
cd -- -MiniBiz-Telegram-Business-Tools
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
\`\`\`

Edit \`.env\`:

\`\`\`env
BOT_TOKEN=your_bot_token
ADMIN_IDS=123456789
DB_PATH=data/minibiz.db
\`\`\`

Use comma-separated numeric Telegram IDs for multiple administrators. Keep \`.env\` private; never commit the real token. Each administrator should open the bot and send \`/start\` before the bot can message them.

Start:

\`\`\`bash
python main.py
\`\`\`

## Tests

Run the automated test suite:

\`\`\`bash
python -m unittest discover -s tests -v
\`\`\`

GitHub Actions runs the same unit tests on pushes and pull requests.

## Data, backup and logs

- SQLite database path defaults to \`data/minibiz.db\`.
- Existing database is backed up with SQLite's online backup API at startup, before schema initialization.
- Up to the latest ten backup files are retained in \`data/backups/\`.
- Application logs are written to \`logs/minibiz.log\`.
- Backups and logs may contain customer information. Restrict access, protect the host, and establish a retention policy with the business owner.
- Back up the database off-device before deploying updates to a live store. Test restore procedures before relying on backups.

## Before delivering to a business

1. Set the customer's own bot token and administrator IDs.
2. Replace demonstration products, categories, descriptions, prices and photos with the business's real catalog.
3. Confirm the currency and price units. The current display label is TJS.
4. Test a complete customer order and each admin status transition.
5. Confirm every administrator can receive messages from the bot.
6. Configure host restart-on-failure and monitor the log file.
7. Agree with the customer on hosting, support, backup handling and who owns the bot token and data.

## Current limitations

This is an MVP storefront, not a complete commerce platform. It does not include online payments, delivery-zone/pricing rules, inventory management, tax invoices, a web dashboard, multi-tenant hosting, or automated customer support. Those features must be scoped separately rather than promised as included.

## Project structure

\`\`\`text
.
├── handlers/
│   ├── admin.py
│   ├── catalog_admin.py
│   └── user.py
├── tests/
│   └── test_database.py
├── data/                 # SQLite database and backups (runtime)
├── logs/                 # Runtime logs
├── .env.example
├── config.py
├── database.py
├── order_queries.py
├── keyboards.py
├── main.py
├── products.py
├── states.py
└── requirements.txt
\`\`\`
