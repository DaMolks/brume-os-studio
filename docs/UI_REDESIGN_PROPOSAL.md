# Cahier des charges UI — proposition de redesign

**Archive : proposition antérieure, remplacée par la direction UI approuvée le 26 décembre 2026 dans `docs/UI_DIRECTION.md`.** Les recommandations ci-dessous sont historiques; en cas de contradiction, la direction approuvée et `docs/PRODUCT.md` font foi. Le pixel art, la barre latérale et les propositions de palette précédentes ne sont plus la direction actuelle.

## Décisions utilisateur intégrées

- L’interface actuelle est jugée insuffisante en qualité et en fonctionnalité.
- Le pixel art est central et doit représenter une équipe de développement animée — pas un personnage isolé ni une illustration statique.
- L’interface doit rendre le travail long, les exigences, les tâches, les agents, les blocages, les essais et les preuves faciles à comprendre.
- Une activité montrée comme réelle doit provenir d’un état confirmé; ne pas fabriquer de progression, d’agent, de quota ou de résultat.
- Desktop et mobile, avec une accessibilité qui ne dépend pas des animations ni des couleurs seules.

## Skills à appliquer

Déjà disponibles dans le profil Hermes :

- `claude-design` — composition d’écran, qualité visuelle, diagnostic anti-interface générique.
- `navigation-ux` — navigation par tâches, hiérarchie et adaptations mobiles.
- `design-md` — tokens et vérification de contraste lorsque la direction visuelle sera choisie.
- `p5js` — animation et rendu canvas; ses principes peuvent être adaptés en JavaScript natif, sans imposer p5.js.
- `dogfood` — essais exploratoires des parcours, états et tailles d’écran.
- `popular-web-designs` — repères de systèmes existants; en tirer des principes sans cloner une marque.
- `creative-ideation` — exploration d’une métaphore visuelle originale.

Une recherche du catalogue Hermes sur pixel art, animation et design d’interface n’a retourné aucun skill supplémentaire. Aucun skill supplémentaire n’a été installé.

## Diagnostic de l’écran actuel

Le prototype est une page d’accueil d’atelier, pas encore un espace de pilotage : la scène est statique, ne montre qu’un personnage sans rôle identifiable et n’est liée à aucun travail. Le formulaire de cadrage est unique plutôt que guidé; la navigation ne mène qu’à Atelier/Projets; un projet ne peut ni être repris ni modifié depuis un espace de travail. Les panneaux et textes ont une hiérarchie trop uniforme. Il manque le suivi des tâches, décisions, dépendances, agents, essais et preuves.

Le redesign doit donc repartir des tâches de l’utilisateur, plutôt que décorer ou recolorer la disposition actuelle.

## Direction d’expérience recommandée

### Navigation et écrans

Cinq destinations centrées sur le projet actif :

1. **Atelier** — projet, phase, prochaine action, décisions en attente, blocages, exigences et activité récente réelle.
2. **Cadrage** — parcours progressif pour mission, utilisateurs, cible, options, exigences, priorités et critères; brouillon enregistrable; synthèse soumise à validation.
3. **Chantier** — tâches par exigence et par statut, dépendances, affectations, essais, corrections et historique.
4. **Tests & livraison** — VM de l’agent et VM utilisateur distinguées, scénarios, résultats, preuves, conformité obligatoire, candidate et accord utilisateur.
5. **Équipe & réglages** — compétences, providers disponibles, modèles principaux/secours, disponibilité réelle ou inconnue, permissions et historique de routage.

Bureau : barre latérale persistante avec sélecteur de projet et destinations de premier niveau. Mobile : navigation inférieure compacte ou menu accessible; les détails s’ouvrent en pleine page et les tableaux se transforment en listes filtrables. Les actions majeures restent visibles sans dépendre d’un survol.

### Écran Atelier

Répondre au premier regard à : **quel projet, dans quelle phase, qui travaille sur quoi, et quelle est la prochaine action ?**

- Sans projet : scène d’équipe au repos et une action principale « Créer mon OS ».
- Avec projet : nom/phase, action suivante, blocages et décisions attendues d’abord; équipe animée ensuite; progrès des exigences et activité récente en dessous.
- Afficher les capacités absentes « non intégrées », pas « en attente » ou « réussies ».
- Ne pas afficher de compteur ou de graphique de démonstration comme donnée réelle.

## Équipe pixel art animée

### Concept proposé

Un studio original en coupe légèrement en perspective, installé dans une brume forestière. Les postes de travail forment un même atelier; chaque personnage a une silhouette, un accessoire et un poste distincts. La scène doit rester un lieu de travail lisible, pas un écran de jeu qui masque les commandes.

Rôles proposés, à confirmer :

- **Orchestration** — tableau de planification et transmission de dossiers.
- **Développement** — poste de code et documentation.
- **Vérification** — poste de comparaison, annotations et demandes de correction.
- **Test VM** — écran du bureau Linux, clavier et souris.

Cette représentation illustre les fonctions du produit; elle ne prétend pas qu’un worker est connecté.

### Animation et vérité de l’état

- Repos : clignement, changement de posture et ambiance légère; aucun geste ne suggère un travail actif.
- Activité réelle : animation propre au rôle seulement après confirmation d’une exécution dans le registre.
- Blocage : arrêt du geste métier et indication du blocage accessible dans l’interface.
- Vérification : scène de comparaison, sans symbole de réussite avant résultat confirmé.
- Fin d’une tâche : geste ponctuel déclenché par un événement confirmé.
- Connexion perdue/état périmé : arrêter les animations opérationnelles et afficher « activité non vérifiable ».
- Distinguer visuellement l’ambiance (brume, pluie, vapeur) des animations porteuses d’un état.
- Commande « Réduire/Suspendre les animations » et respect de `prefers-reduced-motion`.

Composition technique proposée : grille native 480 × 216, nearest-neighbor, personnages de 28–36 px, caméra et échelle cohérentes. Animation en poses pixel-art à 6–10 images/s; boucles d’ambiance lentes et désynchronisées. Aucun texte fonctionnel ne doit être incrusté dans la scène. Toutes les informations/action accessibles aussi en contrôles HTML ordinaires.

### Palette proposée, non validée

GPT‑6.3‑Astra a proposé une base bleu pétrole/ardoise, ivoire et menthe, avec ambre pour l’attention et corail pour les blocages. Cette proposition s’éloigne partiellement du cap forêt/bois déjà évoqué pour Brume; elle n’est donc pas adoptée. Une palette finale devra être validée puis contrôlée pour les contrastes avant implémentation.

## Comportements à concevoir

- Cadrage par étapes avec retour aux étapes antérieures, sauvegarde de brouillon et synthèse à valider.
- Séparation visible des décisions, propositions, hypothèses, questions ouvertes et backlog.
- Une exigence obligatoire sans critère bloque la validation du cadrage, mais ne détruit pas le brouillon.
- Pour chaque exigence, naviguer vers ses tâches, dépendances, responsables, vérificateur, résultats et preuves.
- Distinguer travail terminé et conformité démontrée; le vérificateur peut rouvrir une tâche.
- À la reprise, montrer le dernier état confirmé, les interruptions, les décisions en attente et les preuves disponibles.
- Créer une tâche ne démarre jamais un worker. Avant un lancement soumis à approbation, afficher mission, modèle/provider, secours, accès et limites.
- L’absence de provider n’empêche pas de créer, modifier et reprendre un cadrage.
- Une candidate ne peut être livrée si une exigence obligatoire échoue ou n’a pas les preuves requises; aucune release sans accord utilisateur.

## Critères d’acceptation proposés

1. À 360, 768, 1366 et 1920 px, les parcours principaux restent utilisables sans débordement horizontal ni action inaccessible; cibles tactiles ≥ 44 × 44 px.
2. Sur Atelier, le projet/phase, la prochaine action et tout blocage prioritaire sont visibles sans ouvrir un détail.
3. Quatre rôles proposés sont visuellement distincts par silhouette, poste et accessoire, pas seulement par couleur; animation de repos et animation métier propre à chaque rôle.
4. Tâche créée, active, bloquée, en vérification, terminée et connexion perdue produisent des représentations cohérentes avec les états confirmés; aucune animation métier n’est affichée en état inconnu.
5. Les principaux parcours sont réalisables au clavier; focus, intitulés, erreurs et changements d’état sont annoncés aux technologies d’assistance.
6. Réduction du mouvement ou commande de pause arrête les boucles non essentielles sans perdre d’état fonctionnel.
7. Texte courant ≥ 4,5:1 et éléments graphiques fonctionnels ≥ 3:1; information d’état jamais portée par la seule couleur.
8. Un brouillon avec critère manquant se sauvegarde, mais le cadrage ne peut pas être validé; après fermeture/réouverture, les contenus et priorités persistent.
9. Sans provider, le cadrage reste utilisable et l’indisponibilité des fonctions dépendantes est explicitée; aucune donnée d’agent/quota/résultat fictive.
10. Depuis une exigence obligatoire, retrouver tâche, dépendances, agent, vérificateur et preuves; l’automatisation seule ne satisfait pas le test graphique; un obligatoire en échec bloque la livraison; release exige l’accord utilisateur.

Ces critères sont des cibles de recette, pas des résultats obtenus.

## Premier redesign à réaliser après validation

Un seul vertical slice : Atelier repensé, projet réel sélectionnable, équipe de quatre rôles en animation de repos, création/reprise du cadrage, panneaux d’action suivante et décisions/blocages. Les animations métier restent désactivées tant que l’orchestrateur ne fournit pas un état confirmé. Les providers, workers, pilotage VM et build ISO restent explicitement « non intégrés ».

La palette, la perspective exacte, le choix entre navigation inférieure/menu mobile et le lineup final sont des propositions réversibles; aucun n’est une question bloquante pour produire cette spécification.

## Revue du cahier

Modèle réellement exécuté : `gpt-6.3-astra` via `openai-codex`, réponse complète, non partielle, sans modification de fichiers. Ce document consigne ses recommandations et les distingue des décisions utilisateur.
