-- Teacher insights, slice 1 (docs/TEACHER_INSIGHTS.md sections 1, 4, 5 row 1, 6): English words, read only.
-- For each pupil of each class the caller teaches, and each topic (items.skill: the unit's part) practised in that
-- class in the window: is there enough practice to tell, and if so "could use more practice" or "fine", whether it is
-- "getting stronger", and the few words that kept going wrong. Computed on read from answers and answer_daily; nothing
-- is stored and no new personal data is made. The design was agreed with the backend engineer before this was written.
-- A new migration, not an edit of 0001 to 0014 (docs/LESSONS.md entry 16).
--
-- Who reads what: only a teacher of the class (public.teachers, the same rule as app.teaches) and only a real class
-- (kind 'class': a removed pupil sits in a limbo class, which nobody teaches, and drops out). Anyone else gets no rows,
-- never an error. The S.h learning-history signal (boxes) is not used: the class does not record it yet (the owner's
-- open question 1). Subject teachers come with PHASE4 4B: p_subject is a real filter so that step only widens the join.
--
-- Flagged answers (answers.flag) are counted, as teacher_items counts them: the nightly roll-up cannot tell them apart.

-- the thresholds (section 6), tunable without a migration
alter table private.settings
  add column ins_min_answers   int not null default 8  check (ins_min_answers   between 1 and 500),
  add column ins_min_items     int not null default 4  check (ins_min_items     between 1 and 100),
  add column ins_min_days      int not null default 2  check (ins_min_days      between 1 and 28),
  add column ins_weak_pct      int not null default 60 check (ins_weak_pct      between 1 and 100),
  add column ins_repeat_items  int not null default 3  check (ins_repeat_items  between 1 and 100),
  add column ins_repeat_days   int not null default 2  check (ins_repeat_days   between 2 and 28),
  add column ins_stronger_pts  int not null default 15 check (ins_stronger_pts  between 1 and 100),
  add column ins_half_min      int not null default 4  check (ins_half_min      between 1 and 500),   -- answers in each half before "getting stronger" can show
  add column ins_lesson_pupils int not null default 3  check (ins_lesson_pupils between 1 and 200),
  add column ins_lesson_pct    int not null default 30 check (ins_lesson_pct    between 1 and 100);

-- p_subject: 'en' (the game's English words). p_days: 7, 14 or 28, counted in the class's day (settings.tz), today
-- included. Anything else: no rows.
-- One row per pupil and topic. status: 'unknown' (not enough practice yet to tell), 'more' (could use more practice),
-- 'fine'. n, right_first: answers in the window and those right at the first try. stronger: the newer half of the
-- window is ins_stronger_pts points above the older one. items: up to 4 item keys of the topic that went wrong most.
-- lesson: the topic is "worth a lesson" in that class (the same on every row of that class and topic).
create function public.teacher_insights(p_subject text, p_days int)
returns table (class_id uuid, pupil_id uuid, display_name text, skill text, status text, n int, right_first int,
               stronger boolean, items text[], lesson boolean)
language sql stable security definer set search_path = '' as $$
  with w as (
    select s.*, (now() at time zone s.tz)::date - (p_days - 1) as d0,            -- the window's first day
                (now() at time zone s.tz)::date - (p_days / 2) as mid            -- the older half ends here
    from private.settings s
    where p_subject = 'en' and p_days in (7, 14, 28)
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
  topics as (   -- the topics practised in each class in the window: every pupil of the class gets a row for each
    select distinct me.class_id, pd.skill from pd join me on me.id = pd.pupil_id
  ),
  st as (
    select me.class_id, me.id as pupil_id, me.display_name, tp.skill,
           case when coalesce(pt.n, 0) < w.ins_min_answers or coalesce(pt.words, 0) < w.ins_min_items or coalesce(ph.days, 0) < w.ins_min_days then 'unknown'
                when pt.rf * 100 < w.ins_weak_pct * pt.n or pt.repeats >= w.ins_repeat_items then 'more'
                else 'fine' end as status,
           coalesce(pt.n, 0) as n, coalesce(pt.rf, 0) as right_first,
           -- rf2/t2 >= rf1/t1 + pts/100, multiplied out (no division, no rounding)
           coalesce(ph.t1 >= w.ins_half_min and ph.t2 >= w.ins_half_min
                    and 100 * ph.rf2 * ph.t1 >= 100 * ph.rf1 * ph.t2 + w.ins_stronger_pts * ph.t1 * ph.t2, false) as stronger,
           coalesce(pt.miss, '{}') as items
    from me join topics tp on tp.class_id = me.class_id cross join w
    left join pt on pt.pupil_id = me.id and pt.skill = tp.skill
    left join ph on ph.pupil_id = me.id and ph.skill = tp.skill
  ),
  cl as (   -- per class and topic: worth a lesson?
    select st.class_id, st.skill,
           count(*) filter (where st.status = 'more') >= w.ins_lesson_pupils
           and 100 * count(*) filter (where st.status = 'more') >= w.ins_lesson_pct * count(*) filter (where st.status <> 'unknown') as lesson
    from st cross join w group by st.class_id, st.skill, w.ins_lesson_pupils, w.ins_lesson_pct
  )
  select st.class_id, st.pupil_id, st.display_name, st.skill, st.status, st.n, st.right_first, st.stronger, st.items, cl.lesson
  from st join cl on cl.class_id = st.class_id and cl.skill = st.skill
  order by st.class_id, st.skill, st.display_name
$$;

revoke all on function public.teacher_insights(text, int) from public, anon, authenticated;
grant execute on function public.teacher_insights(text, int) to authenticated;
