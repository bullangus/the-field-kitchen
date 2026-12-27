-- Upvotes and comments for The Field Kitchen.
-- Run once in the Supabase dashboard: SQL Editor > New query > paste this > Run.
-- Visitors use the public (publishable/anon) key, so everything they can do is limited here:
-- they can vote through the two functions, post comments that stay hidden, and read approved ones.

create table if not exists public.recipe_votes (
  recipe text not null check (char_length(recipe) between 1 and 120),
  voter uuid not null,  -- a random id kept in the visitor's browser: one vote per browser
  created_at timestamptz not null default now(),
  primary key (recipe, voter)
);
alter table public.recipe_votes enable row level security;
revoke all on public.recipe_votes from anon, authenticated;

create table if not exists public.recipe_comments (
  id bigint generated always as identity primary key,
  recipe text not null check (char_length(recipe) between 1 and 120),
  name text not null check (char_length(btrim(name)) between 1 and 60),
  body text not null check (char_length(btrim(body)) between 1 and 1000),
  approved boolean not null default false,  -- tick this in the Table Editor to show a comment
  created_at timestamptz not null default now()
);
create index if not exists recipe_comments_recipe on public.recipe_comments (recipe, created_at);
alter table public.recipe_comments enable row level security;
revoke all on public.recipe_comments from anon, authenticated;
grant select (id, recipe, name, body, created_at) on public.recipe_comments to anon, authenticated;
grant insert (recipe, name, body) on public.recipe_comments to anon, authenticated;
drop policy if exists "Approved comments are public" on public.recipe_comments;
create policy "Approved comments are public" on public.recipe_comments
  for select to anon, authenticated using (approved);
drop policy if exists "Anyone can post a comment for approval" on public.recipe_comments;
create policy "Anyone can post a comment for approval" on public.recipe_comments
  for insert to anon, authenticated with check (approved = false);

-- A recipe's vote count, and whether this browser has voted.
create or replace function public.recipe_votes_get(p_recipe text, p_voter uuid)
returns json language sql stable security definer set search_path = '' as $$
  select json_build_object(
    'votes', (select count(*) from public.recipe_votes where recipe = p_recipe),
    'mine', exists (select 1 from public.recipe_votes where recipe = p_recipe and voter = p_voter));
$$;

-- Add or take back this browser's vote, then return the same as recipe_votes_get.
create or replace function public.recipe_votes_set(p_recipe text, p_voter uuid, p_on boolean)
returns json language plpgsql volatile security definer set search_path = '' as $$
begin
  if p_on then
    insert into public.recipe_votes (recipe, voter) values (p_recipe, p_voter) on conflict do nothing;
  else
    delete from public.recipe_votes where recipe = p_recipe and voter = p_voter;
  end if;
  return public.recipe_votes_get(p_recipe, p_voter);
end;
$$;

revoke all on function public.recipe_votes_get(text, uuid) from public;
revoke all on function public.recipe_votes_set(text, uuid, boolean) from public;
grant execute on function public.recipe_votes_get(text, uuid) to anon, authenticated;
grant execute on function public.recipe_votes_set(text, uuid, boolean) to anon, authenticated;
