# Fiabiliser les données de maintenance industrielle — de l'ingestion au dashboard

> Pipeline automatisé qui reçoit chaque jour les données de 100 machines industrielles,
> **détecte** les défauts de qualité, les **corrige**, **garantit** des données fiables
> et les expose dans un dashboard Power BI.

**Stack :** Python · BigQuery · dbt · GitHub Actions · Power BI

## Architecture

```mermaid
flowchart LR
    A[CSV Kaggle<br/>source_full] -->|1 jour / run<br/>+ défauts injectés| B[raw]
    B --> C[staging<br/>typage + tests warn]
    C --> D[marts<br/>modèle en étoile + tests error]
    D --> E[Power BI<br/>Maintenance]
    C & D -->|run_results.json| F[monitoring]
    F --> G[Power BI<br/>Santé des données]
```

Principe : **on construit une fois, on valide, puis on ne fait plus qu'actualiser.**
GitHub Actions lance tout le pipeline chaque matin, sans intervention.

## Détecter → corriger → garantir

| Défaut injecté | Détecté en staging (warn) | Corrigé en marts | Garanti par (error) |
|---|---|---|---|
| Doublons (renvoi passerelle) | `unique_combination_of_columns` | `qualify row_number()` | `unique` sur `telemetry_id` |
| Mesures horaires perdues | test custom `assert_telemetry_hourly_completeness` | signalé (pas d'invention de données) | — |
| Capteur muet (tension vide) | `not_null` | conservé + indicateur `has_missing_sensor` | — |
| Vibration ×10, pression négative | `accepted_range` | valeur → NULL + indicateur `has_outlier` | `accepted_range` |
| Machine inconnue (ID 999) | `relationships` | jointure sur `dim_machine` | `relationships` |
| Source pas mise à jour | `dbt source freshness` | — | — |

Chaque défaut injecté est journalisé dans `monitoring.injected_defects` : on peut vérifier
dans le dashboard que les tests détectent bien tout ce qui a été injecté.

## Données
[Microsoft Azure Predictive Maintenance](https://www.kaggle.com/datasets/arnabbiswas1/microsoft-azure-predictive-maintenance) :
télémétrie horaire, erreurs, maintenances, pannes et référentiel de 100 machines sur l'année 2015.
Données synthétiques ; les défauts de qualité sont injectés volontairement pour simuler un flux réel.

## Lancer le projet

1. **Google Cloud** : créer un projet, activer BigQuery, créer un compte de service
   (rôles *BigQuery Data Editor* + *BigQuery Job User*), télécharger sa clé JSON.
2. **Données** : télécharger les 5 CSV Kaggle dans `data/`.
3. **Local** :
   ```bash
   pip install -r requirements.txt
   export GCP_PROJECT_ID=mon-projet
   gcloud auth application-default login

   python scripts/bootstrap_source.py --data-dir data     # une seule fois
   python scripts/simulate_daily_drop.py --days 270       # historique initial

   cd dbt && dbt deps && dbt build && cd ..
   python scripts/upload_test_results.py --target-dir dbt/target
   ```
4. **GitHub** : ajouter les secrets `GCP_PROJECT_ID` et `GCP_SA_KEY` (contenu de la clé JSON).
   Le workflow `pipeline-quotidien` ajoute ensuite un jour de données chaque matin.

## Structure

```
├── .github/workflows/pipeline.yml   # orchestration quotidienne
├── scripts/
│   ├── bootstrap_source.py          # chargement initial des CSV
│   ├── simulate_daily_drop.py       # arrivée quotidienne + injection de défauts
│   └── upload_test_results.py       # historisation des tests dbt
├── dbt/
│   ├── models/staging/              # typage + détection
│   ├── models/marts/                # modèle en étoile + garantie
│   ├── tests/                       # tests personnalisés
│   └── macros/
└── powerbi/                         # rapport + consignes du template
```

## Usage de l'IA
Le SQL, les tests et les mesures DAX sont écrits à la main. L'IA sert uniquement à documenter
(descriptions des mesures via Power BI Modeling MCP) et à appliquer le template visuel.
