from nba_api.stats.endpoints import shotchartdetail, boxscoretraditionalv2, leaguegamelog
import matplotlib.pyplot as plt
import matplotlib.widgets as widgets
import matplotlib.patches as mpatches
import numpy as np
from scipy.ndimage import gaussian_filter
import tkinter as tk
from tkinter import ttk

def get_game_shots(game_id, season="2023-24", season_type="Regular Season"):
    """
    Returns all shots for a game separated into home and away arrays.

    Each shot contains:
    x, y location
    made/miss
    player
    shot type
    period
    game clock
    """

    box = boxscoretraditionalv2.BoxScoreTraditionalV2(game_id=game_id)
    team_stats = box.get_data_frames()[1]

    home_team_id = team_stats.iloc[0]["TEAM_ID"]
    away_team_id = team_stats.iloc[1]["TEAM_ID"]
    home_team_name = team_stats.iloc[0]["TEAM_CITY"] + " " + team_stats.iloc[0]["TEAM_NAME"]
    away_team_name = team_stats.iloc[1]["TEAM_CITY"] + " " + team_stats.iloc[1]["TEAM_NAME"]

    def fetch_team_shots(team_id):
        shots = shotchartdetail.ShotChartDetail(
            team_id=team_id,
            player_id=0,
            game_id_nullable=game_id,
            season_nullable=season,
            season_type_all_star=season_type,
            context_measure_simple="FGA"
        )

        df = shots.get_data_frames()[0]

        shot_array = []

        for _, row in df.iterrows():
            shot_array.append({
                "player": row["PLAYER_NAME"],
                "x": row["LOC_X"],
                "y": row["LOC_Y"],
                "made": bool(row["SHOT_MADE_FLAG"]),
                "shot_type": row["SHOT_TYPE"],
                "distance": row["SHOT_DISTANCE"],
                "period": row["PERIOD"],
                "clock": row["MINUTES_REMAINING"] * 60 + row["SECONDS_REMAINING"]
            })

        return shot_array

    home_shots = fetch_team_shots(home_team_id)
    away_shots = fetch_team_shots(away_team_id)

    return {
        "home_team_id": home_team_id,
        "away_team_id": away_team_id,
        "home_team_name": home_team_name,
        "away_team_name": away_team_name,
        "home_shots": home_shots,
        "away_shots": away_shots
    }


def select_game():
    """
    Opens a tkinter window to pick a season and game, returns (game_id, season).
    """
    SEASONS = [
        "2024-25", "2023-24", "2022-23", "2021-22",
        "2020-21", "2019-20", "2018-19", "2017-18",
    ]

    result = {"game_id": None, "season": None}

    root = tk.Tk()
    root.title("NBA Heatmap — Select Game")
    root.configure(bg="#1a1a1a")
    root.geometry("1920x1080")
    root.resizable(False, False)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TCombobox", fieldbackground="#2a2a2a", background="#2a2a2a",
                    foreground="white", selectbackground="#FF6600")
    style.configure("TButton", background="#FF6600", foreground="white", font=("Arial", 10, "bold"))

    tk.Label(root, text="NBA Shot Heatmap", bg="#1a1a1a", fg="#FF6600",
             font=("Arial", 16, "bold")).pack(pady=(18, 2))

    season_frame = tk.Frame(root, bg="#1a1a1a")
    season_frame.pack(pady=6)
    tk.Label(season_frame, text="Season:", bg="#1a1a1a", fg="white",
             font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 8))
    season_var = tk.StringVar(value=SEASONS[0])
    season_box = ttk.Combobox(season_frame, textvariable=season_var,
                               values=SEASONS, width=12, state="readonly")
    season_box.pack(side=tk.LEFT)

    status_var = tk.StringVar(value="Click 'Load Games' to fetch the schedule.")
    tk.Label(root, textvariable=status_var, bg="#1a1a1a", fg="#aaaaaa",
             font=("Arial", 9)).pack(pady=(4, 0))

    game_var = tk.StringVar()
    game_box = ttk.Combobox(root, textvariable=game_var, width=55, state="disabled")
    game_box.pack(pady=8, padx=20)

    game_id_map = {}

    def load_games():
        season = season_var.get()
        status_var.set(f"Fetching {season} schedule…")
        root.update()
        try:
            log = leaguegamelog.LeagueGameLog(season=season, season_type_all_star="Regular Season")
            df = log.get_data_frames()[0]
            home_games = df[df["MATCHUP"].str.contains(r"vs\.")].copy()
            home_games = home_games.sort_values("GAME_DATE", ascending=False)
            game_id_map.clear()
            for _, row in home_games.iterrows():
                label = f"{row['GAME_DATE']}  —  {row['MATCHUP']}"
                game_id_map[label] = row["GAME_ID"]
            game_box.configure(values=list(game_id_map.keys()), state="readonly")
            game_box.current(0)
            status_var.set(f"{len(game_id_map)} games loaded.")
        except Exception as e:
            status_var.set(f"Error: {e}")

    ttk.Button(root, text="Load Games", command=load_games).pack(pady=4)

    tk.Label(root, text="— or enter a game ID manually —", bg="#1a1a1a",
             fg="#666666", font=("Arial", 8)).pack(pady=(10, 2))
    manual_frame = tk.Frame(root, bg="#1a1a1a")
    manual_frame.pack()
    tk.Label(manual_frame, text="Game ID:", bg="#1a1a1a", fg="white",
             font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 6))
    manual_entry = tk.Entry(manual_frame, bg="#2a2a2a", fg="white",
                            insertbackground="white", width=16, font=("Arial", 10))
    manual_entry.pack(side=tk.LEFT)

    def confirm():
        manual = manual_entry.get().strip()
        if manual:
            result["game_id"] = manual
            result["season"] = season_var.get()
        elif game_var.get() in game_id_map:
            result["game_id"] = game_id_map[game_var.get()]
            result["season"] = season_var.get()
        else:
            status_var.set("Please load games and select one, or enter a game ID.")
            return
        root.destroy()

    ttk.Button(root, text="Open Heatmap", command=confirm).pack(pady=18)
    root.mainloop()
    return result["game_id"], result["season"]


def create_heatmap(game_data):
    """
    Interactive heatmap with team, shot result, and player toggles.
    """
    away_name = game_data["away_team_name"]
    home_name = game_data["home_team_name"]
    away_shots = game_data["away_shots"]
    home_shots = game_data["home_shots"]
    combined_shots = away_shots + home_shots

    state = {"team": 0, "result": "all", "player": None}

    def get_team_shots():
        if state["team"] == 0:
            return away_shots
        elif state["team"] == 1:
            return home_shots
        return combined_shots

    def apply_filters(shots):
        if state["result"] == "made":
            shots = [s for s in shots if s["made"]]
        elif state["result"] == "missed":
            shots = [s for s in shots if not s["made"]]
        if state["player"] is not None:
            shots = [s for s in shots if s["player"] == state["player"]]
        return shots

    def get_players():
        return ["All Players"] + sorted(set(s["player"] for s in get_team_shots()))

    def get_title():
        team_labels = [away_name, home_name, "Both Teams"]
        title = team_labels[state["team"]]
        if state["player"]:
            title += f" — {state['player']}"
        if state["result"] != "all":
            title += f" ({state['result'].capitalize()})"
        return title

    def draw():
        fig.clear()
        fig.patch.set_facecolor("black")

        shots = apply_filters(get_team_shots())

        ax = fig.add_axes([0.04, 0.20, 0.60, 0.76])
        draw_single(ax, shots, get_title())

        players = get_players()
        current_label = state["player"] if state["player"] else "All Players"
        active_idx = players.index(current_label) if current_label in players else 0
        player_ax = fig.add_axes([0.67, 0.20, 0.31, 0.76])
        player_ax.set_facecolor("#111111")
        for spine in player_ax.spines.values():
            spine.set_edgecolor("#333333")
        radio = widgets.RadioButtons(player_ax, players, active=active_idx, activecolor="#FF6600")
        for lbl in radio.labels:
            lbl.set_color("white")
            lbl.set_fontsize(7.5)

        active_c, inactive_c = "#553300", "#1a1a1a"
        bw, bh, gap = 0.17, 0.055, 0.015
        row1_y, row2_y = 0.115, 0.04

        btn_away_ax = fig.add_axes([0.04,            row1_y, bw, bh])
        btn_home_ax = fig.add_axes([0.04 + bw + gap, row1_y, bw, bh])
        btn_both_ax = fig.add_axes([0.04 + 2*(bw+gap), row1_y, bw, bh])

        btn_away = widgets.Button(btn_away_ax, away_name,   color=active_c if state["team"]==0 else inactive_c, hovercolor="#666666")
        btn_home = widgets.Button(btn_home_ax, home_name,   color=active_c if state["team"]==1 else inactive_c, hovercolor="#666666")
        btn_both = widgets.Button(btn_both_ax, "Both Teams",color=active_c if state["team"]==2 else inactive_c, hovercolor="#666666")

        # Shot result buttons row
        btn_all_ax    = fig.add_axes([0.04,            row2_y, bw, bh])
        btn_made_ax   = fig.add_axes([0.04 + bw + gap, row2_y, bw, bh])
        btn_missed_ax = fig.add_axes([0.04 + 2*(bw+gap), row2_y, bw, bh])

        btn_all_r   = widgets.Button(btn_all_ax,    "All Shots", color=active_c if state["result"]=="all"    else inactive_c, hovercolor="#666666")
        btn_made    = widgets.Button(btn_made_ax,   "Made",      color=active_c if state["result"]=="made"   else inactive_c, hovercolor="#666666")
        btn_missed  = widgets.Button(btn_missed_ax, "Missed",    color=active_c if state["result"]=="missed" else inactive_c, hovercolor="#666666")

        for btn in (btn_away, btn_home, btn_both, btn_all_r, btn_made, btn_missed):
            btn.label.set_color("white")
            btn.label.set_fontsize(8)

        def on_away(_):
            state["team"] = 0; state["player"] = None; draw()
        def on_home(_):
            state["team"] = 1; state["player"] = None; draw()
        def on_both(_):
            state["team"] = 2; state["player"] = None; draw()
        def on_all_r(_):
            state["result"] = "all"; draw()
        def on_made(_):
            state["result"] = "made"; draw()
        def on_missed(_):
            state["result"] = "missed"; draw()
        def on_player(label):
            state["player"] = None if label == "All Players" else label
            draw()

        btn_away.on_clicked(on_away)
        btn_home.on_clicked(on_home)
        btn_both.on_clicked(on_both)
        btn_all_r.on_clicked(on_all_r)
        btn_made.on_clicked(on_made)
        btn_missed.on_clicked(on_missed)
        radio.on_clicked(on_player)

        fig._widgets = (btn_away, btn_home, btn_both, btn_all_r, btn_made, btn_missed, radio)
        fig.canvas.draw_idle()

    def draw_court(ax, color="white", lw=1.5, alpha=0.8):
        # Basket rim
        ax.add_patch(mpatches.Circle((0, 0), radius=7.5, linewidth=lw, color=color, fill=False, alpha=alpha, zorder=5))
        # Backboard
        ax.plot([-30, 30], [-7.5, -7.5], color=color, lw=lw*1.5, alpha=alpha, zorder=5)
        # Restricted area arc
        ax.add_patch(mpatches.Arc((0, 0), 80, 80, angle=0, theta1=0, theta2=180,
                                  linewidth=lw, color=color, alpha=alpha, zorder=5))
        # Paint — outer box
        ax.plot([-80, -80], [-47.5, 142.5], color=color, lw=lw, alpha=alpha, zorder=5)
        ax.plot([ 80,  80], [-47.5, 142.5], color=color, lw=lw, alpha=alpha, zorder=5)
        ax.plot([-80,  80], [142.5, 142.5], color=color, lw=lw, alpha=alpha, zorder=5)
        # Free throw circle (solid top, dashed bottom)
        ax.add_patch(mpatches.Arc((0, 142.5), 120, 120, angle=0, theta1=0, theta2=180,
                                  linewidth=lw, color=color, alpha=alpha, zorder=5))
        ax.add_patch(mpatches.Arc((0, 142.5), 120, 120, angle=0, theta1=180, theta2=360,
                                  linewidth=lw, color=color, alpha=alpha, linestyle="dashed", zorder=5))
        # Three-point corners
        ax.plot([-220, -220], [-47.5, 92.5], color=color, lw=lw, alpha=alpha, zorder=5)
        ax.plot([ 220,  220], [-47.5, 92.5], color=color, lw=lw, alpha=alpha, zorder=5)
        # Three-point arc (radius 237.5, starts at the corner ~22.8°)
        ax.add_patch(mpatches.Arc((0, 0), 475, 475, angle=0, theta1=22.8, theta2=157.2,
                                  linewidth=lw, color=color, alpha=alpha, zorder=5))
        # Baseline and sidelines
        ax.plot([-250, 250], [-47.5, -47.5], color=color, lw=lw, alpha=alpha, zorder=5)
        ax.plot([-250, -250], [-47.5, 422.5], color=color, lw=lw, alpha=alpha, zorder=5)
        ax.plot([ 250,  250], [-47.5, 422.5], color=color, lw=lw, alpha=alpha, zorder=5)
        # Half-court line
        ax.plot([-250, 250], [422.5, 422.5], color=color, lw=lw, alpha=alpha, zorder=5)
        # Half-court circle
        ax.add_patch(mpatches.Arc((0, 422.5), 120, 120, angle=0, theta1=180, theta2=360,
                                  linewidth=lw, color=color, alpha=alpha, zorder=5))

    def draw_single(ax, shots, title):
        ax.set_facecolor("black")
        ax.set_xlim(-250, 250)
        ax.set_ylim(-50, 450)
        ax.set_aspect("equal")
        ax.set_title(title, color="white", fontsize=13, pad=10)
        ax.tick_params(colors="white", labelbottom=False, labelleft=False)
        for spine in ax.spines.values():
            spine.set_edgecolor("#444444")

        if not shots:
            ax.text(0.5, 0.5, "No shots", ha="center", va="center",
                    color="white", fontsize=14, transform=ax.transAxes)
            draw_court(ax)
            return

        x = np.array([s["x"] for s in shots], dtype=float)
        y = np.array([s["y"] for s in shots], dtype=float)

        h, _, _ = np.histogram2d(x, y, bins=60, range=[[-250, 250], [-50, 450]])
        h = gaussian_filter(h, sigma=4)
        h = np.log(h + 1)

        ax.imshow(
            h.T,
            extent=[-250, 250, -50, 450],
            origin="lower",
            cmap="hot",
            aspect="equal",
            interpolation="bilinear",
            vmin=0,
            vmax=h.max(),
            zorder=1,
        )

        draw_court(ax)

    fig = plt.figure(figsize=(14, 9))
    draw()
    plt.show()


game_id, season = select_game()
if game_id:
    game_data = get_game_shots(game_id, season=season)
    create_heatmap(game_data)