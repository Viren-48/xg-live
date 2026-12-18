-- Comparaison des modèles : métriques de probabilité (log loss) et de classification (seuil 0,2).
select
    m.model,
    m.role,
    m.cv_log_loss,
    m.log_loss          as test_log_loss,
    m.auc_roc,
    c.precision_score,
    c.recall_score,
    c.f1_score,
    rank() over (order by m.log_loss) as rank_log_loss
from {{ source('restitution', 'model_metrics') }} m
left join {{ source('restitution', 'classification_metrics') }} c
       on c.model = m.model and c.threshold = 0.2
where m.role <> 'reference'
