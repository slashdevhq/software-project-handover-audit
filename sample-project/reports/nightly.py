"""Saves yesterday's bookings to file storage. Made-up example."""
import os

import boto3
import psycopg


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        rows = db.execute("select id, boat, days from bookings where created_at > now() - interval '1 day'").fetchall()
    text = "\n".join(",".join(map(str, row)) for row in rows)
    boto3.client("s3").put_object(Bucket=os.environ["REPORTS_BUCKET"], Key="bookings.csv", Body=text)


if __name__ == "__main__":
    main()
