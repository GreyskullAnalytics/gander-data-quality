{{ config(alias='date') }}
{# Spans the first year to the last year of any date the facts can carry, so it grows with the data. #}
{# Calendar facts that are the same everywhere. No week, weekend or fiscal columns: those differ between organisations. #}
with seen as (
    select started_at as ts from {{ source('core', 'profile_runs') }}
    union all select started_at from {{ source('core', 'test_runs') }}
    union all select run_date from {{ source('core', 'profile_results') }}
    union all select tested_at from {{ source('core', 'test_results') }}
    union all select scored_at from {{ source('core', 'dq_issue_prevalence') }}
),
bounds as (
    select
        coalesce(year(min(ts)), year(current_date)) as first_year,
        coalesce(year(max(ts)), year(current_date)) as last_year
    from seen
)
select
    d::date as "Date",
    year(d) as "Year",
    'Qtr ' || quarter(d) as "Quarter",
    monthname(d) as "Month",
    month(d) as "MonthNumber",
    strftime(d, '%Y-%m') as "YearMonth",
    day(d) as "Day",
    dayofyear(d) as "DayOfYear",
    dayname(d) as "DayName",
    day(last_day(d)) as "DaysInMonth",
    day(d) = 1 as "IsMonthStart",
    d = last_day(d) as "IsMonthEnd",
    (year(d) % 4 = 0 and year(d) % 100 <> 0) or year(d) % 400 = 0 as "IsLeapYear"
from bounds,
    generate_series(make_date(first_year, 1, 1), make_date(last_year, 12, 31), interval 1 day) as t(d)
