-- Test singulier : toute ligne renvoyée est une erreur. Un xG est une probabilité.
select id, xg
from {{ ref('stg_shot_predictions') }}
where xg < 0 or xg > 1
