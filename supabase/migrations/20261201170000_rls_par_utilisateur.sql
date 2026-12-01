-- Règles d'accès par utilisateur (RLS) pour le connecteur MCP « Mr investor ».
-- L'application Streamlit et les bots se connectent directement à PostgreSQL (rôle propriétaire) et ne sont pas
-- concernés ; ces règles ne s'appliquent qu'aux jetons Supabase Auth (rôle « authenticated »), comme ceux du connecteur.
-- Données de marché : lecture seule pour tout compte connecté. Données personnelles : le propriétaire seulement.

do $$
declare t text;
begin
  foreach t in array array['securities','prices','corporate_actions','dividends','boc_quotes','boc_market','events',
                           'reports','financials','news','impacts','factors','updates'] loop
    execute format('drop policy if exists lecture_marche on public.%I', t);
    execute format('create policy lecture_marche on public.%I for select to authenticated using (true)', t);
  end loop;
  foreach t in array array['portfolios','goals','daily_notes','recommendations'] loop
    execute format('drop policy if exists proprietaire on public.%I', t);
    execute format('create policy proprietaire on public.%I for all to authenticated '
                   'using (owner = (select auth.uid())::text) with check (owner = (select auth.uid())::text)', t);
  end loop;
end $$;

drop policy if exists proprietaire on public.transactions;
create policy proprietaire on public.transactions for all to authenticated
  using (exists (select 1 from public.portfolios p where p.id = portfolio_id and p.owner = (select auth.uid())::text))
  with check (exists (select 1 from public.portfolios p where p.id = portfolio_id and p.owner = (select auth.uid())::text));

drop policy if exists reglages_personnels on public.settings;
create policy reglages_personnels on public.settings for select to authenticated
  using (key like (select auth.uid())::text || '/%');

-- les visiteurs anonymes ne lisent rien
revoke all on all tables in schema public from anon;
