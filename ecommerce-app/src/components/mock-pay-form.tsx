"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { confirmMockPayment } from "@/app/actions";

export function MockPayForm({ orderId }: { orderId: string }) {
  const router = useRouter();
  const [processing, setProcessing] = useState(false);

  async function handlePay(e: React.FormEvent) {
    e.preventDefault();
    setProcessing(true);
    await confirmMockPayment(orderId);
    router.push(`/order/${orderId}`);
    router.refresh();
  }

  return (
    <form onSubmit={handlePay} className="space-y-4">
      <div>
        <label className="mb-1 block text-sm font-medium text-gray-700">
          Card number
        </label>
        <input
          defaultValue="4242 4242 4242 4242"
          className="w-full rounded-md border border-gray-300 px-3 py-2 font-mono outline-none focus:border-indigo-500"
        />
      </div>
      <div className="flex gap-4">
        <div className="flex-1">
          <label className="mb-1 block text-sm font-medium text-gray-700">
            Expiry
          </label>
          <input
            defaultValue="12 / 34"
            className="w-full rounded-md border border-gray-300 px-3 py-2 font-mono outline-none focus:border-indigo-500"
          />
        </div>
        <div className="w-24">
          <label className="mb-1 block text-sm font-medium text-gray-700">
            CVC
          </label>
          <input
            defaultValue="123"
            className="w-full rounded-md border border-gray-300 px-3 py-2 font-mono outline-none focus:border-indigo-500"
          />
        </div>
      </div>
      <button
        type="submit"
        disabled={processing}
        className="w-full rounded-md bg-indigo-600 px-6 py-3 font-medium text-white transition hover:bg-indigo-700 disabled:opacity-60"
      >
        {processing ? "Processing payment…" : "Pay now"}
      </button>
      <p className="text-center text-xs text-gray-400">
        This is a simulated payment. No real card is charged.
      </p>
    </form>
  );
}
