# Plan de réalisation et gates

Ce plan donne un ordre de travail. Il ne verrouille pas de stack avant l’inspection des capacités réelles et un essai technique court.

## État actuel

- Fondation du dépôt et première tranche persistante déjà poussées sur `main`.
- Branche de travail `feat/win-native-desktop-shell` : shell d’application Windows native WPF (.NET 10), création/reprise de projets et cadrage persistant en huit étapes; le backend Python sert uniquement d’API locale.
- Le build WPF passe avec 0 avertissement et 0 erreur; les 23 tests Python passent. La fenêtre native a été lancée sur Windows et un projet existant a été ouvert pour vérifier la vue Projet et son action de cadrage; le parcours complet n’a pas encore été exercé de bout en bout.
- Dock limité à Accueil, Projet et Paramètres; aucun bouton Cadrage dans le dock. L’illustration 2D affichée en vue Projet est un placeholder décoratif; la scène 3D prévue n’est pas encore réalisée.
- L’ancienne UI HTML est conservée comme prototype historique, pas comme interface du logiciel.
- Providers/modèles connectés, workers, orchestration, VMs, builds Arch, essais graphiques et livraison ISO ne sont pas implémentés; ce n’est pas encore le V0 complet.

## 0. Fondation — terminée

- Dépôt privé du harness créé et synchronisé avec GitHub.
- Vision, exigences V0, architecture ouverte et règles de contribution consignées.
- Garder chaque décision traçable et ne pas commiter de secrets.

## 1. Découverte technique courte

- Inspecter Hermes, ses providers réellement disponibles, ses modes d’autorisation et de persistance.
- Comparer brièvement les candidats d’interface/orchestration et choisir le minimum qui satisfait le parcours.
- Définir les frontières d’accès Windows, dépôt, réseau, VM et secrets.
- Valider un mini-parcours local : créer un projet OS, formuler une exigence obligatoire, sauvegarder et reprendre son état.

## 2. Premier parcours fonctionnel

- Interface sombre desktop, sans barre supérieure ou latérale, avec un dock à trois destinations et un cadrage guidé contextuel au projet.
- Saisie et priorisation des exigences, critères d’acceptation, distinction décisions/propositions/inconnues.
- Persistance et vue visuelle des tâches, dépendances, preuves et blocages.
- Configuration par rôle des providers/modèles et de la chaîne de secours, sans inventer l’état de quota.

## 3. Exécution du projet OS

- Créer un dépôt isolé par projet OS et rattacher son plan durable.
- Implémenter orchestration persistante, routage par tags et vérification distincte.
- Ajouter les adaptateurs de construction/test Arch et les deux environnements VM.
- Prouver l’essai du bureau avec clavier/souris, captures, étapes et résultats.

## 4. Gate de candidate V0

Pour chaque exigence obligatoire, fournir le critère, le résultat, la preuve et l’état. Le gate échoue si une exigence obligatoire manque, échoue ou n’a pas de preuve requise.

La candidate doit être testée par l’utilisateur dans sa VM. L’agent ne fusionne ni ne publie la release sans son accord explicite. Les exigences souhaitées ou facultatives ne bloquent pas le gate, mais leur statut est visible.

## Critères de qualité de chaque tranche

- Test ciblé écrit avant le code de production, échec observé, correction minimale et réussite vérifiée.
- Exécution des tests pertinents et du build de la tranche.
- Contrôle visuel manuel de l’interface et vérification clavier/mobile lorsqu’applicable.
- Résultats réels et limites consignés; pas de compatibilité déclarée au-delà de ce qui a été testé.

## Règles GitHub

- Le dépôt du harness héberge son code et ses documents; chaque OS créé aura son dépôt propre.
- Les commits servent les jalons durables; le statut opérationnel détaillé demeure dans le registre du harness.
- Les ISOs sont des artefacts de release, jamais des fichiers ajoutés à l’historique Git.
