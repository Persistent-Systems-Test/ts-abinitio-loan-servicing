import "dotenv/config";
import { PrismaBetterSqlite3 } from "@prisma/adapter-better-sqlite3";
import { PrismaClient } from "../src/generated/prisma/client";

const adapter = new PrismaBetterSqlite3({
  url: process.env.DATABASE_URL ?? "file:./dev.db",
});
const prisma = new PrismaClient({ adapter });

const products = [
  {
    name: "Aurora Wireless Headphones",
    description:
      "Over-ear wireless headphones with active noise cancellation, 30-hour battery life, and plush memory-foam ear cushions.",
    priceCents: 19900,
    image: "https://picsum.photos/seed/headphones/600/600",
    category: "Audio",
  },
  {
    name: "Nimbus Mechanical Keyboard",
    description:
      "Hot-swappable 75% mechanical keyboard with tactile switches, RGB backlighting, and an aluminium frame.",
    priceCents: 12900,
    image: "https://picsum.photos/seed/keyboard/600/600",
    category: "Accessories",
  },
  {
    name: "Vertex 4K Monitor 27\"",
    description:
      "27-inch 4K UHD IPS display with 99% sRGB coverage, USB-C 90W power delivery, and a height-adjustable stand.",
    priceCents: 34900,
    image: "https://picsum.photos/seed/monitor/600/600",
    category: "Displays",
  },
  {
    name: "Pulse Smartwatch",
    description:
      "Fitness smartwatch with heart-rate and SpO2 tracking, built-in GPS, and a 7-day battery on a bright AMOLED screen.",
    priceCents: 15900,
    image: "https://picsum.photos/seed/smartwatch/600/600",
    category: "Wearables",
  },
  {
    name: "Cobalt Bluetooth Speaker",
    description:
      "Portable waterproof speaker with 360° sound, deep bass, and 20 hours of playback. Pair two for true stereo.",
    priceCents: 8900,
    image: "https://picsum.photos/seed/speaker/600/600",
    category: "Audio",
  },
  {
    name: "Lumen Desk Lamp",
    description:
      "LED desk lamp with adjustable colour temperature, wireless phone charging base, and a sleek matte finish.",
    priceCents: 5900,
    image: "https://picsum.photos/seed/desklamp/600/600",
    category: "Home",
  },
  {
    name: "Orbit Wireless Mouse",
    description:
      "Ergonomic wireless mouse with silent clicks, 4000 DPI optical sensor, and a rechargeable battery.",
    priceCents: 4900,
    image: "https://picsum.photos/seed/mouse/600/600",
    category: "Accessories",
  },
  {
    name: "Ember Coffee Grinder",
    description:
      "Conical burr coffee grinder with 40 grind settings for everything from espresso to French press.",
    priceCents: 9900,
    image: "https://picsum.photos/seed/grinder/600/600",
    category: "Home",
  },
];

async function main() {
  await prisma.orderItem.deleteMany();
  await prisma.order.deleteMany();
  await prisma.product.deleteMany();

  for (const product of products) {
    await prisma.product.create({ data: product });
  }

  console.log(`Seeded ${products.length} products.`);
}

main()
  .catch((e) => {
    console.error(e);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
