grant usage on schema public to authenticated;
grant select, insert, update, delete on public.docs to authenticated;
grant select, update, delete on public.members to authenticated;
grant execute on function public.my_role() to authenticated;
grant execute on function public.set_my_name(text) to authenticated;
