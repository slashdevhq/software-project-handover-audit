import mail from "@sendgrid/mail";

export function sendReceipt(to, text) {
  mail.setApiKey(process.env.SENDGRID_API_KEY);
  return mail.send({ to, from: process.env.RECEIPT_FROM, subject: "Your booking", text });
}
