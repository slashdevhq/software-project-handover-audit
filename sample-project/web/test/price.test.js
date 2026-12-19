import assert from "node:assert/strict";
import test from "node:test";
import { rentalPrice } from "../src/price.js";

test("a week or more is 10% off", () => {
  assert.equal(rentalPrice(3, 12000), 36000);
  assert.equal(rentalPrice(7, 12000), 75600);
});
