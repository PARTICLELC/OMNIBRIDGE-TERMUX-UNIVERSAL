create extension if not exists pgcrypto;

create table if not exists public.omnibridge_devices (
  device_id uuid primary key,
  device_name text not null check (length(btrim(device_name)) between 1 and 120),
  platform text not null default 'unknown',
  client_version text not null default '2.0.0',
  status text not null default 'active' check (status in ('active','revoked')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  last_seen_at timestamptz
);

create table if not exists public.omnibridge_jobs (
  id uuid primary key default gen_random_uuid(),
  action text not null check (action in ('status','read_file','write_file','exec')),
  target_device_id uuid references public.omnibridge_devices(device_id),
  claimed_by uuid references public.omnibridge_devices(device_id),
  payload jsonb not null default '{}'::jsonb check (pg_column_size(payload) <= 100000),
  state text not null default 'pending' check (state in ('pending','claimed','completed','failed')),
  result jsonb,
  created_at timestamptz not null default now(),
  claimed_at timestamptz,
  completed_at timestamptz
);

create index if not exists omnibridge_jobs_queue_idx
  on public.omnibridge_jobs(state, created_at);
create index if not exists omnibridge_jobs_target_idx
  on public.omnibridge_jobs(target_device_id, state);

create table if not exists public.omnibridge_device_events (
  id bigint generated always as identity primary key,
  device_id uuid references public.omnibridge_devices(device_id),
  event_type text not null check (length(event_type) between 1 and 80),
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.omnibridge_devices enable row level security;
alter table public.omnibridge_jobs enable row level security;
alter table public.omnibridge_device_events enable row level security;

revoke all on public.omnibridge_devices, public.omnibridge_jobs, public.omnibridge_device_events
  from anon, authenticated;
grant all on public.omnibridge_devices, public.omnibridge_jobs, public.omnibridge_device_events
  to service_role;
grant usage, select on sequence public.omnibridge_device_events_id_seq to service_role;

create or replace function public.omnibridge_claim(p_device_id uuid)
returns setof public.omnibridge_jobs
language sql
set search_path = ''
as $$
  with active_device as (
    select d.device_id
    from public.omnibridge_devices d
    where d.device_id = p_device_id and d.status = 'active'
  ),
  candidate as (
    select j.id
    from public.omnibridge_jobs j
    join active_device d on true
    where j.state = 'pending'
      and (j.target_device_id is null or j.target_device_id = p_device_id)
    order by j.created_at
    for update of j skip locked
    limit 1
  )
  update public.omnibridge_jobs j
  set state = 'claimed', claimed_by = p_device_id, claimed_at = now()
  from candidate c
  where j.id = c.id
  returning j.*;
$$;

create or replace function public.omnibridge_finish(
  p_id uuid,
  p_device_id uuid,
  p_result jsonb,
  p_failed boolean default false
)
returns boolean
language plpgsql
set search_path = ''
as $$
declare
  changed integer;
begin
  update public.omnibridge_jobs
  set state = case when p_failed then 'failed' else 'completed' end,
      result = coalesce(p_result, '{}'::jsonb),
      completed_at = now()
  where id = p_id and claimed_by = p_device_id and state = 'claimed';
  get diagnostics changed = row_count;
  return changed = 1;
end;
$$;

revoke all on function public.omnibridge_claim(uuid) from public, anon, authenticated;
revoke all on function public.omnibridge_finish(uuid, uuid, jsonb, boolean) from public, anon, authenticated;
grant execute on function public.omnibridge_claim(uuid) to service_role;
grant execute on function public.omnibridge_finish(uuid, uuid, jsonb, boolean) to service_role;
