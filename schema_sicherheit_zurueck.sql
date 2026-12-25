-- Rückweg: macht schema_sicherheit.sql rückgängig (nur falls nach dem Umstieg etwas nicht passt).
-- In Supabase im SQL Editor einfügen und ausführen. Die Daten der App bleiben dabei unverändert.
-- Der Änderungsverlauf (Tabelle docs_history) bleibt zur Sicherheit stehen; löschen erst, wenn sicher nicht mehr gebraucht:
--   drop table public.docs_history;

drop trigger if exists docs_log on public.docs;
drop trigger if exists docs_stamp on public.docs;
drop trigger if exists docs_guard_settings on public.docs;
drop trigger if exists keep_admin on public.members;
drop function if exists public.restore_doc(bigint);
drop function if exists public.admin_members();

-- Löschen wieder wie vorher für alle außer „Nur lesen“ und nicht Freigeschaltete
drop policy if exists docs_delete on public.docs;
create policy docs_delete on public.docs for delete to authenticated
  using (public.my_role() not in ('neu','lesen'));

-- Neue Mitglieder wieder mit E-Mail anlegen und die E-Mail-Adressen aus den Anmeldekonten zurückholen
create or replace function public.on_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.members (user_id, email, name, role)
  values (new.id, new.email, coalesce(new.raw_user_meta_data->>'name', split_part(new.email, '@', 1)),
          case when exists (select 1 from public.members where role = 'admin') then 'neu' else 'admin' end)
  on conflict (user_id) do nothing;
  return new;
end $$;
update public.members m set email = u.email from auth.users u where u.id = m.user_id and m.email is null;

-- Namen ändern wieder ohne Längenprüfung
create or replace function public.set_my_name(n text) returns void
language sql security definer set search_path = public as $$
  update public.members set name = n where user_id = auth.uid()
$$;
