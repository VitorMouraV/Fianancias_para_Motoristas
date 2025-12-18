from __future__ import annotations

import csv
import os
from dataclasses import dataclass, asdict
from datetime import datetime, date
from typing import Optional, List, Dict, Any

import tkinter as tk
from tkinter import ttk, messagebox, filedialog


DATA_DIR = "data"


def ensure_data_dir() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)


def br_float(text: str) -> Optional[float]:
    """
    Converte string em float aceitando pt-BR:
    - "12,50" -> 12.5
    - "1.234,56" -> 1234.56
    - "1234.56" -> 1234.56
    """
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None

    # Se tiver vírgula como decimal, remove pontos de milhar e troca vírgula por ponto
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")

    try:
        return float(s)
    except ValueError:
        return None


def fmt_money(x: float) -> str:
    s = f"{x:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_num(x: float, d: int = 2) -> str:
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class DaySetup:
    date_iso: str
    start_odometer_km: float
    avg_km_per_liter: float
    fuel_type: str
    fuel_price_per_liter: float

    # Opcionais / custos
    app_fee_percent: float = 0.0          # ex.: 25 = 25%
    app_fee_fixed: float = 0.0            # R$ fixo por corrida (se existir)
    cost_per_km_extra: float = 0.0        # manutenção/depreciação R$/km
    fixed_costs_day: float = 0.0          # custos fixos do dia (lavagem, almoço etc.)

    # Recomendação (mínimos)
    min_gross_per_km: float = 2.00        # R$/km bruto mínimo
    min_net_profit: float = 5.00          # lucro líquido mínimo (já com tudo)
    min_net_per_hour: float = 25.00       # R$/hora líquido mínimo

    # Metas
    target_net_day: float = 0.0           # meta lucro líquido no dia (0 desativa)
    target_net_per_hour: float = 0.0      # meta líquido por hora (0 desativa)

    end_odometer_km: Optional[float] = None


@dataclass
class Ride:
    ride_id: int
    timestamp_iso: str
    distance_km: float
    gross_value: float
    time_minutes: float
    region: str

    # custos e resultados
    app_fee_value: float
    fuel_liters: float
    fuel_cost: float
    extra_km_cost: float
    net_profit: float
    gross_per_km: float
    net_per_km: float
    net_per_hour: float

    rating: str  # 🟢 Boa / 🟡 Regular / 🔴 Ruim


def compute_ride(setup: DaySetup, distance_km: float, gross_value: float, time_minutes: float) -> Dict[str, float]:
    if distance_km <= 0:
        raise ValueError("Distância deve ser > 0")
    if gross_value < 0:
        raise ValueError("Valor bruto deve ser >= 0")
    if time_minutes <= 0:
        raise ValueError("Tempo deve ser > 0")
    if setup.avg_km_per_liter <= 0:
        raise ValueError("Consumo (km/L) deve ser > 0")
    if setup.fuel_price_per_liter < 0:
        raise ValueError("Preço do combustível deve ser >= 0")

    fuel_liters = distance_km / setup.avg_km_per_liter
    fuel_cost = fuel_liters * setup.fuel_price_per_liter

    app_fee_value = gross_value * (setup.app_fee_percent / 100.0) + setup.app_fee_fixed
    extra_km_cost = distance_km * setup.cost_per_km_extra
    net_profit = gross_value - app_fee_value - fuel_cost - extra_km_cost

    gross_per_km = gross_value / distance_km
    net_per_km = net_profit / distance_km

    hours = time_minutes / 60.0
    net_per_hour = net_profit / hours

    return {
        "app_fee_value": app_fee_value,
        "fuel_liters": fuel_liters,
        "fuel_cost": fuel_cost,
        "extra_km_cost": extra_km_cost,
        "net_profit": net_profit,
        "gross_per_km": gross_per_km,
        "net_per_km": net_per_km,
        "net_per_hour": net_per_hour,
    }


def classify(setup: DaySetup, gross_per_km: float, net_profit: float, net_per_hour: float) -> str:
    ok_gross_km = gross_per_km >= setup.min_gross_per_km
    ok_net = net_profit >= setup.min_net_profit
    ok_net_h = net_per_hour >= setup.min_net_per_hour

    score = sum([ok_gross_km, ok_net, ok_net_h])
    if score == 3:
        return "🟢 Boa"
    elif score == 2:
        return "🟡 Regular"
    else:
        return "🔴 Ruim"


def save_setup_csv(setup: DaySetup, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for k, v in asdict(setup).items():
            w.writerow([k, v])


def load_setup_csv(path: str) -> DaySetup:
    data: Dict[str, str] = {}
    with open(path, "r", newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        for row in r:
            if len(row) >= 2:
                data[row[0]] = row[1]

    def gf(key: str, default: float) -> float:
        v = br_float(data.get(key, str(default)))
        return default if v is None else float(v)

    def gs(key: str, default: str) -> str:
        v = data.get(key, default)
        return v if v is not None else default

    end_raw = data.get("end_odometer_km", "")
    end_val = br_float(end_raw) if end_raw else None

    return DaySetup(
        date_iso=gs("date_iso", date.today().isoformat()),
        start_odometer_km=gf("start_odometer_km", 0.0),
        avg_km_per_liter=gf("avg_km_per_liter", 10.0),
        fuel_type=gs("fuel_type", "gasolina"),
        fuel_price_per_liter=gf("fuel_price_per_liter", 0.0),

        app_fee_percent=gf("app_fee_percent", 0.0),
        app_fee_fixed=gf("app_fee_fixed", 0.0),
        cost_per_km_extra=gf("cost_per_km_extra", 0.0),
        fixed_costs_day=gf("fixed_costs_day", 0.0),

        min_gross_per_km=gf("min_gross_per_km", 2.0),
        min_net_profit=gf("min_net_profit", 5.0),
        min_net_per_hour=gf("min_net_per_hour", 25.0),

        target_net_day=gf("target_net_day", 0.0),
        target_net_per_hour=gf("target_net_per_hour", 0.0),

        end_odometer_km=end_val,
    )


def save_rides_csv(rides: List[Ride], path: str) -> None:
    fields = list(asdict(rides[0]).keys()) if rides else list(asdict(Ride(
        ride_id=0, timestamp_iso="", distance_km=0, gross_value=0, time_minutes=0, region="",
        app_fee_value=0, fuel_liters=0, fuel_cost=0, extra_km_cost=0, net_profit=0,
        gross_per_km=0, net_per_km=0, net_per_hour=0, rating=""
    )).keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for ride in rides:
            w.writerow(asdict(ride))


def load_rides_csv(path: str) -> List[Ride]:
    if not os.path.exists(path):
        return []
    rides: List[Ride] = []
    with open(path, "r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            rides.append(Ride(
                ride_id=int(row["ride_id"]),
                timestamp_iso=row["timestamp_iso"],
                distance_km=float(row["distance_km"]),
                gross_value=float(row["gross_value"]),
                time_minutes=float(row["time_minutes"]),
                region=row.get("region", "") or "",

                app_fee_value=float(row["app_fee_value"]),
                fuel_liters=float(row["fuel_liters"]),
                fuel_cost=float(row["fuel_cost"]),
                extra_km_cost=float(row["extra_km_cost"]),
                net_profit=float(row["net_profit"]),
                gross_per_km=float(row["gross_per_km"]),
                net_per_km=float(row["net_per_km"]),
                net_per_hour=float(row["net_per_hour"]),
                rating=row["rating"],
            ))
    return rides


def totals(setup: DaySetup, rides: List[Ride]) -> Dict[str, float]:
    total_distance = sum(r.distance_km for r in rides)
    total_gross = sum(r.gross_value for r in rides)
    total_minutes = sum(r.time_minutes for r in rides)

    total_app_fee = sum(r.app_fee_value for r in rides)
    total_fuel = sum(r.fuel_cost for r in rides)
    total_extra_km = sum(r.extra_km_cost for r in rides)

    total_net_before_fixed = sum(r.net_profit for r in rides)
    total_net = total_net_before_fixed - setup.fixed_costs_day

    hours = total_minutes / 60.0 if total_minutes > 0 else 0.0
    avg_gross_km = (total_gross / total_distance) if total_distance > 0 else 0.0
    avg_net_km = (total_net_before_fixed / total_distance) if total_distance > 0 else 0.0
    avg_net_h = (total_net_before_fixed / hours) if hours > 0 else 0.0

    return {
        "total_distance": total_distance,
        "total_gross": total_gross,
        "total_minutes": total_minutes,
        "total_app_fee": total_app_fee,
        "total_fuel": total_fuel,
        "total_extra_km": total_extra_km,
        "total_net_before_fixed": total_net_before_fixed,
        "fixed_costs_day": setup.fixed_costs_day,
        "total_net": total_net,
        "hours": hours,
        "avg_gross_km": avg_gross_km,
        "avg_net_km": avg_net_km,
        "avg_net_h": avg_net_h,
    }


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Uber/99 Helper - Decisor de Corridas (Dark Mode)")
        self.geometry("1120x700")
        self.minsize(980, 620)

        ensure_data_dir()
        self.default_setup_path = os.path.join(DATA_DIR, "setup_day.csv")
        self.default_rides_path = os.path.join(DATA_DIR, "rides_day.csv")

        self.setup: Optional[DaySetup] = None
        self.rides: List[Ride] = []

        self._apply_style()
        self._build_ui()
        self._try_load_default_session()

    # -------------------------
    # DARK MODE (somente estética)
    # -------------------------
    def _apply_style(self):
        style = ttk.Style(self)

        # Dark mode consistente
        try:
            style.theme_use("clam")  # o mais "customizável" pro dark
        except tk.TclError:
            pass

        # Paleta dark
        BG = "#0b1220"         # fundo geral
        CARD = "#0f172a"       # "cards"
        CARD2 = "#111c33"      # alternância
        FG = "#e5e7eb"         # texto
        MUTED = "#94a3b8"      # texto secundário
        ACCENT = "#3b82f6"     # destaque
        BORDER = "#1f2a44"     # borda sutil
        SELECT_BG = "#1d4ed8"  # seleção
        SELECT_FG = "#ffffff"

        self.configure(bg=BG)
        self.option_add("*Font", ("Segoe UI", 10))
        self.option_add("*Background", BG)
        self.option_add("*Foreground", FG)
        self.option_add("*insertBackground", FG)

        style.configure(".", background=BG, foreground=FG)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=FG)

        style.configure("TLabelframe", background=BG, foreground=FG, bordercolor=BORDER)
        style.configure("TLabelframe.Label", background=BG, foreground=FG, font=("Segoe UI", 10, "bold"))

        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=FG, padding=(14, 8), borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", CARD2)],
                  foreground=[("selected", FG)])

        style.configure("TEntry",
                        fieldbackground=CARD,
                        foreground=FG,
                        insertcolor=FG,
                        bordercolor=BORDER,
                        lightcolor=BORDER,
                        darkcolor=BORDER)
        style.configure("TCombobox",
                        fieldbackground=CARD,
                        foreground=FG,
                        arrowcolor=FG,
                        bordercolor=BORDER,
                        lightcolor=BORDER,
                        darkcolor=BORDER)
        style.map("TCombobox",
                  fieldbackground=[("readonly", CARD)],
                  foreground=[("readonly", FG)])

        style.configure("TButton", background=CARD2, foreground=FG, padding=(12, 8), bordercolor=BORDER)
        style.map("TButton",
                  background=[("active", "#182441"), ("pressed", "#223157")],
                  foreground=[("disabled", MUTED)])

        style.configure("TSeparator", background=BORDER)

        style.configure("Treeview",
                        background=CARD,
                        fieldbackground=CARD,
                        foreground=FG,
                        rowheight=28,
                        bordercolor=BORDER)
        style.configure("Treeview.Heading",
                        background=CARD2,
                        foreground=FG,
                        font=("Segoe UI", 10, "bold"))
        style.map("Treeview",
                  background=[("selected", SELECT_BG)],
                  foreground=[("selected", SELECT_FG)])

        self._dark = {
            "BG": BG, "CARD": CARD, "CARD2": CARD2, "FG": FG, "MUTED": MUTED,
            "ACCENT": ACCENT, "BORDER": BORDER, "SELECT_BG": SELECT_BG, "SELECT_FG": SELECT_FG
        }

    def _build_ui(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True)

        self.tab_setup = ttk.Frame(nb)
        self.tab_sim = ttk.Frame(nb)
        self.tab_rides = ttk.Frame(nb)
        self.tab_summary = ttk.Frame(nb)

        nb.add(self.tab_setup, text=" Cadastro do Dia")
        nb.add(self.tab_sim, text=" Simulador")
        nb.add(self.tab_rides, text=" Corridas")
        nb.add(self.tab_summary, text="Fechamento")

        self._build_setup_tab()
        self._build_sim_tab()
        self._build_rides_tab()
        self._build_summary_tab()

        self.status_var = tk.StringVar(value="Pronto.")
        status = ttk.Label(root, textvariable=self.status_var, anchor="w")
        status.pack(fill="x", pady=(8, 0))

    def _set_status(self, msg: str):
        self.status_var.set(msg)

    # -------------------------
    # Aba Setup
    # -------------------------
    def _build_setup_tab(self):
        frm = ttk.Frame(self.tab_setup, padding=12)
        frm.pack(fill="both", expand=True)

        left = ttk.LabelFrame(frm, text="Dados do veículo / combustível", padding=10)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))

        right = ttk.LabelFrame(frm, text="Custos / Regras / Metas", padding=10)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 8))

        frm.columnconfigure(0, weight=1)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(0, weight=1)

        self.v_date = tk.StringVar(value=date.today().isoformat())
        self.v_odo = tk.StringVar(value="")
        self.v_kml = tk.StringVar(value="")
        self.v_fuel_type = tk.StringVar(value="gasolina")
        self.v_fuel_price = tk.StringVar(value="")

        row = 0
        ttk.Label(left, text="Data (YYYY-MM-DD):").grid(row=row, column=0, sticky="w")
        ttk.Entry(left, textvariable=self.v_date).grid(row=row, column=1, sticky="ew", padx=(8, 0))
        row += 1

        ttk.Label(left, text="Hodômetro inicial (km):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(left, textvariable=self.v_odo).grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        row += 1

        ttk.Label(left, text="Consumo médio (km/L):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(left, textvariable=self.v_kml).grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        row += 1

        ttk.Label(left, text="Combustível:").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Combobox(left, textvariable=self.v_fuel_type, values=["gasolina", "etanol", "diesel"], state="readonly")\
            .grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        row += 1

        ttk.Label(left, text="Preço do combustível (R$/L):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(left, textvariable=self.v_fuel_price).grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        left.columnconfigure(1, weight=1)

        self.v_app_fee_percent = tk.StringVar(value="0")
        self.v_app_fee_fixed = tk.StringVar(value="0")
        self.v_cost_per_km_extra = tk.StringVar(value="0")
        self.v_fixed_costs_day = tk.StringVar(value="0")

        self.v_min_gross_km = tk.StringVar(value="2,00")
        self.v_min_net_profit = tk.StringVar(value="5,00")
        self.v_min_net_hour = tk.StringVar(value="25,00")

        self.v_target_net_day = tk.StringVar(value="0")
        self.v_target_net_hour = tk.StringVar(value="0")

        r = 0
        ttk.Label(right, text="Taxa do app (% do bruto):").grid(row=r, column=0, sticky="w")
        ttk.Entry(right, textvariable=self.v_app_fee_percent).grid(row=r, column=1, sticky="ew", padx=(8, 0))
        r += 1

        ttk.Label(right, text="Taxa fixa por corrida (R$):").grid(row=r, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(right, textvariable=self.v_app_fee_fixed).grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        r += 1

        ttk.Label(right, text="Custo extra por km (R$/km):").grid(row=r, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(right, textvariable=self.v_cost_per_km_extra).grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        r += 1

        ttk.Label(right, text="Custos fixos do dia (R$):").grid(row=r, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(right, textvariable=self.v_fixed_costs_day).grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        r += 1

        ttk.Separator(right, orient="horizontal").grid(row=r, column=0, columnspan=2, sticky="ew", pady=14)
        r += 1

        ttk.Label(right, text="Mínimo bruto por km (R$/km):").grid(row=r, column=0, sticky="w")
        ttk.Entry(right, textvariable=self.v_min_gross_km).grid(row=r, column=1, sticky="ew", padx=(8, 0))
        r += 1

        ttk.Label(right, text="Mínimo lucro líquido (R$):").grid(row=r, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(right, textvariable=self.v_min_net_profit).grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        r += 1

        ttk.Label(right, text="Mínimo líquido por hora (R$/h):").grid(row=r, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(right, textvariable=self.v_min_net_hour).grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        r += 1

        ttk.Separator(right, orient="horizontal").grid(row=r, column=0, columnspan=2, sticky="ew", pady=14)
        r += 1

        ttk.Label(right, text="Meta lucro líquido do dia (R$) [0 desativa]:").grid(row=r, column=0, sticky="w")
        ttk.Entry(right, textvariable=self.v_target_net_day).grid(row=r, column=1, sticky="ew", padx=(8, 0))
        r += 1

        ttk.Label(right, text="Meta líquido por hora (R$/h) [0 desativa]:").grid(row=r, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(right, textvariable=self.v_target_net_hour).grid(row=r, column=1, sticky="ew", padx=(8, 0), pady=(8, 0))
        right.columnconfigure(1, weight=1)

        btns = ttk.Frame(frm)
        btns.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        btns.columnconfigure(0, weight=1)

        ttk.Button(btns, text="💾 Salvar cadastro do dia", command=self.save_setup).pack(side="left")
        ttk.Button(btns, text="📂 Carregar setup (CSV)", command=self.load_setup_dialog).pack(side="left", padx=8)
        ttk.Button(btns, text="📂 Carregar corridas (CSV)", command=self.load_rides_dialog).pack(side="left")
        ttk.Button(btns, text="🧹 Nova sessão (limpar)", command=self.reset_session).pack(side="right")

        note = ttk.Label(frm, text="Dica: preencha o cadastro do dia primeiro. Depois use Simulador ou registre corridas.",
                         foreground=self._dark["MUTED"])
        note.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def _validate_setup_fields(self) -> DaySetup:
        d = self.v_date.get().strip() or date.today().isoformat()

        odo = br_float(self.v_odo.get())
        kml = br_float(self.v_kml.get())
        fuel_price = br_float(self.v_fuel_price.get())

        if odo is None or odo < 0:
            raise ValueError("Hodômetro inicial inválido.")
        if kml is None or kml <= 0:
            raise ValueError("Consumo (km/L) inválido.")
        if fuel_price is None or fuel_price < 0:
            raise ValueError("Preço do combustível inválido.")

        app_fee_percent = br_float(self.v_app_fee_percent.get())
        app_fee_fixed = br_float(self.v_app_fee_fixed.get())
        cost_per_km_extra = br_float(self.v_cost_per_km_extra.get())
        fixed_costs_day = br_float(self.v_fixed_costs_day.get())

        min_gross_km = br_float(self.v_min_gross_km.get())
        min_net_profit = br_float(self.v_min_net_profit.get())
        min_net_hour = br_float(self.v_min_net_hour.get())

        target_net_day = br_float(self.v_target_net_day.get())
        target_net_hour = br_float(self.v_target_net_hour.get())

        for name, val, allow_zero, minv in [
            ("Taxa %", app_fee_percent, True, 0),
            ("Taxa fixa", app_fee_fixed, True, 0),
            ("Custo extra/km", cost_per_km_extra, True, 0),
            ("Custos fixos do dia", fixed_costs_day, True, 0),
            ("Mínimo bruto/km", min_gross_km, True, 0),
            ("Mínimo lucro líquido", min_net_profit, True, 0),
            ("Mínimo líquido/hora", min_net_hour, True, 0),
            ("Meta líquido dia", target_net_day, True, 0),
            ("Meta líquido/hora", target_net_hour, True, 0),
        ]:
            if val is None:
                raise ValueError(f"{name} inválido.")
            if val < minv:
                raise ValueError(f"{name} deve ser >= {minv}.")

        return DaySetup(
            date_iso=d,
            start_odometer_km=float(odo),
            avg_km_per_liter=float(kml),
            fuel_type=self.v_fuel_type.get().strip() or "gasolina",
            fuel_price_per_liter=float(fuel_price),

            app_fee_percent=float(app_fee_percent),
            app_fee_fixed=float(app_fee_fixed),
            cost_per_km_extra=float(cost_per_km_extra),
            fixed_costs_day=float(fixed_costs_day),

            min_gross_per_km=float(min_gross_km),
            min_net_profit=float(min_net_profit),
            min_net_per_hour=float(min_net_hour),

            target_net_day=float(target_net_day),
            target_net_per_hour=float(target_net_hour),
        )

    def save_setup(self):
        try:
            self.setup = self._validate_setup_fields()
            save_setup_csv(self.setup, self.default_setup_path)
            self._set_status("Cadastro do dia salvo.")
            messagebox.showinfo("OK", "Cadastro do dia salvo em ./data/setup_day.csv")
            self._refresh_summary()
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def load_setup_dialog(self):
        path = filedialog.askopenfilename(
            title="Carregar setup (CSV)",
            filetypes=[("CSV", "*.csv"), ("Todos", "*.*")]
        )
        if not path:
            return
        try:
            setup = load_setup_csv(path)
            self._apply_setup_to_fields(setup)
            self.setup = setup
            self._set_status("Setup carregado.")
            messagebox.showinfo("OK", f"Setup carregado:\n{path}")
            self._refresh_summary()
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao carregar setup.\n{e}")

    def _apply_setup_to_fields(self, setup: DaySetup):
        self.v_date.set(setup.date_iso)
        self.v_odo.set(str(setup.start_odometer_km))
        self.v_kml.set(str(setup.avg_km_per_liter))
        self.v_fuel_type.set(setup.fuel_type)
        self.v_fuel_price.set(str(setup.fuel_price_per_liter))

        self.v_app_fee_percent.set(str(setup.app_fee_percent))
        self.v_app_fee_fixed.set(str(setup.app_fee_fixed))
        self.v_cost_per_km_extra.set(str(setup.cost_per_km_extra))
        self.v_fixed_costs_day.set(str(setup.fixed_costs_day))

        self.v_min_gross_km.set(str(setup.min_gross_per_km))
        self.v_min_net_profit.set(str(setup.min_net_profit))
        self.v_min_net_hour.set(str(setup.min_net_per_hour))

        self.v_target_net_day.set(str(setup.target_net_day))
        self.v_target_net_hour.set(str(setup.target_net_per_hour))

    def reset_session(self):
        if messagebox.askyesno("Confirmar", "Isso vai limpar setup e corridas do dia (na memória).\nDeseja continuar?"):
            self.setup = None
            self.rides = []
            self._clear_setup_fields()
            self._refresh_rides_table()
            self._refresh_summary()
            self._set_status("Sessão limpa.")

    def _clear_setup_fields(self):
        self.v_date.set(date.today().isoformat())
        self.v_odo.set("")
        self.v_kml.set("")
        self.v_fuel_type.set("gasolina")
        self.v_fuel_price.set("")
        self.v_app_fee_percent.set("0")
        self.v_app_fee_fixed.set("0")
        self.v_cost_per_km_extra.set("0")
        self.v_fixed_costs_day.set("0")
        self.v_min_gross_km.set("2,00")
        self.v_min_net_profit.set("5,00")
        self.v_min_net_hour.set("25,00")
        self.v_target_net_day.set("0")
        self.v_target_net_hour.set("0")

    # -------------------------
    # Aba Simulador
    # -------------------------
    def _build_sim_tab(self):
        frm = ttk.Frame(self.tab_sim, padding=12)
        frm.pack(fill="both", expand=True)

        box = ttk.LabelFrame(frm, text="Simular corrida (antes de aceitar)", padding=10)
        box.pack(fill="x")

        self.sim_dist = tk.StringVar(value="")
        self.sim_gross = tk.StringVar(value="")
        self.sim_time = tk.StringVar(value="")
        self.sim_region = tk.StringVar(value="")

        grid = ttk.Frame(box)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)

        ttk.Label(grid, text="Distância (km):").grid(row=0, column=0, sticky="w")
        ttk.Entry(grid, textvariable=self.sim_dist).grid(row=0, column=1, sticky="ew", padx=8)

        ttk.Label(grid, text="Valor bruto (R$):").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(grid, textvariable=self.sim_gross).grid(row=1, column=1, sticky="ew", padx=8, pady=(8, 0))

        ttk.Label(grid, text="Tempo (min):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(grid, textvariable=self.sim_time).grid(row=2, column=1, sticky="ew", padx=8, pady=(8, 0))

        ttk.Label(grid, text="Região (opcional):").grid(row=3, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(grid, textvariable=self.sim_region).grid(row=3, column=1, sticky="ew", padx=8, pady=(8, 0))

        btns = ttk.Frame(box)
        btns.pack(fill="x", pady=(12, 0))

        ttk.Button(btns, text="🧪 Simular", command=self.simulate).pack(side="left")
        ttk.Button(btns, text="➕ Registrar essa corrida", command=self.register_from_sim).pack(side="left", padx=8)

        out = ttk.LabelFrame(frm, text="Resultado", padding=10)
        out.pack(fill="both", expand=True, pady=(12, 0))

        self.sim_text = tk.Text(out, height=16, wrap="word", bd=0, padx=10, pady=10)
        self.sim_text.pack(fill="both", expand=True)

        c = self._dark
        self.sim_text.configure(
            state="disabled",
            bg=c["CARD"],
            fg=c["FG"],
            insertbackground=c["FG"],
            selectbackground=c["SELECT_BG"],
            selectforeground=c["SELECT_FG"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=c["BORDER"],
            highlightcolor=c["BORDER"]
        )

    def _get_setup_or_raise(self) -> DaySetup:
        if self.setup is None:
            self.setup = self._validate_setup_fields()
        return self.setup

    def _read_sim_fields(self) -> Dict[str, Any]:
        dist = br_float(self.sim_dist.get())
        gross = br_float(self.sim_gross.get())
        tmin = br_float(self.sim_time.get())
        region = self.sim_region.get().strip()

        if dist is None or dist <= 0:
            raise ValueError("Distância inválida.")
        if gross is None or gross < 0:
            raise ValueError("Valor bruto inválido.")
        if tmin is None or tmin <= 0:
            raise ValueError("Tempo inválido.")
        return {"dist": float(dist), "gross": float(gross), "tmin": float(tmin), "region": region}

    def simulate(self):
        try:
            setup = self._get_setup_or_raise()
            s = self._read_sim_fields()
            calc = compute_ride(setup, s["dist"], s["gross"], s["tmin"])
            rating = classify(setup, calc["gross_per_km"], calc["net_profit"], calc["net_per_hour"])

            lines = []
            lines.append(f"Classificação: {rating}")
            lines.append(f"Distância: {fmt_num(s['dist'])} km")
            lines.append(f"Tempo: {fmt_num(s['tmin'])} min")
            lines.append(f"Bruto: {fmt_money(s['gross'])}")
            lines.append("")
            lines.append(f"Taxa do app: {fmt_money(calc['app_fee_value'])}  ( {setup.app_fee_percent}% + {fmt_money(setup.app_fee_fixed)} )")
            lines.append(f"Combustível: {fmt_num(calc['fuel_liters'], 3)} L  |  Custo: {fmt_money(calc['fuel_cost'])}")
            lines.append(f"Custo extra (R$/km): {fmt_money(calc['extra_km_cost'])}  ( {fmt_money(setup.cost_per_km_extra)}/km )")
            lines.append("")
            lines.append(f"Lucro líquido estimado: {fmt_money(calc['net_profit'])}")
            lines.append(f"Bruto por km: {fmt_money(calc['gross_per_km'])}")
            lines.append(f"Líquido por km: {fmt_money(calc['net_per_km'])}")
            lines.append(f"Líquido por hora: {fmt_money(calc['net_per_hour'])}")
            lines.append("")
            lines.append("Regras (mínimos):")
            lines.append(f" - Bruto/km >= {fmt_money(setup.min_gross_per_km)}")
            lines.append(f" - Lucro líquido >= {fmt_money(setup.min_net_profit)}")
            lines.append(f" - Líquido/h >= {fmt_money(setup.min_net_per_hour)}")

            self._set_sim_output("\n".join(lines))
            self._set_status("Simulação concluída.")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def register_from_sim(self):
        try:
            setup = self._get_setup_or_raise()
            s = self._read_sim_fields()
            self._register_ride(setup, s["dist"], s["gross"], s["tmin"], s["region"])
            messagebox.showinfo("OK", "Corrida registrada e salva.")
            self._refresh_rides_table()
            self._refresh_summary()
            self._set_status("Corrida registrada (via simulador).")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def _set_sim_output(self, text: str):
        self.sim_text.configure(state="normal")
        self.sim_text.delete("1.0", "end")
        self.sim_text.insert("1.0", text)
        self.sim_text.configure(state="disabled")

    # -------------------------
    # Aba Corridas
    # -------------------------
    def _build_rides_tab(self):
        frm = ttk.Frame(self.tab_rides, padding=12)
        frm.pack(fill="both", expand=True)

        top = ttk.LabelFrame(frm, text="Registrar corrida (direto)", padding=10)
        top.pack(fill="x")

        self.ride_dist = tk.StringVar(value="")
        self.ride_gross = tk.StringVar(value="")
        self.ride_time = tk.StringVar(value="")
        self.ride_region = tk.StringVar(value="")

        g = ttk.Frame(top)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        g.columnconfigure(3, weight=1)

        ttk.Label(g, text="Distância (km):").grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.ride_dist).grid(row=0, column=1, sticky="ew", padx=8)

        ttk.Label(g, text="Valor bruto (R$):").grid(row=0, column=2, sticky="w")
        ttk.Entry(g, textvariable=self.ride_gross).grid(row=0, column=3, sticky="ew", padx=8)

        ttk.Label(g, text="Tempo (min):").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(g, textvariable=self.ride_time).grid(row=1, column=1, sticky="ew", padx=8, pady=(8, 0))

        ttk.Label(g, text="Região:").grid(row=1, column=2, sticky="w", pady=(8, 0))
        ttk.Entry(g, textvariable=self.ride_region).grid(row=1, column=3, sticky="ew", padx=8, pady=(8, 0))

        btns = ttk.Frame(top)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="➕ Registrar corrida", command=self.register_direct).pack(side="left")
        ttk.Button(btns, text="🗑️ Remover corrida selecionada", command=self.delete_selected).pack(side="left", padx=8)
        ttk.Button(btns, text="💾 Salvar corridas (CSV)", command=self.save_rides).pack(side="left")
        ttk.Button(btns, text="📂 Exportar corridas como...", command=self.export_rides_dialog).pack(side="right")

        table_box = ttk.LabelFrame(frm, text="Corridas registradas", padding=10)
        table_box.pack(fill="both", expand=True, pady=(12, 0))

        cols = ("id", "hora", "rating", "km", "bruto", "taxa", "comb", "extra_km", "liquido", "liq_km", "liq_h", "regiao")
        self.tree = ttk.Treeview(table_box, columns=cols, show="headings", height=12)

        headings = {
            "id": "#",
            "hora": "Hora",
            "rating": "Class.",
            "km": "KM",
            "bruto": "Bruto",
            "taxa": "Taxa App",
            "comb": "Comb.",
            "extra_km": "Extra/km",
            "liquido": "Líquido",
            "liq_km": "Líquido/km",
            "liq_h": "Líquido/h",
            "regiao": "Região",
        }
        for c in cols:
            self.tree.heading(c, text=headings[c])
            self.tree.column(c, width=90 if c not in ("regiao",) else 160, anchor="center")

        self.tree.column("rating", width=110)
        self.tree.column("hora", width=90)
        self.tree.column("id", width=50)

        c = self._dark
        self.tree.tag_configure("odd", background=c["CARD"])
        self.tree.tag_configure("even", background=c["CARD2"])

        vsb = ttk.Scrollbar(table_box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def register_direct(self):
        try:
            setup = self._get_setup_or_raise()
            dist = br_float(self.ride_dist.get())
            gross = br_float(self.ride_gross.get())
            tmin = br_float(self.ride_time.get())
            region = (self.ride_region.get().strip() or "")

            if dist is None or dist <= 0:
                raise ValueError("Distância inválida.")
            if gross is None or gross < 0:
                raise ValueError("Valor bruto inválido.")
            if tmin is None or tmin <= 0:
                raise ValueError("Tempo inválido.")

            self._register_ride(setup, float(dist), float(gross), float(tmin), region)
            self._refresh_rides_table()
            self._refresh_summary()
            self._set_status("Corrida registrada.")
            messagebox.showinfo("OK", "Corrida registrada.")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def _register_ride(self, setup: DaySetup, dist: float, gross: float, tmin: float, region: str):
        calc = compute_ride(setup, dist, gross, tmin)
        rating = classify(setup, calc["gross_per_km"], calc["net_profit"], calc["net_per_hour"])

        rid = len(self.rides) + 1
        ride = Ride(
            ride_id=rid,
            timestamp_iso=datetime.now().isoformat(timespec="seconds"),
            distance_km=dist,
            gross_value=gross,
            time_minutes=tmin,
            region=region,

            app_fee_value=calc["app_fee_value"],
            fuel_liters=calc["fuel_liters"],
            fuel_cost=calc["fuel_cost"],
            extra_km_cost=calc["extra_km_cost"],
            net_profit=calc["net_profit"],
            gross_per_km=calc["gross_per_km"],
            net_per_km=calc["net_per_km"],
            net_per_hour=calc["net_per_hour"],
            rating=rating,
        )

        self.rides.append(ride)
        save_setup_csv(setup, self.default_setup_path)
        save_rides_csv(self.rides, self.default_rides_path)

    def _refresh_rides_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for i, r in enumerate(self.rides):
            t = r.timestamp_iso.split("T")[-1]
            tag = "even" if i % 2 == 0 else "odd"
            self.tree.insert("", "end", values=(
                r.ride_id,
                t,
                r.rating,
                fmt_num(r.distance_km),
                fmt_money(r.gross_value),
                fmt_money(r.app_fee_value),
                fmt_money(r.fuel_cost),
                fmt_money(r.extra_km_cost),
                fmt_money(r.net_profit),
                fmt_money(r.net_per_km),
                fmt_money(r.net_per_hour),
                r.region or "",
            ), tags=(tag,))

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma corrida na tabela.")
            return
        if not messagebox.askyesno("Confirmar", "Remover a corrida selecionada?"):
            return

        item = sel[0]
        values = self.tree.item(item, "values")
        ride_id = int(values[0])

        self.rides = [r for r in self.rides if r.ride_id != ride_id]
        for i, r in enumerate(self.rides, start=1):
            r.ride_id = i

        save_rides_csv(self.rides, self.default_rides_path)
        self._refresh_rides_table()
        self._refresh_summary()
        self._set_status("Corrida removida.")

    def save_rides(self):
        try:
            if self.setup is None:
                self.setup = self._validate_setup_fields()
            save_setup_csv(self.setup, self.default_setup_path)
            save_rides_csv(self.rides, self.default_rides_path)
            self._set_status("Corridas salvas.")
            messagebox.showinfo("OK", "Salvo em ./data/setup_day.csv e ./data/rides_day.csv")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def export_rides_dialog(self):
        path = filedialog.asksaveasfilename(
            title="Exportar corridas",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")]
        )
        if not path:
            return
        try:
            save_rides_csv(self.rides, path)
            self._set_status("Exportação concluída.")
            messagebox.showinfo("OK", f"Exportado:\n{path}")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def load_rides_dialog(self):
        path = filedialog.askopenfilename(
            title="Carregar corridas (CSV)",
            filetypes=[("CSV", "*.csv"), ("Todos", "*.*")]
        )
        if not path:
            return
        try:
            self.rides = load_rides_csv(path)
            messagebox.showinfo("OK", f"Corridas carregadas:\n{path}")
            self._refresh_rides_table()
            self._refresh_summary()
            self._set_status("Corridas carregadas.")
        except Exception as e:
            messagebox.showerror("Erro", f"Falha ao carregar corridas.\n{e}")

    # -------------------------
    # Aba Fechamento
    # -------------------------
    def _build_summary_tab(self):
        frm = ttk.Frame(self.tab_summary, padding=12)
        frm.pack(fill="both", expand=True)

        top = ttk.LabelFrame(frm, text="Fechamento do dia", padding=10)
        top.pack(fill="x")

        self.v_end_odo = tk.StringVar(value="")
        g = ttk.Frame(top)
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)

        ttk.Label(g, text="Hodômetro final (km) (opcional):").grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.v_end_odo).grid(row=0, column=1, sticky="ew", padx=8)

        btns = ttk.Frame(top)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="✅ Aplicar hodômetro final", command=self.apply_end_odometer).pack(side="left")
        ttk.Button(btns, text="🔄 Atualizar resumo", command=self._refresh_summary).pack(side="left", padx=8)
        ttk.Button(btns, text="📄 Exportar resumo (TXT)", command=self.export_summary_txt).pack(side="right")

        out = ttk.LabelFrame(frm, text="Resumo", padding=10)
        out.pack(fill="both", expand=True, pady=(12, 0))

        self.sum_text = tk.Text(out, wrap="word", bd=0, padx=10, pady=10)
        self.sum_text.pack(fill="both", expand=True)

        c = self._dark
        self.sum_text.configure(
            state="disabled",
            bg=c["CARD"],
            fg=c["FG"],
            insertbackground=c["FG"],
            selectbackground=c["SELECT_BG"],
            selectforeground=c["SELECT_FG"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=c["BORDER"],
            highlightcolor=c["BORDER"]
        )

    def apply_end_odometer(self):
        try:
            setup = self._get_setup_or_raise()
            endv = br_float(self.v_end_odo.get().strip())
            if endv is None:
                setup.end_odometer_km = None
            else:
                if endv < setup.start_odometer_km:
                    raise ValueError("Hodômetro final não pode ser menor que o inicial.")
                setup.end_odometer_km = float(endv)
            save_setup_csv(setup, self.default_setup_path)
            self._refresh_summary()
            self._set_status("Hodômetro final aplicado.")
            messagebox.showinfo("OK", "Hodômetro final aplicado.")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def export_summary_txt(self):
        path = filedialog.asksaveasfilename(
            title="Exportar resumo do dia",
            defaultextension=".txt",
            filetypes=[("TXT", "*.txt")]
        )
        if not path:
            return
        txt = self._build_summary_text()
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(txt)
            self._set_status("Resumo exportado.")
            messagebox.showinfo("OK", f"Resumo exportado:\n{path}")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def _build_summary_text(self) -> str:
        if self.setup is None:
            return "Cadastre o dia na aba 'Cadastro do Dia'."
        t = totals(self.setup, self.rides)

        lines = []
        lines.append("========= FECHAMENTO DO DIA =========")
        lines.append(f"Data: {self.setup.date_iso}")
        lines.append(f"Combustível: {self.setup.fuel_type} | Preço/L: {fmt_money(self.setup.fuel_price_per_liter)}")
        lines.append(f"Consumo: {fmt_num(self.setup.avg_km_per_liter)} km/L")
        lines.append("")
        lines.append("Custos configurados:")
        lines.append(f" - Taxa do app: {fmt_num(self.setup.app_fee_percent)}% + {fmt_money(self.setup.app_fee_fixed)} por corrida")
        lines.append(f" - Custo extra/km: {fmt_money(self.setup.cost_per_km_extra)} por km")
        lines.append(f" - Custos fixos do dia: {fmt_money(self.setup.fixed_costs_day)}")
        lines.append("")
        lines.append(f"Corridas: {len(self.rides)}")
        lines.append(f"KM (somando corridas): {fmt_num(t['total_distance'])} km")
        if self.setup.end_odometer_km is not None:
            odokm = self.setup.end_odometer_km - self.setup.start_odometer_km
            lines.append(f"KM hodômetro (início->fim): {fmt_num(odokm)} km")
        lines.append(f"Tempo total (corridas): {fmt_num(t['hours'])} h")
        lines.append("")
        lines.append("Totais:")
        lines.append(f" - Bruto: {fmt_money(t['total_gross'])}")
        lines.append(f" - Taxas app: {fmt_money(t['total_app_fee'])}")
        lines.append(f" - Combustível: {fmt_money(t['total_fuel'])}")
        lines.append(f" - Extra/km: {fmt_money(t['total_extra_km'])}")
        lines.append(f" - Líquido (antes fixos): {fmt_money(t['total_net_before_fixed'])}")
        lines.append(f" - Fixos do dia: {fmt_money(t['fixed_costs_day'])}")
        lines.append(f" - Líquido final: {fmt_money(t['total_net'])}")
        lines.append("")
        lines.append("Médias (base líquida antes de fixos):")
        lines.append(f" - Bruto/km: {fmt_money(t['avg_gross_km'])}")
        lines.append(f" - Líquido/km: {fmt_money(t['avg_net_km'])}")
        lines.append(f" - Líquido/h: {fmt_money(t['avg_net_h'])}")

        if self.setup.target_net_day > 0:
            remaining = self.setup.target_net_day - t["total_net"]
            lines.append("")
            lines.append("Meta de lucro líquido do dia:")
            lines.append(f" - Meta: {fmt_money(self.setup.target_net_day)}")
            lines.append(f" - Atual: {fmt_money(t['total_net'])}")
            if remaining > 0:
                lines.append(f" - Falta: {fmt_money(remaining)}")
            else:
                lines.append(f" - ✅ Meta batida! (sobrou {fmt_money(-remaining)})")

        if self.setup.target_net_per_hour > 0 and t["hours"] > 0:
            lines.append("")
            lines.append("Meta de líquido por hora:")
            lines.append(f" - Meta: {fmt_money(self.setup.target_net_per_hour)}")
            lines.append(f" - Atual: {fmt_money(t['avg_net_h'])}")

        lines.append("=====================================")
        return "\n".join(lines)

    def _refresh_summary(self):
        txt = self._build_summary_text()
        self.sum_text.configure(state="normal")
        self.sum_text.delete("1.0", "end")
        self.sum_text.insert("1.0", txt)
        self.sum_text.configure(state="disabled")

    # -------------------------
    # Boot / load default
    # -------------------------
    def _try_load_default_session(self):
        try:
            if os.path.exists(self.default_setup_path):
                setup = load_setup_csv(self.default_setup_path)
                self.setup = setup
                self._apply_setup_to_fields(setup)
            if os.path.exists(self.default_rides_path):
                self.rides = load_rides_csv(self.default_rides_path)
            self._refresh_rides_table()
            self._refresh_summary()
        except Exception:
            self.setup = None
            self.rides = []
            self._refresh_rides_table()
            self._refresh_summary()


if __name__ == "__main__":
    App().mainloop()
