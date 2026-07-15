import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { stripe, isStripeEnabled } from "@/lib/stripe";
import { formatPrice } from "@/lib/format";
import { ClearCartOnMount } from "@/components/clear-cart-on-mount";

export const dynamic = "force-dynamic";

export default async function OrderPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ session_id?: string }>;
}) {
  const { id } = await params;
  const { session_id } = await searchParams;

  let order = await prisma.order.findUnique({
    where: { id },
    include: { items: true },
  });

  if (!order) {
    notFound();
  }

  // Verify Stripe payment when returning from Stripe Checkout.
  if (
    order.status === "PENDING" &&
    session_id &&
    isStripeEnabled &&
    stripe
  ) {
    const session = await stripe.checkout.sessions.retrieve(session_id);
    if (session.payment_status === "paid") {
      order = await prisma.order.update({
        where: { id: order.id },
        data: { status: "PAID", paymentRef: session.id },
        include: { items: true },
      });
    }
  }

  const paid = order.status === "PAID";

  return (
    <div className="mx-auto max-w-2xl px-4 py-12">
      {paid && <ClearCartOnMount />}
      <div className="rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
        {paid ? (
          <>
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-green-100 text-3xl text-green-600">
              ✓
            </div>
            <h1 className="text-2xl font-bold">Thank you for your order!</h1>
            <p className="mt-2 text-gray-500">
              A confirmation has been sent to {order.email}.
            </p>
          </>
        ) : (
          <>
            <h1 className="text-2xl font-bold">Payment pending</h1>
            <p className="mt-2 text-gray-500">
              We haven&apos;t received payment for this order yet.
            </p>
            <Link
              href={`/order/${order.id}/pay`}
              className="mt-4 inline-block rounded-md bg-indigo-600 px-6 py-2.5 font-medium text-white hover:bg-indigo-700"
            >
              Complete payment
            </Link>
          </>
        )}

        <p className="mt-4 text-sm text-gray-400">Order #{order.id}</p>

        <ul className="mt-8 divide-y divide-gray-200 text-left">
          {order.items.map((item) => (
            <li key={item.id} className="flex justify-between py-3">
              <span className="text-gray-600">
                {item.name} × {item.quantity}
              </span>
              <span className="font-medium">
                {formatPrice(item.priceCents * item.quantity)}
              </span>
            </li>
          ))}
        </ul>
        <div className="mt-4 flex justify-between border-t border-gray-200 pt-4 text-lg font-bold">
          <span>Total</span>
          <span>{formatPrice(order.totalCents)}</span>
        </div>

        <Link
          href="/"
          className="mt-8 inline-block text-sm text-indigo-600 hover:underline"
        >
          Continue shopping
        </Link>
      </div>
    </div>
  );
}
