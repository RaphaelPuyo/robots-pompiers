# Simulateur de Robots Pompiers

Prototype Python et conception UML d'un simulateur d'équipe de robots pompiers collaborant via un gestionnaire centralisé.

## Prérequis
- Python 3.8 ou supérieur
- Bibliothèque standard uniquement (`tkinter`, `heapq`, `enum`, `random`).

## Lancement du programme
python simulateur_pompiers.py


## Etat des lieux de ce qui a été testé et fonctionne
- La simulation s ‘exécute à chaque tick d’horloge (proposition des feux, calcul du plus court chemin, attribution des feux aux robots)
- L’algorithme de calcul du plus court chemin Pathfinding A* est pondéré par la la difficulté du terrain (nuances de gris) et le type de robot (pattes, chenilles ou roues)
- Machine à état du robot complète (DISPONIBLE, EN_ROUTE, EXTINCTION, RETOUR_BASE) incluant la réaffectation lors dun retour à la base et le remplissage automatique du réservoir à la base
- L’utilisateur peut ajouter manuellement ou automatiquement des nouveaux feux et des nouveaux robots
- Interface graphique : démarrage/pause, réinitialisation, réglage de la vitesse des ticks, ajout de robots et de feux avec un clic souris 
- Seule la stratégie du robot le plus proche a été implémentée
