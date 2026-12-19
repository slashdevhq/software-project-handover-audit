import http from "node:http";
import { rentalPrice } from "./price.js";

const port = process.env.PORT || 3000;

http
  .createServer((req, res) => {
    res.setHeader("content-type", "text/plain");
    res.end(`A 3-day rental costs $${rentalPrice(3, 12000) / 100}\n`);
  })
  .listen(port);
