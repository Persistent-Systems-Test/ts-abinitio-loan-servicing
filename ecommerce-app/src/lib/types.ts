export type CartItem = {
  productId: string;
  name: string;
  priceCents: number;
  image: string;
  quantity: number;
};

export type CustomerInfo = {
  email: string;
  name: string;
  address: string;
  city: string;
  postalCode: string;
  country: string;
};
