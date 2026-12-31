# MiniBiz — Sellable MVP Roadmap

This roadmap defines the minimum work required before MiniBiz is delivered to a paying small-business customer. The goal is a reliable, configurable Telegram storefront—not an overbuilt commerce platform.

## Release gate 0 — Integrate and protect existing work
- Treat the current `main` branch as the only source of truth for this implementation; PR #4 is excluded.
- Build and verify order pagination/search, SQLite backup, logging, and database tests directly on the PR #5 branch.
- Run the full test suite on the PR #5 branch and verify GitHub Actions.
- Review database schema changes and backup/restore behavior before deployment.

## Release gate 1 — Customer ordering must work end to end
- Verify category navigation, product previous/next navigation, product photos, and empty-category handling.
- Verify persistent cart add, increment, decrement, remove, clear, and checkout flows.
- Ensure inline cart and reply-keyboard cart always show the same database state.
- Verify customer name, phone/contact, order summary, and admin notification.
- Verify customer order history and status notifications.
- Use message editing for catalog/cart navigation where possible; avoid duplicate stale messages.
- Add handler-level tests for callback routing, ownership, invalid/stale callbacks, and FSM transitions.

## Release gate 2 — Admin operations and access control
- Verify admin-only access for every command, callback, and FSM message step.
- Complete category CRUD: add, rename, delete; prevent accidental deletion or clearly confirm cascading product removal.
- Complete product CRUD: add, edit details/price/photo, replace photo, delete.
- Ensure empty categories remain manageable by admins but are hidden from customers.
- Verify order queues for new, accepted, rejected, completed, and all orders; pagination, search, status transitions, and refresh.
- Validate callback data and user-provided text; escape Telegram HTML output.

## Release gate 3 — Data integrity and reliability
- Add tests for category/product CRUD, cart consistency, checkout transactionality, and status transitions.
- Test backup creation, integrity check, restore procedure, and retention.
- Ensure SQLite connections close reliably and database operations use safe transactions and parameterized queries.
- Handle Telegram API errors without silently losing orders; make failures observable in logs.
- Prevent duplicate checkout/order creation from repeated taps or retries.
- Add graceful shutdown and clear startup configuration validation.

## Release gate 4 — Delivery and operations
- Provide a clean .env.example and Russian setup/deployment instructions.
- Document how the owner obtains and protects their own bot token and admin Telegram IDs.
- Provide a deployment recipe for a supported always-on host, restart-on-failure, log access, and update/rollback.
- Confirm the business owns its bot token, catalog, and customer data; never use the developer's personal token for a client.
- Establish backup schedule, retention, restore responsibility, support window, and hosting ownership.
- Run a real acceptance test with a sample business catalog and at least one complete customer/admin order cycle.

## Explicitly out of MVP scope
Online payments, inventory/stock management, delivery-zone pricing, tax/accounting documents, web dashboard, multi-tenant SaaS hosting, and automated support. Quote these as separate upgrades, not as included features.

## Definition of sellable
MiniBiz is ready for a first paid installation when all release gates above are checked, tests pass, a real Telegram acceptance test succeeds, the customer can manage their own catalog and orders, and deployment/backup ownership is documented. Until then, sell only as a supervised pilot with the limitations stated clearly.
