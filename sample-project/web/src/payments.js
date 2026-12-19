import Stripe from "stripe";
import { rentalPrice } from "./price.js";

export function startPayment(days, centsPerDay) {
  const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);
  return stripe.paymentIntents.create({ amount: rentalPrice(days, centsPerDay), currency: "usd" });
}
