# Atelier hybride — plan d’intégration

Décision : conversation avec le coordinateur et édition directe partagent le même projet. Les huit étapes guident sans imposer un ordre de correction. Idée, proposition, décision, validation et permission d’exécuter sont distinctes.

1. Sécuriser la saisie : brouillon automatique, fermeture et navigation sans perte, erreurs et conflits explicites. Recette : reproduire la perte, puis vérifier le texte en base après fermeture.
2. Reprise et projets : date d’activité réelle, recherche, création, renommage, duplication, archivage, suppression confirmée. Continuité de la vue et de la saisie.
3. Édition : accès direct aux étapes, exigences multiples et priorités, validation localisée, synthèse navigable, concentration et actions visibles.
4. Mémoire : idées, décisions motivées et historique, références annotées, révisions immuables, comparaison et restauration vers un brouillon. Palette de commandes et raccourcis.
5. Coordinateur : conversation persistante par projet, fournisseur et modèle configurables, suggestions structurées acceptées explicitement, fonctionnement hors connexion en édition directe.
6. Exécution : rôles, routage, vérification indépendante, tâches autorisées et traçables. Pas de lancement implicite après validation.
7. Construction Arch et VM isolées : prérequis, construction reproductible, tests et preuves, séparation VM agent/utilisateur.
8. Itération visuelle : avant/après, retours, restauration et candidate soumise à accord explicite. Aucune publication automatique.

Chaque lot exige un test rouge puis vert, revue du diff, tests de régression, compilation et inspection des vues WPF concernées. Tests sur stockage jetable. Ne pas publier de secrets, données locales ou ISO. Les jalons Git ne valent pas preuve de compatibilité physique.
## Affectation et transmission — décision produit

Chaque rôle et chaque spécialiste possède sa propre affectation de modèle, sans dépendance au nom Luna ou Astra. Cadrage conversationnel par défaut : synthèse, recommandation et une question à la fois. L’édition directe reste secondaire. Les réglages de profils ne déclenchent aucune tâche.

Après autorisation, le pilote reçoit une version identifiée du cadrage, ses exigences, décisions, questions ouvertes et limites. Il découpe le travail et attribue à chaque spécialiste une mission, un périmètre et des critères de réussite. Un relecteur indépendant examine toutes les productions et preuves, y compris les échecs. Il renvoie à l’auteur concerné le constat, la reproduction, une piste de correction et le test attendu. Le pilote supervise les nouvelles tentatives, borne les boucles et remonte les blocages. Aucun agent ne valide seul ses propres modifications. Les exécutions restent à implémenter au-delà du dialogue de cadrage.

Les agents ne doivent jamais ouvrir une fenêtre sur le bureau actif de l’utilisateur. Compiler en configuration Recette puis exécuter tests/recette_windows.py sur son bureau Win32 isolé. En cas d’échec, interrompre la recette, sans repli sur le bureau visible.
