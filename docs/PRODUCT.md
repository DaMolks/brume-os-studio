# Spécification produit — Brume OS Studio

## Objectif

Créer un atelier personnel spécialisé qui aide à concevoir et livrer des systèmes d’exploitation Linux à partir d’une distribution de base. La V0 commence par les OS de bureau; le serveur viendra dans une évolution ultérieure.

L’atelier ne promet pas une compatibilité universelle. Il doit rendre visibles les besoins, les décisions, le travail des agents, les blocages, les essais et les preuves, puis aider à produire une candidate testable.

## Cible initiale

- Poste de développement initial : PC Windows de l’utilisateur.
- Base du premier OS : Arch Linux.
- Cible matérielle envisagée : PC Intel/AMD généralistes, démarrage UEFI et BIOS/Legacy; ARM n’est pas dans la cible initiale.
- VMs : une VM dédiée à l’agent et une VM distincte pour les recettes utilisateur.
- Secure Boot et compatibilité physique exhaustive ne sont pas promis par la V0.

Ces points décrivent le périmètre visé, pas une preuve de compatibilité sur chaque machine.

## Parcours de la V0

1. L’utilisateur décrit l’OS qu’il veut créer.
2. Un agent de cadrage transforme la demande en exigences et fait préciser leur priorité : obligatoire, souhaitée ou facultative.
3. Chaque exigence obligatoire reçoit un critère d’acceptation vérifiable; les ambiguïtés et dépendances restent visibles.
4. L’orchestrateur établit un plan, étiquette les tâches par compétences et les confie aux agents appropriés, dans les limites d’autorisation définies.
5. Un vérificateur distinct contrôle les changements et peut les accepter, demander une correction ou rouvrir une tâche. Les reprises sont bornées; une branche indépendante peut continuer.
6. L’agent construit et essaie réellement le bureau dans sa VM avec clavier et souris. Les traces, étapes, captures et résultats sont consultables.
7. L’utilisateur teste la candidate dans sa propre VM. L’échec d’une exigence obligatoire bloque la livraison V0.
8. Après accord de l’utilisateur, le dépôt du projet OS peut être fusionné/tagué et la candidate publiée comme artefact; une ISO n’est pas stockée dans l’historique Git.

## Exigences produit obligatoires

### Cadrage et maîtrise du périmètre

- Séparer décisions validées, propositions, hypothèses, questions ouvertes et idées de backlog.
- Ne pas modifier silencieusement les exigences ou critères validés.
- Afficher la progression par exigence et tâche, y compris dépendances, agent, statut, essais, blocages et preuves.
- Ne déclarer la V0 livrable que si toutes les exigences obligatoires passent.

### Interface

- Logiciel Windows natif WPF (.NET 10), sans navigateur ni WebView2; le backend Python local reste interne à l’application.
- Thème sombre obligatoire; interface desktop moderne, flat, sobre et lisible. Pas de barre applicative conventionnelle en haut ou sur le côté.
- Dock inférieur limité à Accueil, Projet et Paramètres. Le cadrage s’ouvre depuis le projet actif, pas depuis le dock.
- Scène de bureau 3D centrale et décorative uniquement dans les écrans d’un projet, dont le cadrage : coordination, bureaux des agents, serveur/VM et pause.
- Ne représenter une activité réelle que sur un état confirmé; aucun agent actif, quota, test ou résultat fictif.
- Préserver l’accessibilité, le clavier, la réduction des animations et l’usage sur petits écrans.
- Les huit étapes persistantes du cadrage sont spécifiées dans [`UI_DIRECTION.md`](UI_DIRECTION.md).

### Agents et modèles

- Les tâches sont routées par compétence vers des agents spécialisés, avec un vérificateur distinct.
- L’utilisateur configure dans l’interface les fournisseurs disponibles, le modèle principal par rôle/agent et les modèles de secours.
- Le routeur peut basculer après une réponse réelle d’épuisement de quota ou selon un seuil explicitement configuré. Si la donnée de quota n’est pas exposée, l’état reste « inconnu »; ne pas inventer une disponibilité.
- Présenter le fournisseur, le modèle, la mission et la raison du choix avant le premier lancement effectif d’un worker; respecter l’accord explicite requis.

### Construction, essais et livraison

- Fournir les outils adaptés au code, à la construction et à la virtualisation; chaque action nécessaire doit pouvoir être appelée par les agents autorisés.
- Les scripts automatisés ne remplacent pas le test graphique interactif du bureau en VM.
- Conserver les preuves d’essai, notamment captures, étapes et résultats.
- Publier une candidate seulement après les gates obligatoires; publier une release seulement après validation utilisateur.

## Hors périmètre initial

- OS serveur comme parcours V0.
- ARM, promesse de compatibilité universelle et certification de toutes les configurations physiques.
- Secure Boot par défaut.
- Plateforme multi-utilisateur ou service hébergé avant qu’un outil personnel local fonctionne.
- Publication automatique d’une release sans validation de la candidate par l’utilisateur.

## Catalogue

Le harness doit aider à choisir environnements de bureau, personnalisation, suites logicielles et services système pertinents. Les choix affichés devront s’appuyer sur des sources identifiées et préciser ce qui a réellement été essayé; le catalogue complet pourra être consulté sur demande. Les nouvelles recettes/skills trouvées par recherche sont proposées avant leur intégration.
