"use server";

import { headers } from "next/headers";
import { prisma } from "@/lib/prisma";
import { stripe, isStripeEnabled } from "@/lib/stripe";
import type { CartItem, CustomerInfo } from "@/lib/types";

type CheckoutInput = {
  customer: CustomerInfo;
  items: Pick<CartItem, "productId" | "quantity">[];
};

type CheckoutResult =
  | { ok: true; redirectUrl: string }
  | { ok: false; error: string };

async function getBaseUrl() {
  const h = await headers();
  const host = h.get("host") ?? "localhost:3000";
  const protocol = host.startsWith("localhost") ? "http" : "https";
  return `${protocol}://${host}`;
}

export async function createCheckout(
  input: CheckoutInput
): Promise<CheckoutResult> {
  const { customer, items } = input;

  if (!items || items.length === 0) {
    return { ok: false, error: "Your cart is empty." };
  }

  // Re-fetch products from the DB so pricing can't be tampered with client-side.
  const products = await prisma.product.findMany({
    where: { id: { in: items.map((i) => i.productId) } },
  });

  const lineItems = items
    .map((item) => {
      const product = products.find((p) => p.id === item.productId);
      if (!product) return null;
      const quantity = Math.max(1, Math.min(99, Math.floor(item.quantity)));
      return { product, quantity };
    })
    .filter((x): x is NonNullable<typeof x> => x !== null);

  if (lineItems.length === 0) {
    return { ok: false, error: "No valid products in cart." };
  }

  const totalCents = lineItems.reduce(
    (sum, li) => sum + li.product.priceCents * li.quantity,
    0
  );

  const order = await prisma.order.create({
    data: {
      email: customer.email,
      name: customer.name,
      address: customer.address,
      city: customer.city,
      postalCode: customer.postalCode,
      country: customer.country,
      totalCents,
      paymentProvider: isStripeEnabled ? "stripe" : "mock",
      items: {
        create: lineItems.map((li) => ({
          productId: li.product.id,
          name: li.product.name,
          priceCents: li.product.priceCents,
          quantity: li.quantity,
        })),
      },
    },
  });

  const baseUrl = await getBaseUrl();

  if (isStripeEnabled && stripe) {
    const session = await stripe.checkout.sessions.create({
      mode: "payment",
      customer_email: customer.email,
      line_items: lineItems.map((li) => ({
        quantity: li.quantity,
        price_data: {
          currency: "usd",
          unit_amount: li.product.priceCents,
          product_data: { name: li.product.name },
        },
      })),
      success_url: `${baseUrl}/order/${order.id}?session_id={CHECKOUT_SESSION_ID}`,
      cancel_url: `${baseUrl}/checkout?canceled=1`,
      metadata: { orderId: order.id },
    });

    await prisma.order.update({
      where: { id: order.id },
      data: { paymentRef: session.id },
    });

    if (!session.url) {
      return { ok: false, error: "Could not start Stripe checkout." };
    }
    return { ok: true, redirectUrl: session.url };
  }

  // Mock payment flow when Stripe is not configured.
  return { ok: true, redirectUrl: `/order/${order.id}/pay` };
}

export async function confirmMockPayment(orderId: string): Promise<void> {
  await prisma.order.update({
    where: { id: orderId },
    data: { status: "PAID", paymentRef: `mock_${Date.now()}` },
  });
}
