import { notFound, redirect } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { formatPrice } from "@/lib/format";
import { MockPayForm } from "@/components/mock-pay-form";

export const dynamic = "force-dynamic";

export default async function PayPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const order = await prisma.order.findUnique({ where: { id } });

  if (!order) {
    notFound();
  }

  if (order.status === "PAID") {
    redirect(`/order/${order.id}`);
  }

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="rounded-xl border border-gray-200 bg-white p-8 shadow-sm">
        <div className="mb-6 text-center">
          <p className="text-sm text-gray-500">Amount due</p>
          <p className="text-3xl font-bold">
            {formatPrice(order.totalCents)}
          </p>
        </div>
        <MockPayForm orderId={order.id} />
      </div>
    </div>
  );
}
