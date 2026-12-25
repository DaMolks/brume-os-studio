# Règles de travail du dépôt

- Répondre et documenter en français, sauf noms d’API ou termes techniques usuels.
- Lire `docs/PRODUCT.md`, `docs/ARCHITECTURE.md` et `docs/DELIVERY.md` avant de modifier le périmètre.
- Ne pas présenter une proposition technique comme une décision validée. Consigner les choix et leurs raisons; signaler explicitement les inconnues.
- Ne jamais élargir ou réduire silencieusement le périmètre. Mettre les idées hors périmètre au backlog et demander validation avant de changer une exigence obligatoire.
- La direction UI validée est le thème sombre, flat moderne, sans barre supérieure ni latérale; le dock inférieur comporte Accueil, Projet et Paramètres, jamais Cadrage. La scène 3D de bureau est décorative et limitée aux écrans de projet. Voir `docs/UI_DIRECTION.md`. Cette décision remplace l’ancienne exigence visuelle de pixel art.
- Aucun lancement de worker/agent autonome sans l’accord explicite de l’utilisateur pour ce lancement. Une tâche créée n’est pas une autorisation de l’exécuter.
- Ne jamais publier une image ISO ou une release avant la validation explicite de la candidate par l’utilisateur.
- Écrire un test ciblé avant le code de production, observer son échec, implémenter le minimum, puis exécuter le test et la suite pertinente.
- Ne pas ajouter de secret, jeton, credential ou donnée personnelle au dépôt. Utiliser les mécanismes locaux sécurisés.
- Ne déclarer un test, une tâche ou une compatibilité comme réussis que sur la base d’une exécution ou d’une preuve réelle. Distinguer résultat automatisé et essai graphique interactif en VM.
- Avant une modification, inspecter les fichiers concernés. Après modification, exécuter les vérifications pertinentes et rapporter précisément ce qui reste non testé.
