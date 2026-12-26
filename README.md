# Brume OS Studio

Atelier local desktop de création, de construction et de validation de systèmes Linux, avec une interface sombre, moderne et flat; le cadrage progresse en étapes persistantes et la scène de bureau 3D reste dans les projets.

## Intention

Le premier parcours vise la création d’un OS de bureau basé sur Arch. Le harness doit aider à cadrer le projet, transformer les exigences en tâches vérifiables, construire et tester en VM, puis préparer une candidate que l’utilisateur valide avant toute publication.

## Principes fixés

- Thème sombre obligatoire; interface desktop flat moderne, sans barre conventionnelle en haut ou sur le côté.
- Dock inférieur limité à Accueil, Projet et Paramètres; le cadrage s’ouvre depuis le projet.
- Cadrage en huit étapes standardisées, réponses libres classées décision/proposition/hypothèse/question, brouillon sauvegardé et repris.
- La scène de bureau 3D est centrale et décorative dans les projets seulement; aucun état d’agent n’est simulé.
- Le cadrage classe chaque besoin comme obligatoire, souhaité ou facultatif. Chaque besoin obligatoire reçoit un critère d’acceptation vérifiable.
- Les agents spécialisés sont routés par compétences; un vérificateur indépendant contrôle leurs résultats quand cette capacité sera implémentée.
- L’agent dispose d’une VM de test dédiée; l’utilisateur dispose d’une VM distincte pour essayer la candidate.
- Tous les critères obligatoires doivent réussir avant la sortie V0. Les tests graphiques interactifs doivent être accompagnés de preuves.
- Les fournisseurs et modèles disponibles sont configurables dans l’interface par rôle, avec une chaîne de secours par agent.
- Une candidate n’est publiée qu’après validation explicite de l’utilisateur.

## État

Le premier incrément du logiciel Windows natif est en développement : shell WPF (.NET 10), création/reprise de projets et cadrage persistant en huit étapes, avec API Python locale interne et SQLite sous `%LOCALAPPDATA%`. Le dock natif contient uniquement Accueil, Projet et Paramètres; aucun navigateur ni WebView2 n’est utilisé. Projet et Cadrage utilisent la vue isométrique statique de la maquette approuvée, pas un moteur 3D temps réel. Les providers connectés, workers, orchestration, VMs, builds Arch, essais graphiques et livraison restent à implémenter : ce n’est pas encore le V0 complet.

## Démarrage local de la tranche actuelle

Prérequis : .NET 10 SDK et Python 3 accessibles dans le `PATH`. Depuis le dossier du dépôt :

```bash
dotnet run --project desktop/BrumeOSStudio.Desktop/BrumeOSStudio.Desktop.csproj
```

L’application ouvre une fenêtre WPF et démarre son backend Python local sur `127.0.0.1:8765` s’il n’est pas déjà actif. Les données restent sous `%LOCALAPPDATA%`, hors du dépôt. L’ancienne page HTML est conservée comme prototype historique; elle n’est pas l’interface du produit desktop.

Pour exécuter les tests Python et construire l’application native :

```bash
python -m unittest discover -s tests -v
dotnet build desktop/BrumeOSStudio.Desktop/BrumeOSStudio.Desktop.csproj -v:minimal
```

## Documents

- [`docs/PRODUCT.md`](docs/PRODUCT.md) — vision, périmètre et exigences V0
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — principes, composants envisagés et décisions ouvertes
- [`docs/DELIVERY.md`](docs/DELIVERY.md) — ordre de réalisation et critères de validation
- [`docs/UI_DIRECTION.md`](docs/UI_DIRECTION.md) — direction UI approuvée et parcours de cadrage
- [`docs/UI_REDESIGN_PROPOSAL.md`](docs/UI_REDESIGN_PROPOSAL.md) — proposition antérieure archivée
- [`AGENTS.md`](AGENTS.md) — règles de travail pour les agents et contributeurs