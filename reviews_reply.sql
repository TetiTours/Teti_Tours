-- Run once in Supabase: SQL Editor -> New query -> paste -> Run

alter table public.reviews add column if not exists owner_response text;
alter table public.reviews add column if not exists responded_at timestamptz;

-- Only the signed-in admin can write a reply. Anyone else (the public
-- review form) always gets an empty reply, even if they try to send one.
create or replace function public.reviews_protect_response()
returns trigger language plpgsql as $$
begin
  if coalesce(auth.role(), 'anon') not in ('authenticated', 'service_role') then
    if tg_op = 'INSERT' then
      new.owner_response := null;
      new.responded_at := null;
    else
      new.owner_response := old.owner_response;
      new.responded_at := old.responded_at;
    end if;
  end if;
  return new;
end;
$$;

drop trigger if exists reviews_protect_response on public.reviews;
create trigger reviews_protect_response
before insert or update on public.reviews
for each row execute function public.reviews_protect_response();
