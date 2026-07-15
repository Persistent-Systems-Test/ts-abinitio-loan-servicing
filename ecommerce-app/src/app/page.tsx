import { prisma } from "@/lib/prisma";
import { ProductCard } from "@/components/product-card";

export const dynamic = "force-dynamic";

export default async function Home() {
  const products = await prisma.product.findMany({
    orderBy: { createdAt: "asc" },
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-10">
      <section className="mb-10 rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 px-8 py-12 text-white">
        <h1 className="text-3xl font-bold sm:text-4xl">
          Gear that keeps you moving.
        </h1>
        <p className="mt-3 max-w-xl text-indigo-100">
          Browse our demo catalog, add items to your cart, and check out
          end-to-end with a secure payment flow.
        </p>
      </section>

      <div className="mb-6 flex items-baseline justify-between">
        <h2 className="text-2xl font-semibold">All products</h2>
        <span className="text-sm text-gray-500">
          {products.length} items
        </span>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
        {products.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>
    </div>
  );
}
