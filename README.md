# MiniBiz — Telegram Business Tools

MiniBiz is a Russian-language Telegram storefront built with Python, aiogram 3 and SQLite. It is intended for a single small business per bot installation.

## Customer features

- Browse categories that contain available products.
- View product descriptions, prices and Telegram-hosted photos.
- Add products to a persistent cart; change quantities, remove items or clear the cart.
- Submit an order with a customer name and phone number.
- Review previous orders and their current statuses.
- Contact the business administrator.

## Administrator features

- Access restricted by numeric Telegram IDs in \`ADMIN_IDS\`.
- Create, rename and delete categories.
- Add, edit and delete products, including photos.
- Review new, accepted, rejected, completed and all orders.
- Search orders by order number, Telegram ID, username, customer name or phone with paginated results using `/find query`.
- Accept or reject new orders and complete accepted orders.
- Customer notifications when an order status changes.

## Requirements

- Python 3.10 or newer.
- A Telegram bot token created with BotFather.
- At least one administrator's numeric Telegram ID.
- An always-on host with outbound internet access to Telegram.

## Installation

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
BOT_TOKEN=your_telegram_bot_token
ADMIN_IDS=123456789
DB_PATH=data/minibiz.db
\`\`\`

Never commit the real bot token or share it with customers. The customer should own their bot token and administrator list. Run the bot:

\`\`\`bash
python main.py
\`\`\`

The database is created automatically. A demo catalog is seeded only when the database is first created; deleting all categories will not cause demo products to reappear after restart.

## Data protection and logs

- SQLite uses foreign-key enforcement and a busy timeout.
- Order creation, order-item insertion and the buyer's cart clearing happen in one database transaction.
- Cart quantities are bounded to 99 per product.
- A verified SQLite online backup is created before startup when an existing database is present.
- Backups are stored under \`data/backups/\` by default and the newest 10 are retained.
- Application logs are written to both the console and \`logs/minibiz.log\`.

Backups must be copied to storage outside the application host as part of a real customer's recovery plan. A local backup does not protect against loss of the entire server or disk.

## Tests

Run the automated database suite:

\`\`\`bash
python -m unittest discover -s tests -v
python -m compileall -q .
\`\`\`

GitHub Actions runs these checks on pushes to the development branch and pull requests targeting \`main\`.

## Acceptance checklist before a paid installation

1. Replace the demo catalog with the business's real products, prices and photos.
2. Confirm all intended administrator Telegram IDs and test access with a non-admin account.
3. Complete a real customer order from category selection through admin notification.
4. Accept, reject and complete test orders; verify customer notifications.
5. Test cart add, increment, decrement, deletion, clear and checkout.
6. Confirm backup creation and perform a restore test before launch.
7. Configure the host to restart the process after failure and monitor logs.
8. Agree with the business on hosting ownership, backup copies, support and update responsibilities.

## Explicit MVP limitations

This release does not include online payments, stock/inventory control, delivery-zone pricing, tax/accounting documents, a web dashboard, multi-tenant SaaS hosting or automated customer support. These must be scoped and priced as separate upgrades.

MiniBiz should be sold as a supervised installation only after the acceptance checklist passes on the actual deployment environment.
