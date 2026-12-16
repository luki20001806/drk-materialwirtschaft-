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
