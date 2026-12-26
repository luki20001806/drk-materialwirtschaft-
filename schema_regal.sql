-- DRK Materialwirtschaft: Regal-Terminal anbinden.
-- In Supabase unter "SQL Editor" einfügen und einmal ausführen. Erneutes Ausführen schadet nicht.
--
-- Das Terminal bekommt keinen Benutzer, sondern einen eigenen Schlüssel. Damit darf es nur regal_sync
-- (Verpflegungsboxen lesen, Bewegungen und Kontrollen melden) und regal_login (PIN prüfen) aufrufen.
-- Wer am Terminal etwas ändert, meldet sich mit PIN oder NFC-Karte an. Der Name wird hier aus dem
-- Benutzerkonto gelesen, nicht vom Terminal übernommen.
-- Verträgt sich mit schema_sicherheit.sql, die Reihenfolge der beiden Skripte ist egal.

create extension if not exists pgcrypto with schema extensions;

create table if not exists public.regal_geraete (
  id text primary key,
  name text not null,
  token_hash text not null unique,
  created_at timestamptz not null default now(),
  last_seen timestamptz
);
create table if not exists public.regal_events (
  eid uuid primary key,
  dev text not null references public.regal_geraete(id) on delete cascade,
  ts timestamptz not null default now()
);
-- Anmeldung am Terminal: PIN nur als Hash, NFC-Karte nur als Prüfsumme ihrer Nummer.
create table if not exists public.regal_personen (
  user_id uuid primary key references auth.users(id) on delete cascade,
  pin_hash text,
  karte text unique,
  fehler int not null default 0,
  gesperrt_bis timestamptz
);
-- Verlauf: wer hat wann was gemacht. Wird nach einem Jahr gelöscht.
create table if not exists public.regal_log (
  id bigint generated always as identity primary key,
  ts timestamptz not null,
  dev text,
  uid uuid,
  wer text not null default '',
  was text not null,
  box text,
  nr text,
  txt text not null default ''
);
create index if not exists regal_log_ts on public.regal_log (ts desc);
-- Kein direkter Zugriff: nur über die Funktionen unten. Den Verlauf dürfen freigeschaltete Benutzer lesen.
alter table public.regal_geraete enable row level security;
alter table public.regal_events enable row level security;
alter table public.regal_personen enable row level security;
alter table public.regal_log enable row level security;
revoke all on public.regal_geraete, public.regal_events, public.regal_personen, public.regal_log from anon, authenticated;
grant select on public.regal_log to authenticated;
drop policy if exists regal_log_lesen on public.regal_log;
create policy regal_log_lesen on public.regal_log for select to authenticated using (public.my_role() <> 'neu');

-- Darf diese Person am Terminal arbeiten? Liefert den Namen oder null.
create or replace function public.regal_wer(p_uid uuid) returns text
language sql stable security definer set search_path = public as $$
  select left(coalesce(nullif(trim(name), ''), 'Ohne Namen'), 60) from members
    where user_id = p_uid and role in ('admin', 'bl', 'el', 'wart', 'helfer');
$$;
revoke all on function public.regal_wer(uuid) from public, anon, authenticated;

-- Eigene PIN festlegen (in der App, angemeldet).
create or replace function public.regal_pin(p_pin text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if public.regal_wer(auth.uid()) is null then raise exception 'Dafür fehlt die Freischaltung'; end if;
  if p_pin !~ '^[0-9]{4,8}$' then raise exception 'Die PIN braucht 4 bis 8 Ziffern'; end if;
  if p_pin ~ '^(.)\1+$' or '0123456789' like '%' || p_pin || '%' or '9876543210' like '%' || p_pin || '%' then raise exception 'Diese PIN ist zu leicht zu erraten'; end if;
  insert into regal_personen (user_id, pin_hash) values (auth.uid(), extensions.crypt(p_pin, extensions.gen_salt('bf', 8)))
    on conflict (user_id) do update set pin_hash = excluded.pin_hash, fehler = 0, gesperrt_bis = null;
end $$;

-- Admin: Anmeldung einer Person am Terminal zurücksetzen (PIN vergessen, Karte verloren).
create or replace function public.regal_person_weg(p_uid uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if public.my_role() <> 'admin' and p_uid is distinct from auth.uid() then raise exception 'Nur Admins dürfen das für andere'; end if;
  delete from regal_personen where user_id = p_uid;
end $$;

-- Terminal prüft eine PIN. Nach 5 falschen Versuchen ist die Person 5 Minuten gesperrt.
create or replace function public.regal_login(p_token text, p_uid uuid, p_pin text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare p regal_personen; v_name text := public.regal_wer(p_uid);
begin
  if not exists (select 1 from regal_geraete where token_hash = encode(sha256(convert_to(coalesce(p_token, ''), 'utf8')), 'hex')) then
    raise exception 'Unbekanntes Terminal' using errcode = '28000'; end if;
  select * into p from regal_personen where user_id = p_uid for update;
  if v_name is null or p.pin_hash is null then return jsonb_build_object('error', 'Bitte zuerst in der App eine PIN festlegen.'); end if;
  if p.gesperrt_bis > now() then return jsonb_build_object('error', 'Zu viele falsche Versuche. Bitte 5 Minuten warten.', 'gesperrt', true); end if;
  if extensions.crypt(coalesce(p_pin, ''), p.pin_hash) <> p.pin_hash then
    update regal_personen set fehler = case when fehler >= 4 then 0 else fehler + 1 end,
      gesperrt_bis = case when fehler >= 4 then now() + interval '5 minutes' end where user_id = p_uid;
    return jsonb_build_object('error', 'Die PIN stimmt nicht.');
  end if;
  update regal_personen set fehler = 0, gesperrt_bis = null where user_id = p_uid;
  return jsonb_build_object('id', p_uid, 'name', v_name, 'stand', left(encode(sha256(convert_to(p.pin_hash, 'utf8')), 'hex'), 12));
end $$;

-- Admin legt in der App ein Terminal an. Der Schlüssel wird nur dieses eine Mal angezeigt.
create or replace function public.regal_neu(p_name text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare v_id text := substr(replace(gen_random_uuid()::text, '-', ''), 1, 8);
        v_tok text := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
        v_name text := left(coalesce(nullif(trim(p_name), ''), 'Lagerregal'), 60);
begin
  if public.my_role() <> 'admin' then raise exception 'Nur Admins dürfen Terminals anlegen'; end if;
  insert into regal_geraete (id, name, token_hash) values (v_id, v_name, encode(sha256(convert_to(v_tok, 'utf8')), 'hex'));
  insert into docs (col, id, data) values ('regal', 'g-' || v_id, jsonb_build_object('art', 'geraet', 'name', v_name, 'karenz', 10));
  return jsonb_build_object('id', v_id, 'token', v_tok);
end $$;

create or replace function public.regal_weg(p_id text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if public.my_role() <> 'admin' then raise exception 'Nur Admins dürfen Terminals entfernen'; end if;
  delete from regal_geraete where id = p_id;
  delete from docs where col = 'regal' and id = 'g-' || p_id;
end $$;

-- Ein Ereignis des Terminals verarbeiten.
create or replace function public.regal_event(p_dev text, e jsonb) returns void
language plpgsql security definer set search_path = public as $$
declare
  k text := e->>'t';
  v_ts timestamptz := least(coalesce((e->>'ts')::timestamptz, now()), now());
  iso text := to_char(v_ts at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"');
  d text := to_char(v_ts at time zone 'Europe/Berlin', 'YYYY-MM-DD');
  v_uid uuid := nullif(e->>'uid', '')::uuid;
  who text := public.regal_wer(v_uid);                       -- null = nicht angemeldet
  zweck text := left(coalesce(e->>'zweck', ''), 80);
  tg text := left(regexp_replace(coalesce(e->>'tag', ''), '[^0-9A-Za-z-]', '', 'g'), 40);
  b jsonb; t jsonb; l jsonb; i int; soll numeric; ist numeric; why text; missing boolean := false; txt text; fehlt text := '';
begin
  if k in ('check', 'assign', 'claim', 'karte') and who is null then raise exception 'Ohne gültige Anmeldung'; end if;
  -- Änderungsverlauf der App: die angemeldete Person eintragen, nicht "unbekannt". Gilt nur für dieses Ereignis.
  perform set_config('request.jwt.claim.sub', case when who is null then '' else v_uid::text end, true);

  if k in ('in', 'out', 'used') then
    select data into t from docs where col = 'regal' and id = 't-' || tg for update;
    if t is null then return; end if;
    if k in ('in', 'out') then
      if coalesce(t->>'since', '') > iso then return; end if;                 -- veraltete Meldung
      update docs set data = t || jsonb_build_object('in', k = 'in', 'since', iso, 'dev', p_dev, 'wer', case when k = 'out' then coalesce(who, '') else '' end, 'zweck', case when k = 'out' then zweck else '' end),
        updated_at = clock_timestamp() where col = 'regal' and id = 't-' || tg;
      if k = 'out' or (t->'in') = 'false'::jsonb then        -- das erste Einlernen ist keine Rückgabe
        insert into regal_log (ts, dev, uid, wer, was, box, nr, txt) select v_ts, p_dev, case when k = 'out' then v_uid end, case when k = 'out' then coalesce(who, '') else '' end, k, id, data->>'nr', case when k = 'out' then zweck else '' end
          from docs where col = 'boxes' and id = t->>'box';
      end if;
      return;
    end if;
    -- 'used': länger als die Karenzzeit draußen -> Box auf die Kontrollliste "Nach Einsatz"
    select data into b from docs where col = 'boxes' and id = t->>'box' for update;
    if b is null or jsonb_typeof(b->'post') = 'object' then return; end if;
    select left(data->>'name', 80) into why from docs where col = 'missions' and (data->>'active') = 'true' order by updated_at desc limit 1;
    why := coalesce(nullif(why, ''), nullif(zweck, ''), nullif(t->>'zweck', ''), 'Regal verlassen');
    who := coalesce(who, nullif(t->>'wer', ''));
    update docs set updated_at = clock_timestamp(), updated_by = null, data = b || jsonb_build_object(
        'post', jsonb_build_object('why', why, 'd', d, 'by', coalesce(who || ' (Regal)', 'Regal (automatisch)')),
        'ev', coalesce(b->'ev', '[]'::jsonb) || jsonb_build_array(jsonb_build_object('d', d, 'ts', iso, 't', 'Regal verlassen, automatisch auf „Nach Einsatz prüfen“ gesetzt', 'by', coalesce(who, 'Regal'), 'why', why)))
      where col = 'boxes' and id = t->>'box';

  elsif k = 'check' then
    -- Kontrolle am Terminal: ist = {"0": 5, ...} (Zeilennummer -> vorhandene Menge), names = {"0": "Teebeutel", ...}
    select data into b from docs where col = 'boxes' and id = e->>'box' for update;
    if b is null or not coalesce((b->>'vp')::boolean, false) then return; end if;
    for i in 0 .. coalesce(jsonb_array_length(b->'lines'), 0) - 1 loop
      l := b->'lines'->i;
      if coalesce(trim(l->>'i'), '') = '' then continue; end if;
      soll := coalesce(substring(l->>'q' from '(?:^|\s)(\d+)')::numeric, 0);
      if (e->'ist') ? i::text and e->'names'->>(i::text) = l->>'i' then       -- Zeile wurde inzwischen nicht umbenannt
        ist := greatest(0, least(99999, floor((e->'ist'->>(i::text))::numeric)));
        l := l || jsonb_build_object('n', case when ist >= soll then '' else ist::text end);
        b := jsonb_set(b, array['lines', i::text], l);
      end if;
      ist := substring(l->>'n' from '(?:^|\s)(\d+)')::numeric;                -- leer = vollständig
      if ist < soll then
        missing := true; fehlt := fehlt || case when fehlt = '' then '' else ', ' end || (l->>'i') || ' ' || ist || ' statt ' || soll; end if;
    end loop;
    txt := case when jsonb_typeof(b->'post') = 'object'
      then 'Nach Einsatz kontrolliert' || case when missing then ', Fehlendes auf Einkaufsliste' else ': vollständig' end || ' · ' || coalesce(b->'post'->>'why', '')
      else 'Kontrolle am Regal-Terminal' end;
    update docs set updated_at = clock_timestamp(), data = b || jsonb_build_object('chk', d, 'chkBy', who, 'post', null,
        'ev', coalesce(b->'ev', '[]'::jsonb) || jsonb_build_array(jsonb_build_object('d', d, 'ts', iso, 't', txt, 'by', who)))
      where col = 'boxes' and id = e->>'box';
    insert into regal_log (ts, dev, uid, wer, was, box, nr, txt) values (v_ts, p_dev, v_uid, who, 'check', e->>'box', b->>'nr', left(fehlt, 400));

  elsif k = 'claim' then
    -- Nachträglich: "Ich habe diese Box mitgenommen"
    select data into t from docs where col = 'regal' and data->>'art' = 'tag' and data->>'box' = e->>'box' and data->'in' = 'false'::jsonb and coalesce(data->>'wer', '') = '' for update;
    if t is null then return; end if;
    update docs set data = t || jsonb_build_object('wer', who, 'zweck', zweck), updated_at = clock_timestamp() where col = 'regal' and id = 't-' || (t->>'tag');
    insert into regal_log (ts, dev, uid, wer, was, box, nr, txt) select v_ts, p_dev, v_uid, who, 'claim', id, data->>'nr', zweck from docs where col = 'boxes' and id = e->>'box';

  elsif k = 'karte' and e->>'karte' ~ '^[0-9a-f]{64}$' then
    update regal_personen set karte = null where karte = e->>'karte';
    insert into regal_personen (user_id, karte) values (v_uid, e->>'karte') on conflict (user_id) do update set karte = excluded.karte;

  elsif k = 'assign' and tg <> '' then
    -- Funk-Tag oder NFC-Aufkleber einer Box zuordnen. Eine Box hat höchstens einen Funk-Tag.
    if not exists (select 1 from docs where col = 'boxes' and id = e->>'box' and (data->>'vp') = 'true') then return; end if;
    if e->>'art' = 'nfc' then
      insert into docs (col, id, data) values ('regal', 'n-' || tg, jsonb_build_object('art', 'nfc', 'tag', tg, 'box', e->>'box'))
        on conflict (col, id) do update set data = excluded.data, updated_at = clock_timestamp();
    else
      delete from docs where col = 'regal' and data->>'art' = 'tag' and data->>'box' = e->>'box' and id <> 't-' || tg;
      insert into docs (col, id, data) values ('regal', 't-' || tg, jsonb_build_object('art', 'tag', 'tag', tg, 'box', e->>'box', 'cal', iso, 'in', null, 'since', iso, 'dev', p_dev))
        on conflict (col, id) do update set data = excluded.data, updated_at = clock_timestamp();
    end if;
    insert into regal_log (ts, dev, uid, wer, was, box, nr, txt) select v_ts, p_dev, v_uid, who, 'assign', id, data->>'nr', case when e->>'art' = 'nfc' then 'NFC-Aufkleber' else 'Funk-Tag ' || tg end from docs where col = 'boxes' and id = e->>'box';
  end if;
end $$;
revoke all on function public.regal_event(text, jsonb) from public, anon, authenticated;

-- Einziger Zugang für das Terminal: Ereignisse abliefern, Zustand melden, aktuellen Stand holen.
create or replace function public.regal_sync(p_token text, p_events jsonb default '[]', p_status jsonb default null, p_rev text default '') returns jsonb
language plpgsql security definer set search_path = public as $$
declare g regal_geraete; e jsonb; n int; done jsonb := '[]'; v_rev text; v_leute jsonb; r jsonb; kv record;
begin
  select * into g from regal_geraete where token_hash = encode(sha256(convert_to(coalesce(p_token, ''), 'utf8')), 'hex');
  if g.id is null then raise exception 'Unbekanntes Terminal' using errcode = '28000'; end if;
  update regal_geraete set last_seen = now() where id = g.id;

  for e in select * from jsonb_array_elements(coalesce(p_events, '[]')) limit 200 loop
    insert into regal_events (eid, dev) values ((e->>'eid')::uuid, g.id) on conflict do nothing;
    get diagnostics n = row_count;
    if n = 1 then
      begin perform regal_event(g.id, e);
      exception when others then raise warning 'Ereignis %: %', e->>'eid', sqlerrm; end;   -- ein kaputtes Ereignis darf die Schlange nicht blockieren
    end if;
    done := done || jsonb_build_array(e->>'eid');
  end loop;
  perform set_config('request.jwt.claim.sub', '', true);
  delete from regal_events where dev = g.id and ts < now() - interval '60 days';
  delete from regal_log where ts < now() - interval '1 year';

  if p_status is not null then
    update docs set updated_at = clock_timestamp(), data = data || jsonb_build_object('name', g.name,
        'seen', to_char(now() at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'),
        'ok', p_status->'ok', 'ver', p_status->'ver', 'neu', coalesce(p_status->'neu', '[]'))
      where col = 'regal' and id = 'g-' || g.id;
    for kv in select key, value from jsonb_each(coalesce(p_status->'bat', '{}')) loop
      update docs set data = data || jsonb_build_object('bat', kv.value), updated_at = clock_timestamp()
        where col = 'regal' and id = 't-' || kv.key and data->'bat' is distinct from kv.value;
    end loop;
  end if;

  -- Meldungen des Terminals (alle paar Minuten) sollen den Änderungsverlauf der App nicht füllen. Bewegungen stehen in regal_log.
  if to_regclass('public.docs_history') is not null then
    execute $q$delete from public.docs_history where col = 'regal' and op = 'update'$q$; end if;

  select coalesce(to_char(max(updated_at), 'YYYYMMDDHH24MISSUS'), '') || '-' || count(*) into v_rev from docs
    where (col = 'boxes' and data->>'vp' = 'true') or (col = 'regal' and data->>'art' <> 'geraet') or col = 'missions';
  select coalesce(jsonb_agg(jsonb_build_object('id', m.user_id, 'name', public.regal_wer(m.user_id), 'pin', p.pin_hash is not null, 'karte', p.karte,
      'stand', left(encode(sha256(convert_to(p.pin_hash, 'utf8')), 'hex'), 12)) order by m.name), '[]') into v_leute
    from members m left join regal_personen p using (user_id) where public.regal_wer(m.user_id) is not null;
  v_rev := v_rev || '-' || md5(v_leute::text) || '-' || (select coalesce(max(id), 0) from regal_log);
  r := jsonb_build_object('rev', v_rev, 'done', done, 'name', g.name,
    'karenz', coalesce((select data->'karenz' from docs where col = 'regal' and id = 'g-' || g.id), '10'));
  if v_rev is distinct from p_rev then
    r := r || jsonb_build_object(
      'boxes', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'nr', data->'nr', 'title', data->'title', 'frn', data->'frn', 'col', data->'col',
                  'chk', data->'chk', 'post', data->'post', 'lines', data->'lines')), '[]') from docs where col = 'boxes' and data->>'vp' = 'true'),
      'tags', (select coalesce(jsonb_agg(data), '[]') from docs where col = 'regal' and data->>'art' in ('tag', 'nfc')),
      'people', v_leute,
      'einsatz', (select left(data->>'name', 80) from docs where col = 'missions' and (data->>'active') = 'true' order by updated_at desc limit 1),
      'verlauf', (select coalesce(jsonb_agg(to_jsonb(x)), '[]') from (select ts, wer, was, nr, txt from regal_log order by ts desc, id desc limit 60) x));
  end if;
  return r;
end $$;

revoke all on function public.regal_neu(text), public.regal_weg(text), public.regal_pin(text), public.regal_person_weg(uuid), public.regal_login(text, uuid, text),
  public.regal_sync(text, jsonb, jsonb, text) from public, anon;
grant execute on function public.regal_neu(text), public.regal_weg(text), public.regal_pin(text), public.regal_person_weg(uuid) to authenticated;
grant usage on schema public to anon;
grant execute on function public.regal_sync(text, jsonb, jsonb, text) to anon, authenticated;
grant execute on function public.regal_login(text, uuid, text) to anon, authenticated;
