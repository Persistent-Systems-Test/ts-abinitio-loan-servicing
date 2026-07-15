"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useCart } from "@/lib/cart-context";
import type { CartItem } from "@/lib/types";

type Props = {
  product: Omit<CartItem, "quantity">;
  className?: string;
};

export function AddToCartButton({ product, className }: Props) {
  const { addItem } = useCart();
  const router = useRouter();
  const [added, setAdded] = useState(false);

  function handleAdd() {
    addItem(product);
    setAdded(true);
    setTimeout(() => setAdded(false), 1500);
  }

  return (
    <div className="flex flex-col gap-2 sm:flex-row">
      <button
        onClick={handleAdd}
        className={
          className ??
          "rounded-md bg-indigo-600 px-5 py-2.5 font-medium text-white transition hover:bg-indigo-700"
        }
      >
        {added ? "Added ✓" : "Add to cart"}
      </button>
      <button
        onClick={() => {
          addItem(product);
          router.push("/cart");
        }}
        className="rounded-md border border-gray-300 px-5 py-2.5 font-medium text-gray-800 transition hover:bg-gray-100"
      >
        Buy now
      </button>
    </div>
  );
}
