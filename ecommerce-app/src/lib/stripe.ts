import Stripe from "stripe";

const secretKey = process.env.STRIPE_SECRET_KEY;

export const isStripeEnabled = Boolean(secretKey);

export const stripe = secretKey ? new Stripe(secretKey) : null;
