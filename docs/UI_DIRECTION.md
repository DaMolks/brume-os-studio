# Direction UI approuvée — Brume OS Studio

**Statut : approuvée par l’utilisateur le 26 décembre 2026.** Cette direction remplace les anciennes propositions de pixel art et de navigation. Les maquettes SVG correspondantes sont dans [`../mockups/gpt-6-3/`](../mockups/gpt-6-3/).

## Principes non négociables

- Thème sombre imposé; interface desktop moderne, flat, sobre et lisible.
- Interface livrée sous forme d’un logiciel Windows natif WPF; pas de page web, navigateur ou WebView2 comme coque produit.
- Pas de barre applicative conventionnelle en haut ni de barre latérale persistante.
- Dock inférieur limité à **Accueil**, **Projet** et **Paramètres**. Aucun bouton **Cadrage** dans le dock.
- Le cadrage s’ouvre depuis le projet concerné, par une action contextuelle telle que « Commencer/Reprendre le cadrage ».
- La scène de bureau en 3D est centrale et décorative, uniquement dans les écrans appartenant à un projet, y compris le cadrage. Jamais sur l’accueil ou les paramètres.
- Le bureau représente quatre espaces : coordination, postes des agents, salle serveur/VM, salle de pause.
- La scène ne prétend pas montrer une activité réelle. Ne placer ou animer un agent comme actif que si un état confirmé existe; tant que l’orchestrateur ne fournit pas cet état, l’illustration reste d’ambiance.
- Les maquettes et exemples ne constituent pas des états de production ni des preuves de compatibilité.

## Écrans

### Accueil

Présente les projets locaux, leur reprise et la création d’un projet. Aucune scène 3D de bureau. Une illustration décorative non-3D peut être utilisée sans représenter une activité opérationnelle.

### Projet

Présente le projet sélectionné et la scène de bureau comme élément visuel principal. Donne accès au cadrage, aux exigences et aux décisions par des actions liées au projet. La scène n’est pas un tableau de bord opérationnel.

### Cadrage

Le cadrage commence après la création du projet et progresse en huit étapes standardisées :

1. Vision et intention
2. Utilisateurs et usages
3. Parcours et expérience
4. Fonctions et contenu
5. Cible technique et compatibilité
6. Contraintes, sécurité et non-objectifs
7. Critères d’acceptation et tests
8. Synthèse et validation

Une étape principale à la fois, saisie libre, relances utiles, progression, retour et reprise du brouillon après fermeture. Les réponses peuvent être classées comme décision, proposition, hypothèse ou question ouverte. La validation est distincte de l’enregistrement du brouillon; chaque exigence obligatoire doit alors avoir un critère d’acceptation vérifiable.

### Paramètres

Écran sans scène 3D. Regroupe les réglages disponibles; les intégrations absentes (providers, routage de modèles, VMs) sont explicitement indiquées comme non intégrées et ne présentent pas de faux état de connexion ou de quota.

## Navigation, accessibilité et vérité de l’état

- Les actions essentielles ont un chemin visible; le cadrage n’est pas caché dans un menu contextuel exclusif.
- Navigation clavier, focus visible, libellés accessibles, contraste suffisant et respect de la réduction des animations.
- Ne pas utiliser une animation, une couleur ou une illustration comme unique signal d’état.
- Ne jamais afficher comme réels un provider, un agent, un worker, un quota, un build ou un test qui n’a pas été vérifié.

## État de réalisation

Le shell Windows natif WPF (.NET 10) est en cours : il affiche Accueil, Projet, Paramètres, les projets persistants et le cadrage en huit étapes; le backend Python n’est appelé qu’en local pour l’API/SQLite. L’ancienne UI HTML est un prototype non utilisé par l’application. La persistance est couverte par tests et le build WPF est vérifié. Projet et Cadrage utilisent la vue isométrique statique de la maquette approuvée, pas un moteur 3D temps réel. Ce slice ne constitue pas encore le V0 complet : providers, agents, orchestration, VMs, construction Arch, essais graphiques et livraison restent à réaliser.

## Réalisation Windows

La fenêtre cible la zone de travail du moniteur du pointeur, à 80 % sur chaque axe, en pixels physiques (PerMonitorV2). L’atelier passe sous le contenu en largeur réduite. Le dock reste accessible pendant le défilement. Les trois PNG embarqués proviennent des calques de `01-accueil.svg` (lac et marque) et `02-projet.svg` (atelier) du dépôt. Les textes et les commandes restent natifs. Le réglage de taille de texte est propre à l’utilisateur Windows.

Après compilation avec `dotnet build desktop/BrumeOSStudio.Desktop -c Recette`, `python tests/recette_windows.py` (Windows, Pillow et pywin32) lance le client sur un stockage temporaire isolé, contrôle les dimensions, crée un projet de recette, rouvre le brouillon et vérifie la validation en base. Les captures sous `artifacts/recette` doivent être inspectées séparément. Pour les essais multi-écrans, relancer depuis chaque moniteur avec des DPI différents et une barre des tâches décalée.