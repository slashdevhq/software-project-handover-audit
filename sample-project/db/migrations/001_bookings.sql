create table bookings (
  id serial primary key,
  boat text not null,
  days integer not null check (days > 0),
  created_at timestamptz not null default now()
);
