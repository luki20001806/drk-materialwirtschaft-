-- DRK Materialwirtschaft: Regal-Terminal anbinden.
-- In Supabase unter "SQL Editor" einfügen und einmal ausführen. Erneutes Ausführen schadet nicht.
--
-- Das Terminal bekommt keinen Benutzer, sondern einen eigenen Schlüssel. Damit darf es nur die eine
-- Funktion regal_sync aufrufen: Verpflegungsboxen lesen, "draußen / zurück" melden und Kontrollen eintragen.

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
-- Kein direkter Zugriff: nur über die Funktionen unten.
alter table public.regal_geraete enable row level security;
alter table public.regal_events enable row level security;
revoke all on public.regal_geraete, public.regal_events from anon, authenticated;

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
  who text := left(coalesce(nullif(trim(e->>'by'), ''), 'Terminal'), 60);
  tg text := left(regexp_replace(coalesce(e->>'tag', ''), '[^0-9A-Za-z-]', '', 'g'), 40);
  b jsonb; t jsonb; l jsonb; i int; soll numeric; ist numeric; why text; missing boolean := false; txt text;
begin
  if k in ('in', 'out', 'used') then
    select data into t from docs where col = 'regal' and id = 't-' || tg for update;
    if t is null then return; end if;
    if k in ('in', 'out') then
      if coalesce(t->>'since', '') > iso then return; end if;                 -- veraltete Meldung
      update docs set data = t || jsonb_build_object('in', k = 'in', 'since', iso, 'dev', p_dev), updated_at = clock_timestamp() where col = 'regal' and id = 't-' || tg;
      return;
    end if;
    -- 'used': länger als die Karenzzeit draußen -> Box auf die Kontrollliste "Nach Einsatz"
    select data into b from docs where col = 'boxes' and id = t->>'box' for update;
    if b is null or jsonb_typeof(b->'post') = 'object' then return; end if;
    select left(data->>'name', 80) into why from docs where col = 'missions' and (data->>'active') = 'true' limit 1;
    why := coalesce(nullif(why, ''), 'Regal verlassen');
    update docs set updated_at = clock_timestamp(), data = b || jsonb_build_object(
        'post', jsonb_build_object('why', why, 'd', d, 'by', 'Regal (automatisch)'),
        'ev', coalesce(b->'ev', '[]'::jsonb) || jsonb_build_array(jsonb_build_object('d', d, 'ts', iso, 't', 'Regal verlassen, automatisch auf „Nach Einsatz prüfen“ gesetzt', 'by', 'Regal', 'why', why)))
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
      if coalesce(l->>'n', '') <> '' and (l->>'n')::numeric < soll then missing := true; end if;
    end loop;
    txt := case when jsonb_typeof(b->'post') = 'object'
      then 'Nach Einsatz kontrolliert' || case when missing then ', Fehlendes auf Einkaufsliste' else ': vollständig' end || ' · ' || coalesce(b->'post'->>'why', '')
      else 'Kontrolle am Regal-Terminal' end;
    update docs set updated_at = clock_timestamp(), data = b || jsonb_build_object('chk', d, 'chkBy', who, 'post', null,
        'ev', coalesce(b->'ev', '[]'::jsonb) || jsonb_build_array(jsonb_build_object('d', d, 'ts', iso, 't', txt, 'by', who)))
      where col = 'boxes' and id = e->>'box';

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
  end if;
end $$;
revoke all on function public.regal_event(text, jsonb) from public, anon, authenticated;

-- Einziger Zugang für das Terminal: Ereignisse abliefern, Zustand melden, aktuellen Stand holen.
create or replace function public.regal_sync(p_token text, p_events jsonb default '[]', p_status jsonb default null, p_rev text default '') returns jsonb
language plpgsql security definer set search_path = public as $$
declare g regal_geraete; e jsonb; n int; done jsonb := '[]'; v_rev text; r jsonb; kv record;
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
  delete from regal_events where dev = g.id and ts < now() - interval '60 days';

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

  select coalesce(to_char(max(updated_at), 'YYYYMMDDHH24MISSUS'), '') || '-' || count(*) into v_rev from docs
    where (col = 'boxes' and data->>'vp' = 'true') or (col = 'regal' and data->>'art' <> 'geraet');
  r := jsonb_build_object('rev', v_rev, 'done', done, 'name', g.name,
    'karenz', coalesce((select data->'karenz' from docs where col = 'regal' and id = 'g-' || g.id), '10'));
  if v_rev is distinct from p_rev then
    r := r || jsonb_build_object(
      'boxes', (select coalesce(jsonb_agg(jsonb_build_object('id', id, 'nr', data->'nr', 'title', data->'title', 'frn', data->'frn', 'col', data->'col',
                  'chk', data->'chk', 'post', data->'post', 'lines', data->'lines')), '[]') from docs where col = 'boxes' and data->>'vp' = 'true'),
      'tags', (select coalesce(jsonb_agg(data), '[]') from docs where col = 'regal' and data->>'art' in ('tag', 'nfc')),
      'people', (select coalesce(jsonb_agg(name order by name), '[]') from members where role in ('admin', 'bl', 'el', 'wart', 'helfer') and coalesce(name, '') <> ''));
  end if;
  return r;
end $$;

revoke all on function public.regal_neu(text), public.regal_weg(text), public.regal_sync(text, jsonb, jsonb, text) from public, anon;
grant execute on function public.regal_neu(text), public.regal_weg(text) to authenticated;
grant usage on schema public to anon;
grant execute on function public.regal_sync(text, jsonb, jsonb, text) to anon, authenticated;
