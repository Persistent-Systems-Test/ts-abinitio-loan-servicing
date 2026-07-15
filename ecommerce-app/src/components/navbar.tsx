"use client";

import Link from "next/link";
import { useCart } from "@/lib/cart-context";

export function Navbar() {
  const { itemCount, isLoaded } = useCart();

  return (
    <header className="sticky top-0 z-10 border-b border-gray-200 bg-white/90 backdrop-blur">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
        <Link href="/" className="text-xl font-bold tracking-tight">
          Nimbus<span className="text-indigo-600">Store</span>
        </Link>
        <div className="flex items-center gap-6 text-sm font-medium">
          <Link href="/" className="hover:text-indigo-600">
            Products
          </Link>
          <Link
            href="/cart"
            className="relative flex items-center gap-2 rounded-md bg-indigo-600 px-4 py-2 text-white transition hover:bg-indigo-700"
          >
            Cart
            {isLoaded && itemCount > 0 && (
              <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-white px-1.5 text-xs font-bold text-indigo-600">
                {itemCount}
              </span>
            )}
          </Link>
        </div>
      </nav>
    </header>
  );
}
