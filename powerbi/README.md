# Rapport Power BI

## Connexion
Accueil → Obtenir des données → **Google BigQuery** → projet GCP → importer :

| Dataset | Tables | Rôle |
|---|---|---|
| `marts` | `fct_telemetry`, `fct_failures`, `dim_machine`, `dim_date` | Page **Maintenance** |
| `monitoring` | `dbt_test_results`, `injected_defects` | Page **Santé des données** |

Relations (vue modèle) : `fct_*[machine_id] → dim_machine`, `fct_*[date_key] → dim_date`.
Aucune fusion ni nettoyage dans Power Query : tout est fait en amont dans dbt.

## Pages prévues
1. **Accueil** : contexte, architecture, date de dernière mise à jour
2. **Maintenance** : disponibilité, pannes par modèle/composant, MTBF, waterfall écart cible/réel
3. **Santé des données** : % de tests réussis, défauts injectés vs détectés, évolution par jour

## À venir
- `CLAUDE.md` : consignes du template (thème, page d'accueil, conventions de nommage)
- Documentation des mesures DAX via le connecteur Power BI Modeling MCP
