# Nimbus Store — Demo E-commerce App

A full end-to-end e-commerce storefront: product catalog → product detail → cart → checkout → payment → order confirmation.

## Stack

- **Next.js 16** (App Router) + **TypeScript** + **Tailwind CSS v4**
- **Prisma 7** + **SQLite** (via the `better-sqlite3` driver adapter)
- **Stripe** test-mode Checkout, with a built-in **mock payment** fallback

## Features

- Product catalog and product detail pages (data from SQLite via Prisma)
- Client-side cart persisted in `localStorage` (add / update quantity / remove)
- Checkout with a shipping form and server-side order creation
- Payments:
  - If `STRIPE_SECRET_KEY` is set → real **Stripe Checkout** (test cards, no real charge)
  - Otherwise → a **simulated payment** page so the full flow works with zero setup
- Order confirmation page (verifies Stripe session on return; clears the cart)

## Getting started

```bash
npm install                 # installs deps and generates the Prisma client
cp .env.example .env        # sets DATABASE_URL (SQLite) and optional Stripe key
npm run db:migrate          # creates the SQLite schema
npm run db:seed             # loads 8 demo products
npm run dev                 # http://localhost:3000
```

## Enabling real Stripe payments

Add a test secret key from https://dashboard.stripe.com/test/apikeys to `.env`:

```
STRIPE_SECRET_KEY="sk_test_..."
```

Restart the dev server. Checkout will now redirect to Stripe Checkout. Use test
card `4242 4242 4242 4242`, any future expiry, any CVC.

## Scripts

| Script | Description |
| --- | --- |
| `npm run dev` | Start the dev server |
| `npm run build` | Production build |
| `npm run lint` | Lint |
| `npm run db:migrate` | Apply Prisma migrations |
| `npm run db:seed` | Seed demo products |
| `npm run db:reset` | Reset the database and re-seed |

## Project structure

```
prisma/               Prisma schema, migrations, seed script
src/app/              App Router pages
  page.tsx            Product catalog
  products/[id]/      Product detail
  cart/               Cart
  checkout/           Checkout form
  order/[id]/         Order confirmation
  order/[id]/pay/     Mock payment page
  actions.ts          Server actions (createCheckout, confirmMockPayment)
src/components/       UI components (navbar, product card, forms)
src/lib/              prisma client, stripe client, cart context, helpers
```
