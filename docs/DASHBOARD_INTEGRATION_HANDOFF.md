# Para Officinal Express — developer handoff

Para Officinal Express is a chat-based order preparation tool. The client types a list in French or Darija, for example `Uriage huile lavante 500 ml - 5, Savon Novobac - 2`. The app looks up catalogue references, asks the client to resolve ambiguous matches, and builds a draft for review. The public Vercel site runs the simulator. Confirmations create test receipts and do not reserve inventory, submit WooCommerce orders, or trigger fulfilment.

## Mind map

```mermaid
mindmap
  root((Para Officinal Express))
    Main dashboard
      Profil
      Nouvelle commande
        Launch Express
      Consultation Produit
      Passation and Suivi de commande
    Order conversation
      French or Darija
      Product and quantity or exact SKU
      Deterministic catalogue matching
      Explicit SKU selection for ambiguity
    Draft review
      Exact references and quantities
      Product photos where verified
      Stock limits and availability messages
      Regular prices in MAD
      Product count quantity and total
    Simulator
      Explicit confirmation
      SIM receipt and order history
      Turso test database on Vercel
      SQLite on localhost
    Future real ordering
      Dashboard identity and customer account
      Live stock and customer pricing
      Existing order service
      Duplicate prevention and authoritative receipt
```

## First integration step

Add **Nouvelle commande** between **Profil** and **Consultation Produit** in the main dashboard sidebar. Link it to the [Express simulator](https://para-officinal-expres.vercel.app/), preferably as a top-level page. Label the destination **Commandes simulées** so the user knows what confirmation means. Keep the dashboard’s existing order entry and tracking flows available.

This approach requires a navigation change only. Express keeps its own browser session and test history. The dashboard account does not establish an Express identity. Avoid passing a customer ID, session token, order text, or credentials in the link. An iframe would require changes to the existing framing policy and session handling.

## Request flow and code entry points

| Step | Existing interface | Details |
| --- | --- | --- |
| Load the workspace | `GET /api/workspace` | Returns draft revision, messages, intentions, products, and simulated history. Express uses its own HttpOnly cookie. |
| Start an order | `POST /api/conversations` | Create a conversation and use its ID in the `X-Express-Conversation` header for conversation-scoped calls. |
| Interpret the message | `POST /api/message` | Send `text`, `request` (client-generated request ID), and `revision`. The deployed interpreter runs deterministic matching without calling an external AI provider. |
| Review the draft | `GET /api/search?q=...`, `POST /api/intentions`, `POST /api/workspace` | Preserves SKU strings, including leading zeros. Ambiguous results, including duplicate names, require an explicit choice. Confirm additions before changing the draft. |
| Confirm in the simulator | `POST /api/confirm` | Requires explicit confirmation and the reviewed revision. Repeating a successful confirmation returns the same `SIM-…` ID. The transaction records the simulated snapshot and clears the confirmed draft. |

Frontend entry points are [app.js](../web/app.js) and [conversation.js](../web/conversation.js). The ordering handlers are in [server.py](../server.py), with [api/index.py](../api/index.py) as the Vercel entry point. Catalogue imports and matching are in [catalogue.py](../catalogue.py). See [architecture](ARCHITECTURE.md) for schema, session, and order revision details.

## Catalogue and totals

- Match products by exact SKU. Keep source SKUs and names intact and store search derivations separately.
- The hosted simulator displays stock and regular prices from the supplied snapshot. It rejects quantities above the snapshot, zero stock, and unknown stock at confirmation. It does not decrement stock across simulated orders.
- The updated local draft summary counts distinct SKUs, adds quantities and computes the total in MAD from unit prices in centimes. A missing price makes the total unavailable. The latest local summary and removal of **Réidentifier** are pending deployment.
- Use only verified photo mappings for the exact SKU and product name.

## If the dashboard needs real order submission

Implement this against a separate staging environment first. The dashboard developer needs the existing authentication contract, authoritative catalogue and price/stock endpoints, the order creation contract, and a test account. Those contracts are outside the Express repository.

1. Resolve the authenticated dashboard account server-side and enforce ownership on every draft, conversation, and receipt.
2. Treat Express as the draft builder. Send only explicitly reviewed SKU strings and quantities to the order service. At confirmation, fetch current stock and account-specific prices from authoritative systems and show any changes for review.
3. Submit through the existing order service with an idempotency key. Stock allocation and order creation must be coordinated by the authoritative service so concurrent clients cannot buy the same stock.
4. Use the authoritative order ID and status for **Suivi de commande**. Keep the draft recoverable on timeout or rejection. Reconcile uncertain responses before retrying.

## Developer acceptance checks

- The dashboard opens **Nouvelle commande** from the correct sidebar position.
- A request with a missing pack size requires SKU review and an out-of-stock product shows the correct message.
- Changing a quantity updates the product count, quantity, and MAD total. A missing price is explicit.
- A retry creates only one simulated receipt, and older draft revisions prompt a reload.
- The sandbox flow uses test data and has no path to real order submission.

Source branch on GitHub: [codex/para-officinal-workspace](https://github.com/symbioteathleticsoff-dotcom/Para-Officinal-Expres/tree/codex/para-officinal-workspace). The deployed site is a Vercel Production target running the simulator with the dedicated Turso test database.
