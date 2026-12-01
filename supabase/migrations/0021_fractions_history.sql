-- Teacher insights, slice 1b (docs/TEACHER_INSIGHTS.md section 5, row 1b): the fractions skills.
-- Append-only: 0003 and 0018 are not edited (docs/LESSONS.md entry 16).
--   1. The 14 skills of js/review.js are items of game 'math' (supabase/seed/catalog.sql: item_key the skill, skill
--      its island: conv, add, sub). js/api.js events() sends a skill's answers out of the learning history S.h
--      (m:<skill>: n and wrong), so only devices that record a history send them (the switch ?hist=1; nothing is
--      switched on for the class).
--   2. record_events: such an answer is counted per pupil, day and skill straight into answer_daily (never a raw row),
--      earns no points, and counts against none of the words' caps; it has its own cap of max_rows_day answers a day.
--      It is not in pupil_totals (the teacher table's answers and error % stay the words', the lead's decision), so
--      totals_check and the yearly fold (fold_history: pupil_carry.tries) leave the math rows of answer_daily out. The
--      function is 0003's, with only that branch added (the 0004 wrapper public.record_events calls it).
--   3. teacher_insights(p_subject, p_days) also answers 'math': topics are the islands, items the skills; "enough
--      practice" asks for at most as many different items as the topic has (conversion has 2 skills); and each row
--      gives `slip`, the pupil's most frequent fraction-mistake tag of that island in the window (S.h.mx, the record),
--      or null. The return type gains a column, so the function is dropped and created again with its grants.

-- a fractions skill's answers that reached the server on this day (their own cap)
alter table private.pupil_days add column math int not null default 0;

create or replace function app.record_events(p_batch uuid, p_events jsonb) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  v_pupil uuid := app.pupil_id();
  s   private.settings;
  tot public.pupil_totals;
  d   private.pupil_days;      -- the day the event belongs to
  a   private.pupil_days;      -- the day it reached the server
  r   jsonb;
  v_now timestamptz := clock_timestamp();
  v_today date; v_at timestamptz; v_day date; v_ms numeric;
  v_type text; v_game text; v_key text; v_ok boolean; v_first boolean;
  v_item int; v_pts int; v_flag int; n int; v_size int; v_old int;
  added int := 0; flagged int := 0; gained int := 0;
begin
  if v_pupil is null then raise exception 'not a pupil' using errcode = '42501'; end if;
  select * into s from private.settings;
  if p_batch is null or p_events is null or jsonb_typeof(p_events) <> 'array' or jsonb_array_length(p_events) > s.max_batch
     or pg_column_size(p_events) > 65536 then
    raise exception 'bad input' using errcode = '22023';
  end if;
  -- one writer per pupil at a time: two devices, or a retry racing the first try, cannot lose or double an update
  select * into tot from public.pupil_totals where pupil_id = v_pupil for update;
  v_today := (v_now at time zone s.tz)::date;
  -- Storage is finite (500 MB for everybody). A pupil's device may call this so many times a day and add so many
  -- answer rows a day; beyond that nothing is written but one counter, so a console loop cannot fill the database.
  a := private.day_row(v_pupil, v_today);
  update private.pupil_days set calls = calls + 1 where pupil_id = v_pupil and day = v_today;
  if s.storage_brake then      -- checked first: past the day's calls the brake must still say so (review of #35)
    -- the database is near the free plan's size: nothing is written until the owner acts. Not a silent loss (review
    -- S4): the answer says so, and the device keeps the batch and sends it again later with the same id.
    perform private.flag_add(v_pupil, 'storage', v_today);
    return jsonb_build_object('ok', false, 'e', 'brake', 'points', tot.points);
  end if;
  if a.calls >= s.max_calls_day or a.batches >= s.max_batches_day then
    perform private.flag_add(v_pupil, 'daycap', v_today);
    return jsonb_build_object('ok', true, 'capped', true, 'points', tot.points, 'added', 0, 'flagged', jsonb_array_length(p_events));
  end if;
  if jsonb_array_length(p_events) = 0 then      -- nothing to do, nothing to remember
    return jsonb_build_object('ok', true, 'points', tot.points, 'added', 0, 'flagged', 0);
  end if;
  insert into private.answer_batches (pupil_id, batch_id) values (v_pupil, p_batch) on conflict do nothing;
  if not found then return jsonb_build_object('ok', true, 'dup', true, 'points', tot.points, 'added', 0, 'flagged', 0); end if;

  for r in select e.value from jsonb_array_elements(p_events) with ordinality e(value, i) order by e.i loop
    v_type := case when jsonb_typeof(r) = 'object' then r ->> 'type' end;
    v_game := r ->> 'game';
    a := private.day_row(v_pupil, v_today);

    if v_type = 'answer' then
      -- the time of the answer: the client's clock, but never in the future and never older than the back-fill
      -- window. (It is not forced after the pupil's previous answer: a phone that was offline may deliver an hour
      -- that lies before what the laptop sent since, and that is honest play.)
      v_ms := case when jsonb_typeof(r -> 't') = 'number' then (r ->> 't')::numeric end;
      v_at := case when v_ms between 0 and 1e14 then to_timestamp((v_ms / 1000.0)::double precision) else v_now end;
      v_at := least(v_now, greatest(v_at, v_now - make_interval(hours => s.backfill_hours)));
      v_day := (v_at at time zone s.tz)::date;
      d := private.day_row(v_pupil, v_day);
      select id into v_item from public.items where game = v_game and item_key = r ->> 'item';
      if v_item is null then      -- not in the catalogue: nothing is stored
        perform private.flag_add(v_pupil, 'items', v_today); flagged := flagged + 1; continue;
      end if;
      if v_game = 'math' then
        -- a fractions skill (0021): counted per pupil, day and skill in answer_daily, never as a raw row; no points,
        -- and not against the words' caps (rate, rows, item); its own cap of max_rows_day answers a day
        -- counted on the day it arrives, never the day the client claims (a back-dated answer buys no room;
        -- docs/LESSONS.md entry 20)
        if a.math >= s.max_rows_day then
          perform private.flag_add(v_pupil, 'daycap', v_today); flagged := flagged + 1; continue;
        end if;
        update private.pupil_days set math = math + 1 where pupil_id = v_pupil and day = v_today;
        v_ok := (r -> 'correct') = 'true'::jsonb;
        v_first := (r -> 'first_try') = 'true'::jsonb;
        insert into public.answer_daily as t (pupil_id, day, item_id, tries, correct, first_try, pts)
          values (v_pupil, v_day, v_item, 1, v_ok::int, (v_ok and v_first)::int, 0)
          on conflict (pupil_id, day, item_id) do update
            set tries = t.tries + 1, correct = t.correct + excluded.correct, first_try = t.first_try + excluded.first_try;
        added := added + 1;      -- not in pupil_totals: the teacher table's answers and error % stay the words' (below)
        continue;
      end if;
      if a.stored >= s.max_rows_day then      -- the day's rows are used up: count it, write nothing
        perform private.flag_add(v_pupil, 'daycap', v_today); flagged := flagged + 1; continue;
      end if;
      update private.pupil_days set stored = stored + 1 where pupil_id = v_pupil and day = v_today;
      v_ok := (r -> 'correct') = 'true'::jsonb;
      v_first := (r -> 'first_try') = 'true'::jsonb;
      v_pts := case when v_ok and v_first then s.pts_first when v_ok then s.pts_later else 0 end;
      v_flag := 0;
      select count(*) into n from public.answers where pupil_id = v_pupil and at > v_at - interval '1 minute' and at <= v_at;
      if n >= s.max_per_minute then
        v_flag := 1;
      elsif v_pts > 0 and (d.pointed >= s.max_pointed_day or a.arrived >= s.max_pointed_day) then
        v_flag := 2;       -- by the day the answer claims, and by the day it arrived: back-dating buys nothing
      elsif v_pts > 0 then
        select count(*) into n from public.answers
         where pupil_id = v_pupil and item_id = v_item and pts > 0
           and at >= (v_day::timestamp at time zone s.tz) and at < ((v_day + 1)::timestamp at time zone s.tz);
        if n >= s.max_item_day then v_flag := 3; end if;
      end if;
      if v_flag > 0 then
        v_pts := 0; flagged := flagged + 1;
        perform private.flag_add(v_pupil, (array['rate', 'daycap', 'repeat'])[v_flag], v_today);
      end if;
      insert into public.answers (at, pupil_id, item_id, pts, flag, correct, first_try)
        values (v_at, v_pupil, v_item, v_pts, v_flag, v_ok, v_first);
      added := added + 1; gained := gained + v_pts;
      tot.answers := tot.answers + 1;
      if v_ok and v_first then tot.first_try := tot.first_try + 1; else tot.wrong := tot.wrong + 1; end if;
      tot.last_at := greatest(coalesce(tot.last_at, v_at), v_at);
      if v_pts > 0 then
        update private.pupil_days set pointed = pointed + 1 where pupil_id = v_pupil and day = v_day;
        update private.pupil_days set arrived = arrived + 1 where pupil_id = v_pupil and day = v_today;
        if a.arrived + 1 = s.unusual_answers then perform private.flag_add(v_pupil, 'unusual', v_today); end if;
        gained := gained + private.day_bonus(v_pupil, v_today, v_now, s.pts_day);     -- by the day it arrived: back-dating collects no extra bonus
      end if;

    elsif v_type = 'level' then
      v_key := r ->> 'level'; n := private.ev_int(r -> 'stars');
      if n is null or n > 3 or not exists (select 1 from public.levels where game = v_game and level_key = v_key and game not in ('read', 'exam')) then
        perform private.flag_add(v_pupil, 'items', v_today); flagged := flagged + 1; continue;
      end if;
      added := added + 1;
      if n = 0 then continue; end if;
      insert into public.level_best as b (pupil_id, game, level_key, stars, at) values (v_pupil, v_game, v_key, n, v_now)
        on conflict (pupil_id, game, level_key) do update set stars = greatest(b.stars, excluded.stars), at = excluded.at;
      if a.levels >= s.max_levels_day then
        perform private.flag_add(v_pupil, 'levels', v_today); flagged := flagged + 1; continue;
      end if;
      insert into public.points (pupil_id, delta, reason, ref, at) values (v_pupil, n * s.pts_star, 'stars', v_game || ':' || v_key, v_now);
      update private.pupil_days set levels = levels + 1 where pupil_id = v_pupil and day = v_today;
      if a.levels + 1 = s.unusual_levels then perform private.flag_add(v_pupil, 'unusual', v_today); end if;
      gained := gained + n * s.pts_star + private.day_bonus(v_pupil, v_today, v_now, s.pts_day);

    elsif v_type = 'read' then
      v_key := r ->> 'text';
      if not exists (select 1 from public.levels where game = 'read' and level_key = v_key) then
        perform private.flag_add(v_pupil, 'items', v_today); flagged := flagged + 1; continue;
      end if;
      added := added + 1;
      -- a perfect text pays once, ever; a repeat is normal play, not a flag
      if exists (select 1 from public.points where pupil_id = v_pupil and reason = 'read' and ref = v_key) then continue; end if;
      insert into public.points (pupil_id, delta, reason, ref, at) values (v_pupil, s.pts_read, 'read', v_key, v_now);
      gained := gained + s.pts_read + private.day_bonus(v_pupil, v_today, v_now, s.pts_day);

    elsif v_type = 'exam' then
      v_key := r ->> 'paper'; n := private.ev_int(r -> 'right');
      select size into v_size from public.levels where game = 'exam' and level_key = v_key;
      if v_size is null or n is null or n > v_size then
        perform private.flag_add(v_pupil, 'items', v_today); flagged := flagged + 1; continue;
      end if;
      added := added + 1;
      if a.exams >= s.max_exams_day then
        perform private.flag_add(v_pupil, 'bonus', v_today); flagged := flagged + 1; continue;
      end if;
      update private.pupil_days set exams = exams + 1 where pupil_id = v_pupil and day = v_today;
      if n > 0 then
        insert into public.points (pupil_id, delta, reason, ref, at) values (v_pupil, n * s.pts_exam_right, 'exam', v_key, v_now);
        gained := gained + n * s.pts_exam_right + private.day_bonus(v_pupil, v_today, v_now, s.pts_day);
      end if;

    elsif v_type = 'run' then
      n := private.ev_int(r -> 'points');
      if n is null or n = 0 or n > s.max_run_day then
        perform private.flag_add(v_pupil, 'bonus', v_today); flagged := flagged + 1; continue;
      end if;
      added := added + 1;
      n := least(n, s.max_run_day - a.run_pts);      -- the game's own daily cap, enforced here
      if n <= 0 then perform private.flag_add(v_pupil, 'bonus', v_today); flagged := flagged + 1; continue; end if;
      update private.pupil_days set run_pts = run_pts + n where pupil_id = v_pupil and day = v_today;
      -- one row per pupil and day, grown in place: a stream of small runs adds no rows
      update public.points set delta = delta + n, at = v_now where pupil_id = v_pupil and reason = 'run' and ref = v_today::text;
      if not found then
        insert into public.points (pupil_id, delta, reason, ref, at) values (v_pupil, n, 'run', v_today::text, v_now);
      end if;
      gained := gained + n + private.day_bonus(v_pupil, v_today, v_now, s.pts_day);

    else
      perform private.flag_add(v_pupil, 'items', v_today); flagged := flagged + 1;
    end if;
  end loop;

  if added = 0 then delete from private.answer_batches where pupil_id = v_pupil and batch_id = p_batch;
  else update private.pupil_days set batches = batches + 1 where pupil_id = v_pupil and day = v_today;
  end if;
  if added > 0 then
    select count(distinct date_trunc('hour', at)) into n from public.answers where pupil_id = v_pupil and at > v_now - interval '24 hours';
    if n >= s.marathon_hours then perform private.flag_add(v_pupil, 'marathon', v_today); end if;
  end if;

  update public.pupil_totals set points = points + gained, answers = tot.answers, first_try = tot.first_try,
         wrong = tot.wrong, last_at = tot.last_at where pupil_id = v_pupil;
  return jsonb_build_object('ok', true, 'points', tot.points + gained, 'added', added, 'flagged', flagged);
end $$;

-- ---------- the fraction-mistake tags the game writes (js/mdata.js, the third element of each wrong answer) ----------
-- by island; a tag used in two islands is in both. Only these are shown as a slip: S.h.mx is in the pupil's own record,
-- so any other key is ignored (the second review of 1b, S2). tests/db.py compares this list with js/mdata.js.
create function app.math_tags() returns table (tag text, island text) language sql immutable set search_path = '' as $$
  values
    ('add-dens', 'add'),
    ('borrow-abs', 'sub'),
    ('borrow-keep-w', 'sub'),
    ('carry-lost', 'add'),
    ('den-change', 'conv'),
    ('i2m-rem-flip', 'conv'),
    ('i2m-rem-off', 'conv'),
    ('i2m-swap', 'conv'),
    ('i2m-too-few-w', 'conv'),
    ('i2m-too-many-w', 'conv'),
    ('m2i-mult-n', 'conv'),
    ('m2i-no-mult', 'conv'),
    ('m2i-sub', 'conv'),
    ('n-count', 'add'),
    ('n-count', 'sub'),
    ('w-count', 'add'),
    ('w-count', 'sub'),
    ('w-off', 'conv') $$;
revoke all on function app.math_tags() from public, anon, authenticated;
grant execute on function app.math_tags() to service_role;

-- ---------- teacher_insights: English and fractions ----------
-- p_subject 'en' or 'math'. As 0018, plus: `slip`; the topic's own number of items as the ceiling of ins_min_items.
drop function public.teacher_insights(text, int);
create function public.teacher_insights(p_subject text, p_days int)
returns table (class_id uuid, pupil_id uuid, display_name text, skill text, status text, n int, right_first int,
               stronger boolean, items text[], lesson boolean, slip text)
language sql stable security definer set search_path = '' as $$
  with w as (
    select s.*, (now() at time zone s.tz)::date - (p_days - 1) as d0,            -- the window's first day
                (now() at time zone s.tz)::date - (p_days / 2) as mid            -- the older half ends here
    from private.settings s
    where p_subject in ('en', 'math') and p_days in (7, 14, 28)
  ),
  me as (   -- the caller's pupils: classes she teaches, real classes only
    select p.id, p.class_id, p.display_name
    from public.pupils p
    join public.classes c on c.id = p.class_id and c.kind = 'class'
    join public.teachers t on t.class_id = p.class_id and t.user_id = auth.uid()
    where exists (select 1 from w)
  ),
  r as (    -- raw answers and the roll-up; disjoint, since the roll-up deletes what it moves (0009 maintenance)
    select a.pupil_id, (a.at at time zone w.tz)::date as day, a.item_id, 1 as tries, (a.correct and a.first_try)::int as rf
      from public.answers a join me on me.id = a.pupil_id cross join w
      where a.at >= (w.d0::timestamp at time zone w.tz)
    union all
    select d.pupil_id, d.day, d.item_id, d.tries, d.first_try          -- first_try here is already "right at the first try"
      from public.answer_daily d join me on me.id = d.pupil_id cross join w
      where d.day >= w.d0
  ),
  pd as (   -- per pupil, topic, word and day
    select r.pupil_id, i.skill, i.item_key, r.day, sum(r.tries)::int as t, sum(r.rf)::int as rf
    from r join public.items i on i.id = r.item_id and i.game = p_subject and i.skill <> ''
    group by 1, 2, 3, 4
  ),
  pw as (   -- per pupil, topic and word: on how many days it was not right at the first try
    select pupil_id, skill, item_key, sum(t)::int as t, sum(rf)::int as rf, count(*) filter (where t > rf)::int as bad_days
    from pd group by 1, 2, 3
  ),
  pt as (   -- per pupil and topic
    select pw.pupil_id, pw.skill, sum(pw.t)::int as n, sum(pw.rf)::int as rf, count(*)::int as words,
           count(*) filter (where pw.bad_days >= w.ins_repeat_days)::int as repeats,
           coalesce((array_agg(pw.item_key order by pw.t - pw.rf desc, pw.item_key) filter (where pw.t > pw.rf))[1:4], '{}') as miss
    from pw cross join w group by pw.pupil_id, pw.skill, w.ins_repeat_days
  ),
  ph as (   -- per pupil and topic: days, and the two halves of the window
    select pd.pupil_id, pd.skill, count(distinct pd.day)::int as days,
           coalesce(sum(pd.t)  filter (where pd.day <= w.mid), 0)::bigint as t1, coalesce(sum(pd.rf) filter (where pd.day <= w.mid), 0)::bigint as rf1,
           coalesce(sum(pd.t)  filter (where pd.day >  w.mid), 0)::bigint as t2, coalesce(sum(pd.rf) filter (where pd.day >  w.mid), 0)::bigint as rf2
    from pd cross join w group by pd.pupil_id, pd.skill
  ),
  cat as (      -- how many items each topic has: "enough practice" never asks for more different items than that
    select i.skill, count(*)::int as n from public.items i where i.game = p_subject and i.skill <> '' group by i.skill
  ),
  slips as (    -- fractions: the pupil's most frequent mistake tag of each island seen in the window (S.h.mx in the
                -- record: {tag: [count, last day]}, days counted from 2026-01-01 as js/hist.js dayNo does)
    select distinct on (me.id, t.skill) me.id as pupil_id, t.skill, t.tag
    from me join public.progress g on g.pupil_id = me.id cross join w
    cross join lateral jsonb_each(case when p_subject = 'math' and jsonb_typeof(g.state -> 'h' -> 'mx') = 'object'
                                       then g.state -> 'h' -> 'mx' else '{}'::jsonb end) m
    join app.math_tags() k on k.tag = m.key
    cross join lateral (select k.island as skill, m.key as tag,
                               app.safe_int(m.value -> 0, 999) as cnt, app.safe_int(m.value -> 1, 99999) as last_day) t
    where jsonb_typeof(m.value) = 'array' and t.cnt > 0
      and t.last_day >= w.d0 - date '2026-01-01'
    order by me.id, t.skill, t.cnt desc, t.tag
  ),
  topics as (   -- the topics practised in each class in the window: every pupil of the class gets a row for each
    select distinct me.class_id, pd.skill from pd join me on me.id = pd.pupil_id
  ),
  st as (
    select me.class_id, me.id as pupil_id, me.display_name, tp.skill,
           case when coalesce(pt.n, 0) < w.ins_min_answers or coalesce(pt.words, 0) < least(w.ins_min_items, coalesce(cat.n, w.ins_min_items))
                     or coalesce(ph.days, 0) < w.ins_min_days then 'unknown'
                when pt.rf * 100 < w.ins_weak_pct * pt.n or pt.repeats >= w.ins_repeat_items then 'more'
                else 'fine' end as status,
           coalesce(pt.n, 0) as n, coalesce(pt.rf, 0) as right_first,
           -- rf2/t2 >= rf1/t1 + pts/100, multiplied out (no division, no rounding)
           coalesce(ph.t1 >= w.ins_half_min and ph.t2 >= w.ins_half_min
                    and 100 * ph.rf2 * ph.t1 >= 100 * ph.rf1 * ph.t2 + w.ins_stronger_pts * ph.t1 * ph.t2, false) as stronger,
           coalesce(pt.miss, '{}') as items, sl.tag as slip
    from me join topics tp on tp.class_id = me.class_id cross join w
    left join cat on cat.skill = tp.skill
    left join slips sl on sl.pupil_id = me.id and sl.skill = tp.skill
    left join pt on pt.pupil_id = me.id and pt.skill = tp.skill
    left join ph on ph.pupil_id = me.id and ph.skill = tp.skill
  ),
  cl as (   -- per class and topic: worth a lesson?
    select st.class_id, st.skill,
           count(*) filter (where st.status = 'more') >= w.ins_lesson_pupils
           and 100 * count(*) filter (where st.status = 'more') >= w.ins_lesson_pct * count(*) filter (where st.status <> 'unknown') as lesson
    from st cross join w group by st.class_id, st.skill, w.ins_lesson_pupils, w.ins_lesson_pct
  )
  select st.class_id, st.pupil_id, st.display_name, st.skill, st.status, st.n, st.right_first, st.stronger, st.items, cl.lesson, st.slip
  from st join cl on cl.class_id = st.class_id and cl.skill = st.skill
  order by st.class_id, st.skill, st.display_name
$$;

revoke all on function public.teacher_insights(text, int) from public, anon, authenticated;
grant execute on function public.teacher_insights(text, int) to authenticated;

-- ---------- a fractions skill's answers are not in pupil_totals: the fold and the check leave them out ----------
create or replace function private.fold_history(p_now timestamptz) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare s private.settings; v_start date := private.year_start(p_now); v_daily date; n_daily int; n_year int := 0;
begin
  select * into s from private.settings;
  v_daily := (p_now at time zone s.tz)::date - s.daily_days;
  if s.year_end_delete and v_start > v_daily then v_daily := v_start; end if;
  -- at most fold_per_run rows of each kind a night: a first night after a long time cannot run for hours
  with old as (delete from public.answer_daily d using (select pupil_id, day, item_id from public.answer_daily where day < v_daily limit s.fold_per_run) x
               where d.pupil_id = x.pupil_id and d.day = x.day and d.item_id = x.item_id returning d.pupil_id, d.pts, d.tries, d.item_id),
  -- a fractions skill's rows (0021) go with the rest, but their tries are not carried: they were never in pupil_totals
  agg as (select o.pupil_id, sum(o.pts)::bigint as pts, coalesce(sum(o.tries) filter (where i.game <> 'math'), 0)::bigint as tries
          from old o join public.items i on i.id = o.item_id group by 1),
  ins as (insert into private.pupil_carry as c (pupil_id, pts, tries) select * from agg
          on conflict (pupil_id) do update set pts = c.pts + excluded.pts, tries = c.tries + excluded.tries returning 1)
  select (select count(*) from old) into n_daily;
  if s.year_end_delete then
    with old as (delete from public.answers where id in (select id from public.answers where at < (v_start::timestamp at time zone s.tz) limit s.fold_per_run)
                 returning pupil_id, pts),
    agg as (select pupil_id, sum(pts)::bigint as pts, count(*)::bigint as tries from old group by 1),
    ins as (insert into private.pupil_carry as c (pupil_id, pts, tries) select * from agg
            on conflict (pupil_id) do update set pts = c.pts + excluded.pts, tries = c.tries + excluded.tries returning 1)
    select (select count(*) from old) into n_year;
  end if;
  return jsonb_build_object('daily_folded', n_daily, 'answers_folded', n_year, 'year_start', v_start);
end $$;

create or replace function private.totals_check() returns table (pupil_id uuid, stored_points int, real_points bigint, stored_answers int, real_answers bigint)
language sql security definer set search_path = '' as $$
  select t.pupil_id, t.points, c.pts, t.answers, c.n
  from public.pupil_totals t
  cross join lateral (
    select coalesce((select sum(a.pts) from public.answers a where a.pupil_id = t.pupil_id), 0)
         + coalesce((select sum(d.pts) from public.answer_daily d where d.pupil_id = t.pupil_id), 0)
         + coalesce((select k.pts from private.pupil_carry k where k.pupil_id = t.pupil_id), 0)
         + coalesce((select sum(p.delta) from public.points p where p.pupil_id = t.pupil_id), 0) as pts,
           coalesce((select count(*) from public.answers a where a.pupil_id = t.pupil_id), 0)
         + coalesce((select sum(d.tries) from public.answer_daily d join public.items i on i.id = d.item_id and i.game <> 'math'
                      where d.pupil_id = t.pupil_id), 0)
         + coalesce((select k.tries from private.pupil_carry k where k.pupil_id = t.pupil_id), 0) as n
  ) c
  where t.points <> c.pts or t.answers <> c.n
$$;

revoke all on all functions in schema private from public, anon, authenticated;
grant execute on all functions in schema private to service_role;
