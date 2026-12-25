# Brume OS Studio

Atelier local de création, de construction et de validation de systèmes Linux, avec une interface pixel art et une orchestration par agents spécialisés.

## Intention

Le premier parcours vise la création d’un OS de bureau basé sur Arch. Le harness doit aider à cadrer le projet, transformer les exigences en tâches vérifiables, construire et tester en VM, puis préparer une candidate que l’utilisateur valide avant toute publication.

## Principes fixés

- L’interface pixel art est centrale et obligatoire; elle représente une équipe de développement animée, pas un sprite décoratif isolé.
- Le cadrage classe chaque besoin comme obligatoire, souhaité ou facultatif. Chaque besoin obligatoire reçoit un critère d’acceptation vérifiable.
- Les agents spécialisés sont routés par compétences; un vérificateur indépendant contrôle leurs résultats.
- L’agent dispose d’une VM de test dédiée; l’utilisateur dispose d’une VM distincte pour essayer la candidate.
- Tous les critères obligatoires doivent réussir avant la sortie V0. Les tests graphiques interactifs doivent être accompagnés de preuves.
- Les fournisseurs et modèles disponibles sont configurables dans l’interface par rôle, avec une chaîne de secours par agent.
- Une candidate n’est publiée qu’après validation explicite de l’utilisateur.

## État

Dépôt privé créé. Le premier vertical slice est en cours : cadrage local d’un projet OS, exigences priorisées et critères obligatoires, stockage SQLite et interface pixel art. La stack d’orchestration et les capacités Hermes restent à vérifier avant de figer l’architecture.

## Démarrage local de la tranche actuelle

Depuis le dossier du dépôt :

```bash
python -m src.server
```

Puis ouvrir `http://127.0.0.1:8765`. Les données sont sauvegardées dans `BrumeOSStudio/state.sqlite3` sous `%LOCALAPPDATA%`, hors du dépôt. Pour exécuter les tests :

```bash
python -m unittest discover -s tests -v
```

## Documents

- [`docs/PRODUCT.md`](docs/PRODUCT.md) — vision, périmètre et exigences V0
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — principes, composants envisagés et décisions ouvertes
- [`docs/DELIVERY.md`](docs/DELIVERY.md) — ordre de réalisation et critères de validation
- [`docs/UI_REDESIGN_PROPOSAL.md`](docs/UI_REDESIGN_PROPOSAL.md) — cahier des charges UI proposé, à valider avant redesign
- [`AGENTS.md`](AGENTS.md) — règles de travail pour les agents et contributeurs
