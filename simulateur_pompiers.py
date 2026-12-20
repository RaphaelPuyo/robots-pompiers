import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import heapq
import random
from enum import Enum
from typing import List, Tuple, Optional, Dict


class EtatRobot(Enum):
    DISPONIBLE = "Disponible"
    EN_ROUTE_FEU = "En route"
    EXTINCTION = "Extinction"
    RETOUR_BASE = "Retour base"


class Incendie:
    _id_counter = 1

    def __init__(self, x: int, y: int, puissance: float = 100.0):
        self.id = Incendie._id_counter
        Incendie._id_counter += 1
        self.x = x
        self.y = y
        self.puissance = puissance
        self.puissance_max = puissance

    @property
    def position(self) -> Tuple[int, int]:
        return (self.x, self.y)

    def est_eteint(self) -> bool:
        return self.puissance <= 0

    def reduire_puissance(self, quantite: float):
        self.puissance = max(0.0, self.puissance - quantite)


class Carte:
    def __init__(self, largeur: int = 25, hauteur: int = 20):
        self.largeur = largeur
        self.hauteur = hauteur
        # Difficulté entre 1.0 (facile/clair) et 5.0 (difficile/foncé)
        self.grille: List[List[float]] = [
            [1.0 for _ in range(largeur)] for _ in range(hauteur)
        ]
        self.base: Tuple[int, int] = (1, 1)
        self.generer_terrain_aleatoire()

    def generer_terrain_aleatoire(self):
        for y in range(self.hauteur):
            for x in range(self.largeur):
                self.grille[y][x] = random.choice([1.0, 1.0, 2.0, 3.0, 4.5])
        bx, by = self.base
        self.grille[by][bx] = 1.0

    def charger_pgm(self, chemin: str):
        """Charge une image en niveaux de gris au format PGM (P2 ASCII) simple."""
        with open(chemin, "r", encoding="utf-8") as f:
            tokens = [
                t for line in f if not line.startswith("#") for t in line.split()
            ]
        if tokens[0] != "P2":
            raise ValueError("Seul le format PGM ASCII (P2) est supporté sans Pillow.")
        self.largeur = int(tokens[1])
        self.hauteur = int(tokens[2])
        max_val = int(tokens[3])
        pixels = [int(v) for v in tokens[4:]]
        self.grille = []
        for y in range(self.hauteur):
            ligne = []
            for x in range(self.largeur):
                val = pixels[y * self.largeur + x]
                # Plus le pixel est sombre (proche de 0), plus le terrain est difficile
                difficulte = 1.0 + 4.0 * (1.0 - val / max(1, max_val))
                ligne.append(round(difficulte, 2))
            self.grille.append(ligne)
        self.base = (0, 0)

    def get_voisins(self, pos: Tuple[int, int]) -> List[Tuple[int, int]]:
        x, y = pos
        voisins = []
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.largeur and 0 <= ny < self.hauteur:
                voisins.append((nx, ny))
        return voisins

    def est_adjacent(self, p1: Tuple[int, int], p2: Tuple[int, int]) -> bool:
        return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1]) == 1


class Robot:
    def __init__(
        self,
        nom: str,
        type_robot: str,
        base: Tuple[int, int],
        vitesse: float,
        capacite_eau: float,
        couleur: str,
    ):
        self.nom = nom
        self.type_robot = type_robot
        self.base = base
        self.position = base
        self.vitesse = vitesse  # Points de mouvement par tick
        self.capacite_eau_max = capacite_eau
        self.eau_restante = capacite_eau
        self.couleur = couleur
        self.etat = EtatRobot.DISPONIBLE
        self.cible: Optional[Incendie] = None
        self.chemin: List[Tuple[int, int]] = []
        self.progres_deplacement = 0.0

    def cout_case(self, difficulte: float) -> float:
        """Coût de déplacement selon le type de robot."""
        if self.type_robot == "Roues":
            return difficulte * 1.5  # Rapide sur plat, lent sur terrain difficile
        elif self.type_robot == "Chenilles":
            return 1.0 + (difficulte - 1.0) * 0.6  # Équilibré
        else:  # Pattes
            return 1.0 + (difficulte - 1.0) * 0.2  # Presque insensible au relief

    def a_star(
        self, depart: Tuple[int, int], dest: Tuple[int, int], carte: Carte
    ) -> Tuple[float, List[Tuple[int, int]]]:
        """Calcule le plus court chemin pondéré (algorithme A*)."""
        if depart == dest:
            return 0.0, []
        pq = [(0.0, 0.0, depart, [])]
        visites = {}
        while pq:
            _, cout, courant, chemin = heapq.heappop(pq)
            if courant in visites and visites[courant] <= cout:
                continue
            visites[courant] = cout
            if courant == dest:
                return cout, chemin
            for v in carte.get_voisins(courant):
                c_case = self.cout_case(carte.grille[v[1]][v[0]])
                nouveau_cout = cout + c_case
                heuristique = abs(v[0] - dest[0]) + abs(v[1] - dest[1])
                heapq.heappush(
                    pq, (nouveau_cout + heuristique, nouveau_cout, v, chemin + [v])
                )
        return float("inf"), []

    def recevoir_proposition(
        self, feux: List[Incendie], carte: Carte
    ) -> Optional[Dict[Incendie, Tuple[float, List[Tuple[int, int]]]]]:
        """Protocole : refuse si occupé ou sans eau, sinon calcule les distances."""
        if self.etat in (EtatRobot.EN_ROUTE_FEU, EtatRobot.EXTINCTION):
            return None
        if self.eau_restante <= 0:
            return None

        offres = {}
        for feu in feux:
            if feu.est_eteint():
                continue
            # Cherche la case adjacente au feu la plus proche
            meilleur_cout = float("inf")
            meilleur_chemin = []
            for adj in carte.get_voisins(feu.position):
                cout, chemin = self.a_star(self.position, adj, carte)
                if cout < meilleur_cout:
                    meilleur_cout = cout
                    meilleur_chemin = chemin
            if meilleur_cout < float("inf"):
                offres[feu] = (meilleur_cout / self.vitesse, meilleur_chemin)
        return offres

    def assigner_mission(self, feu: Incendie, chemin: List[Tuple[int, int]]):
        self.cible = feu
        self.chemin = list(chemin)
        self.etat = EtatRobot.EN_ROUTE_FEU
        self.progres_deplacement = 0.0

    def lancer_retour_base(self, carte: Carte):
        self.cible = None
        _, self.chemin = self.a_star(self.position, self.base, carte)
        self.etat = EtatRobot.RETOUR_BASE
        self.progres_deplacement = 0.0

    def avancer(self, carte: Carte):
        if not self.chemin:
            return
        prochaine = self.chemin[0]
        cout = self.cout_case(carte.grille[prochaine[1]][prochaine[0]])
        self.progres_deplacement += self.vitesse
        if self.progres_deplacement >= cout:
            self.progres_deplacement -= cout
            self.position = self.chemin.pop(0)

    def evoluer(self, carte: Carte):
        """Machine à états exécutée à chaque tick."""
        if self.etat == EtatRobot.EN_ROUTE_FEU:
            if self.cible is None or self.cible.est_eteint():
                self.lancer_retour_base(carte)
                return
            if carte.est_adjacent(self.position, self.cible.position):
                self.etat = EtatRobot.EXTINCTION
            else:
                self.avancer(carte)
                if carte.est_adjacent(self.position, self.cible.position):
                    self.etat = EtatRobot.EXTINCTION

        elif self.etat == EtatRobot.EXTINCTION:
            if self.cible is None or self.cible.est_eteint():
                self.lancer_retour_base(carte)
                return
            debit = min(15.0, self.eau_restante)
            self.cible.reduire_puissance(debit)
            self.eau_restante -= debit
            if self.cible.est_eteint() or self.eau_restante <= 0:
                self.lancer_retour_base(carte)

        elif self.etat == EtatRobot.RETOUR_BASE:
            if self.position == self.base:
                self.eau_restante = self.capacite_eau_max
                self.etat = EtatRobot.DISPONIBLE
            else:
                self.avancer(carte)
                if self.position == self.base:
                    self.eau_restante = self.capacite_eau_max
                    self.etat = EtatRobot.DISPONIBLE


class Manager:
    def affecter_missions(self, robots: List[Robot], feux: List[Incendie], carte: Carte):
        feux_actifs = [f for f in feux if not f.est_eteint()]
        if not feux_actifs:
            return

        # 1. Collecte des propositions des robots disponibles
        offres_robots: Dict[Robot, Dict[Incendie, Tuple[float, List[Tuple[int, int]]]]] = {}
        for robot in robots:
            prop = robot.recevoir_proposition(feux_actifs, carte)
            if prop:
                offres_robots[robot] = prop

        # 2. Stratégie : pour chaque feu, affecter le robot libre le plus proche
        robots_assignes = set()
        for feu in feux_actifs:
            meilleur_robot = None
            meilleur_temps = float("inf")
            meilleur_chemin = []
            for robot, offres in offres_robots.items():
                if robot in robots_assignes:
                    continue
                if feu in offres:
                    temps, chemin = offres[feu]
                    if temps < meilleur_temps:
                        meilleur_temps = temps
                        meilleur_robot = robot
                        meilleur_chemin = chemin
            if meilleur_robot is not None:
                meilleur_robot.assigner_mission(feu, meilleur_chemin)
                robots_assignes.add(meilleur_robot)


class SimulateurUI:
    TAILLE_CASE = 28

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Simulateur de Robots Pompiers")

        self.carte = Carte(24, 18)
        self.manager = Manager()
        self.robots: List[Robot] = []
        self.feux: List[Incendie] = []
        self.en_cours = False
        self.tick_count = 0
        self.mode_clic = tk.StringVar(value="FEU")

        self._construire_interface()
        self._initialiser_scenario_defaut()
        self.dessiner()

    def _construire_interface(self):
        # Barre supérieure
        top = ttk.Frame(self.root, padding=6)
        top.pack(fill=tk.X)

        ttk.Button(top, text="Démarrer / Pause", command=self.toggle_sim).pack(side=tk.LEFT, padx=3)
        ttk.Button(top, text="Réinitialiser", command=self.reinitialiser).pack(side=tk.LEFT, padx=3)
        ttk.Button(top, text="Charger PGM", command=self.charger_carte).pack(side=tk.LEFT, padx=3)

        ttk.Label(top, text="Vitesse :").pack(side=tk.LEFT, padx=(12, 2))
        self.vitesse_var = tk.IntVar(value=3)
        ttk.Scale(top, from_=1, to=10, variable=self.vitesse_var, orient=tk.HORIZONTAL, length=120).pack(side=tk.LEFT)

        self.lbl_info = ttk.Label(top, text="Tick: 0 | Feux: 0")
        self.lbl_info.pack(side=tk.RIGHT, padx=6)

        # Zone principale
        main = ttk.Frame(self.root)
        main.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        w = self.carte.largeur * self.TAILLE_CASE
        h = self.carte.hauteur * self.TAILLE_CASE
        self.canvas = tk.Canvas(main, width=w, height=h, bg="white", highlightthickness=1)
        self.canvas.pack(side=tk.LEFT)
        self.canvas.bind("<Button-1>", self.clic_carte)

        # Panneau latéral
        side = ttk.Frame(main, padding=8, width=240)
        side.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Label(side, text="Clic sur la carte :", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        ttk.Radiobutton(side, text="Ajouter un incendie", variable=self.mode_clic, value="FEU").pack(anchor=tk.W)
        ttk.Radiobutton(side, text="Déplacer la base", variable=self.mode_clic, value="BASE").pack(anchor=tk.W)

        ttk.Separator(side).pack(fill=tk.X, pady=8)
        ttk.Label(side, text="Ajouter un robot :", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        self.entry_nom = ttk.Entry(side)
        self.entry_nom.insert(0, "R-4")
        self.entry_nom.pack(fill=tk.X, pady=2)

        self.type_var = tk.StringVar(value="Chenilles")
        ttk.Combobox(side, textvariable=self.type_var, values=["Roues", "Chenilles", "Pattes"], state="readonly").pack(fill=tk.X, pady=2)
        ttk.Button(side, text="+ Ajouter Robot", command=self.ajouter_robot_ui).pack(fill=tk.X, pady=4)

        ttk.Separator(side).pack(fill=tk.X, pady=8)
        ttk.Label(side, text="État des robots :", font=("Arial", 10, "bold")).pack(anchor=tk.W)
        self.txt_robots = tk.Text(side, width=28, height=16, state=tk.DISABLED, font=("Consolas", 9))
        self.txt_robots.pack(fill=tk.BOTH, expand=True, pady=4)

    def _creer_robot_par_type(self, nom: str, type_r: str) -> Robot:
        configs = {
            "Roues": (2.0, 120.0, "#1E88E5"),
            "Chenilles": (1.4, 200.0, "#43A047"),
            "Pattes": (1.0, 80.0, "#8E24AA"),
        }
        v, cap, col = configs[type_r]
        return Robot(nom, type_r, self.carte.base, v, cap, col)

    def _initialiser_scenario_defaut(self):
        self.robots = [
            self._creer_robot_par_type("R-1", "Roues"),
            self._creer_robot_par_type("R-2", "Chenilles"),
            self._creer_robot_par_type("R-3", "Pattes"),
        ]
        self.feux = [
            Incendie(18, 4, 120.0),
            Incendie(12, 14, 150.0),
            Incendie(20, 13, 90.0),
        ]
        self.tick_count = 0

    def ajouter_robot_ui(self):
        nom = self.entry_nom.get().strip() or f"R-{len(self.robots)+1}"
        self.robots.append(self._creer_robot_par_type(nom, self.type_var.get()))
        self.entry_nom.delete(0, tk.END)
        self.entry_nom.insert(0, f"R-{len(self.robots)+1}")
        self.dessiner()

    def clic_carte(self, event):
        x = event.x // self.TAILLE_CASE
        y = event.y // self.TAILLE_CASE
        if not (0 <= x < self.carte.largeur and 0 <= y < self.carte.hauteur):
            return
        if self.mode_clic.get() == "FEU":
            self.feux.append(Incendie(x, y, 120.0))
        else:
            self.carte.base = (x, y)
            for r in self.robots:
                r.base = (x, y)
        self.dessiner()

    def charger_carte(self):
        chemin = filedialog.askopenfilename(filetypes=[("Images PGM", "*.pgm"), ("Tous", "*.*")])
        if chemin:
            try:
                self.carte.charger_pgm(chemin)
                self.reinitialiser()
            except Exception as e:
                messagebox.showerror("Erreur", str(e))

    def toggle_sim(self):
        self.en_cours = not self.en_cours
        if self.en_cours:
            self.boucle_tick()

    def reinitialiser(self):
        self.en_cours = False
        self.carte.generer_terrain_aleatoire()
        self._initialiser_scenario_defaut()
        self.dessiner()

    def boucle_tick(self):
        if not self.en_cours:
            return
        self.tick_count += 1
        self.manager.affecter_missions(self.robots, self.feux, self.carte)
        for r in self.robots:
            r.evoluer(self.carte)
        self.dessiner()

        if all(f.est_eteint() for f in self.feux) and all(r.etat == EtatRobot.DISPONIBLE for r in self.robots):
            self.en_cours = False
            messagebox.showinfo("Simulation terminée", f"Tous les incendies sont éteints en {self.tick_count} ticks !")
            return

        delai_ms = max(40, int(600 / max(1, self.vitesse_var.get())))
        self.root.after(delai_ms, self.boucle_tick)

    def dessiner(self):
        self.canvas.delete("all")
        t = self.TAILLE_CASE

        # Grille (niveaux de gris selon la difficulté)
        for y in range(self.carte.hauteur):
            for x in range(self.carte.largeur):
                diff = self.carte.grille[y][x]
                gris = int(245 - (diff - 1.0) * 35)
                couleur = f"#{gris:02x}{gris:02x}{gris:02x}"
                self.canvas.create_rectangle(x * t, y * t, (x + 1) * t, (y + 1) * t, fill=couleur, outline="#dddddd")

        # Base
        bx, by = self.carte.base
        self.canvas.create_rectangle(bx * t + 2, by * t + 2, (bx + 1) * t - 2, (by + 1) * t - 2, fill="#1565C0", outline="black", width=2)
        self.canvas.create_text(bx * t + t / 2, by * t + t / 2, text="B", fill="white", font=("Arial", 10, "bold"))

        # Feux
        feux_actifs = 0
        for f in self.feux:
            if f.est_eteint():
                continue
            feux_actifs += 1
            fx, fy = f.position
            self.canvas.create_oval(fx * t + 3, fy * t + 3, (fx + 1) * t - 3, (fy + 1) * t - 3, fill="#E53935", outline="#FFB300", width=2)
            self.canvas.create_text(fx * t + t / 2, fy * t + t / 2, text=str(int(f.puissance)), fill="white", font=("Arial", 7, "bold"))

        # Robots
        for r in self.robots:
            rx, ry = r.position
            self.canvas.create_oval(rx * t + 4, ry * t + 4, (rx + 1) * t - 4, (ry + 1) * t - 4, fill=r.couleur, outline="black")
            self.canvas.create_text(rx * t + t / 2, ry * t + t / 2, text=r.nom, fill="white", font=("Arial", 7, "bold"))

        # Mise à jour infos
        self.lbl_info.config(text=f"Tick: {self.tick_count} | Feux actifs: {feux_actifs}")
        self.txt_robots.config(state=tk.NORMAL)
        self.txt_robots.delete("1.0", tk.END)
        for r in self.robots:
            self.txt_robots.insert(
                tk.END,
                f"{r.nom} ({r.type_robot[:4]})\n  État: {r.etat.value}\n  Eau : {int(r.eau_restante)}/{int(r.capacite_eau_max)}\n\n",
            )
        self.txt_robots.config(state=tk.DISABLED)


if __name__ == "__main__":
    root = tk.Tk()
    app = SimulateurUI(root)
    root.mainloop()