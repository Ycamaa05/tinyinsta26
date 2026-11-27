# TinyInsta passe-t-elle à l'échelle ? Benchmark 2026

Rapport individuel, projet Données massives et Cloud.

Pour régénérer tous les CSV et toutes les figures à partir des journaux bruts de `raw/` : `pip install -r bench/requirements.txt pandas matplotlib && python bench/analyze.py`

## 1. Montage

- Projet GCP : `oussama-tp1`. Région App Engine : À COMPLÉTER.
- Application : version par défaut déployée avec `app.yaml` (autoscaling, au plus 10 instances).
- Versions de mesure : `fixed1`, `fixed2`, `fixed4` (manual scaling, 1, 2 et 4 instances) pour les parties 1 et 2 ; `threadsN` (même configuration, gunicorn avec 8 threads) pour la partie 3. Classe d'instance : B1.
- Dates : mesures réalisées le 27/11/2026.
- Client de charge : Locust lancé depuis Cloud Shell (Cloud Shell). Les 5 premières secondes de chaque run sont écartées de l'analyse (`TRIM_S` dans `bench/analyze.py`), après un échauffement dédié.
- Jeux de données : générés avec `bench/seed_exact.py` (base, u100, u10000, p10, p100, p1000, f05 à f100).
- Scripts : `bench/run_part1.sh`, `bench/run_part2.sh`, `bench/run_part3.sh` (orchestration des mesures), `deploy_threads.sh` (déploiement de la correction), `bench/analyze.py` (figures et CSV). Journaux bruts dans `raw/`.

## 2. Résultats

### Partie 1 : coût d'une requête

**Hypothèse.** En lisant `get_timeline`, je m'attendais à ceci. La requête est un `IN` sur les F+1 auteurs (les followees et l'utilisateur lui-même), triée par date décroissante avec une limite de 20, et un index `(author, created desc)` existe. Le temps ne devrait donc dépendre ni de U (le nombre total d'utilisateurs n'intervient pas dans une requête par auteur) ni de P (l'index évite de parcourir tous les posts d'un auteur pour n'en garder que 20). Pour F, je m'attendais à une croissance modérée, puisque Datastore éclate le `IN` en sous-requêtes qu'il fusionne. Je n'avais pas prévu que le `try/except` du code pouvait changer de chemin d'exécution.

**Protocole.** Version `fixed1`, un seul utilisateur Locust (`-u 1`), 60 s par jeu de données, après un échauffement de 15 s.

![fig1a](figures/fig1a.png)

*Fig. 1a. Temps serveur médian selon U (avec P=20, F=20) et selon P (avec U=100, F=20). Version `fixed1`, `-u 1`. Données : `figures/fig1a.csv`.*

![fig1b](figures/fig1b.png)

*Fig. 1b. Temps serveur et latence client médians selon F (U=120, P=20). Version `fixed1`, `-u 1`. Données : `figures/fig1b.csv`.*

Facteurs U et P :

| Jeu de données | Temps serveur médian (ms) | Latence client médiane (ms) | Requêtes réussies | Instances |
|---|---|---|---|---|
| U=100 (P=20, F=20) | 27.7 | 42.2 | 1120 | 1 |
| U=1000 (P=20, F=20), référence | 27.6 | 41.6 | 1121 | 1 |
| U=10000 (P=20, F=20) | 28.8 | 43.6 | 1135 | 1 |
| P=10 (U=100, F=20) | 25.4 | 39.2 | 1215 | 1 |
| P=100 (U=100, F=20) | 25.6 | 39.7 | 1226 | 1 |
| P=1000 (U=100, F=20) | 26.3 | 40.0 | 1216 | 1 |

Facteur F (extrait ; les 20 valeurs sont dans `figures/fig1b.csv`) :

| F (followees) | Temps serveur médian (ms) | Latence client médiane (ms) | Requêtes réussies | Instances |
|---|---|---|---|---|
| 5 | 23.8 | 37.7 | 1243 | 1 |
| 25 | 28.4 | 42.0 | 1180 | 1 |
| 30 | 541.0 | 555.7 | 94 | 1 |
| 50 | 958.2 | 978.2 | 53 | 1 |
| 100 | 1744.6 | 1759.3 | 28 | 1 |

**Résultats.** U et P ne changent presque rien : multiplier le nombre d'utilisateurs par 100 ou le nombre de posts par 100 laisse le temps serveur entre 25.4 et 28.8 ms. C'est conforme à mon hypothèse.

Pour F, l'hypothèse n'est confirmée qu'en partie. Le temps augmente très peu tant que F est petit, puis il est multiplié par 19 entre F=25 et F=30, et croît ensuite linéairement. Ce qui m'avait échappé : le code ne reste pas sur la même requête. Au-delà d'un certain nombre d'auteurs, le `IN` unique échoue (probablement à cause d'une limite sur le nombre de valeurs d'un `IN` dans Firestore ; je n'ai pas vérifié la valeur exacte dans la documentation). Les deux `except` des lignes 57 et 65 de `main.py` avalent l'erreur sans rien signaler, et le code se rabat sur la boucle des lignes 66 à 71 : une requête séquentielle par auteur, puis un tri côté serveur. Les mesures sont cohérentes avec ce scénario : à partir de la rupture, le temps serveur vaut environ 18 ms par auteur, quel que soit F, ce qui est la signature d'une boucle séquentielle. Je n'ai pas de preuve directe du changement de chemin (un log, par exemple), seulement cette rupture de courbe et cette proportionnalité.

**Part du réseau.** La différence entre la latence client médiane et le temps serveur médian est d'environ 15 ms (de 12 à 23 ms selon les jeux), en médiane sur les 26 runs de la partie 1. Le réseau et le passage par le frontend de la plateforme représentent donc un coût fixe de cet ordre, qui ne dépend pas de la taille des données.

**Entités lues et coût.** Je compte 1 lecture pour l'entité `User`, plus les posts renvoyés par la requête : au plus 20 tant que le `IN` fonctionne, et dans la boucle de repli jusqu'à 20 posts par auteur, soit jusqu'à 20 × (F+1) entités avant le tri. Ce comptage est une hypothèse à confronter à la facture. U et P n'interviennent pas dans ce nombre (tant que chaque auteur a au moins 20 posts).

| Cas | Entités lues par timeline (hypothèse) | Coût de 1 million de timelines |
|---|---|---|
| Référence (F=20, F ≤ 25 : `IN` unique) | 21 | [À COMPLÉTER] (prix par 100 000 lectures) |
| F=25 (`IN` unique) | 21 | [À COMPLÉTER] (prix par 100 000 lectures) |
| F=30 (boucle séquentielle) | 621 | [À COMPLÉTER] (prix par 100 000 lectures) |
| F=100 (boucle séquentielle) | 2021 | [À COMPLÉTER] (prix par 100 000 lectures) |

Le prix par lecture est à reporter depuis la grille tarifaire officielle de Datastore.

### Partie 2 : capacité

**Hypothèse.** L'application est lancée par `gunicorn -b :$PORT main:app`, sans option : un seul worker synchrone par instance. Une instance ne devrait donc traiter qu'une requête à la fois, et sa capacité maximale devrait valoir environ 1 / temps serveur, soit 36 requêtes par seconde avec le temps serveur de référence de 27.6 ms. Le débit maximal devrait croître à peu près linéairement avec le nombre d'instances, et la latence médiane devrait exploser au-delà de la saturation, puisque les requêtes font la queue.

**Protocole.** Versions `fixed1`, `fixed2`, `fixed4`, jeu `base` (U=1000, P=20, F=20), concurrence C ∈ {1, 2, 4, 8, 16, 32, 64}, 60 s par point, après un échauffement de 20 s ; une version à la fois.

![fig2a](figures/fig2a.png)

*Fig. 2a. Débit selon la concurrence C, une courbe par N. Jeu base, U=1000, P=20, F=20. Données : `figures/fig2a.csv`.*

![fig2b](figures/fig2b.png)

*Fig. 2b. Latence médiane mesurée et prédiction de la loi de Little (C / débit), jeu base. Données : `figures/fig2b.csv`.*

La partie 2 n'a pas été mesurée à ce jour : [À COMPLÉTER]

### Partie 3 : correction

**Goulot choisi.** La concurrence par instance : un seul worker synchrone traite une requête à la fois (voir partie 2).

**Modification.** `gunicorn -b :$PORT --workers 1 --threads 8 main:app`, déployée dans les versions `threadsN` avec `deploy_threads.sh`, puis mesurée avec exactement le même protocole que la partie 2 (`bench/run_part3.sh`).

**Hypothèse.** Une requête de timeline passe l'essentiel de son temps à attendre Datastore (entrées-sorties). Avec 8 threads, une instance peut faire avancer plusieurs requêtes pendant ces attentes, donc la capacité par instance devrait augmenter nettement. Le gain devrait cependant rester borné par le processeur de l'instance et par le verrou global de l'interpréteur Python, qui empêche deux threads d'exécuter du code Python en même temps.

![fig3](figures/fig3.png)

*Fig. 3. Débit avant (workers synchrones) et après (8 threads) selon C et N. Jeu base, U=1000, P=20, F=20. Données : `figures/fig3.csv`.*

La partie 3 n'a pas été mesurée à ce jour : [À COMPLÉTER]

## 3. Tableau des verdicts

| Dimension | Passe à l'échelle ? | Jusqu'où ? | Pourquoi (mécanisme) | Preuve |
|---|---|---|---|---|
| Utilisateurs (U) | Oui | Jusqu'à 10 000 (testé) | La requête est un accès par index sur les auteurs suivis ; le nombre total d'utilisateurs n'intervient pas | Fig. 1a |
| Posts par utilisateur (P) | Oui | Jusqu'à 1 000 par utilisateur (testé) | L'index `(author, created desc)` avec `limit` n'examine qu'une poignée de posts par auteur | Fig. 1a |
| Followees (F) | Non, au-delà de F=25 | Rupture entre F=25 et F=30 (×19) | Au-delà de la limite du `IN`, repli sur une requête séquentielle par auteur (~18 ms chacune) | Fig. 1b |
| Instances (N) | [À COMPLÉTER] | | | Fig. 2a |

## 4. Validité

1. **Instances ayant réellement servi les mesures.** Partie 1 : 1 instance pour les 26 jeux (`fixed1`). Parties 2 et 3 : [À COMPLÉTER]
2. **Indépendance des runs et ordre.** Les runs de chaque partie sont enchaînés dans l'ordre des scripts `run_part*.sh`, sur les mêmes instances, avec un échauffement avant chaque série (et 5 s de pause entre deux valeurs de C pour la partie 2). Les runs ne sont donc pas strictement indépendants : un effet de cache ou de démarrage à chaud sur une instance a pu bénéficier aux runs suivants. Je n'ai pas fait de seconde passe dans l'ordre inverse pour le mesurer ; la stabilité des médianes pour U, P et F petit suggère que l'effet est faible.
3. **Part du réseau.** d'environ 15 ms (de 12 à 23 ms selon les jeux), en médiane sur les 26 runs de la partie 1 (partie 1).
4. **Échecs et codes HTTP.** Partie 1 : 0 échec(s) sur 13953 requêtes ; codes observés : 200 : 13953. Je compte comme un échec toute réponse dont le statut n'est pas 200 et toute exception côté client (statut 0 dans le CSV, par exemple une erreur de résolution DNS). Les échecs restent dans les CSV bruts ; l'analyse ne retient pour le débit et les médianes que les réponses 200.
5. **Chemin de code réellement exercé.** Deux limites. D'abord, avec `-u 1`, le Locust fourni n'interroge qu'un seul utilisateur (`<préfixe>_u00000`) : les médianes de la partie 1 portent donc sur un seul compte et non sur un échantillon. Ensuite, la courbe en F correspond à deux chemins de code différents (`IN` unique, puis boucle séquentielle) ; c'est la rupture de la courbe qui me l'a révélé, et non une vérification directe.
6. **Coût de la campagne.** Voir la section 5.

