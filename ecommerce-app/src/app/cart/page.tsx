"use client";

import Image from "next/image";
import Link from "next/link";
import { useCart } from "@/lib/cart-context";
import { formatPrice } from "@/lib/format";

export default function CartPage() {
  const { items, totalCents, updateQuantity, removeItem, isLoaded } = useCart();

  if (!isLoaded) {
    return <div className="mx-auto max-w-4xl px-4 py-16 text-gray-500">Loading…</div>;
  }

  if (items.length === 0) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 text-center">
        <h1 className="text-2xl font-semibold">Your cart is empty</h1>
        <p className="mt-2 text-gray-500">
          Find something you like in the catalog.
        </p>
        <Link
          href="/"
          className="mt-6 inline-block rounded-md bg-indigo-600 px-6 py-3 font-medium text-white hover:bg-indigo-700"
        >
          Browse products
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="mb-6 text-2xl font-bold">Your cart</h1>
      <ul className="divide-y divide-gray-200 rounded-xl border border-gray-200 bg-white">
        {items.map((item) => (
          <li key={item.productId} className="flex items-center gap-4 p-4">
            <div className="relative h-20 w-20 shrink-0 overflow-hidden rounded-md bg-gray-100">
              <Image
                src={item.image}
                alt={item.name}
                fill
                sizes="80px"
                className="object-cover"
              />
            </div>
            <div className="flex-1">
              <h2 className="font-medium">{item.name}</h2>
              <p className="text-sm text-gray-500">
                {formatPrice(item.priceCents)}
              </p>
            </div>
            <div className="flex items-center rounded-md border border-gray-300">
              <button
                aria-label="Decrease quantity"
                onClick={() =>
                  updateQuantity(item.productId, item.quantity - 1)
                }
                className="px-3 py-1 text-lg hover:bg-gray-100"
              >
                −
              </button>
              <span className="w-8 text-center">{item.quantity}</span>
              <button
                aria-label="Increase quantity"
                onClick={() =>
                  updateQuantity(item.productId, item.quantity + 1)
                }
                className="px-3 py-1 text-lg hover:bg-gray-100"
              >
                +
              </button>
            </div>
            <div className="w-24 text-right font-semibold">
              {formatPrice(item.priceCents * item.quantity)}
            </div>
            <button
              onClick={() => removeItem(item.productId)}
              className="text-sm text-gray-400 hover:text-red-600"
            >
              Remove
            </button>
          </li>
        ))}
      </ul>

      <div className="mt-6 flex flex-col items-end gap-4">
        <div className="text-lg">
          Subtotal:{" "}
          <span className="font-bold">{formatPrice(totalCents)}</span>
        </div>
        <Link
          href="/checkout"
          className="rounded-md bg-indigo-600 px-8 py-3 font-medium text-white hover:bg-indigo-700"
        >
          Proceed to checkout
        </Link>
      </div>
    </div>
  );
}
