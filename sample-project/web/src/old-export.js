// Makes a spreadsheet file for the accountant.
export function toCsv(bookings) {
  return bookings.map((b) => [b.id, b.boat, b.days].join(",")).join("\n");
}
