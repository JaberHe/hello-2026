#!/usr/bin/env python3
"""
Écrit un texte dans le graphe de contributions GitHub en créant des commits antidatés.

Usage :
    python github_graph_text.py "HELLO" --dry-run   # aperçu, vue « 12 derniers mois » du profil
    python github_graph_text.py "HELLO"             # crée les commits
    python github_graph_text.py "HELLO" --year 2023 # dans une année civile précise

À lancer DANS un dépôt git vide (git init), puis pousser vers un dépôt GitHub public.
L'e-mail git (git config user.email) doit être un e-mail vérifié de ton compte GitHub.
Pour tout annuler : supprimer le dépôt sur GitHub, les cases disparaissent.
"""
import argparse
import datetime as dt
import os
import subprocess
import sys

# Police 5 lignes de haut (lundi -> vendredi), largeur variable. "#" = case allumée.
FONT = {
    "A": [".##.", "#..#", "####", "#..#", "#..#"],
    "B": ["###.", "#..#", "###.", "#..#", "###."],
    "C": [".###", "#...", "#...", "#...", ".###"],
    "D": ["###.", "#..#", "#..#", "#..#", "###."],
    "E": ["####", "#...", "###.", "#...", "####"],
    "F": ["####", "#...", "###.", "#...", "#..."],
    "G": [".###", "#...", "#.##", "#..#", ".###"],
    "H": ["#..#", "#..#", "####", "#..#", "#..#"],
    "I": ["###", ".#.", ".#.", ".#.", "###"],
    "J": ["...#", "...#", "...#", "#..#", ".##."],
    "K": ["#..#", "#.#.", "##..", "#.#.", "#..#"],
    "L": ["#...", "#...", "#...", "#...", "####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#"],
    "O": [".##.", "#..#", "#..#", "#..#", ".##."],
    "P": ["###.", "#..#", "###.", "#...", "#..."],
    "Q": [".##.", "#..#", "#..#", "#.#.", ".#.#"],
    "R": ["###.", "#..#", "###.", "#.#.", "#..#"],
    "S": [".###", "#...", ".##.", "...#", "###."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#..#", "#..#", "#..#", "#..#", ".##."],
    "V": ["#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", ".#.#.", "..#..", "..#..", "..#.."],
    "Z": ["####", "...#", ".##.", "#...", "####"],
    "0": [".##.", "#..#", "#..#", "#..#", ".##."],
    "1": [".#", "##", ".#", ".#", ".#"],
    "2": ["###.", "...#", ".##.", "#...", "####"],
    "3": ["###.", "...#", ".##.", "...#", "###."],
    "!": ["#", "#", "#", ".", "#"],
    "?": ["###", "..#", ".##", "...", ".#."],
    "-": ["...", "...", "###", "...", "..."],
    "♥": [".#.#.", "#####", "#####", ".###.", "..#.."],
    " ": ["..", "..", "..", "..", ".."],
}


def build_bitmap(text):
    """Renvoie une grille de 5 lignes (str) avec 1 colonne vide entre les caractères."""
    rows = [""] * 5
    for i, ch in enumerate(text.upper()):
        if ch not in FONT:
            sys.exit(f"Caractère non supporté : {ch!r}. Disponibles : {''.join(sorted(FONT))}")
        glyph = FONT[ch]
        for r in range(5):
            rows[r] += glyph[r] + ("." if i < len(text) - 1 else "")
    return rows


def year_grid(year):
    """Premier dimanche affiché et nombre de colonnes (semaines) du graphe de l'année."""
    jan1 = dt.date(year, 1, 1)
    dec31 = dt.date(year, 12, 31)
    first_sunday = jan1 - dt.timedelta(days=(jan1.weekday() + 1) % 7)
    n_cols = (dec31 - first_sunday).days // 7 + 1
    return first_sunday, n_cols


def rolling_grid(today):
    """Grille de la vue par défaut du profil : les 12 derniers mois jusqu'à aujourd'hui."""
    start = today - dt.timedelta(days=365)
    first_sunday = start - dt.timedelta(days=(start.weekday() + 1) % 7)
    n_cols = (today - first_sunday).days // 7 + 1
    return first_sunday, n_cols


def plan(text, year, start_col=None):
    bitmap = build_bitmap(text)
    width = len(bitmap[0])
    today = dt.date.today()
    first_sunday, n_cols = rolling_grid(today) if year is None else year_grid(year)
    # On évite la 1re et la dernière colonne (semaines incomplètes) et on centre.
    usable = n_cols - 2
    if width > usable:
        sys.exit(f"Texte trop long : {width} colonnes, {usable} max.")
    if start_col is None:
        start_col = 1 + (usable - width) // 2
    if start_col < 1 or start_col + width > n_cols - 1:
        sys.exit(f"--start-col hors limites (1 à {n_cols - 1 - width}).")
    dates = []
    for r, line in enumerate(bitmap):
        for c, px in enumerate(line):
            if px == "#":
                # ligne 0 du texte = lundi (ligne 1 du graphe, dimanche = 0)
                d = first_sunday + dt.timedelta(weeks=start_col + c, days=r + 1)
                if (year is not None and d.year != year) or d > today:
                    sys.exit(f"Date hors limites calculée : {d}")
                dates.append(d)
    return bitmap, sorted(dates), start_col, n_cols


def preview(bitmap, start_col, n_cols):
    print("Aperçu (ligne du haut = dimanche) :\n")
    empty = "·" * n_cols
    print("  " + empty)
    for line in bitmap:
        row = "·" * start_col + line.replace("#", "█").replace(".", "·")
        print("  " + row + "·" * (n_cols - len(row)))
    print("  " + empty)
    print("  " + empty)


def make_commits(dates, per_day):
    if subprocess.run(["git", "rev-parse", "--git-dir"], capture_output=True).returncode != 0:
        sys.exit("Ce dossier n'est pas un dépôt git. Lance d'abord : git init")
    email = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True).stdout.strip()
    if not email:
        sys.exit("Configure ton e-mail : git config user.email \"ton-email-github@exemple.com\"")
    print(f"\nE-mail utilisé : {email} (doit être vérifié sur ton compte GitHub)")
    total = len(dates) * per_day
    n = 0
    for d in dates:
        for k in range(per_day):
            stamp = f"{d.isoformat()}T12:{k:02d}:00"
            with open("pixels.txt", "a", encoding="utf-8") as f:
                f.write(f"{stamp}\n")
            env = dict(os.environ, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
            subprocess.run(["git", "add", "pixels.txt"], check=True)
            subprocess.run(["git", "commit", "-q", "-m", f"pixel {d.isoformat()}"], env=env, check=True)
            n += 1
        print(f"\r{n}/{total} commits", end="", flush=True)
    print("\nTerminé. Il ne reste plus qu'à pousser vers GitHub.")


def main():
    p = argparse.ArgumentParser(description="Écrire un texte dans le graphe de contributions GitHub.")
    p.add_argument("text", help='Texte à écrire, ex. "HELLO"')
    p.add_argument("--year", type=int, default=None,
                   help="Année civile du graphe. Sans cette option : vue par défaut du profil (12 derniers mois)")
    p.add_argument("--start-col", type=int, default=None,
                   help="Colonne (semaine) où commence le texte, 0 = première colonne affichée. Défaut : centré")
    p.add_argument("--per-day", type=int, default=10, help="Commits par case (plus = vert plus foncé)")
    p.add_argument("--dry-run", action="store_true", help="Afficher l'aperçu sans créer de commits")
    a = p.parse_args()

    bitmap, dates, start_col, n_cols = plan(a.text, a.year, a.start_col)
    preview(bitmap, start_col, n_cols)
    print(f"\n{len(dates)} cases, {len(dates) * a.per_day} commits, du {dates[0]} au {dates[-1]}.")
    if not a.dry_run:
        make_commits(dates, a.per_day)


if __name__ == "__main__":
    main()
