-- Bilan par match et par équipe : tirs, buts, xG du modèle et xG StatsBomb.
select
    match_id,
    competition_name,
    team,
    count(*)                              as shots,
    sum(is_goal)::int                     as goals,
    round(sum(xg)::numeric, 3)            as xg,
    round(sum(statsbomb_xg)::numeric, 3)  as statsbomb_xg,
    round((sum(is_goal) - sum(xg))::numeric, 3) as goals_minus_xg   -- > 0 : l'équipe a sur-performé
from {{ ref('stg_shot_predictions') }}
group by match_id, competition_name, team
