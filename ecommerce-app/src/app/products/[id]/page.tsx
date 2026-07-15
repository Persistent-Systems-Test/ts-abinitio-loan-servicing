import Image from "next/image";
import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import { formatPrice } from "@/lib/format";
import { AddToCartButton } from "@/components/add-to-cart-button";

export const dynamic = "force-dynamic";

export default async function ProductPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const product = await prisma.product.findUnique({ where: { id } });

  if (!product) {
    notFound();
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-10">
      <Link
        href="/"
        className="mb-6 inline-block text-sm text-indigo-600 hover:underline"
      >
        ← Back to products
      </Link>
      <div className="grid gap-8 md:grid-cols-2">
        <div className="relative aspect-square overflow-hidden rounded-xl border border-gray-200 bg-gray-100">
          <Image
            src={product.image}
            alt={product.name}
            fill
            sizes="(max-width: 768px) 100vw, 50vw"
            className="object-cover"
            priority
          />
        </div>
        <div className="flex flex-col">
          <span className="text-xs font-medium uppercase tracking-wide text-indigo-600">
            {product.category}
          </span>
          <h1 className="mt-1 text-3xl font-bold">{product.name}</h1>
          <p className="mt-4 text-2xl font-bold">
            {formatPrice(product.priceCents)}
          </p>
          <p className="mt-4 leading-relaxed text-gray-600">
            {product.description}
          </p>
          <p className="mt-4 text-sm text-green-600">
            In stock — ships in 2-3 business days
          </p>
          <div className="mt-8">
            <AddToCartButton
              product={{
                productId: product.id,
                name: product.name,
                priceCents: product.priceCents,
                image: product.image,
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
