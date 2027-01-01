{{ config(alias='result_status') }}
select s.k::int as "ResultStatusKey", s.n as "ResultStatusName"
from (values (1, 'Passed'), (2, 'Failed'), (3, 'Warning'), (4, 'Error'), (5, 'Skipped'), (6, 'Log'), (-1, 'Unknown')) as s(k, n)
