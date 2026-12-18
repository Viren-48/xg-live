-- Un match ne peut pas avoir plus de buts que de tirs.
select match_id, team, goals, shots
from {{ ref('mart_match_xg') }}
where goals > shots
