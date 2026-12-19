// Price of a boat rental in cents. Seven days or more get 10% off.
export function rentalPrice(days, centsPerDay) {
  if (!Number.isInteger(days) || days < 1) throw new Error("Choose at least one day");
  const full = days * centsPerDay;
  return days >= 7 ? Math.round(full * 0.9) : full;
}
