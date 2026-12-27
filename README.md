# MiniBiz — Telegram Business Tools

Minimal Telegram storefront MVP built with **aiogram 3** and Python's built-in **sqlite3**.

## MVP features

- Product catalog with optional product photos.
- Product selection and quantity input.
- Customer name and phone collection.
- Orders saved in SQLite.
- New-order notifications sent to configured admins.
- Admin order controls: accept, reject, complete.
- `/orders` command for the latest orders.
- Ready-to-use `images/` directory for future product photos.

## Project structure

```text
MiniBiz/
├── handlers/
│   ├── __init__.py
│   ├── admin.py
│   └── user.py
├── images/
│   └── .gitkeep
├── data/                 # SQLite database is created here
├── .env.example
├── .gitignore
├── config.py
├── database.py
├── keyboards.py
├── main.py
├── products.py
├── requirements.txt
└── states.py
```

## Setup

Python 3.10+ is recommended.

1. Clone the repository:

   ```bash
   git clone https://github.com/cosmos634/-MiniBiz-Telegram-Business-Tools.git
   cd -MiniBiz-Telegram-Business-Tools
   ```

2. Create and activate a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate
   ```

   On Windows use `.venv\\Scripts\\activate`.

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Create your environment file:

   ```bash
   cp .env.example .env
   ```

5. Edit `.env` and set:

   - `BOT_TOKEN`: token from BotFather.
   - `ADMIN_IDS`: comma-separated Telegram numeric IDs, for example `123456789,987654321`.
   - `DB_PATH`: SQLite path (default: `data/minibiz.db`).

6. Run:

   ```bash
   python main.py
   ```

The database and tables are created automatically on first start.

## Add product images later

Edit the `image` field for a product in `products.py`, then put the matching file inside `images/`.

Example: product with `"image": "coffee.jpg"` will use `images/coffee.jpg`. If the image is absent, the bot sends a text product card instead.

## Admin commands

- `/orders` — show the 10 latest orders.
- New order notifications include buttons to accept, reject, or complete an order.

Only Telegram IDs listed in `ADMIN_IDS` can manage orders.

## Notes

- This is an MVP: it does not include online payments, a cart with multiple products, inventory tracking, or a web dashboard.
- The admin must start the bot once (send `/start`) before Telegram allows the bot to message that admin.
- Product catalog data is currently configured in `products.py`; orders are persisted in SQLite.
