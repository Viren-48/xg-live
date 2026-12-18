-- Nettoyage des prédictions en direct : on ne garde que les tirs exploitables et on ajoute
-- la distance au but (le but est en x = 120, y = 40) et l'écart entre buts et xG.
select
    id,
    match_id,
    competition_name,
    home_team,
    away_team,
    team,
    player,
    minute,
    is_penalty,
    coalesce(is_goal, 0)                              as is_goal,
    xg,
    statsbomb_xg,
    sqrt(power(120 - shot_x, 2) + power(40 - shot_y, 2)) as distance_to_goal,
    predicted_at
from {{ source('restitution', 'shot_predictions') }}
where xg is not null
