# TinyInsta et le passage à l'échelle : ce que j'ai mesuré

Projet Données massives et Cloud, rapport individuel, édition 2026.

**En bref.** J'ai cherché à savoir si TinyInsta tient la charge quand les données grossissent (U, P, F) et quand on ajoute des instances (N). Le nombre d'utilisateurs et le nombre de posts par utilisateur n'ont presque aucun effet sur le temps d'une timeline. Le nombre de comptes suivis est le vrai point faible : le temps explose dès que F dépasse {{F_BREAK_FROM}}, parce que le code change de chemin d'exécution. Les résultats sur les instances sont détaillés en partie 2.

Pour régénérer les CSV et les figures depuis les journaux bruts : `pip install -r bench/requirements.txt pandas matplotlib && python bench/analyze.py`

## 1. Montage

| Élément | Valeur |
|---|---|
| Projet GCP | `oussama-tp1` |
| Région App Engine | {{REGION}} |
| Version par défaut | autoscaling (`app.yaml`), au plus 10 instances |
| Versions de mesure | `fixed1`, `fixed2`, `fixed4` (manual scaling, classe {{INSTANCE_CLASS}}) ; `threads1`, `threads2`, `threads4` pour la correction |
| Date des mesures | 27/11/2026 |
| Client de charge | Locust lancé depuis Cloud Shell ({{CLIENT_REGION}}) |
| Traitement des runs | 5 premières secondes ignorées (`TRIM_S` dans `bench/analyze.py`), échauffement avant chaque série |

Les jeux de données viennent de `bench/seed_exact.py` (base, u100, u10000, p10, p100, p1000, f05 à f100). Les mesures sont lancées par `bench/run_part1.sh`, `bench/run_part2.sh` et `bench/run_part3.sh`, et la correction est déployée avec `deploy_threads.sh`. Tous les journaux bruts sont dans `raw/`.

## 2. Résultats

### Partie 1 : de quoi dépend le temps d'une timeline ?

**Ce que j'attendais.** `get_timeline` lit d'abord l'entité `User`, puis exécute un `IN` sur les F+1 auteurs (les comptes suivis et l'utilisateur), trié par date décroissante, limité à 20 résultats, avec un index `(author, created desc)`. J'en déduisais que U ne compte pas (une requête par clé ignore le nombre total d'utilisateurs) et que P non plus (l'index permet de s'arrêter après les 20 posts les plus récents). Pour F, je prévoyais une hausse douce, Datastore découpant le `IN` en sous-requêtes fusionnées. Je n'avais pas vu que les `try/except` du code pouvaient faire basculer l'exécution vers un autre algorithme.

**Comment j'ai mesuré.** `fixed1`, un seul utilisateur Locust (`-u 1`), 60 s par jeu, après 15 s d'échauffement.

![fig1a](figures/fig1a.png)

*Fig. 1a. Temps serveur médian en fonction de U (P=20, F=20) et de P (U=100, F=20). `fixed1`, `-u 1`. Données : `figures/fig1a.csv`.*

![fig1b](figures/fig1b.png)

*Fig. 1b. Temps serveur et latence client médians en fonction de F (U=120, P=20). `fixed1`, `-u 1`. Données : `figures/fig1b.csv`.*

Effet de U et de P :

{{P1_TABLE}}

Effet de F (extrait, les 20 valeurs sont dans `figures/fig1b.csv`) :

{{P1_F_TABLE}}

**Ce que j'ai observé.** Pour U et P, rien ne bouge : le temps serveur reste entre {{UP_MIN}} et {{UP_MAX}} ms, même quand je multiplie le nombre d'utilisateurs ou de posts par 100. Mon hypothèse est confirmée.

Pour F, elle ne l'est qu'à moitié. Le temps croît à peine pour les petites valeurs, puis il est multiplié par {{F_BREAK_RATIO}} entre F={{F_BREAK_FROM}} et F={{F_BREAK_TO}}, et grimpe ensuite en ligne droite. Ce que j'avais manqué : à partir d'un certain nombre d'auteurs, le `IN` unique échoue (sans doute une limite de Firestore sur le nombre de valeurs d'un `IN`, dont je n'ai pas vérifié la valeur dans la documentation). Les `except` des lignes 57 et 65 de `main.py` absorbent l'erreur en silence, et le code bascule dans la boucle des lignes 66 à 71 : une requête par auteur, l'une après l'autre, puis un tri en mémoire. Les mesures concordent : après la rupture, chaque auteur coûte environ {{PER_AUTHOR_MS}} ms, quel que soit F, ce qui est la marque d'une boucle séquentielle. Je n'ai pas de preuve directe du basculement (un log, par exemple) : mon argument repose sur la forme de la courbe et sur cette proportionnalité.

**Part du réseau.** L'écart entre latence client et temps serveur est {{NETWORK}}. C'est un coût fixe, indépendant de la taille des données.

**Entités lues et prix.** Je compte une lecture pour l'entité `User`, plus les posts renvoyés : au plus 20 tant que le `IN` fonctionne, et dans la boucle de repli jusqu'à 20 par auteur, soit 20 × (F+1) avant le tri. C'est une hypothèse de comptage, à comparer à la facture. U et P n'entrent pas dans ce nombre tant que chaque auteur a au moins 20 posts.

{{COST_TABLE}}

### Partie 2 : combien de timelines par seconde ?

**Ce que j'attendais.** Le serveur est lancé par `gunicorn -b :$PORT main:app`, sans option : un seul worker synchrone par instance. Une instance ne traite donc qu'une requête à la fois, et sa capacité devrait valoir environ 1 / temps serveur, soit {{PRED_CAPACITY}} requêtes par seconde avec les {{BASE_SERVER_MS}} ms du jeu de référence. Avec N instances, le débit maximal devrait croître à peu près comme N, et la latence devrait s'envoler au-delà de la saturation puisque les requêtes s'accumulent dans la file.

**Comment j'ai mesuré.** `fixed1`, `fixed2`, `fixed4`, jeu `base` (U=1000, P=20, F=20), concurrence C ∈ {1, 2, 4, 8, 16, 32, 64}, 60 s par point après 20 s d'échauffement, une version à la fois.

![fig2a](figures/fig2a.png)

*Fig. 2a. Débit en fonction de C, une courbe par N. Jeu base (U=1000, P=20, F=20). Données : `figures/fig2a.csv`.*

![fig2b](figures/fig2b.png)

*Fig. 2b. Latence médiane mesurée et prédiction de la loi de Little (C / débit). Jeu base. Données : `figures/fig2b.csv`.*

{{P2_RESULTS}}

### Partie 3 : lever un goulot

**Goulot visé.** Le worker unique et synchrone de gunicorn : une instance ne sert qu'une requête à la fois (partie 2).

**Correction.** Lancer gunicorn avec `--workers 1 --threads 8`, déployé dans les versions `threadsN` par `deploy_threads.sh`, puis mesuré avec le protocole exact de la partie 2 (`bench/run_part3.sh`).

**Ce que j'attendais.** Une timeline passe l'essentiel de son temps à attendre Datastore. Avec 8 threads, l'instance peut avancer sur d'autres requêtes pendant ces attentes, donc sa capacité devrait augmenter nettement. Le gain restera plafonné par le processeur de l'instance et par le verrou global de l'interpréteur Python, qui empêche deux threads d'exécuter du Python au même instant.

![fig3](figures/fig3.png)

*Fig. 3. Débit avant (workers synchrones) et après (8 threads) en fonction de C et N. Jeu base (U=1000, P=20, F=20). Données : `figures/fig3.csv`.*

{{P3_RESULTS}}

## 3. Tableau des verdicts

| Dimension | Passe à l'échelle ? | Jusqu'où ? | Pourquoi (mécanisme) | Preuve |
|---|---|---|---|---|
| Utilisateurs (U) | Oui | Jusqu'à 10 000 (testé) | La requête passe par un index sur les auteurs suivis : le nombre total d'utilisateurs n'entre pas en jeu | Fig. 1a |
| Posts par utilisateur (P) | Oui | Jusqu'à 1 000 par utilisateur (testé) | L'index `(author, created desc)` avec `limit` ne parcourt que quelques posts par auteur | Fig. 1a |
| Followees (F) | Non, au-delà de F={{F_BREAK_FROM}} | Rupture entre F={{F_BREAK_FROM}} et F={{F_BREAK_TO}} (×{{F_BREAK_RATIO}}) | Passé la limite du `IN`, repli sur une requête séquentielle par auteur (~{{PER_AUTHOR_MS}} ms chacune) | Fig. 1b |
{{VERDICT_N_ROW}}

## 4. Validité

1. **Instances qui ont réellement servi.** {{VALID_INSTANCES}}
2. **Indépendance des runs, effet de l'ordre.** Les runs d'une même partie sont enchaînés dans l'ordre des scripts, sur les mêmes instances, avec un échauffement avant chaque série et 5 s de pause entre deux valeurs de C en partie 2. Ils ne sont donc pas totalement indépendants : un cache ou un démarrage à chaud a pu profiter aux runs suivants. Je n'ai pas refait une passe dans l'ordre inverse pour le mesurer ; la stabilité des médianes pour U, P et F petit laisse penser que l'effet est faible.
3. **Part du réseau.** {{NETWORK}} (partie 1).
4. **Échecs et codes HTTP.** {{VALID_FAILS}}
5. **Chemin de code réellement exercé.** Deux réserves. Avec `-u 1`, le Locust fourni ne sollicite qu'un seul utilisateur (`<préfixe>_u00000`) : les médianes de la partie 1 décrivent donc un seul compte, pas un échantillon. Et la courbe en F recouvre deux chemins de code (`IN` unique, puis boucle séquentielle) ; c'est la rupture de la courbe qui me l'a fait découvrir, je ne l'ai pas vérifié directement.
6. **Coût de la campagne.** Voir la section 5.

