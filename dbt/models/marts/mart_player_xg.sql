-- Classement des joueurs : buts, xG cumulé et efficacité (buts - xG), penalties exclus.
select
    player,
    team,
    count(*)                              as shots,
    sum(is_goal)::int                     as goals,
    round(sum(xg)::numeric, 2)            as xg,
    round((sum(is_goal) - sum(xg))::numeric, 2) as goals_minus_xg
from {{ ref('stg_shot_predictions') }}
where not coalesce(is_penalty, false)
group by player, team
