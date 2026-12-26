-- DRK Materialwirtschaft: Tabellen, Rechte und Live-Abgleich.
-- Hinweis: Wird dieses Skript erneut ausgeführt, danach auch schema_sicherheit.sql noch einmal ausführen (sonst gelten wieder die alten Lösch- und E-Mail-Regeln).
-- In Supabase unter "SQL Editor" einfügen und einmal ausführen.

-- Mitglieder und Rollen. 'neu' = registriert, aber noch nicht freigeschaltet.
create table if not exists public.members (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text,
  name text,
  role text not null default 'neu' check (role in ('neu','admin','bl','el','wart','helfer','lesen')),
  created_at timestamptz not null default now()
);

-- Alle App-Daten als Dokumente (wie bisher): Sammlung + Id + JSON.
create table if not exists public.docs (
  col text not null,
  id text not null,
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  updated_by uuid default auth.uid(),
  primary key (col, id)
);
alter table public.docs replica identity full;

create or replace function public.my_role() returns text
language sql stable security definer set search_path = public as $$
  select coalesce((select role from public.members where user_id = auth.uid()), 'neu')
$$;

-- Neue Anmeldung: Eintrag in members. Die allererste Person wird Admin.
create or replace function public.on_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.members (user_id, email, name, role)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'name', split_part(new.email, '@', 1)),
          case when exists (select 1 from public.members where role = 'admin') then 'neu' else 'admin' end)
  on conflict (user_id) do nothing;
  return new;
end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.on_new_user();

alter table public.members enable row level security;
alter table public.docs enable row level security;

drop policy if exists members_read on public.members;
create policy members_read on public.members for select to authenticated
  using (user_id = auth.uid() or public.my_role() not in ('neu'));
drop policy if exists members_admin on public.members;
create policy members_admin on public.members for update to authenticated
  using (public.my_role() = 'admin') with check (public.my_role() = 'admin');
drop policy if exists members_admin_del on public.members;
create policy members_admin_del on public.members for delete to authenticated
  using (public.my_role() = 'admin' and user_id <> auth.uid());
drop policy if exists members_self_name on public.members;

-- Eigenen Namen ändern (Rolle bleibt gleich)
create or replace function public.set_my_name(n text) returns void
language sql security definer set search_path = public as $$
  update public.members set name = n where user_id = auth.uid()
$$;

drop policy if exists docs_read on public.docs;
create policy docs_read on public.docs for select to authenticated
  using (public.my_role() <> 'neu');
drop policy if exists docs_write on public.docs;
create policy docs_write on public.docs for insert to authenticated
  with check (public.my_role() not in ('neu','lesen'));
drop policy if exists docs_update on public.docs;
create policy docs_update on public.docs for update to authenticated
  using (public.my_role() not in ('neu','lesen')) with check (public.my_role() not in ('neu','lesen'));
drop policy if exists docs_delete on public.docs;
create policy docs_delete on public.docs for delete to authenticated
  using (public.my_role() not in ('neu','lesen'));

-- Live-Abgleich zwischen Geräten
do $$ begin
  alter publication supabase_realtime add table public.docs;
exception when duplicate_object then null; end $$;
do $$ begin
  alter publication supabase_realtime add table public.members;
exception when duplicate_object then null; end $$;

-- Ablage für hochgeladene Lagekarten
insert into storage.buckets (id, name, public) values ('assets', 'assets', true) on conflict (id) do nothing;
drop policy if exists assets_upload on storage.objects;
create policy assets_upload on storage.objects for insert to authenticated
  with check (bucket_id = 'assets' and public.my_role() not in ('neu','lesen'));

-- Zugriffsrechte für angemeldete Nutzer (Zeilen-Regeln oben gelten zusätzlich)
grant usage on schema public to authenticated;
grant select, insert, update, delete on public.docs to authenticated;
grant select, update, delete on public.members to authenticated;
grant execute on function public.my_role() to authenticated;
grant execute on function public.set_my_name(text) to authenticated;
-- Admin darf in der App ein neues Passwort für eine Person setzen (ohne Mailversand).
create extension if not exists pgcrypto with schema extensions;
create or replace function public.admin_set_password(uid uuid, pw text) returns void
language plpgsql security definer set search_path = public, extensions, auth as $$
begin
  if public.my_role() <> 'admin' then raise exception 'Nur Admins dürfen Passwörter setzen'; end if;
  if length(pw) < 8 then raise exception 'Mindestens 8 Zeichen'; end if;
  update auth.users set encrypted_password = extensions.crypt(pw, extensions.gen_salt('bf')), updated_at = now() where id = uid;
end $$;
revoke all on function public.admin_set_password(uuid, text) from public, anon;
grant execute on function public.admin_set_password(uuid, text) to authenticated;
