{{ config(alias='time') }}
select
    (time '00:00' + to_minutes(m))::time as "Time",
    m // 60 as "Hour",
    m % 60 as "Minute",
    case when (m // 60) % 12 = 0 then 12 else (m // 60) % 12 end as "Hour12",
    case when m // 60 < 12 then 'AM' else 'PM' end as "AmPm",
    printf('%02d:%02d', m // 60, m % 60) as "HourMinute",
    m as "MinuteOfDay"
from range(0, 1440) as t(m)
