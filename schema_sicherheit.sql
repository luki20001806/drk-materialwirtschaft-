-- DRK Materialwirtschaft: Sicherheits-Update (Dezember 2026)
-- In Supabase unter "SQL Editor" einfügen und einmal ausführen. Kann gefahrlos mehrfach ausgeführt werden.
-- Die App funktioniert auch ohne dieses Skript weiter; mit ihm gilt zusätzlich:
--   1. Löschen dürfen nur noch Admin, Bereitschaftsleitung, Einsatzleitung und Material-/Gerätewart.
--   2. Jede Änderung und jedes Löschen wird 60 Tage lang mitgeschrieben (wer, wann, alter Stand).
--      Admins sehen das in der App unter Einstellungen → Änderungsverlauf und können Gelöschtes wiederherstellen.
--   3. E-Mail-Adressen der Mitglieder sehen nur noch Admins (Datenschutz). Alle anderen sehen Name und Rolle.
--   4. Der letzte Admin kann sich nicht selbst die Admin-Rolle nehmen oder gelöscht werden.
--   5. Bei jeder Änderung wird gespeichert, wer sie gemacht hat (updated_by).
--   6. Wichtige Einstellungen (Name, Logo, QR-Formular-Link, App-Adresse, Rechte je Rolle) ändern nur Admin und Bereitschaftsleitung.
--      Helfer können zusätzlich E-Mail-Empfänger, Bezugsquellen und Fristen nicht verstellen.
--   7. Der eigene Name darf 1 bis 60 Zeichen lang sein.

-- 1. Löschen nur für leitende Rollen ------------------------------------------------------------
drop policy if exists docs_delete on public.docs;
create policy docs_delete on public.docs for delete to authenticated
  using (public.my_role() in ('admin','bl','el','wart'));

-- 5. Wer hat zuletzt geändert --------------------------------------------------------------------
create or replace function public.docs_stamp() returns trigger
language plpgsql set search_path = public as $$
begin
  new.updated_by := coalesce(auth.uid(), new.updated_by);
  return new;
end $$;
-- 6. Wichtige Einstellungen schützen: Wer nicht darf, dessen Änderung an diesen Feldern wird still auf den alten Wert zurückgesetzt.
--    Alles andere (z. B. Prüfername) speichert weiter ganz normal.
create or replace function public.docs_guard_settings() returns trigger
language plpgsql set search_path = public as $$
declare r text := public.my_role(); k text;
  keep text[] := array['org','unit','cross','rolePerms','members','defRole','appUrl','formUrl','formUrlUse'];
begin
  if new.col <> 'settings' or r in ('admin','bl') or auth.uid() is null then return new; end if;
  if r = 'helfer' then keep := keep || array['mailTo','vpSrc','warnDays','expDays','vpDays','labelFmt','vpCart','opsMap']; end if;
  foreach k in array keep loop
    if tg_op = 'UPDATE' and old.data ? k then new.data := jsonb_set(new.data, array[k], old.data -> k, true);
    else new.data := new.data - k; end if;
  end loop;
  return new;
end $$;
drop trigger if exists docs_guard_settings on public.docs;
create trigger docs_guard_settings before insert or update on public.docs for each row execute function public.docs_guard_settings();
drop trigger if exists docs_stamp on public.docs;
create trigger docs_stamp before insert or update on public.docs for each row execute function public.docs_stamp();

-- 2. Änderungsverlauf und Papierkorb -------------------------------------------------------------
create table if not exists public.docs_history (
  hid bigserial primary key,
  col text not null,
  id text not null,
  op text not null check (op in ('update','delete')),
  data jsonb not null,
  at timestamptz not null default now(),
  by uuid default auth.uid()
);
create index if not exists docs_history_at on public.docs_history (at desc);
create index if not exists docs_history_doc on public.docs_history (col, id, at desc);
alter table public.docs_history enable row level security;
drop policy if exists docs_history_read on public.docs_history;
create policy docs_history_read on public.docs_history for select to authenticated
  using (public.my_role() = 'admin');
revoke all on public.docs_history from anon, authenticated;
grant select on public.docs_history to authenticated;

create or replace function public.docs_log() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'DELETE' then
    insert into public.docs_history (col, id, op, data, by) values (old.col, old.id, 'delete', old.data, auth.uid());
    return old;
  end if;
  -- Tippen in Feldern speichert oft mehrmals hintereinander: pro Dokument und Person höchstens alle 10 Minuten ein Eintrag
  if old.data is distinct from new.data and not exists (
       select 1 from public.docs_history h where h.col = old.col and h.id = old.id and h.op = 'update'
         and h.by is not distinct from auth.uid() and h.at > now() - interval '10 minutes') then
    insert into public.docs_history (col, id, op, data, by) values (old.col, old.id, 'update', old.data, auth.uid());
  end if;
  if random() < 0.02 then delete from public.docs_history where at < now() - interval '60 days'; end if;
  return new;
end $$;
drop trigger if exists docs_log on public.docs;
create trigger docs_log after update or delete on public.docs for each row execute function public.docs_log();

-- Wiederherstellen (nur Admin): legt den alten Stand wieder an bzw. setzt ihn zurück
create or replace function public.restore_doc(h bigint) returns void
language plpgsql security definer set search_path = public as $$
declare r public.docs_history;
begin
  if public.my_role() <> 'admin' then raise exception 'Nur Admins dürfen wiederherstellen'; end if;
  select * into r from public.docs_history where hid = h;
  if not found then raise exception 'Eintrag nicht gefunden'; end if;
  insert into public.docs (col, id, data, updated_at, updated_by) values (r.col, r.id, r.data, now(), auth.uid())
  on conflict (col, id) do update set data = excluded.data, updated_at = now(), updated_by = auth.uid();
end $$;
revoke all on function public.restore_doc(bigint) from public, anon;
grant execute on function public.restore_doc(bigint) to authenticated;

-- 3. E-Mail-Adressen nur für Admins ----------------------------------------------------------------
-- Die Adresse steht ohnehin im Anmeldekonto (auth.users). In der für alle lesbaren Mitgliederliste wird sie gelöscht.
create or replace function public.on_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.members (user_id, email, name, role)
  values (new.id, null, coalesce(nullif(new.raw_user_meta_data->>'name', ''), split_part(new.email, '@', 1)),
          case when exists (select 1 from public.members where role = 'admin') then 'neu' else 'admin' end)
  on conflict (user_id) do nothing;
  return new;
end $$;
update public.members set email = null where email is not null;
create or replace function public.admin_members() returns table (user_id uuid, email text, name text, role text, created_at timestamptz)
language plpgsql stable security definer set search_path = public, auth as $$
begin
  if public.my_role() <> 'admin' then raise exception 'Nur für Admins'; end if;
  return query select m.user_id, u.email::text, m.name, m.role, m.created_at
    from public.members m left join auth.users u on u.id = m.user_id order by m.name;
end $$;
revoke all on function public.admin_members() from public, anon;
grant execute on function public.admin_members() to authenticated;

-- 4. Immer mindestens ein Admin ----------------------------------------------------------------------
create or replace function public.keep_admin() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if old.role = 'admin' and (tg_op = 'DELETE' or new.role <> 'admin')
     and not exists (select 1 from public.members where role = 'admin' and user_id <> old.user_id) then
    raise exception 'Es muss mindestens einen Admin geben';
  end if;
  return case when tg_op = 'DELETE' then old else new end;
end $$;
drop trigger if exists keep_admin on public.members;
create trigger keep_admin before update or delete on public.members for each row execute function public.keep_admin();

-- 7. Eigenen Namen ändern: nur sinnvolle Länge (1 bis 60 Zeichen), Leerzeichen am Rand weg ---------------
create or replace function public.set_my_name(n text) returns void
language plpgsql security definer set search_path = public as $$
begin
  n := btrim(coalesce(n, ''));
  if length(n) < 1 or length(n) > 60 then raise exception 'Name bitte mit 1 bis 60 Zeichen'; end if;
  update public.members set name = n where user_id = auth.uid();
end $$;
revoke all on function public.set_my_name(text) from public, anon;
grant execute on function public.set_my_name(text) to authenticated;
