# Architecture — décisions et points à vérifier

**Statut :** principes produit actés; architecture logicielle non verrouillée.

## Principes d’architecture

- Fonctionner d’abord sur le PC Windows de l’utilisateur; garder un chemin d’hébergement Linux futur sans construire une plateforme multi-utilisateur prématurée.
- Séparer l’interface, l’orchestration, les adaptateurs d’exécution (outils/VM), le routage modèle et le stockage durable de l’état.
- Persister le plan, les décisions, les dépendances, les tentatives, les résultats et les preuves pour pouvoir reprendre après fermeture ou redémarrage.
- Distinguer l’état de l’orchestrateur du dépôt Git de chaque OS. Versionner dans le dépôt OS ses configs, décisions et livrables durables; conserver l’état d’exécution dans un registre exportable/sauvegardable.
- Produire les ISOs comme artefacts de release, pas comme objets Git suivis.

## Première tranche technique (provisoire)

Le premier incrément V0 utilise HTML/CSS/JavaScript sans dépendance de build, servi par un petit serveur Python standard; projets et brouillons de cadrage sont stockés dans SQLite hors du dépôt. L’interface est desktop-first et reprend la direction sombre validée. Cette coque locale permet de prouver création/reprise et cadrage multi-étapes sur Windows sans ajouter de dépendances. Elle ne verrouille ni l’orchestrateur, ni les adaptateurs VM, ni l’empaquetage natif final.

Alternatives différées : une stack web avec dépendances de build (plus structurée pour une grande interface, mais plus coûteuse à installer maintenant) et un moteur d’orchestration externe (à comparer après l’inventaire réel Hermes/VM).

### API et persistance du premier vertical slice

- `GET /api/health`, `GET/POST /api/projects` et `GET/PUT /api/projects/{id}/framing` sont implémentés localement.
- `projects` conserve l’identité du projet et ses exigences validées; `framing` conserve le brouillon des huit étapes, les réponses typées, l’étape courante, une révision et la date de validation.
- Les mises à jour portent une révision attendue; un conflit renvoie HTTP 409 au lieu d’écraser une modification concurrente.
- La validation du cadrage est distincte de la sauvegarde du brouillon et ne lance aucun agent.
- Cette API n’intègre encore ni providers, ni workers, ni exécution VM, ni build Arch.

## Domaines fonctionnels envisagés

1. **Interface de cadrage et de suivi** — parcours guidé, priorités, critères d’acceptation, board visuel, pixels art, blocages et preuves.
2. **Orchestrateur durable** — graphe de tâches/dépendances, reprise idempotente, tentatives bornées, délégation par tags, interruptions et escalades.
3. **Registre des rôles et modèles** — fournisseurs autorisés, modèle principal et chaîne de secours par agent, disponibilité observée et journal de bascule.
4. **Adaptateurs d’exécution** — dépôt Git, construction Arch, outils système, VM agent, VM utilisateur et capture des preuves.
5. **Vérification et release** — contrôle indépendant des tâches, gate des exigences obligatoires, candidate et accord utilisateur avant fusion/release.

Ce sont des frontières de conception, pas encore des packages ou services imposés.

## Routage des modèles

- Inventorier les fournisseurs réellement pris en charge par l’installation et les connexions configurées; ne pas promettre un fournisseur absent.
- L’utilisateur choisit les modèles pour les rôles spécialisés depuis l’interface, y compris une chaîne de secours.
- Déclencher le secours après un signal fiable du fournisseur (quota/rate limit) ou un seuil de consommation configuré par l’utilisateur.
- Si le quota n’est pas consultable, l’indiquer « inconnu » et attendre une erreur observable ou un seuil utilisateur; ne pas présenter une estimation comme un fait.
- Journaliser le modèle tenté, la cause de bascule et le résultat. Ne pas exposer de secrets.

## Sécurité et autorisations

- Lancer les agents seulement dans un périmètre d’accès explicite. Définir les autorisations de fichiers, réseau, dépôt, VM et secrets avant l’exécution autonome.
- Créer une tâche ne vaut pas autorisation de démarrer un worker. Avant le premier lancement, afficher fournisseur/modèle, mission et accès, puis obtenir l’accord explicite requis par le prompt source.
- Les agents peuvent opérer autonomement dans le mandat validé; tout changement de portée ou critère nécessite un nouvel accord.
- L’agent peut être libre dans sa VM dédiée, qui reste distincte de la VM de recette utilisateur.
- Ne jamais publier une release avant validation explicite de la candidate.

## Décisions actées

- Produit spécialisé de création d’OS Linux; outil distinct de l’idée initiale de studio généraliste.
- Premier parcours : OS de bureau basé sur Arch; serveur à terme.
- PC Windows local d’abord; Intel/AMD généralistes, UEFI et BIOS/Legacy comme cible envisagée; ARM hors cible initiale.
- Direction UI validée : thème sombre, interface flat desktop, pas de barre supérieure/latérale, dock inférieur Accueil/Projet/Paramètres, scène 3D de bureau décorative dans les projets seulement.
- Exigences obligatoires accompagnées de critères vérifiables; aucun gate V0 si l’une échoue.
- Deux VMs distinctes et essai graphique réel de l’agent avec preuves.
- Fournisseurs/modèles configurés par l’utilisateur selon les rôles, avec secours configurable.
- Un dépôt GitHub par projet OS; candidat testé par l’utilisateur avant release.

## À vérifier avant verrouillage technique

- Capacités de l’installation Hermes réellement présentes pour providers, agents/skills, permissions, persistance, reprise et intégrations.
- Options d’orchestration et interface qui satisfont le mieux le flux local Windows, la reprise, l’usage mobile et le coût de maintenance. Temporal + OpenHands reste une piste, pas une décision.
- Mécanisme de contrôle de VM graphique (clavier/souris, snapshots, capture et reprise) et politique d’isolation.
- Constructibilité reproductible de l’ISO Arch et traitement des artefacts trop volumineux pour GitHub Releases.
- Premier scénario de bout en bout et ses seuils de réussite.

Ces vérifications peuvent être conduites pendant le premier vertical slice; elles ne remettent pas en cause les exigences produit déjà actées.
