"""
===============================================================================
UNIVERSIDAD TECNOLÓGICA NACIONAL - FACULTAD REGIONAL BUENOS AIRES
CÁTEDRA DE TECNOLOGÍAS DE LA AUTOMATIZACIÓN / TEORÍA DE CONTROL (K-4521)
Cátedra Civale

SIMULADOR INTERACTIVO DE ESCRITORIO EN TIEMPO REAL (TKINTER + MATPLOTLIB)
Control de Lazo Cerrado para Administración de CPU Mediante DVFS
Integrantes: Garmon, Gonzalo Gabriel & Fernandez Cruz, Mateo

Características principales:
  - Escala temporal explícita: 1 paso de simulación (Δt = 1.0 s) equivale a
    1.0 segundo real de operación del servidor (modo 1x = Tiempo Real 1:1,
    con opciones 0.5x cámara lenta y 2x..20x acelerado sin alterar Δt).
  - Sintonización en caliente SIN reiniciar la simulación (ni en vivo ni en pausa).
  - Control de ejecución: Iniciar, Pausar, Avanzar paso a paso (+1 s), +60 s,
    Lote 300 s, Reiniciar, Exportar CSV/TXT y Múltiples Ventanas.
  - Comparativa simultánea en vivo (Lazo A vs. Lazo B bajo las mismas
    perturbaciones) y comparativa superpuesta de corridas guardadas (Snapshots).
===============================================================================
"""

import os
import sys
import copy
import datetime
import numpy as np
import pandas as pd

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
except ImportError as exc:
    sys.stderr.write(
        "ERROR: No se encontró el módulo 'tkinter' en esta instalación de Python.\n"
        " - En Windows / instalador oficial de python.org viene incluido por defecto.\n"
        " - En macOS con Homebrew ejecute: brew install python-tk\n"
        " - En Ubuntu/Debian ejecute: sudo apt-get install python3-tk\n"
        f"Detalle: {exc}\n"
    )
    sys.exit(1)

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.collections import LineCollection
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


# =============================================================================
# CONSTANTES FÍSICAS DEL MODELO (IDÉNTICAS AL INFORME Y A simulacion.py)
# =============================================================================
DELTA_T_SEG = 1.0          # 1 paso discreto = Δt = 1.0 segundo real del proceso
FACTOR_CAPACIDAD_GHZ = 2500.0  # req/s evacuadas por cada GHz al 100% de CPU
TAU_PLANTA = 4.0           # Constante de tiempo de planta Gp(s) = K / (tau*s + 1)
A_ZOH = float(np.exp(-DELTA_T_SEG / TAU_PLANTA))  # Retenedor ZOH: e^(-1/4) ≈ 0.7788
VOLTAJE_MAX = 5.0          # Normalización eléctrica: 0 V = 0% CPU, 5 V = 100% CPU
LIMITE_TERMICO = 90.0      # Disparo de señal de hardware PROCHOT# (°C)
FACTOR_THROTTLING = 0.60   # Degradación al 60% de capacidad en contingencia térmica
TOPE_FREC_THROTTLING = 2.60  # Frecuencia máxima segura bajo Thermal Throttling (GHz)

SPEED_OPTIONS = [
    ("0.5x — Cámara lenta (2.0 s/paso)", 2000, 1, 0.5),
    ("1x — Tiempo Real (1.0 s/paso)", 1000, 1, 1.0),
    ("2x — Acelerado (0.5 s/paso)", 500, 1, 2.0),
    ("5x — Rápido (0.2 s/paso)", 200, 1, 5.0),
    ("10x — Muy rápido (0.1 s/paso)", 100, 1, 10.0),
    ("20x — Ultra rápido (0.05 s/paso)", 50, 2, 20.0),
]

WINDOW_OPTIONS = [
    ("Últimos 100 s", 100),
    ("Últimos 200 s", 200),
    ("Últimos 300 s", 300),
    ("Todo el historial", 0),
]

AUTOPAUSE_OPTIONS = [
    ("Auto-pausa: Desactivada", "none"),
    ("Auto-pausa: Cualquier falla", "any"),
    ("Auto-pausa: Crítico (Umbral/PROCHOT#)", "critical"),
    ("Auto-pausa: Al detectar DoS", "dos"),
    ("Auto-pausa: Al detectar Térmica", "thermal"),
]

THEMES = {
    "dark": {
        "app_bg": "#0b1120",
        "header_bg": "#060a14",
        "header_fg": "#f8fafc",
        "header_sub": "#94a3b8",
        "clock_bg": "#172236",
        "clock_fg": "#38bdf8",
        "card_bg": "#131c2e",
        "card_border": "#263349",
        "card_alt": "#182234",
        "divider": "#1e293b",
        "fg": "#f1f5f9",
        "fg_muted": "#94a3b8",
        "fg_sub": "#cbd5e1",
        "tab_bg": "#162033",
        "tab_fg": "#94a3b8",
        "btn_bg": "#1e293b",
        "btn_active": "#293548",
        "btn_border": "#334155",
        "accent_bg": "#3b82f6",
        "accent_active": "#2563eb",
        "accent_border": "#2563eb",
        "input_bg": "#1e293b",
        "input_fg": "#f8fafc",
        "trough": "#263349",
        "sash": "#1e293b",
        "grid": "#243247",
        "spine": "#334155",
        "tick": "#94a3b8",
        "axis_label": "#cbd5e1",
        "title": "#f8fafc",
        "legend_bg": "#0f172a",
        "legend_edge": "#334155",
        "deadband": "#eab308",
        "deadband_alpha": 0.14,
        "cpu_norm": "#60a5fa",
        "cpu_dos": "#fb923c",
        "cpu_crit": "#f87171",
        "cpu_fill": "#ef4444",
        "cpu_fill_alpha": 0.28,
        "setpoint": "#2dd4bf",
        "umbral": "#f87171",
        "ceil": "#64748b",
        "req": "#a78bfa",
        "temp": "#fb7185",
        "prochot": "#f43f5e",
        "dvfs": "#4ade80",
        "fmax": "#22c55e",
        "th_cap": "#fbbf24",
        "fmin": "#94a3b8",
        "pid_p": "#60a5fa",
        "pid_i": "#4ade80",
        "pid_d": "#c084fc",
        "pid_u": "#f8fafc",
        "cmp_a": "#60a5fa",
        "cmp_b": "#fb923c",
        "dos_span": "#f97316",
        "th_span": "#ef4444",
        "dos_badge_bg": "#431407",
        "dos_badge_fg": "#fed7aa",
        "dos_badge_edge": "#fb923c",
        "crit_badge_bg": "#450a0a",
        "crit_badge_fg": "#fecaca",
        "crit_badge_edge": "#f87171",
        "tooltip_norm_bg": "#0f172a",
        "tooltip_dos_bg": "#2b1206",
        "tooltip_crit_bg": "#2f0b0b",
        "tooltip_sub_bg": "#0b2239",
        "tooltip_band_bg": "#08271b",
        "log_bg": "#0f172a",
        "log_fg": "#e2e8f0",
        "log_tags": {
            "normal": ("#4ade80", "#0f172a"),
            "alerta": ("#fdba74", "#431407"),
            "critico": ("#fca5a5", "#450a0a"),
            "sub": ("#38bdf8", "#0f172a"),
            "evento": ("#2dd4bf", "#042f2e"),
        },
        "badges": {
            "LISTO": {"bg": "#1e293b", "fg": "#cbd5e1", "label": "● LISTO"},
            "NORMAL": {"bg": "#064e3b", "fg": "#6ee7b7", "label": "● NORMAL (EN BANDA)"},
            "ALERTA": {"bg": "#7c2d12", "fg": "#fdba74", "label": "▲ ALERTA SOBRECARGA"},
            "CRÍTICO": {"bg": "#7f1d1d", "fg": "#fca5a5", "label": "■ CRÍTICO (THROTTLING)"},
            "UMBRAL": {"bg": "#7f1d1d", "fg": "#fca5a5", "label": "■ FALLA: CPU ≥ UMBRAL"},
            "SUBUTILIZADO": {"bg": "#0c4a6e", "fg": "#7dd3fc", "label": "▼ SUBUTILIZADO (AHORRO)"},
        },
        "block_states": {
            "neutral": ("#182234", "#263349", "#f1f5f9", "#94a3b8"),
            "ref": ("#172554", "#3b82f6", "#dbeafe", "#93c5fd"),
            "band": ("#422006", "#eab308", "#fef08a", "#fde047"),
            "alert": ("#431407", "#fb923c", "#fed7aa", "#fdba74"),
            "sub": ("#0c4a6e", "#38bdf8", "#e0f2fe", "#7dd3fc"),
            "ok": ("#052e16", "#22c55e", "#dcfce7", "#86efac"),
            "crit": ("#450a0a", "#ef4444", "#fee2e2", "#fca5a5"),
        },
        "tree_a": ("#93c5fd", "#172554"),
        "tree_b": ("#fdba74", "#431407"),
        "palette": ["#60a5fa", "#fb923c", "#4ade80", "#c084fc", "#f87171", "#22d3ee"],
        "vline": "#94a3b8",
        "marker": "#2dd4bf",
        "sp_hint": "#60a5fa",
        "tb_bg": "#131c2e",
        "tb_btn_bg": "#cbd5e1",
    },
    "light": {
        "app_bg": "#f1f5f9",
        "header_bg": "#0f172a",
        "header_fg": "#ffffff",
        "header_sub": "#94a3b8",
        "clock_bg": "#1e293b",
        "clock_fg": "#38bdf8",
        "card_bg": "#ffffff",
        "card_border": "#e2e8f0",
        "card_alt": "#f8fafc",
        "divider": "#f1f5f9",
        "fg": "#0f172a",
        "fg_muted": "#64748b",
        "fg_sub": "#334155",
        "tab_bg": "#e2e8f0",
        "tab_fg": "#475569",
        "btn_bg": "#ffffff",
        "btn_active": "#f8fafc",
        "btn_border": "#cbd5e1",
        "accent_bg": "#2563eb",
        "accent_active": "#1d4ed8",
        "accent_border": "#1d4ed8",
        "input_bg": "#ffffff",
        "input_fg": "#0f172a",
        "trough": "#e2e8f0",
        "sash": "#e2e8f0",
        "grid": "#e2e8f0",
        "spine": "#cbd5e1",
        "tick": "#475569",
        "axis_label": "#334155",
        "title": "#0f172a",
        "legend_bg": "#ffffff",
        "legend_edge": "#e2e8f0",
        "deadband": "#fef3c7",
        "deadband_alpha": 0.60,
        "cpu_norm": "#1d4ed8",
        "cpu_dos": "#ea580c",
        "cpu_crit": "#dc2626",
        "cpu_fill": "#fca5a5",
        "cpu_fill_alpha": 0.55,
        "setpoint": "#0f766e",
        "umbral": "#991b1b",
        "ceil": "#94a3b8",
        "req": "#7c3aed",
        "temp": "#e11d48",
        "prochot": "#881337",
        "dvfs": "#15803d",
        "fmax": "#16a34a",
        "th_cap": "#d97706",
        "fmin": "#64748b",
        "pid_p": "#2563eb",
        "pid_i": "#16a34a",
        "pid_d": "#9333ea",
        "pid_u": "#0f172a",
        "cmp_a": "#1d4ed8",
        "cmp_b": "#ea580c",
        "dos_span": "#fb923c",
        "th_span": "#ef4444",
        "dos_badge_bg": "#fff7ed",
        "dos_badge_fg": "#9a3412",
        "dos_badge_edge": "#ea580c",
        "crit_badge_bg": "#fee2e2",
        "crit_badge_fg": "#991b1b",
        "crit_badge_edge": "#dc2626",
        "tooltip_norm_bg": "#ffffff",
        "tooltip_dos_bg": "#fff7ed",
        "tooltip_crit_bg": "#fef2f2",
        "tooltip_sub_bg": "#f0f9ff",
        "tooltip_band_bg": "#f0fdf4",
        "log_bg": "#f8fafc",
        "log_fg": "#0f172a",
        "log_tags": {
            "normal": ("#15803d", "#f8fafc"),
            "alerta": ("#c2410c", "#fff7ed"),
            "critico": ("#b91c1c", "#fee2e2"),
            "sub": ("#0369a1", "#f8fafc"),
            "evento": ("#0f766e", "#f0fdfa"),
        },
        "badges": {
            "LISTO": {"bg": "#e2e8f0", "fg": "#1e293b", "label": "● LISTO"},
            "NORMAL": {"bg": "#dcfce7", "fg": "#15803d", "label": "● NORMAL (EN BANDA)"},
            "ALERTA": {"bg": "#ffedd5", "fg": "#c2410c", "label": "▲ ALERTA SOBRECARGA"},
            "CRÍTICO": {"bg": "#fee2e2", "fg": "#b91c1c", "label": "■ CRÍTICO (THROTTLING)"},
            "UMBRAL": {"bg": "#fee2e2", "fg": "#b91c1c", "label": "■ FALLA: CPU ≥ UMBRAL"},
            "SUBUTILIZADO": {"bg": "#e0f2fe", "fg": "#0369a1", "label": "▼ SUBUTILIZADO (AHORRO)"},
        },
        "block_states": {
            "neutral": ("#f8fafc", "#e2e8f0", "#0f172a", "#64748b"),
            "ref": ("#eff6ff", "#93c5fd", "#1e3a8a", "#1d4ed8"),
            "band": ("#fefce8", "#eab308", "#854d0e", "#a16207"),
            "alert": ("#fff7ed", "#ea580c", "#9a3412", "#c2410c"),
            "sub": ("#f0f9ff", "#0284c7", "#075985", "#0369a1"),
            "ok": ("#f0fdf4", "#16a34a", "#166534", "#15803d"),
            "crit": ("#fee2e2", "#dc2626", "#991b1b", "#b91c1c"),
        },
        "tree_a": ("#1d4ed8", "#eff6ff"),
        "tree_b": ("#c2410c", "#fff7ed"),
        "palette": ["#1d4ed8", "#ea580c", "#15803d", "#9333ea", "#dc2626", "#0891b2"],
        "vline": "#334155",
        "marker": "#0f766e",
        "sp_hint": "#2563eb",
        "tb_bg": "#ffffff",
        "tb_btn_bg": "#ffffff",
    },
}

COMPARE_PRESETS = {
    "Banda Muerta ±5% (A) vs. Sin Banda Muerta 0% (B — Chattering)": (
        {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.08, "kd": 0.25},
        {"setpoint": 75.0, "banda": 0.0, "kp": 0.45, "ki": 0.08, "kd": 0.25},
    ),
    "PID Completo (A) vs. Solo Proporcional Kp (B — Error estacionario)": (
        {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.08, "kd": 0.25},
        {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.00, "kd": 0.00},
    ),
    "Setpoint 75% (A) vs. Setpoint 60% (B — Mayor reserva dinámica)": (
        {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.08, "kd": 0.25},
        {"setpoint": 60.0, "banda": 5.0, "kp": 0.45, "ki": 0.08, "kd": 0.25},
    ),
    "PID Nominal (A) vs. PID Agresivo (B — Respuesta subamortiguada)": (
        {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.08, "kd": 0.25},
        {"setpoint": 75.0, "banda": 1.0, "kp": 1.40, "ki": 0.25, "kd": 0.05},
    ),
}


def format_mmss(seconds: int) -> str:
    mins, secs = divmod(int(seconds), 60)
    return f"{mins:02d}m {secs:02d}s"


def extract_contiguous_intervals(ts: list, mask: list) -> list[tuple[int, int]]:
    """Agrupa índices consecutivos con mask=True en intervalos (t_inicio, t_fin)."""
    intervals = []
    start_t = None
    prev_t = None
    for t_val, active in zip(ts, mask):
        if active:
            if start_t is None:
                start_t = t_val
            prev_t = t_val
        elif start_t is not None:
            intervals.append((start_t, prev_t))
            start_t = None
            prev_t = None
    if start_t is not None:
        intervals.append((start_t, prev_t))
    return intervals


# =============================================================================
# MOTOR DE SIMULACIÓN DE UN LAZO CERRADO DVFS + PID
# =============================================================================
class ControlLoopEngine:
    """Encapsula el estado dinámico de un lazo cerrado CPU/DVFS independiente."""

    def __init__(self, frec_base: float = 2.40, setpoint_init: float = 75.0):
        self.reset(frec_base=frec_base, setpoint_init=setpoint_init)

    def reset(self, frec_base: float = 2.40, setpoint_init: float = 75.0):
        self.t = 0
        self.frec = float(frec_base)
        self.int_err = 0.0
        self.prev_err = 0.0
        self.uso_previo = float(setpoint_init)
        self.history = []
        self.step_details = []  # telemetría auxiliar UI (P/I/D/capacidad) sin alterar esquema CSV
        self.param_events = []  # lista de (t, descripcion)
        self.conmutaciones = 0

    def register_param_change(self, description: str):
        if self.t <= 0:
            return
        if self.param_events and self.param_events[-1][0] == self.t:
            self.param_events[-1] = (self.t, description)
        else:
            self.param_events.append((self.t, description))

    def step(
        self,
        params: dict,
        req_total: float,
        temp: float,
        es_dos: bool = False,
    ) -> dict:
        """Avanza exactamente Δt = 1.0 segundo físico usando los parámetros vigentes."""
        t = self.t
        setpoint_cpu = float(params["setpoint"])
        margen_tol = float(params["banda"])
        kp = float(params["kp"])
        ki = float(params["ki"])
        kd = float(params["kd"])
        frec_min = float(params.get("frec_min", 1.20))
        frec_max = float(params.get("frec_max", 3.60))

        # 1. Capacidad efectiva de la planta (con protección térmica PROCHOT#)
        capacidad = self.frec * FACTOR_CAPACIDAD_GHZ
        throttling = temp >= LIMITE_TERMICO
        if throttling:
            capacidad *= FACTOR_THROTTLING

        # 2. Dinámica de la planta discretizada por Retenedor de Orden Cero (ZOH)
        uso_estatico = min(100.0, (req_total / max(capacidad, 1e-6)) * 100.0)
        uso = (A_ZOH * self.uso_previo) + ((1.0 - A_ZOH) * uso_estatico)
        volts = (uso / 100.0) * VOLTAJE_MAX

        # 3. Punto suma: error porcentual respecto del setpoint actual
        err = uso - setpoint_cpu
        en_banda = abs(err) <= margen_tol

        # 4. Controlador PID Digital con Banda Muerta y Anti-Windup
        if en_banda:
            accion_p = 0.0
            accion_i = 0.0
            accion_d = 0.0
            self.int_err *= 0.98
            salida_pid = 0.0
            estado = "NORMAL (BANDA MUERTA)"
        else:
            self.int_err = float(np.clip(self.int_err + err * DELTA_T_SEG, -25.0, 25.0))
            derivada = (err - self.prev_err) / DELTA_T_SEG

            accion_p = kp * (err / 100.0)
            accion_i = ki * (self.int_err / 100.0)
            accion_d = kd * (derivada / 100.0)
            salida_pid = accion_p + accion_i + accion_d

            if err > 0:
                estado = "CRÍTICO (THROTTLING)" if throttling else "ALERTA SOBRECARGA"
            else:
                estado = "SUBUTILIZADO (AHORRO)"

        # 5. Actuador DVFS con saturación física
        lim_sup = min(frec_max, TOPE_FREC_THROTTLING) if throttling else frec_max
        nueva_frec = round(float(np.clip(self.frec + salida_pid, frec_min, lim_sup)), 2)

        conmuto = abs(nueva_frec - self.frec) > 1e-6
        if conmuto:
            self.conmutaciones += 1

        record = {
            "tiempo": t,
            "cpu_usage": uso,
            "volts": volts,
            "setpoint": setpoint_cpu,
            "banda": margen_tol,
            "frecuencia": nueva_frec,
            "peticiones": req_total,
            "temperatura": temp,
            "error": err,
            "salida_pid": salida_pid,
            "estado": estado,
            "en_banda": en_banda,
            "conmuto": conmuto,
            "throttling": throttling,
            "es_dos": es_dos,
        }

        nueva_cap = nueva_frec * FACTOR_CAPACIDAD_GHZ * (FACTOR_THROTTLING if throttling else 1.0)
        self.history.append(record)
        self.step_details.append({
            "p": float(accion_p),
            "i": float(accion_i),
            "d": float(accion_d),
            "capacidad_actual": float(capacidad),
            "nueva_capacidad": float(nueva_cap),
            "lim_sup": float(lim_sup),
        })
        self.t += 1
        self.frec = nueva_frec
        self.prev_err = err
        self.uso_previo = uso
        return record

    def summary_metrics(self) -> dict:
        if not self.history:
            return {
                "pasos": 0,
                "cpu_actual": 0.0,
                "cpu_media": 0.0,
                "cpu_pico": 0.0,
                "mae": 0.0,
                "pct_banda": 0.0,
                "conmutaciones": 0,
                "frec_actual": self.frec,
                "frec_media": self.frec,
                "pot_relativa_pct": 0.0,
            }
        cpus = np.array([r["cpu_usage"] for r in self.history])
        errs = np.array([abs(r["error"]) for r in self.history])
        bandas = np.array([1.0 if r["en_banda"] else 0.0 for r in self.history])
        frecs = np.array([r["frecuencia"] for r in self.history])
        f_mean = float(np.mean(frecs))
        # Ley cúbica aproximada P ∝ f^3 normalizada respecto a f_max = 3.60 GHz
        pot_rel = float(np.mean((frecs / 3.60) ** 3) * 100.0)
        return {
            "pasos": len(self.history),
            "cpu_actual": float(cpus[-1]),
            "cpu_media": float(np.mean(cpus)),
            "cpu_pico": float(np.max(cpus)),
            "mae": float(np.mean(errs)),
            "pct_banda": float(np.mean(bandas) * 100.0),
            "conmutaciones": int(self.conmutaciones),
            "frec_actual": float(frecs[-1]),
            "frec_media": f_mean,
            "pot_relativa_pct": pot_rel,
        }


class DisturbanceGenerator:
    """Genera perturbaciones de carga (DoS) y térmicas reproducibles por instante t."""

    def __init__(self, use_seed: bool = True, seed: int = 2026):
        self.use_seed = use_seed
        self.seed = seed
        self.rng = np.random.default_rng(seed if use_seed else None)

    def reset(self, use_seed: bool = True, seed: int = 2026):
        self.use_seed = use_seed
        self.seed = seed
        self.rng = np.random.default_rng(seed if use_seed else None)

    def sample(self, t: int, cfg: dict):
        req_base = float(self.rng.uniform(4100.0, 4800.0))
        req_extra = 0.0
        es_dos = False

        if cfg.get("dos_vivo", False):
            es_dos = True
            req_extra = max(req_extra, float(cfg.get("dos_vivo_mag", 4500.0)))

        if cfg.get("dos1_on", False):
            ini = int(cfg.get("dos1_ini", 80))
            dur = int(cfg.get("dos1_dur", 11))
            if ini <= t < ini + dur:
                es_dos = True
                req_extra = max(req_extra, float(cfg.get("dos1_mag", 4500.0)))

        if cfg.get("dos2_on", False):
            ini = int(cfg.get("dos2_ini", 200))
            dur = int(cfg.get("dos2_dur", 11))
            if ini <= t < ini + dur:
                es_dos = True
                req_extra = max(req_extra, float(cfg.get("dos2_mag", 4600.0)))

        req_total = req_base + req_extra

        temp_override = None
        es_thermal = False
        if cfg.get("th_vivo", False):
            es_thermal = True
            temp_override = float(cfg.get("th_vivo_temp", 95.0))

        if cfg.get("th_prog_on", False):
            ini = int(cfg.get("th_prog_ini", 140))
            dur = int(cfg.get("th_prog_dur", 21))
            if ini <= t < ini + dur:
                es_thermal = True
                temp_override = max(temp_override or 0.0, float(cfg.get("th_prog_temp", 95.0)))

        if es_thermal:
            temp = (temp_override or 95.0) + float(self.rng.uniform(-0.5, 1.0))
        else:
            temp = 40.0 + float(self.rng.uniform(-1.5, 1.5))

        return req_total, temp, es_dos


# =============================================================================
# WIDGET AUXILIAR: PANEL CON SCROLL VERTICAL
# =============================================================================
class ScrollableFrame(ttk.Frame):
    def __init__(self, parent, width=285, bg="#f1f5f9", *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.canvas = tk.Canvas(self, width=width, bg=bg, highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, style="TFrame")

        self.inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self.window_id, width=e.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # Habilitar rueda del mouse solo cuando el cursor está sobre el panel
        self.canvas.bind("<Enter>", self._bind_mousewheel)
        self.canvas.bind("<Leave>", self._unbind_mousewheel)

    def _bind_mousewheel(self, _event):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

    def _unbind_mousewheel(self, _event):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _on_mousewheel(self, event):
        delta = -1 * (event.delta if abs(event.delta) < 10 else int(event.delta / 120))
        self.canvas.yview_scroll(delta, "units")


# =============================================================================
# APLICACIÓN PRINCIPAL DE ESCRITORIO (TKINTER)
# =============================================================================
class DVFSSimulatorWindow:
    """Ventana completa del simulador DVFS (puede abrirse en múltiples instancias)."""

    def __init__(self, master, window_index: int = 1, shared_snapshots: list = None):
        self.master = master
        self.window_index = window_index
        self.shared_snapshots = shared_snapshots if shared_snapshots is not None else []
        self._closing = False

        self._ui_font = "Segoe UI" if sys.platform.startswith("win") else "Helvetica"
        self._mono_font = "Consolas" if sys.platform.startswith("win") else "Courier"

        suffix = "" if window_index == 1 else f" — Ventana #{window_index}"
        self.master.title(
            f"Simulador de Control de CPU (DVFS) — UTN FRBA (K-4521 | Cátedra Civale){suffix}"
        )
        self.master.geometry("1420x900")
        self.master.minsize(1120, 700)
        self.master.protocol("WM_DELETE_WINDOW", self._on_close)

        self.v_projector = tk.BooleanVar(value=False)
        self.v_dark_mode = tk.BooleanVar(value=True)
        self._card_boxes = []
        self._card_titles = []
        self._card_dividers = []
        self._scroll_canvases = []
        self._mpl_toolbars = []
        self._setup_styles()

        # Motores independientes: Pestaña 1 (principal) y Pestaña 2 (comparativa A vs B)
        self.engine = ControlLoopEngine(frec_base=2.40, setpoint_init=75.0)
        self.dist_gen = DisturbanceGenerator(use_seed=True, seed=2026)
        self.running = False
        self.after_id = None
        self._step_counter = 0
        self._autopause_reason = ""

        self.engine_a = ControlLoopEngine(frec_base=2.40, setpoint_init=75.0)
        self.engine_b = ControlLoopEngine(frec_base=2.40, setpoint_init=75.0)
        self.dist_gen_cmp = DisturbanceGenerator(use_seed=True, seed=2026)
        self.cmp_running = False
        self.cmp_after_id = None
        self._cmp_step_counter = 0

        # Cachés para tooltips interactivos en gráficos
        self._main_hover_cache = None
        self._main_hover_idx = None
        self._main_vlines = []
        self._main_tooltips = {}

        self._cmp_hover_cache = None
        self._cmp_hover_idx = None
        self._cmp_vlines = []
        self._cmp_tooltips = {}

        self._snap_hover_cache = None
        self._snap_hover_idx = None
        self._snap_vlines = []
        self._snap_tooltips = {}

        self._build_header()

        self.notebook = ttk.Notebook(self.master)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.tab_main = ttk.Frame(self.notebook)
        self.tab_compare_live = ttk.Frame(self.notebook)
        self.tab_snapshots = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_main, text="  Simulador en Tiempo Real (Lazo Principal)  ")
        self.notebook.add(self.tab_compare_live, text="  Comparativa en Vivo (Lazo A vs. Lazo B)  ")
        self.notebook.add(self.tab_snapshots, text="  Comparativa de Corridas Guardadas (Snapshots)  ")
        self.notebook.bind("<<NotebookTabChanged>>", lambda _e: self.master.focus_set())

        self._build_tab_main()
        self._build_tab_compare_live()
        self._build_tab_snapshots()
        self._bind_shortcuts()

        self._apply_theme_to_widgets()
        self._refresh_main_view()
        self._refresh_cmp_view()
        self._refresh_snapshots_list()

    def _th(self) -> dict:
        return THEMES["dark" if self.v_dark_mode.get() else "light"]

    def _font_scale(self) -> float:
        return 1.22 if self.v_projector.get() else 1.0

    def _lw_scale(self) -> float:
        return 1.25 if self.v_projector.get() else 1.0

    def _setup_styles(self):
        style = ttk.Style(self.master)
        for theme in ("clam", "aqua", "default"):
            if theme in style.theme_names():
                try:
                    style.theme_use(theme)
                    break
                except tk.TclError:
                    pass
        self._style = style
        self._apply_ttk_theme()

    def _apply_ttk_theme(self):
        th = self._th()
        style = self._style
        f = self._ui_font
        self.master.configure(background=th["app_bg"])

        # Dropdown list colors for ttk.Combobox popdowns
        self.master.option_add("*TCombobox*Listbox.background", th["input_bg"])
        self.master.option_add("*TCombobox*Listbox.foreground", th["input_fg"])
        self.master.option_add("*TCombobox*Listbox.selectBackground", th["accent_bg"])
        self.master.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

        style.configure(".", background=th["app_bg"], foreground=th["fg"], font=(f, 9))
        style.configure("TFrame", background=th["app_bg"])
        style.configure("TLabel", background=th["app_bg"], foreground=th["fg"])
        style.configure("Muted.TLabel", background=th["app_bg"], foreground=th["fg_muted"], font=(f, 8))
        style.configure("TPanedwindow", background=th["app_bg"])
        style.configure("Sash", sashthickness=5, gripcount=0, background=th["sash"])
        style.configure("TSeparator", background=th["card_border"])
        style.configure("Vertical.TScrollbar", background=th["btn_border"], troughcolor=th["app_bg"], arrowcolor=th["fg_muted"], bordercolor=th["app_bg"])

        style.configure("Card.TFrame", background=th["card_bg"])
        style.configure("Card.TLabel", background=th["card_bg"], foreground=th["fg"])
        style.configure("CardSub.TLabel", background=th["card_bg"], foreground=th["fg_muted"], font=(f, 8))
        style.configure("Card.TCheckbutton", background=th["card_bg"], foreground=th["fg"])
        style.map("Card.TCheckbutton", background=[("active", th["card_alt"])])
        style.configure("Card.Horizontal.TScale", background=th["card_bg"], troughcolor=th["trough"], bordercolor=th["card_border"])
        style.configure("TCheckbutton", background=th["app_bg"], foreground=th["fg"])
        style.map("TCheckbutton", background=[("active", th["card_alt"])])
        style.configure("Header.TCheckbutton", background=th["header_bg"], foreground=th["header_sub"])
        style.map("Header.TCheckbutton", background=[("active", th["clock_bg"])], foreground=[("active", th["header_fg"])])

        style.configure("TNotebook", background=th["app_bg"], borderwidth=0, tabmargins=(2, 4, 2, 0))
        style.configure("TNotebook.Tab", padding=(12, 4), font=(f, 9), background=th["tab_bg"], foreground=th["tab_fg"], bordercolor=th["card_border"])
        style.map("TNotebook.Tab", background=[("selected", th["card_bg"])], foreground=[("selected", th["fg"])])

        style.configure("TButton", padding=(8, 4), background=th["btn_bg"], foreground=th["fg"], bordercolor=th["btn_border"])
        style.map("TButton", background=[("active", th["btn_active"]), ("pressed", th["card_border"])])
        style.configure("Accent.TButton", padding=(10, 4), background=th["accent_bg"], foreground="#ffffff", bordercolor=th["accent_border"], font=(f, 9, "bold"))
        style.map("Accent.TButton", background=[("active", th["accent_active"]), ("pressed", th["accent_border"])], foreground=[("active", "#ffffff")])

        style.configure("TCombobox", fieldbackground=th["input_bg"], background=th["btn_bg"], foreground=th["input_fg"], arrowcolor=th["fg_muted"], bordercolor=th["btn_border"])
        style.map("TCombobox", fieldbackground=[("readonly", th["input_bg"])], selectbackground=[("readonly", th["input_bg"])], selectforeground=[("readonly", th["input_fg"])], foreground=[("readonly", th["input_fg"])])
        style.configure("TSpinbox", fieldbackground=th["input_bg"], background=th["btn_bg"], foreground=th["input_fg"], arrowcolor=th["fg_muted"], bordercolor=th["btn_border"])

        style.configure("Treeview", background=th["card_bg"], fieldbackground=th["card_bg"], foreground=th["fg"], bordercolor=th["card_border"], rowheight=24)
        style.configure("Treeview.Heading", background=th["btn_bg"], foreground=th["fg_sub"], bordercolor=th["card_border"], font=(f, 8, "bold"))
        style.map("Treeview.Heading", background=[("active", th["btn_active"])])
        style.map("Treeview", background=[("selected", th["accent_bg"])], foreground=[("selected", "#ffffff")])

        style.configure("Header.TFrame", background=th["header_bg"])
        style.configure("HeaderTitle.TLabel", background=th["header_bg"], foreground=th["header_fg"], font=(f, 11, "bold"))
        style.configure("HeaderSub.TLabel", background=th["header_bg"], foreground=th["header_sub"], font=(f, 8))
        style.configure("ClockBadge.TLabel", background=th["clock_bg"], foreground=th["clock_fg"], font=(f, 8, "bold"), padding=(8, 3))
        self._apply_dynamic_font_styles()

    def _apply_dynamic_font_styles(self):
        th = self._th()
        f = self._ui_font
        proj = self.v_projector.get()
        self._style.configure("Section.TLabelframe", background=th["card_bg"], bordercolor=th["card_border"])
        self._style.configure("Section.TLabelframe.Label", background=th["card_bg"], foreground=th["fg"], font=(f, 10 if proj else 9, "bold"))
        self._style.configure("KPITitle.TLabel", background=th["card_bg"], font=(f, 9 if proj else 8), foreground=th["fg_muted"])
        self._style.configure("KPIVal.TLabel", background=th["card_bg"], font=(f, 14 if proj else 11, "bold"), foreground=th["fg"])
        self._style.configure("KPISub.TLabel", background=th["card_bg"], font=(f, 9 if proj else 8), foreground=th["fg_muted"])

    def _style_mpl_toolbar(self, tb):
        th = self._th()
        tb.configure(background=th["tb_bg"])
        for child in tb.winfo_children():
            cls = child.winfo_class()
            try:
                if cls in ("Frame", "TFrame"):
                    child.configure(background=th["tb_bg"])
                elif cls in ("Label", "TLabel"):
                    child.configure(background=th["tb_bg"], foreground=th["fg_muted"])
                elif cls in ("Button", "Checkbutton"):
                    child.configure(background=th["tb_btn_bg"], activebackground=th["btn_active"], relief="flat")
            except tk.TclError:
                pass

    def _apply_theme_to_widgets(self):
        th = self._th()
        self._apply_ttk_theme()

        for cv in self._scroll_canvases:
            cv.configure(bg=th["app_bg"])
        if hasattr(self, "main_plot_canvas"):
            self.main_plot_canvas.configure(bg=th["card_bg"])
            self.main_plot_inner.configure(bg=th["card_bg"])
            self.main_plot_wrap.configure(bg=th["card_bg"])
        for box in self._card_boxes:
            box.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
        for hdr in self._card_titles:
            hdr.configure(bg=th["card_bg"])
            for ch in hdr.winfo_children():
                if isinstance(ch, tk.Label):
                    ch.configure(bg=th["card_bg"], fg=th["fg"])
        for div in self._card_dividers:
            div.configure(bg=th["divider"])
        for tb_wrap, tb in self._mpl_toolbars:
            tb_wrap.configure(bg=th["tb_bg"])
            self._style_mpl_toolbar(tb)

        for fig in (self.fig_main, self.fig_cmp, self.fig_snaps):
            fig.set_facecolor(th["card_bg"])

        if hasattr(self, "lbl_sp_volts"):
            self.lbl_sp_volts.configure(foreground=th["sp_hint"])

        if hasattr(self, "block_frame"):
            self.block_frame.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
            self.block_row.configure(bg=th["card_bg"])
            for arr in self.block_arrows:
                arr.configure(bg=th["card_bg"], fg=th["fg_muted"])

        if hasattr(self, "txt_log"):
            sz = 11 if self.v_projector.get() else 9
            self.txt_log.configure(bg=th["log_bg"], fg=th["log_fg"], insertbackground=th["fg"])
            for tag_name, (fg_c, bg_c) in th["log_tags"].items():
                kw = {"foreground": fg_c, "background": bg_c}
                if tag_name in ("critico", "evento"):
                    kw["font"] = (self._mono_font, sz, "bold")
                self.txt_log.tag_configure(tag_name, **kw)

        if hasattr(self, "tree_cmp"):
            self.tree_cmp.tag_configure("lazo_a", foreground=th["tree_a"][0], background=th["tree_a"][1])
            self.tree_cmp.tag_configure("lazo_b", foreground=th["tree_b"][0], background=th["tree_b"][1])

        if hasattr(self, "lb_snaps"):
            self.lb_snaps.configure(
                bg=th["log_bg"],
                fg=th["fg"],
                selectbackground=th["accent_bg"],
                selectforeground="#ffffff",
                highlightbackground=th["card_border"],
            )

    def _on_toggle_dark(self):
        self._apply_theme_to_widgets()
        if hasattr(self, "main_plot_canvas"):
            self._sync_main_plot_height()
        self._refresh_main_view()
        self._refresh_cmp_view()
        self._redraw_snapshots()

    def _on_toggle_projector(self):
        self._apply_dynamic_font_styles()
        proj = self.v_projector.get()
        if hasattr(self, "txt_log"):
            sz = 11 if proj else 9
            self.txt_log.configure(font=(self._mono_font, sz))
            self.txt_log.tag_configure("critico", font=(self._mono_font, sz, "bold"))
            self.txt_log.tag_configure("evento", font=(self._mono_font, sz, "bold"))
        if hasattr(self, "block_cards"):
            f = self._ui_font
            for title_lbl, val_lbl, sub_lbl, _box in self.block_cards.values():
                title_lbl.configure(font=(f, 8 if proj else 7, "bold"))
                val_lbl.configure(font=(f, 10 if proj else 8, "bold"))
                sub_lbl.configure(font=(f, 8 if proj else 7))
        if hasattr(self, "main_plot_canvas"):
            self._sync_main_plot_height()
        self._refresh_main_view()
        self._refresh_cmp_view()
        self._redraw_snapshots()

    def _bind_shortcuts(self):
        self.master.bind("<space>", self._on_shortcut_space)
        self.master.bind("<Right>", self._on_shortcut_right)
        self.master.bind("<F5>", self._on_shortcut_reset)
        self.master.bind("<Control-r>", self._on_shortcut_reset)
        self.master.bind("<Control-R>", self._on_shortcut_reset)

    def _is_input_widget_focused(self) -> bool:
        w = self.master.focus_get()
        return isinstance(w, (tk.Entry, ttk.Entry, ttk.Spinbox, tk.Text, ttk.Combobox))

    def _active_tab_index(self) -> int:
        try:
            return self.notebook.index(self.notebook.select())
        except tk.TclError:
            return 0

    def _on_shortcut_space(self, _event):
        if self._is_input_widget_focused():
            return
        idx = self._active_tab_index()
        if idx == 0:
            if self.running:
                self._pause_main()
            else:
                self._start_main()
            return "break"
        if idx == 1:
            if self.cmp_running:
                self._pause_cmp()
            else:
                self._start_cmp()
            return "break"

    def _on_shortcut_right(self, _event):
        if self._is_input_widget_focused():
            return
        idx = self._active_tab_index()
        if idx == 0:
            self._step_once_main()
            return "break"
        if idx == 1:
            self._step_once_cmp()
            return "break"

    def _on_shortcut_reset(self, _event):
        if self._is_input_widget_focused():
            return
        idx = self._active_tab_index()
        if idx == 0:
            self._reset_main()
            return "break"
        if idx == 1:
            self._reset_cmp()
            return "break"

    def _build_header(self):
        hdr = ttk.Frame(self.master, style="Header.TFrame", padding=(12, 5))
        hdr.pack(fill="x")

        left = ttk.Frame(hdr, style="Header.TFrame")
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(
            left,
            text="Control de CPU en Lazo Cerrado (DVFS)",
            style="HeaderTitle.TLabel",
        ).pack(side="left")
        ttk.Label(
            left,
            text="  ·  UTN FRBA (K-4521 | Cátedra Civale)",
            style="HeaderSub.TLabel",
        ).pack(side="left", padx=(4, 0))

        right = ttk.Frame(hdr, style="Header.TFrame")
        right.pack(side="right")
        ttk.Checkbutton(
            right,
            text="Modo Oscuro",
            variable=self.v_dark_mode,
            style="Header.TCheckbutton",
            command=self._on_toggle_dark,
            takefocus=False,
        ).pack(side="left", padx=(0, 10))
        ttk.Label(
            right,
            text="Δt = 1.0 s real | τ = 4.0 s | ZOH a = 0.7788",
            style="ClockBadge.TLabel",
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            right,
            text="Nueva Ventana",
            command=self._open_new_window,
            takefocus=False,
        ).pack(side="left")

    def _open_new_window(self):
        top = tk.Toplevel(self.master)
        DVFSSimulatorWindow(
            top,
            window_index=self.window_index + 1,
            shared_snapshots=self.shared_snapshots,
        )

    def _on_close(self):
        self._closing = True
        self._pause_main()
        self._pause_cmp()
        self.master.destroy()

    # =========================================================================
    # HELPERS COMPARTIDOS DE GRÁFICOS, FALLAS Y TOOLTIPS INTERACTIVOS
    # =========================================================================
    def _draw_fault_overlays(
        self,
        axes: list,
        ts: list,
        dos_mask: list,
        th_mask: list,
        crit_mask: list = None,
        show_labels: bool = True,
        badge_ax_cpu=None,
        badge_ax_dist=None,
        badge_ax_th=None,
    ):
        """Sombrea en rojo/naranja los intervalos de falla y añade etiquetas legibles."""
        if not ts:
            return
        th = self._th()
        dos_spans = extract_contiguous_intervals(ts, dos_mask)
        th_spans = extract_contiguous_intervals(ts, th_mask)
        crit_spans = extract_contiguous_intervals(ts, crit_mask) if crit_mask is not None else []

        fs = 7.5 * self._font_scale()

        for t0, t1 in dos_spans:
            for ax in axes:
                ax.axvspan(t0 - 0.5, t1 + 0.5, color=th["dos_span"], alpha=0.16, zorder=0)
            if show_labels and badge_ax_dist is not None:
                badge_ax_dist.text(
                    (t0 + t1) / 2.0,
                    0.96,
                    "! DoS",
                    transform=badge_ax_dist.get_xaxis_transform(),
                    ha="center",
                    va="top",
                    fontsize=fs,
                    fontweight="bold",
                    color=th["dos_badge_fg"],
                    bbox=dict(boxstyle="round,pad=0.22", facecolor=th["dos_badge_bg"], edgecolor=th["dos_badge_edge"], alpha=0.92),
                    clip_on=True,
                    zorder=7,
                )

        th_label_ax = badge_ax_th if badge_ax_th is not None else badge_ax_dist
        for t0, t1 in th_spans:
            for ax in axes:
                ax.axvspan(t0 - 0.5, t1 + 0.5, color=th["th_span"], alpha=0.22, zorder=0)
            if show_labels and th_label_ax is not None:
                overlaps_dos = (badge_ax_th is None) and any(not (t1 < d0 or t0 > d1) for d0, d1 in dos_spans)
                y_pos = 0.80 if overlaps_dos else 0.96
                th_label_ax.text(
                    (t0 + t1) / 2.0,
                    y_pos,
                    "PROCHOT# ≥90°C",
                    transform=th_label_ax.get_xaxis_transform(),
                    ha="center",
                    va="top",
                    fontsize=fs,
                    fontweight="bold",
                    color=th["crit_badge_fg"],
                    bbox=dict(boxstyle="round,pad=0.22", facecolor=th["crit_badge_bg"], edgecolor=th["crit_badge_edge"], alpha=0.94),
                    clip_on=True,
                    zorder=7,
                )

        if show_labels and badge_ax_cpu is not None:
            for t0, t1 in crit_spans:
                badge_ax_cpu.text(
                    (t0 + t1) / 2.0,
                    0.97,
                    "CRÍTICO ≥ Umbral",
                    transform=badge_ax_cpu.get_xaxis_transform(),
                    ha="center",
                    va="top",
                    fontsize=fs,
                    fontweight="bold",
                    color=th["crit_badge_fg"],
                    bbox=dict(boxstyle="round,pad=0.20", facecolor=th["crit_badge_bg"], edgecolor=th["crit_badge_edge"], alpha=0.92),
                    clip_on=True,
                    zorder=7,
                )

    def _plot_cpu_with_faults(self, ax, ts: list, cpus: list, umbral: float, dos_mask: list, th_mask: list, crit_mask: list):
        """Dibuja % CPU con cambio de color a rojo/naranja en fallas y umbral crítico."""
        th = self._th()
        lw = self._lw_scale()
        highlight = self.v_highlight_faults.get()

        if not highlight:
            ax.plot(ts, cpus, color=th["cpu_norm"], linewidth=1.8 * lw, label="% CPU medido (ZOH)", zorder=4)
            return

        fault_mask = [c or th_f for c, th_f in zip(crit_mask, th_mask)]
        if len(ts) >= 2:
            segments = [[(ts[i], cpus[i]), (ts[i + 1], cpus[i + 1])] for i in range(len(ts) - 1)]
            seg_colors = []
            seg_widths = []
            for i in range(len(ts) - 1):
                if fault_mask[i] or fault_mask[i + 1]:
                    seg_colors.append(th["cpu_crit"])
                    seg_widths.append(2.6 * lw)
                elif dos_mask[i] or dos_mask[i + 1]:
                    seg_colors.append(th["cpu_dos"])
                    seg_widths.append(2.2 * lw)
                else:
                    seg_colors.append(th["cpu_norm"])
                    seg_widths.append(1.8 * lw)
            lc = LineCollection(segments, colors=seg_colors, linewidths=seg_widths, zorder=4)
            ax.add_collection(lc)

        ax.plot([], [], color=th["cpu_norm"], linewidth=1.8 * lw, label="% CPU normal (ZOH)")

        if any(crit_mask):
            ax.fill_between(
                ts,
                umbral,
                cpus,
                where=np.array(crit_mask, dtype=bool),
                interpolate=True,
                color=th["cpu_fill"],
                alpha=th["cpu_fill_alpha"],
                zorder=2,
                label=f"Exceso ≥ {umbral:.0f}%",
            )

        crit_pts = [(t, c) for t, c, f in zip(ts, cpus, fault_mask) if f]
        dos_pts = [(t, c) for t, c, d, f in zip(ts, cpus, dos_mask, fault_mask) if d and not f]
        if dos_pts:
            ax.scatter(
                [p[0] for p in dos_pts],
                [p[1] for p in dos_pts],
                color=th["cpu_dos"],
                s=16 * lw,
                zorder=5,
                label="CPU bajo DoS",
            )
        if crit_pts:
            ax.scatter(
                [p[0] for p in crit_pts],
                [p[1] for p in crit_pts],
                color=th["cpu_crit"],
                s=24 * lw,
                zorder=6,
                label="CPU Crítico / Throttling",
            )
        if len(ts) == 1 and not crit_pts and not dos_pts:
            ax.scatter([ts[0]], [cpus[0]], color=th["cpu_norm"], s=24 * lw, zorder=5)

    def _set_clean_xlim(self, ax, ts: list):
        if not ts:
            return
        if len(ts) == 1:
            ax.set_xlim(ts[0] - 0.8, ts[0] + 0.8)
        else:
            ax.set_xlim(ts[0] - 0.5, ts[-1] + 0.5)

    def _prepare_hover_artists(self, axes_for_vlines: list, axis_anchors: dict, font_size: float = 8.0):
        """Crea líneas guía verticales y cuadros tooltip ocultos tras redibujar los ejes."""
        th = self._th()
        vlines = []
        for ax in axes_for_vlines:
            vl = ax.axvline(x=0, color=th["vline"], linestyle=":", linewidth=1.1, visible=False, zorder=9)
            vlines.append(vl)

        tooltips = {}
        for ax in axis_anchors:
            ann = ax.annotate(
                "",
                xy=(0, 0),
                xytext=(14, -14),
                textcoords="offset points",
                fontsize=font_size,
                family=self._mono_font,
                color=th["fg"],
                bbox=dict(boxstyle="round,pad=0.35", facecolor=th["tooltip_norm_bg"], edgecolor=th["spine"], alpha=0.96, linewidth=1.1),
                visible=False,
                zorder=12,
                annotation_clip=False,
            )
            tooltips[ax] = ann
        return vlines, tooltips

    def _update_hover_display(self, event, canvas, cache, vlines, tooltips, last_idx_attr: str, text_builder):
        if not cache or not cache.get("ts") or event.inaxes not in tooltips or event.xdata is None:
            if getattr(self, last_idx_attr) is not None:
                self._clear_hover_display(canvas, vlines, tooltips, last_idx_attr)
            return

        ts = cache["ts"]
        t0 = ts[0]
        idx = int(round(event.xdata)) - t0
        if idx < 0 or idx >= len(ts):
            return

        if getattr(self, last_idx_attr) == idx and tooltips[event.inaxes].get_visible():
            return
        setattr(self, last_idx_attr, idx)

        x_val = ts[idx]
        for vl in vlines:
            vl.set_xdata([x_val, x_val])
            vl.set_visible(True)

        text, edge_col, bg_col = text_builder(cache, idx)
        ax_hit = event.inaxes
        y_val = cache["anchors"][ax_hit][idx]

        x_lo, x_hi = ax_hit.get_xlim()
        y_lo, y_hi = ax_hit.get_ylim()
        fx = (x_val - x_lo) / max(x_hi - x_lo, 1e-6)
        fy = (y_val - y_lo) / max(y_hi - y_lo, 1e-6)
        dx = -14 if fx > 0.56 else 14
        dy = -14 if fy > 0.52 else 14
        ha = "right" if fx > 0.56 else "left"
        va = "top" if fy > 0.52 else "bottom"

        th = self._th()
        for ax, ann in tooltips.items():
            if ax is ax_hit:
                ann.xy = (x_val, y_val)
                ann.xytext = (dx, dy)
                ann.set_ha(ha)
                ann.set_va(va)
                ann.set_color(th["fg"])
                ann.set_text(text)
                ann.get_bbox_patch().set_edgecolor(edge_col)
                ann.get_bbox_patch().set_facecolor(bg_col)
                ann.set_visible(True)
            else:
                ann.set_visible(False)

        canvas.draw_idle()

    def _clear_hover_display(self, canvas, vlines, tooltips, last_idx_attr: str):
        changed = getattr(self, last_idx_attr) is not None
        setattr(self, last_idx_attr, None)
        for vl in vlines:
            if vl.get_visible():
                vl.set_visible(False)
                changed = True
        for ann in tooltips.values():
            if ann.get_visible():
                ann.set_visible(False)
                changed = True
        if changed:
            canvas.draw_idle()

    # =========================================================================
    # HELPERS DE TARJETAS Y ESTILO MINIMALISTA
    # =========================================================================
    def _make_card_section(self, parent, title: str, padx: int = 6, pady: tuple = (0, 6)) -> ttk.Frame:
        th = self._th()
        outer = tk.Frame(parent, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1)
        outer.pack(fill="x", padx=padx, pady=pady)
        hdr = tk.Frame(outer, bg=th["card_bg"])
        hdr.pack(fill="x", padx=10, pady=(7, 3))
        tk.Label(hdr, text=title, font=(self._ui_font, 9, "bold"), bg=th["card_bg"], fg=th["fg"], anchor="w").pack(fill="x")
        div = tk.Frame(outer, bg=th["divider"], height=1)
        div.pack(fill="x", padx=10, pady=(0, 4))
        body = ttk.Frame(outer, style="Card.TFrame", padding=(10, 2, 10, 8))
        body.pack(fill="x")
        self._card_boxes.append(outer)
        self._card_titles.append(hdr)
        self._card_dividers.append(div)
        return body

    def _style_axes_clean(self, ax, keep_right: bool = False):
        th = self._th()
        ax.set_facecolor(th["card_bg"])
        ax.spines["top"].set_visible(False)
        if not keep_right:
            ax.spines["right"].set_visible(False)
        for side in ("left", "bottom", "right"):
            if side == "right" and not keep_right:
                continue
            ax.spines[side].set_color(th["spine"])
            ax.spines[side].set_linewidth(0.8)
        ax.grid(True, color=th["grid"], linestyle="-", linewidth=0.65, alpha=0.85)

    def _style_twin_axes_clean(self, ax_t):
        th = self._th()
        ax_t.set_facecolor("none")
        ax_t.spines["top"].set_visible(False)
        ax_t.spines["left"].set_visible(False)
        ax_t.spines["bottom"].set_visible(False)
        ax_t.spines["right"].set_color(th["spine"])
        ax_t.spines["right"].set_linewidth(0.8)

    # =========================================================================
    # PESTAÑA 1: SIMULADOR EN TIEMPO REAL (LAZO INDIVIDUAL)
    # =========================================================================
    def _build_tab_main(self):
        # 1) Barra superior — Fila 1: Controles principales + Auto-pausa + Velocidad
        ctrl_bar = ttk.Frame(self.tab_main, padding=(8, 6, 8, 2))
        ctrl_bar.pack(fill="x")

        self.btn_play = ttk.Button(
            ctrl_bar, text="▶ Iniciar", style="Accent.TButton", command=self._start_main, takefocus=False
        )
        self.btn_play.pack(side="left", padx=(0, 3))
        self.btn_pause = ttk.Button(ctrl_bar, text="⏸ Pausar", command=self._pause_main, takefocus=False)
        self.btn_pause.pack(side="left", padx=2)
        ttk.Button(ctrl_bar, text="⏭ +1 s", command=self._step_once_main, takefocus=False).pack(side="left", padx=2)
        ttk.Button(ctrl_bar, text="⏩ +60 s", command=lambda: self._advance_batch_main(60), takefocus=False).pack(side="left", padx=2)
        ttk.Button(ctrl_bar, text="⚡ 300 s", command=self._run_batch_300_main, takefocus=False).pack(side="left", padx=2)
        ttk.Button(ctrl_bar, text="↺ Reiniciar", command=self._reset_main, takefocus=False).pack(side="left", padx=(6, 2))

        spd_frame = ttk.Frame(ctrl_bar)
        spd_frame.pack(side="right")

        self.var_autopause = tk.StringVar(value=AUTOPAUSE_OPTIONS[0][0])
        cb_ap = ttk.Combobox(
            spd_frame,
            textvariable=self.var_autopause,
            values=[o[0] for o in AUTOPAUSE_OPTIONS],
            state="readonly",
            width=25,
        )
        cb_ap.pack(side="left", padx=(0, 6))

        ttk.Label(spd_frame, text="Vel.:").pack(side="left", padx=(0, 3))
        self.var_speed = tk.StringVar(value=SPEED_OPTIONS[1][0])  # 1x Tiempo Real por defecto
        self.cb_speed = ttk.Combobox(
            spd_frame,
            textvariable=self.var_speed,
            values=[o[0] for o in SPEED_OPTIONS],
            state="readonly",
            width=26,
        )
        self.cb_speed.pack(side="left")
        self.cb_speed.bind("<<ComboboxSelected>>", lambda _e: self._update_status_main())

        # Fila 2: Estado minimalista + Herramientas y vistas opcionales
        status_bar = ttk.Frame(self.tab_main, padding=(8, 2, 8, 4))
        status_bar.pack(fill="x")

        self.lbl_state_badge = tk.Label(
            status_bar,
            text="● LISTO",
            font=(self._ui_font, 8, "bold"),
            bg="#e2e8f0",
            fg="#1e293b",
            padx=9,
            pady=2,
            relief="flat",
        )
        self.lbl_state_badge.pack(side="left", padx=(0, 8))

        self.lbl_status_main = ttk.Label(
            status_bar,
            text="Listo (t = 0 s) · [Espacio] Play/Pausa · [→] +1 s",
            font=(self._ui_font, 9),
            foreground="#334155",
        )
        self.lbl_status_main.pack(side="left")

        tools_right = ttk.Frame(status_bar)
        tools_right.pack(side="right")
        ttk.Button(tools_right, text="↺ Nominales", command=self._restore_nominal_main, takefocus=False).pack(side="left", padx=2)
        ttk.Button(tools_right, text="📌 Guardar", command=self._save_main_snapshot, takefocus=False).pack(side="left", padx=2)
        ttk.Button(tools_right, text="💾 CSV", command=self._export_csv, takefocus=False).pack(side="left", padx=2)
        ttk.Button(tools_right, text="📄 TXT", command=self._export_txt, takefocus=False).pack(side="left", padx=2)
        ttk.Separator(tools_right, orient="vertical").pack(side="left", fill="y", padx=6)

        self.v_show_blocks = tk.BooleanVar(value=False)
        self.v_show_pid_plot = tk.BooleanVar(value=False)
        self.v_show_log = tk.BooleanVar(value=False)
        ttk.Checkbutton(tools_right, text="Bloques", variable=self.v_show_blocks, command=self._toggle_block_diagram, takefocus=False).pack(side="left", padx=3)
        ttk.Checkbutton(tools_right, text="P/I/D", variable=self.v_show_pid_plot, command=self._on_toggle_pid_plot, takefocus=False).pack(side="left", padx=3)
        ttk.Checkbutton(tools_right, text="Log", variable=self.v_show_log, command=self._toggle_log_panel, takefocus=False).pack(side="left", padx=3)
        ttk.Checkbutton(tools_right, text="Proyector", variable=self.v_projector, command=self._on_toggle_projector, takefocus=False).pack(side="left", padx=3)

        # 2) Franja compacta de 5 KPIs en tarjetas blancas limpias
        kpi_bar = ttk.Frame(self.tab_main, padding=(8, 0, 8, 4))
        kpi_bar.pack(fill="x")
        self.kpi_widgets = {}
        kpi_defs = [
            ("tiempo", "Tiempo Simulado", "0 s (00m 00s)", "Δt = 1.0 s · 1x"),
            ("cpu", "Uso de CPU", "75.0 %  (e +0.0%)", "Tráfico: 0 req/s"),
            ("volts", "Realimentación", "3.75 V  (Ref 3.75 V)", "Banda: ±5.0%"),
            ("frec", "Actuador DVFS", "2.40 GHz  (u +0.000)", "0 conm. · En banda: —"),
            ("temp", "Temp. Silicio", "40.0 °C", "Normal (< 90°C)"),
        ]
        for idx, (key, title, val, sub) in enumerate(kpi_defs):
            card_wrap = tk.Frame(kpi_bar, bg=self._th()["card_bg"], highlightbackground=self._th()["card_border"], highlightthickness=1, padx=9, pady=4)
            card_wrap.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 4, 0))
            self._card_boxes.append(card_wrap)
            kpi_bar.columnconfigure(idx, weight=1)
            top_row = ttk.Frame(card_wrap, style="Card.TFrame")
            top_row.pack(fill="x")
            ttk.Label(top_row, text=title, style="KPITitle.TLabel").pack(side="left")
            lbl_s = ttk.Label(top_row, text=sub, style="KPISub.TLabel")
            lbl_s.pack(side="right")
            lbl_v = ttk.Label(card_wrap, text=val, style="KPIVal.TLabel")
            lbl_v.pack(anchor="w", pady=(1, 0))
            self.kpi_widgets[key] = (lbl_v, lbl_s)

        # 2.5) Diagrama de Bloques (oculto por defecto para maximizar gráficos; activable en 1 clic)
        self._build_block_diagram(self.tab_main)

        # 3) Cuerpo principal: Sidebar minimalista + Área amplia de gráficos
        self.main_body = ttk.PanedWindow(self.tab_main, orient="horizontal")
        self.main_body.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        left_scroll = ScrollableFrame(self.main_body, width=282, bg=self._th()["app_bg"])
        self._scroll_canvases.append(left_scroll.canvas)
        self.main_body.add(left_scroll, weight=0)
        p = left_scroll.inner

        ttk.Label(
            p,
            text="Ajustes en vivo aplican en t+1 sin reiniciar",
            font=(self._ui_font, 8, "italic"),
            style="Muted.TLabel",
        ).pack(anchor="w", padx=8, pady=(2, 5))

        # Variables Tkinter del lazo principal
        self.v_sp = tk.DoubleVar(value=75.0)
        self.v_banda = tk.DoubleVar(value=5.0)
        self.v_umbral = tk.DoubleVar(value=85.0)
        self.v_kp = tk.DoubleVar(value=0.45)
        self.v_ki = tk.DoubleVar(value=0.08)
        self.v_kd = tk.DoubleVar(value=0.25)
        self.v_fmin = tk.DoubleVar(value=1.20)
        self.v_fbase = tk.DoubleVar(value=2.40)
        self.v_fmax = tk.DoubleVar(value=3.60)

        self.v_dos_vivo = tk.BooleanVar(value=False)
        self.v_dos_vivo_mag = tk.IntVar(value=4500)
        self.v_th_vivo = tk.BooleanVar(value=False)
        self.v_th_vivo_temp = tk.DoubleVar(value=95.0)

        self.v_dos1_on = tk.BooleanVar(value=True)
        self.v_dos1_ini = tk.IntVar(value=80)
        self.v_dos1_dur = tk.IntVar(value=11)
        self.v_dos1_mag = tk.IntVar(value=4500)

        self.v_dos2_on = tk.BooleanVar(value=True)
        self.v_dos2_ini = tk.IntVar(value=200)
        self.v_dos2_dur = tk.IntVar(value=11)
        self.v_dos2_mag = tk.IntVar(value=4600)

        self.v_th_prog_on = tk.BooleanVar(value=True)
        self.v_th_prog_ini = tk.IntVar(value=140)
        self.v_th_prog_dur = tk.IntVar(value=21)
        self.v_th_prog_temp = tk.DoubleVar(value=95.0)

        self.v_ventana = tk.StringVar(value=WINDOW_OPTIONS[0][0])
        self.v_show_markers = tk.BooleanVar(value=True)
        self.v_highlight_faults = tk.BooleanVar(value=True)
        self.v_use_seed = tk.BooleanVar(value=True)

        # Sección 1: Referencia y Umbrales
        sec1 = self._make_card_section(p, "1. Referencia y Umbrales")
        self._add_slider(sec1, "Setpoint CPU (%)", self.v_sp, 40.0, 90.0, 1.0, "{:.0f}%", on_change=lambda: self._on_main_param_edited("Setpoint"), card=True)
        self.lbl_sp_volts = ttk.Label(sec1, text="Ref θi: 3.75 V (0–5 V)", style="CardSub.TLabel", foreground="#2563eb")
        self.lbl_sp_volts.pack(anchor="w", pady=(0, 3))
        self._add_slider(sec1, "Banda Muerta (±%)", self.v_banda, 0.0, 10.0, 0.5, "±{:.1f}%", on_change=lambda: self._on_main_param_edited("Banda"), card=True)
        self._add_slider(sec1, "Umbral Crítico (%)", self.v_umbral, 80.0, 98.0, 1.0, "{:.0f}%", on_change=self._refresh_main_view, card=True)

        # Sección 2: Controlador PID
        sec2 = self._make_card_section(p, "2. Controlador PID")
        self._add_slider(sec2, "Kp (Proporcional)", self.v_kp, 0.0, 2.0, 0.05, "{:.2f}", on_change=lambda: self._on_main_param_edited("Kp"), card=True)
        self._add_slider(sec2, "Ki (Integral)", self.v_ki, 0.0, 0.5, 0.01, "{:.2f}", on_change=lambda: self._on_main_param_edited("Ki"), card=True)
        self._add_slider(sec2, "Kd (Derivativa)", self.v_kd, 0.0, 1.0, 0.05, "{:.2f}", on_change=lambda: self._on_main_param_edited("Kd"), card=True)

        # Sección 3: Límites Físicos DVFS
        sec3 = self._make_card_section(p, "3. Límites DVFS (GHz)")
        row_f = ttk.Frame(sec3, style="Card.TFrame")
        row_f.pack(fill="x")
        for idx, (lbl, var, lo, hi) in enumerate([
            ("Mín:", self.v_fmin, 0.8, 2.0),
            ("Base:", self.v_fbase, 1.5, 3.2),
            ("Máx:", self.v_fmax, 2.5, 5.0),
        ]):
            ttk.Label(row_f, text=lbl, style="CardSub.TLabel").grid(row=0, column=idx * 2, sticky="w", padx=(0, 2))
            sb = ttk.Spinbox(
                row_f,
                textvariable=var,
                from_=lo,
                to=hi,
                increment=0.1,
                width=5,
                format="%.2f",
                command=lambda w=lbl: self._on_dvfs_limit_edited(w),
            )
            sb.grid(row=0, column=idx * 2 + 1, padx=(0, 6))
            sb.bind("<Return>", lambda _e, w=lbl: self._on_dvfs_limit_edited(w))
            sb.bind("<FocusOut>", lambda _e, w=lbl: self._on_dvfs_limit_edited(w))

        # Sección 4: Perturbaciones en vivo (Manuales)
        sec4 = self._make_card_section(p, "4. Perturbaciones en Vivo")
        ttk.Checkbutton(
            sec4,
            text="Inyectar Ataque DoS AHORA",
            variable=self.v_dos_vivo,
            style="Card.TCheckbutton",
            command=lambda: self._on_main_param_edited("DoS manual"),
        ).pack(anchor="w")
        self._add_slider(sec4, "Carga DoS (+req/s)", self.v_dos_vivo_mag, 1000, 8000, 500, "+{:.0f}", card=True)
        ttk.Checkbutton(
            sec4,
            text="Provocar Falla Térmica AHORA",
            variable=self.v_th_vivo,
            style="Card.TCheckbutton",
            command=lambda: self._on_main_param_edited("Falla térmica manual"),
        ).pack(anchor="w", pady=(4, 0))
        self._add_slider(sec4, "Temperatura (°C)", self.v_th_vivo_temp, 80.0, 105.0, 1.0, "{:.0f}°C", card=True)

        # Sección 5: Perturbaciones programadas
        sec5 = self._make_card_section(p, "5. Perturbaciones Programadas (s)")
        self._add_sched_row(sec5, "DoS 1 (+4500):", self.v_dos1_on, self.v_dos1_ini, self.v_dos1_dur, card=True)
        self._add_sched_row(sec5, "Térmica (95°C):", self.v_th_prog_on, self.v_th_prog_ini, self.v_th_prog_dur, card=True)
        self._add_sched_row(sec5, "DoS 2 (+4600):", self.v_dos2_on, self.v_dos2_ini, self.v_dos2_dur, card=True)

        # Sección 6: Visualización y Semilla
        sec6 = self._make_card_section(p, "6. Visualización y Semilla", pady=(0, 8))
        ttk.Label(sec6, text="Ventana visible:", style="CardSub.TLabel").pack(anchor="w")
        cb_win = ttk.Combobox(sec6, textvariable=self.v_ventana, values=[w[0] for w in WINDOW_OPTIONS], state="readonly")
        cb_win.pack(fill="x", pady=(2, 5))
        cb_win.bind("<<ComboboxSelected>>", lambda _e: self._refresh_main_view())
        ttk.Checkbutton(
            sec6,
            text="Resaltar fallas en rojo",
            variable=self.v_highlight_faults,
            style="Card.TCheckbutton",
            command=self._refresh_main_view,
        ).pack(anchor="w")
        ttk.Checkbutton(
            sec6,
            text="Marcar cambios en vivo",
            variable=self.v_show_markers,
            style="Card.TCheckbutton",
            command=self._refresh_main_view,
        ).pack(anchor="w")
        ttk.Checkbutton(sec6, text="Semilla fija (2026)", variable=self.v_use_seed, style="Card.TCheckbutton").pack(anchor="w")

        # --- Panel derecho: Gráficos protagonistas + Log opcional ---
        self.right_pane_main = ttk.PanedWindow(self.main_body, orient="vertical")
        self.main_body.add(self.right_pane_main, weight=1)

        chart_card = tk.Frame(self.right_pane_main, bg=self._th()["card_bg"], highlightbackground=self._th()["card_border"], highlightthickness=1)
        self._card_boxes.append(chart_card)
        self.right_pane_main.add(chart_card, weight=5)

        self.main_plot_wrap = tk.Frame(chart_card, bg=self._th()["card_bg"])
        self.main_plot_wrap.pack(fill="both", expand=True, padx=4, pady=(4, 0))

        self.main_plot_canvas = tk.Canvas(
            self.main_plot_wrap,
            bg=self._th()["card_bg"],
            highlightthickness=0,
            borderwidth=0,
        )
        main_plot_scroll = ttk.Scrollbar(self.main_plot_wrap, orient="vertical", command=self.main_plot_canvas.yview)
        self.main_plot_inner = tk.Frame(self.main_plot_canvas, bg=self._th()["card_bg"])
        self._main_plot_win_id = self.main_plot_canvas.create_window((0, 0), window=self.main_plot_inner, anchor="nw")
        self.main_plot_canvas.configure(yscrollcommand=main_plot_scroll.set)
        self.main_plot_canvas.pack(side="left", fill="both", expand=True)
        main_plot_scroll.pack(side="right", fill="y")

        self.fig_main = Figure(figsize=(10.2, 12.6), dpi=100, facecolor=self._th()["card_bg"])
        self._rebuild_main_axes()
        self.canvas_main = FigureCanvasTkAgg(self.fig_main, master=self.main_plot_inner)
        self.main_mpl_widget = self.canvas_main.get_tk_widget()
        self.main_mpl_widget.pack(fill="both", expand=True)
        self.canvas_main.mpl_connect("motion_notify_event", self._on_hover_main)
        self.canvas_main.mpl_connect("axes_leave_event", lambda _e: self._clear_hover_display(
            self.canvas_main, self._main_vlines, self._main_tooltips, "_main_hover_idx"
        ))

        self.main_plot_canvas.bind("<Configure>", self._on_main_plot_viewport_resize)
        self.main_plot_wrap.bind("<Enter>", self._bind_main_plot_wheel)
        self.main_plot_wrap.bind("<Leave>", self._unbind_main_plot_wheel)

        toolbar_frame = tk.Frame(chart_card, bg=self._th()["tb_bg"])
        toolbar_frame.pack(fill="x", padx=4, pady=(0, 2))
        tb_main = NavigationToolbar2Tk(self.canvas_main, toolbar_frame)
        self._mpl_toolbars.append((toolbar_frame, tb_main))

        # Log creado pero oculto por defecto para dar máximo espacio a los gráficos
        self.log_frame_main = ttk.LabelFrame(
            self.right_pane_main,
            text="Tablero de Control Segundo a Segundo (Coloreado por estado)",
            style="Section.TLabelframe",
            padding=4,
        )
        self.txt_log = tk.Text(self.log_frame_main, height=6, font=(self._mono_font, 9), wrap="none", bg=self._th()["log_bg"], fg=self._th()["log_fg"], relief="flat")
        log_scroll = ttk.Scrollbar(self.log_frame_main, orient="vertical", command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=log_scroll.set, state="disabled")
        self.txt_log.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

    def _build_block_diagram(self, parent):
        th = self._th()
        self.block_frame = tk.Frame(parent, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1, padx=8, pady=5)
        self.block_row = tk.Frame(self.block_frame, bg=th["card_bg"])
        self.block_row.pack(fill="x")

        self.block_cards = {}
        self.block_arrows = []
        blocks = [
            ("ref", "1. Referencia θi", "75% (3.75 V)", "Setpoint"),
            ("sum", "2. Sumador e(t)", "e: +0.0 %", "Banda: ±5.0%"),
            ("pid", "3. Controlador PID", "P:+0.00 I:+0.00 D:+0.00", "u: +0.000 GHz"),
            ("dvfs", "4. Actuador DVFS", "2.40 GHz", "Tope: 3.60 GHz"),
            ("planta", "5. Planta Gp(s)", "75.0 % CPU", "Cap: 6000 | 40°C"),
            ("sensor", "6. Sensor H(s)", "f(t): 3.75 V", "0–5 V"),
        ]
        f = self._ui_font
        col = 0
        bg0, bd0, fg0, sub0 = th["block_states"]["neutral"]
        for idx, (key, title, val, sub) in enumerate(blocks):
            box = tk.Frame(self.block_row, bg=bg0, highlightbackground=bd0, highlightthickness=1, padx=6, pady=3)
            box.grid(row=0, column=col, sticky="nsew")
            self.block_row.columnconfigure(col, weight=1)
            lbl_t = tk.Label(box, text=title, font=(f, 7, "bold"), bg=bg0, fg=sub0, anchor="w")
            lbl_t.pack(fill="x")
            lbl_v = tk.Label(box, text=val, font=(f, 8, "bold"), bg=bg0, fg=fg0, anchor="w")
            lbl_v.pack(fill="x")
            lbl_s = tk.Label(box, text=sub, font=(f, 7), bg=bg0, fg=sub0, anchor="w")
            lbl_s.pack(fill="x")
            self.block_cards[key] = (lbl_t, lbl_v, lbl_s, box)
            col += 1
            if idx < len(blocks) - 1:
                arr = tk.Label(self.block_row, text="→", font=(f, 10, "bold"), bg=th["card_bg"], fg=th["fg_muted"])
                arr.grid(row=0, column=col, padx=3)
                self.block_arrows.append(arr)
                col += 1

    def _toggle_block_diagram(self):
        if self.v_show_blocks.get():
            self.block_frame.pack(fill="x", padx=8, pady=(0, 4), before=self.main_body)
            self._update_block_diagram()
        else:
            self.block_frame.pack_forget()

    def _toggle_log_panel(self):
        if self.v_show_log.get():
            self.right_pane_main.add(self.log_frame_main, weight=1)
        else:
            try:
                self.right_pane_main.forget(self.log_frame_main)
            except tk.TclError:
                pass

    def _style_block_card(self, key: str, state_key: str):
        th = self._th()
        bg, border, val_fg, sub_fg = th["block_states"][state_key]
        lbl_t, lbl_v, lbl_s, box = self.block_cards[key]
        box.configure(bg=bg, highlightbackground=border, highlightthickness=2 if state_key != "neutral" else 1)
        lbl_t.configure(bg=bg, fg=sub_fg)
        lbl_v.configure(bg=bg, fg=val_fg)
        lbl_s.configure(bg=bg, fg=sub_fg)

    def _update_block_diagram(self):
        if not self.v_show_blocks.get() or not hasattr(self, "block_cards"):
            return
        params = self._get_main_params()
        sp = params["setpoint"]
        sp_v = (sp / 100.0) * VOLTAJE_MAX

        if not self.engine.history:
            self.block_cards["ref"][1].configure(text=f"{sp:.0f}% ({sp_v:.2f} V)")
            self.block_cards["ref"][2].configure(text=f"Umbral: {params['umbral']:.0f}%")
            self.block_cards["sum"][1].configure(text="e: +0.0 %")
            self.block_cards["sum"][2].configure(text=f"Banda: ±{params['banda']:.1f}%")
            self.block_cards["pid"][1].configure(text="P:+0.00 I:+0.00 D:+0.00")
            self.block_cards["pid"][2].configure(text="u(k): +0.000 GHz")
            self.block_cards["dvfs"][1].configure(text=f"{self.engine.frec:.2f} GHz")
            self.block_cards["dvfs"][2].configure(text=f"Rango [{params['frec_min']:.1f}–{params['frec_max']:.1f}]")
            self.block_cards["planta"][1].configure(text=f"{sp:.1f} % CPU")
            self.block_cards["planta"][2].configure(text="Esperando inicio")
            self.block_cards["sensor"][1].configure(text=f"f(t): {sp_v:.2f} V")
            self.block_cards["sensor"][2].configure(text="Escala 0–5 V")
            for k in self.block_cards:
                self._style_block_card(k, "neutral")
            return

        rec = self.engine.history[-1]
        det = self.engine.step_details[-1] if self.engine.step_details else {"p": 0.0, "i": 0.0, "d": 0.0, "nueva_capacidad": 0.0, "lim_sup": params["frec_max"]}
        crit_cpu = rec["cpu_usage"] >= params["umbral"]

        self.block_cards["ref"][1].configure(text=f"{sp:.0f}% ({sp_v:.2f} V)")
        self.block_cards["ref"][2].configure(text=f"Umbral: {params['umbral']:.0f}%")
        self._style_block_card("ref", "ref")

        self.block_cards["sum"][1].configure(text=f"e: {rec['error']:+.1f} %")
        self.block_cards["sum"][2].configure(
            text="EN BANDA MUERTA" if rec["en_banda"] else f"Fuera de ±{params['banda']:.1f}%"
        )
        self._style_block_card("sum", "band" if rec["en_banda"] else ("alert" if rec["error"] > 0 else "sub"))

        self.block_cards["pid"][1].configure(text=f"P:{det['p']:+.2f} I:{det['i']:+.2f} D:{det['d']:+.2f}")
        self.block_cards["pid"][2].configure(text=f"u(k): {rec['salida_pid']:+.3f} GHz")
        self._style_block_card("pid", "neutral" if rec["en_banda"] else "ok")

        self.block_cards["dvfs"][1].configure(text=f"{rec['frecuencia']:.2f} GHz")
        self.block_cards["dvfs"][2].configure(
            text=f"TOPE {det['lim_sup']:.2f} GHz (PROCHOT#)" if rec["throttling"] else f"Tope: {det['lim_sup']:.2f} GHz"
        )
        self._style_block_card("dvfs", "crit" if rec["throttling"] else ("ok" if rec["conmuto"] else "neutral"))

        self.block_cards["planta"][1].configure(text=f"{rec['cpu_usage']:.1f} % ({int(rec['peticiones'])}/s)")
        self.block_cards["planta"][2].configure(
            text=f"Cap: {int(det['nueva_capacidad'])}/s | {rec['temperatura']:.1f}°C"
        )
        self._style_block_card("planta", "crit" if (rec["throttling"] or crit_cpu) else ("alert" if rec["es_dos"] else "neutral"))

        self.block_cards["sensor"][1].configure(text=f"f(t): {rec['volts']:.2f} V")
        self.block_cards["sensor"][2].configure(text=f"ΔV: {rec['volts'] - sp_v:+.2f} V vs θi")
        self._style_block_card("sensor", "crit" if crit_cpu else "neutral")

    def _main_plot_target_height(self) -> int:
        return 1440 if self.v_projector.get() else 1260

    def _sync_main_plot_height(self):
        if not hasattr(self, "main_plot_canvas"):
            return
        w = max(self.main_plot_canvas.winfo_width(), 480)
        h = self._main_plot_target_height()
        self.main_plot_canvas.itemconfigure(self._main_plot_win_id, width=w, height=h)
        self.main_mpl_widget.configure(width=w, height=h)
        self.main_plot_canvas.configure(scrollregion=(0, 0, w, h))

    def _on_main_plot_viewport_resize(self, event):
        w = max(event.width, 480)
        h = self._main_plot_target_height()
        self.main_plot_canvas.itemconfigure(self._main_plot_win_id, width=w, height=h)
        self.main_mpl_widget.configure(width=w, height=h)
        self.main_plot_canvas.configure(scrollregion=(0, 0, w, h))

    def _bind_main_plot_wheel(self, _event):
        self.main_plot_canvas.bind_all("<MouseWheel>", self._on_main_plot_mousewheel)
        self.main_plot_canvas.bind_all("<Button-4>", lambda _e: self.main_plot_canvas.yview_scroll(-1, "units"))
        self.main_plot_canvas.bind_all("<Button-5>", lambda _e: self.main_plot_canvas.yview_scroll(1, "units"))

    def _unbind_main_plot_wheel(self, _event):
        self.main_plot_canvas.unbind_all("<MouseWheel>")
        self.main_plot_canvas.unbind_all("<Button-4>")
        self.main_plot_canvas.unbind_all("<Button-5>")

    def _on_main_plot_mousewheel(self, event):
        delta = -1 * (event.delta if abs(event.delta) < 10 else int(event.delta / 120))
        self.main_plot_canvas.yview_scroll(delta, "units")

    def _rebuild_main_axes(self):
        self.fig_main.clear()
        ratios = [0.85, 1.0, 1.0, 1.0, 0.95, 0.95, 1.15]
        self.axes_main = list(
            self.fig_main.subplots(7, 1, sharex=True, gridspec_kw={"height_ratios": ratios})
        )
        self.ax_main_ref_v = self.axes_main[0].twinx()
        self.ax_main_cpu_v = self.axes_main[6].twinx()

    def _on_toggle_pid_plot(self):
        self._redraw_plot_main()

    def _add_slider(self, parent, label, var, lo, hi, step, fmt, on_change=None, card: bool = False):
        f_style = "Card.TFrame" if card else "TFrame"
        l_style = "Card.TLabel" if card else "TLabel"
        s_style = "Card.Horizontal.TScale" if card else "Horizontal.TScale"
        row = ttk.Frame(parent, style=f_style)
        row.pack(fill="x", pady=0)
        ttk.Label(row, text=label, font=(self._ui_font, 8), style=l_style).pack(side="left")
        lbl_val = ttk.Label(row, text=fmt.format(var.get()), font=(self._ui_font, 8, "bold"), style=l_style)
        lbl_val.pack(side="right")

        def _cb(val_str):
            raw = float(val_str)
            snapped = round(round((raw - lo) / step) * step + lo, 4)
            if isinstance(var, tk.IntVar):
                snapped = int(round(snapped))
            var.set(snapped)
            lbl_val.configure(text=fmt.format(snapped))
            if on_change:
                on_change()

        sc = ttk.Scale(parent, from_=lo, to=hi, value=var.get(), orient="horizontal", style=s_style, command=_cb)
        sc.pack(fill="x", pady=(0, 3))
        var._scale_widget = sc
        var._val_label = lbl_val
        var._val_fmt = fmt
        return sc

    def _sync_slider_widget(self, var, new_val):
        var.set(new_val)
        if hasattr(var, "_scale_widget"):
            var._scale_widget.set(new_val)
        if hasattr(var, "_val_label"):
            var._val_label.configure(text=var._val_fmt.format(new_val))

    def _add_sched_row(self, parent, title, v_on, v_ini, v_dur, card: bool = False):
        f_style = "Card.TFrame" if card else "TFrame"
        c_style = "Card.TCheckbutton" if card else "TCheckbutton"
        l_style = "CardSub.TLabel" if card else "TLabel"
        row = ttk.Frame(parent, style=f_style)
        row.pack(fill="x", pady=2)
        ttk.Checkbutton(row, text=title, variable=v_on, width=14, style=c_style).pack(side="left")
        ttk.Label(row, text="t0:", style=l_style).pack(side="left")
        ttk.Spinbox(row, textvariable=v_ini, from_=0, to=9999, increment=5, width=4).pack(side="left", padx=2)
        ttk.Label(row, text="dur:", style=l_style).pack(side="left")
        ttk.Spinbox(row, textvariable=v_dur, from_=1, to=600, increment=5, width=4).pack(side="left", padx=2)

    def _safe_float(self, var, fallback: float) -> float:
        try:
            return float(var.get())
        except (tk.TclError, ValueError):
            return fallback

    def _safe_int(self, var, fallback: int) -> int:
        try:
            return int(var.get())
        except (tk.TclError, ValueError):
            return fallback

    def _get_main_params(self) -> dict:
        f_min = self._safe_float(self.v_fmin, 1.20)
        f_base = self._safe_float(self.v_fbase, 2.40)
        f_max = self._safe_float(self.v_fmax, 3.60)
        if f_max < f_min:
            f_max = f_min
        return {
            "setpoint": self.v_sp.get(),
            "banda": self.v_banda.get(),
            "umbral": self.v_umbral.get(),
            "kp": self.v_kp.get(),
            "ki": self.v_ki.get(),
            "kd": self.v_kd.get(),
            "frec_min": f_min,
            "frec_base": f_base,
            "frec_max": f_max,
        }

    def _get_main_dist_cfg(self) -> dict:
        return {
            "dos_vivo": self.v_dos_vivo.get(),
            "dos_vivo_mag": self.v_dos_vivo_mag.get(),
            "th_vivo": self.v_th_vivo.get(),
            "th_vivo_temp": self.v_th_vivo_temp.get(),
            "dos1_on": self.v_dos1_on.get(),
            "dos1_ini": self._safe_int(self.v_dos1_ini, 80),
            "dos1_dur": self._safe_int(self.v_dos1_dur, 11),
            "dos1_mag": self.v_dos1_mag.get(),
            "dos2_on": self.v_dos2_on.get(),
            "dos2_ini": self._safe_int(self.v_dos2_ini, 200),
            "dos2_dur": self._safe_int(self.v_dos2_dur, 11),
            "dos2_mag": self.v_dos2_mag.get(),
            "th_prog_on": self.v_th_prog_on.get(),
            "th_prog_ini": self._safe_int(self.v_th_prog_ini, 140),
            "th_prog_dur": self._safe_int(self.v_th_prog_dur, 21),
            "th_prog_temp": self.v_th_prog_temp.get(),
        }

    def _get_speed_tuple(self, var_str: str):
        for opt in SPEED_OPTIONS:
            if opt[0] == var_str:
                return opt
        return SPEED_OPTIONS[1]

    def _get_window_size(self, var_str: str) -> int:
        for label, size in WINDOW_OPTIONS:
            if label == var_str:
                return size
        return 100

    def _get_autopause_mode(self) -> str:
        val = self.var_autopause.get()
        for label, code in AUTOPAUSE_OPTIONS:
            if label == val:
                return code
        return "none"

    def _check_autopause_trigger(self, rec: dict, prev_rec: dict, params: dict) -> tuple[bool, str]:
        mode = self._get_autopause_mode()
        if mode == "none":
            return False, ""

        is_dos = bool(rec["es_dos"])
        is_th = bool(rec["throttling"])
        is_umbral = float(rec["cpu_usage"]) >= float(params["umbral"])
        is_crit = is_th or is_umbral

        was_dos = bool(prev_rec["es_dos"]) if prev_rec else False
        was_th = bool(prev_rec["throttling"]) if prev_rec else False
        was_umbral = (float(prev_rec["cpu_usage"]) >= float(params["umbral"])) if prev_rec else False
        was_crit = was_th or was_umbral

        if mode == "dos" and is_dos and not was_dos:
            return True, "Inicio de Ataque DoS"
        if mode == "thermal" and is_th and not was_th:
            return True, "Disparo Térmico PROCHOT# (≥90°C)"
        if mode == "critical" and is_crit and not was_crit:
            if is_th and not was_th:
                return True, "Falla Térmica PROCHOT# (≥90°C)"
            return True, f"CPU superó Umbral Crítico ({params['umbral']:.0f}%)"
        if mode == "any":
            reasons = []
            if is_dos and not was_dos:
                reasons.append("Ataque DoS")
            if is_th and not was_th:
                reasons.append("Falla Térmica PROCHOT#")
            if is_umbral and not was_umbral:
                reasons.append(f"CPU ≥ {params['umbral']:.0f}%")
            if reasons:
                return True, " + ".join(reasons)
        return False, ""

    def _on_dvfs_limit_edited(self, what: str):
        try:
            _ = float(self.v_fmin.get())
            _ = float(self.v_fbase.get())
            _ = float(self.v_fmax.get())
        except (tk.TclError, ValueError):
            return
        self._on_main_param_edited(f"Límite DVFS {what}")
        if not self.running:
            self._refresh_main_view()

    def _on_main_param_edited(self, what: str):
        sp_v = (self.v_sp.get() / 100.0) * VOLTAJE_MAX
        self.lbl_sp_volts.configure(text=f"Ref θi: {sp_v:.2f} V (0–5 V)")
        if self.engine.t > 0:
            desc = (
                f"{what} (SP={self.v_sp.get():.0f}%, ±{self.v_banda.get():.1f}%, "
                f"PID={self.v_kp.get():.2f}/{self.v_ki.get():.2f}/{self.v_kd.get():.2f})"
            )
            self.engine.register_param_change(desc)
            self._append_log_line(f"--- [CAMBIO EN VIVO en t={self.engine.t:04d}s] {desc} (sin reinicio) ---", tag="evento")
            if not self.running:
                self._refresh_main_view()
        elif not self.running:
            self._refresh_main_view()

    def _restore_nominal_main(self):
        self._sync_slider_widget(self.v_sp, 75.0)
        self._sync_slider_widget(self.v_banda, 5.0)
        self._sync_slider_widget(self.v_umbral, 85.0)
        self._sync_slider_widget(self.v_kp, 0.45)
        self._sync_slider_widget(self.v_ki, 0.08)
        self._sync_slider_widget(self.v_kd, 0.25)
        self.v_fmin.set(1.20)
        self.v_fbase.set(2.40)
        self.v_fmax.set(3.60)
        self.v_dos_vivo.set(False)
        self._sync_slider_widget(self.v_dos_vivo_mag, 4500)
        self.v_th_vivo.set(False)
        self._sync_slider_widget(self.v_th_vivo_temp, 95.0)
        self.v_dos1_on.set(True)
        self.v_dos1_ini.set(80)
        self.v_dos1_dur.set(11)
        self.v_th_prog_on.set(True)
        self.v_th_prog_ini.set(140)
        self.v_th_prog_dur.set(21)
        self.v_dos2_on.set(True)
        self.v_dos2_ini.set(200)
        self.v_dos2_dur.set(11)
        self._on_main_param_edited("Restaurar nominales")
        self._refresh_main_view()

    def _start_main(self):
        self.master.focus_set()
        if self.running:
            return
        self._autopause_reason = ""
        self.running = True
        self._update_status_main()
        self._tick_main()

    def _pause_main(self, reason: str = ""):
        self.running = False
        self._autopause_reason = reason
        if self.after_id is not None:
            try:
                self.master.after_cancel(self.after_id)
            except tk.TclError:
                pass
            self.after_id = None
        self._update_status_main()

    def _reset_main(self):
        self.master.focus_set()
        self._pause_main()
        self._autopause_reason = ""
        self.engine.reset(frec_base=self._safe_float(self.v_fbase, 2.40), setpoint_init=self.v_sp.get())
        self.dist_gen.reset(use_seed=self.v_use_seed.get(), seed=2026)
        self._step_counter = 0
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")
        self._update_status_main()
        self._refresh_main_view()

    def _log_tag_for_record(self, rec: dict, params: dict) -> str:
        if rec["throttling"] or rec["cpu_usage"] >= params["umbral"] or "CRÍTICO" in rec["estado"]:
            return "critico"
        if "ALERTA" in rec["estado"] or rec["es_dos"]:
            return "alerta"
        if "SUBUTILIZADO" in rec["estado"]:
            return "sub"
        return "normal"

    def _execute_one_step_main(self):
        params = self._get_main_params()
        cfg = self._get_main_dist_cfg()
        req, temp, es_dos = self.dist_gen.sample(self.engine.t, cfg)
        rec = self.engine.step(params, req, temp, es_dos=es_dos)
        det = self.engine.step_details[-1]
        tag = self._log_tag_for_record(rec, params)
        self._append_log_line(
            f"[t={rec['tiempo']:04d}s] CPU: {rec['cpu_usage']:5.1f}% ({rec['volts']:4.2f}V) | "
            f"Err: {rec['error']:+5.1f}% | Req: {int(rec['peticiones']):5d}/s | "
            f"Temp: {rec['temperatura']:4.1f}°C | DVFS: {rec['frecuencia']:4.2f} GHz | "
            f"PID(P:{det['p']:+.2f} I:{det['i']:+.2f} D:{det['d']:+.2f}) u:{rec['salida_pid']:+6.3f} | [{rec['estado']}]",
            tag=tag,
        )
        return rec

    def _step_once_main(self):
        self.master.focus_set()
        self._pause_main()
        self._execute_one_step_main()
        self._update_status_main()
        self._refresh_main_view()

    def _advance_batch_main(self, n_steps: int):
        self.master.focus_set()
        was_running = self.running
        self._pause_main()
        for _ in range(n_steps):
            self._execute_one_step_main()
        self._update_status_main()
        self._refresh_main_view()
        if was_running:
            self._start_main()

    def _run_batch_300_main(self):
        self.master.focus_set()
        self._reset_main()
        if self._get_window_size(self.v_ventana.get()) in (100, 200):
            self.v_ventana.set(WINDOW_OPTIONS[2][0])  # Últimos 300 s para ver toda la corrida
        for _ in range(300):
            self._execute_one_step_main()
        self._update_status_main()
        self._refresh_main_view()

    def _tick_main(self):
        if not self.running or self._closing:
            return
        prev_rec = self.engine.history[-1] if self.engine.history else None
        params = self._get_main_params()
        rec = self._execute_one_step_main()
        self._step_counter += 1

        should_pause, pause_reason = self._check_autopause_trigger(rec, prev_rec, params)
        if should_pause:
            self._pause_main(reason=pause_reason)
            self._refresh_main_view()
            return

        _, interval_ms, redraw_every, _ = self._get_speed_tuple(self.var_speed.get())
        self._update_kpis_main()
        self._update_block_diagram()
        if self._step_counter % redraw_every == 0:
            self._redraw_plot_main()
        self._update_status_main()
        self.after_id = self.master.after(interval_ms, self._tick_main)

    def _update_status_main(self):
        th = self._th()
        _, interval_ms, _, mult = self._get_speed_tuple(self.var_speed.get())
        t_now = self.engine.t
        params = self._get_main_params()

        if not self.engine.history:
            badge_key = "LISTO"
        else:
            rec = self.engine.history[-1]
            if rec["throttling"] or "CRÍTICO" in rec["estado"]:
                badge_key = "CRÍTICO"
            elif rec["cpu_usage"] >= params["umbral"]:
                badge_key = "UMBRAL"
            elif "ALERTA" in rec["estado"] or rec["es_dos"]:
                badge_key = "ALERTA"
            elif "SUBUTILIZADO" in rec["estado"]:
                badge_key = "SUBUTILIZADO"
            else:
                badge_key = "NORMAL"

        st = th["badges"][badge_key]
        self.lbl_state_badge.configure(text=st["label"], bg=st["bg"], fg=st["fg"])

        if self.running:
            self.lbl_status_main.configure(
                text=f"En vivo · t = {t_now} s ({format_mmss(t_now)}) · {mult:g}x",
                foreground=th["dvfs"],
            )
        elif self._autopause_reason:
            self.lbl_status_main.configure(
                text=f"Auto-pausa (t = {t_now - 1} s): {self._autopause_reason}",
                foreground=th["cpu_crit"],
            )
        elif t_now > 0:
            self.lbl_status_main.configure(
                text=f"Pausado · t = {t_now} s ({format_mmss(t_now)}) · [→] +1 s",
                foreground=th["th_cap"],
            )
        else:
            self.lbl_status_main.configure(
                text="Listo (t = 0 s) · [Espacio] Play/Pausa · [→] +1 s",
                foreground=th["fg_sub"],
            )

    def _append_log_line(self, line: str, tag: str = None):
        self.txt_log.configure(state="normal")
        if tag:
            self.txt_log.insert("end", line + "\n", tag)
        else:
            self.txt_log.insert("end", line + "\n")
        num_lines = int(self.txt_log.index("end-1c").split(".")[0])
        if num_lines > 600:
            self.txt_log.delete("1.0", f"{num_lines - 500}.0")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _update_kpis_main(self):
        th = self._th()
        params = self._get_main_params()
        sp_volts = (params["setpoint"] / 100.0) * VOLTAJE_MAX
        _, _, _, mult = self._get_speed_tuple(self.var_speed.get())
        if not self.engine.history:
            self.kpi_widgets["tiempo"][0].configure(text="0 s (00m 00s)", foreground=th["fg"])
            self.kpi_widgets["tiempo"][1].configure(text=f"Δt = 1.0 s · {mult:g}x", foreground=th["fg_muted"])
            self.kpi_widgets["cpu"][0].configure(text=f"{params['setpoint']:.1f} %  (e +0.0%)", foreground=th["fg"])
            self.kpi_widgets["cpu"][1].configure(text="Tráfico: —", foreground=th["fg_muted"])
            self.kpi_widgets["volts"][0].configure(text=f"{sp_volts:.2f} V  (Ref {sp_volts:.2f} V)", foreground=th["fg"])
            self.kpi_widgets["volts"][1].configure(text=f"Banda: ±{params['banda']:.1f}%", foreground=th["fg_muted"])
            self.kpi_widgets["frec"][0].configure(text=f"{self.engine.frec:.2f} GHz  (u +0.000)", foreground=th["fg"])
            self.kpi_widgets["frec"][1].configure(text="0 conm. · En banda: —", foreground=th["fg_muted"])
            self.kpi_widgets["temp"][0].configure(text="40.0 °C", foreground=th["fg"])
            self.kpi_widgets["temp"][1].configure(text="Normal (< 90°C)", foreground=th["fg_muted"])
            return

        rec = self.engine.history[-1]
        m = self.engine.summary_metrics()
        self.kpi_widgets["tiempo"][0].configure(text=f"{rec['tiempo']} s ({format_mmss(rec['tiempo'])})", foreground=th["fg"])
        self.kpi_widgets["tiempo"][1].configure(text=f"{m['pasos']} ciclos · {mult:g}x", foreground=th["fg_muted"])
        self.kpi_widgets["cpu"][0].configure(
            text=f"{rec['cpu_usage']:.1f} %  (e {rec['error']:+.1f}%)",
            foreground=th["cpu_crit"] if rec["cpu_usage"] >= params["umbral"] else (th["cpu_dos"] if rec["es_dos"] else th["fg"]),
        )
        self.kpi_widgets["cpu"][1].configure(text=f"Tráfico: {int(rec['peticiones'])} req/s", foreground=th["fg_muted"])
        self.kpi_widgets["volts"][0].configure(text=f"{rec['volts']:.2f} V  (Ref {sp_volts:.2f} V)", foreground=th["fg"])
        self.kpi_widgets["volts"][1].configure(text=f"Banda: ±{params['banda']:.1f}%", foreground=th["fg_muted"])
        self.kpi_widgets["frec"][0].configure(text=f"{rec['frecuencia']:.2f} GHz  (u {rec['salida_pid']:+.3f})", foreground=th["fg"])
        self.kpi_widgets["frec"][1].configure(text=f"{m['conmutaciones']} conm. · {m['pct_banda']:.0f}% banda", foreground=th["fg_muted"])
        self.kpi_widgets["temp"][0].configure(
            text=f"{rec['temperatura']:.1f} °C",
            foreground=th["cpu_crit"] if rec["throttling"] else th["fg"],
        )
        self.kpi_widgets["temp"][1].configure(
            text="PROCHOT# ACTIVO" if rec["throttling"] else "Normal (< 90°C)",
            foreground=th["cpu_crit"] if rec["throttling"] else th["fg_muted"],
        )

    def _refresh_main_view(self):
        self._update_status_main()
        self._update_kpis_main()
        self._update_block_diagram()
        self._redraw_plot_main()

    def _redraw_plot_main(self):
        th = self._th()
        params = self._get_main_params()
        ax_ref, ax_err, ax_pid, ax_dvfs, ax_p1, ax_p2, ax_cpu = self.axes_main
        ax_ref_v = self.ax_main_ref_v
        ax_cpu_v = self.ax_main_cpu_v
        all_axes = list(self.axes_main) + [ax_ref_v, ax_cpu_v]
        for ax in all_axes:
            ax.clear()

        fs = self._font_scale()
        lw = self._lw_scale()

        win = self._get_window_size(self.v_ventana.get())
        if win > 0 and len(self.engine.history) > win:
            data = self.engine.history[-win:]
            details = self.engine.step_details[-win:]
        else:
            data = self.engine.history
            details = self.engine.step_details

        show_pid_breakdown = self.v_show_pid_plot.get()
        pid_title_base = (
            "3. Acción de Control PID: u(k) y desglose P / I / D"
            if show_pid_breakdown
            else "3. Acción de Control PID: Señal de salida u(k)"
        )

        if not data:
            self._main_hover_cache = None
            self._main_vlines = []
            self._main_tooltips = {}
            for ax_i, ax in enumerate(self.axes_main):
                self._style_axes_clean(ax, keep_right=(ax_i in (0, 6)))
                ax.tick_params(labelsize=8.2 * fs, colors=th["tick"])
            for ax_t in (ax_ref_v, ax_cpu_v):
                self._style_twin_axes_clean(ax_t)
                ax_t.tick_params(labelsize=8.2 * fs, colors=th["tick"])
                ax_t.yaxis.set_label_position("right")
                ax_t.yaxis.tick_right()

            ax_ref.set_ylim(30, 100)
            ax_ref_v.set_ylim(1.5, 5.0)
            ax_ref.set_ylabel("SP (%)", fontsize=8.5 * fs, color=th["axis_label"])
            ax_ref_v.set_ylabel("θi (V)", fontsize=8.5 * fs, color=th["axis_label"])
            ax_err.set_ylabel("Error (%)", fontsize=8.5 * fs, color=th["axis_label"])
            ax_pid.set_ylabel("u(k) (GHz)", fontsize=8.5 * fs, color=th["axis_label"])
            ax_dvfs.set_ylabel("Frec (GHz)", fontsize=8.5 * fs, color=th["axis_label"])
            ax_p1.set_ylabel("Req / s", fontsize=8.5 * fs, color=th["axis_label"])
            ax_p2.set_ylabel("Temp (°C)", fontsize=8.5 * fs, color=th["axis_label"])
            ax_cpu.set_ylim(0, 110)
            ax_cpu_v.set_ylim(0, 5.5)
            ax_cpu.set_ylabel("% CPU", fontsize=8.5 * fs, color=th["axis_label"])
            ax_cpu_v.set_ylabel("f(t) [V]", fontsize=8.5 * fs, color=th["axis_label"])

            ax_cpu.text(
                0.5,
                0.5,
                "Presioná '▶ Iniciar' o '⚡ 300 s' para visualizar las 7 señales alineadas",
                ha="center",
                va="center",
                transform=ax_cpu.transAxes,
                fontsize=10.5 * fs,
                color=th["fg_muted"],
            )
            ax_ref.set_title("1. Referencia / Setpoint (θi)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_err.set_title("2. Error del Lazo e(t) = y(t) − θi", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_pid.set_title(pid_title_base, loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_dvfs.set_title("4. Actuador DVFS — Frecuencia de Reloj (f_CPU)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_p1.set_title("5a. Perturbación Externa P₁: Demanda de Tráfico (req/s)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_p2.set_title("5b. Perturbación Interna P₂: Temperatura de Silicio (°C)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_cpu.set_title("6. Variable Controlada (% Uso de CPU) y Realimentación f(t) [0–5 V]", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])
            ax_cpu.set_xlabel("Tiempo simulado t [segundos reales — Δt = 1.0 s]", fontsize=9 * fs, color=th["axis_label"])
            self.fig_main.tight_layout(pad=0.85, h_pad=0.55)
            self.canvas_main.draw_idle()
            return

        ts = [r["tiempo"] for r in data]
        sps = [r["setpoint"] for r in data]
        sps_v = [(sp / 100.0) * VOLTAJE_MAX for sp in sps]
        bandas = [r["banda"] for r in data]
        errs = [r["error"] for r in data]
        us = [r["salida_pid"] for r in data]
        frecs = [r["frecuencia"] for r in data]
        reqs = [r["peticiones"] for r in data]
        temps = [r["temperatura"] for r in data]
        cpus = [r["cpu_usage"] for r in data]
        volts = [r["volts"] for r in data]
        dos_mask = [bool(r["es_dos"]) for r in data]
        th_mask = [bool(r["throttling"]) for r in data]
        crit_mask = [float(r["cpu_usage"]) >= params["umbral"] for r in data]

        highlight = self.v_highlight_faults.get()
        if highlight:
            self._draw_fault_overlays(
                axes=self.axes_main,
                ts=ts,
                dos_mask=dos_mask,
                th_mask=th_mask,
                crit_mask=crit_mask,
                show_labels=True,
                badge_ax_cpu=ax_cpu,
                badge_ax_dist=ax_p1,
                badge_ax_th=ax_p2,
            )

        # Marcas verticales de cambios de parámetros en vivo en todos los ejes
        if self.v_show_markers.get() and self.engine.param_events:
            t_min_vis, t_max_vis = ts[0], ts[-1]
            for ev_t, _ev_desc in self.engine.param_events:
                if t_min_vis <= ev_t <= t_max_vis:
                    for ax_m in self.axes_main:
                        ax_m.axvline(x=ev_t, color=th["marker"], linestyle=":", linewidth=1.3, alpha=0.85)
                    ax_ref.text(ev_t - 0.8, 34, f"Δp@{ev_t}s", fontsize=7.2 * fs, color=th["marker"], rotation=90, va="bottom", ha="right", clip_on=True)

        # -----------------------------------------------------------------
        # 1. Referencia / Setpoint (θi) [%] y [V]
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_ref, keep_right=True)
        self._style_twin_axes_clean(ax_ref_v)
        sp_actual = params["setpoint"]
        sp_actual_v = (sp_actual / 100.0) * VOLTAJE_MAX
        ax_ref.step(
            ts, sps, where="post", color=th["setpoint"], linewidth=1.9 * lw,
            label=f"Setpoint θi ({sp_actual:.0f}% = {sp_actual_v:.2f} V)", zorder=4,
        )
        ax_ref.set_ylabel("SP (%)", fontsize=8.5 * fs, color=th["axis_label"])
        ax_ref.set_ylim(30, 100)
        ax_ref.set_yticks([40, 60, 75, 90])
        ax_ref.tick_params(labelsize=8.2 * fs, colors=th["tick"])

        ax_ref_v.yaxis.set_label_position("right")
        ax_ref_v.yaxis.tick_right()
        ax_ref_v.set_ylabel("θi (V)", fontsize=8.5 * fs, color=th["setpoint"])
        ax_ref_v.set_ylim(1.5, 5.0)
        ax_ref_v.set_yticks([2.0, 3.0, 3.75, 4.5])
        ax_ref_v.tick_params(axis="y", labelcolor=th["setpoint"], colors=th["tick"], labelsize=8.0 * fs)
        leg_ref = ax_ref.legend(loc="upper right", fontsize=7.4 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_ref.get_texts():
            t_lbl.set_color(th["fg"])
        ax_ref.set_title(
            f"1. Referencia / Setpoint (θi = {sp_actual:.0f}% ≙ {sp_actual_v:.2f} V)  ·  t = {ts[0]}–{ts[-1]} s",
            loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"],
        )

        # -----------------------------------------------------------------
        # 2. Error del Lazo e(t) [%] con Banda Muerta
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_err)
        b_pos = bandas
        b_neg = [-b for b in bandas]
        ax_err.fill_between(
            ts, b_neg, b_pos, color=th["deadband"], alpha=th["deadband_alpha"],
            label=f"Banda Muerta (±{params['banda']:.1f}%)", zorder=1,
        )
        ax_err.step(ts, b_pos, where="post", color=th["th_cap"], linestyle="--", linewidth=0.9 * lw, alpha=0.8)
        ax_err.step(ts, b_neg, where="post", color=th["th_cap"], linestyle="--", linewidth=0.9 * lw, alpha=0.8)
        ax_err.axhline(y=0.0, color=th["ceil"], linestyle="-", linewidth=0.8, alpha=0.6)
        ax_err.plot(ts, errs, color=th["cpu_norm"], linewidth=1.7 * lw, label="Error e(t)", zorder=4)
        out_pts = [(t, e) for t, e, b in zip(ts, errs, bandas) if abs(e) > b]
        if highlight and out_pts:
            ax_err.scatter(
                [p[0] for p in out_pts], [p[1] for p in out_pts],
                color=th["cpu_dos"], s=14 * lw, zorder=5, label="Fuera de banda",
            )
        max_abs_err = max([abs(e) for e in errs] + bandas + [6.0])
        err_lim = max(12.0, min(55.0, max_abs_err * 1.22))
        ax_err.set_ylim(-err_lim, err_lim)
        ax_err.set_ylabel("Error (%)", fontsize=8.5 * fs, color=th["axis_label"])
        ax_err.tick_params(labelsize=8.2 * fs, colors=th["tick"])
        leg_err = ax_err.legend(loc="upper right", ncol=3, fontsize=7.3 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_err.get_texts():
            t_lbl.set_color(th["fg"])
        ax_err.set_title("2. Error del Lazo e(t) = y(t) − θi  (Zona de Banda Muerta)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])

        # -----------------------------------------------------------------
        # 3. Acción de Control PID u(k) [GHz] (+ P/I/D si está tildado)
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_pid)
        ax_pid.axhline(y=0.0, color=th["ceil"], linestyle="-", linewidth=0.8, alpha=0.6)
        if show_pid_breakdown and details:
            ps = [d["p"] for d in details]
            is_ = [d["i"] for d in details]
            ds = [d["d"] for d in details]
            ax_pid.plot(ts, ps, color=th["pid_p"], linewidth=1.25 * lw, label="Acción P", zorder=3)
            ax_pid.plot(ts, is_, color=th["pid_i"], linewidth=1.25 * lw, label="Acción I", zorder=3)
            ax_pid.plot(ts, ds, color=th["pid_d"], linewidth=1.25 * lw, label="Acción D", zorder=3)
            ax_pid.plot(ts, us, color=th["pid_u"], linestyle="--", linewidth=1.65 * lw, label="Salida u(k)", zorder=4)
            ncol_pid = 4
        else:
            ax_pid.step(ts, us, where="post", color=th["pid_u"], linewidth=1.75 * lw, label="Salida PID u(k) [ΔGHz]", zorder=4)
            ncol_pid = 1
        ax_pid.set_ylabel("u(k) (GHz)", fontsize=8.5 * fs, color=th["axis_label"])
        ax_pid.margins(y=0.25)
        ax_pid.tick_params(labelsize=8.2 * fs, colors=th["tick"])
        leg_pid = ax_pid.legend(loc="upper right", ncol=ncol_pid, fontsize=7.3 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_pid.get_texts():
            t_lbl.set_color(th["fg"])
        ax_pid.set_title(pid_title_base, loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])

        # -----------------------------------------------------------------
        # 4. Actuador DVFS — Frecuencia de Reloj (f_CPU) [GHz]
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_dvfs)
        ax_dvfs.step(ts, frecs, where="post", color=th["dvfs"], linewidth=1.9 * lw, label="Frecuencia CPU", zorder=4)
        if highlight and any(th_mask):
            ax_dvfs.scatter(
                [t for t, th_v in zip(ts, th_mask) if th_v],
                [f for f, th_v in zip(frecs, th_mask) if th_v],
                color=th["cpu_crit"], s=18 * lw, zorder=5, label="Tope PROCHOT#",
            )
        ax_dvfs.axhline(y=params["frec_max"], color=th["fmax"], linestyle=":", linewidth=1.1 * lw, label=f"Máx ({params['frec_max']:.2f} GHz)")
        ax_dvfs.axhline(y=TOPE_FREC_THROTTLING, color=th["th_cap"], linestyle="--", linewidth=1.1 * lw, alpha=0.85, label="PROCHOT# (2.60 GHz)")
        ax_dvfs.axhline(y=params["frec_min"], color=th["fmin"], linestyle=":", linewidth=1.1 * lw, label=f"Mín ({params['frec_min']:.2f} GHz)")
        ax_dvfs.set_ylabel("Frec (GHz)", fontsize=8.5 * fs, color=th["axis_label"])
        ax_dvfs.set_ylim(max(0.4, params["frec_min"] - 0.40), params["frec_max"] + 0.40)
        ax_dvfs.tick_params(labelsize=8.2 * fs, colors=th["tick"])
        leg_dvfs = ax_dvfs.legend(loc="lower right", ncol=3, fontsize=7.2 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_dvfs.get_texts():
            t_lbl.set_color(th["fg"])
        ax_dvfs.set_title("4. Actuador DVFS — Frecuencia de Reloj (f_CPU)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])

        # -----------------------------------------------------------------
        # 5a. Perturbación Externa P₁: Tráfico de Usuarios / DoS [req/s]
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_p1)
        ax_p1.plot(ts, reqs, color=th["req"], linewidth=1.6 * lw, label="Demanda de Tráfico (req/s)", zorder=4)
        if highlight and any(dos_mask):
            ax_p1.scatter(
                [t for t, d in zip(ts, dos_mask) if d],
                [r for r, d in zip(reqs, dos_mask) if d],
                color=th["cpu_dos"], s=16 * lw, zorder=5, label="Ráfaga DoS",
            )
        ax_p1.set_ylabel("Req / s", fontsize=8.5 * fs, color=th["req"])
        ax_p1.tick_params(axis="y", labelcolor=th["req"], colors=th["tick"], labelsize=8.2 * fs)
        ax_p1.tick_params(axis="x", labelsize=8.2 * fs, colors=th["tick"])
        r_min, r_max = min(reqs), max(reqs)
        ax_p1.set_ylim(max(0.0, r_min * 0.85), max(r_max * 1.32, r_min + 500.0))
        leg_p1 = ax_p1.legend(loc="upper right", ncol=1, fontsize=7.3 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_p1.get_texts():
            t_lbl.set_color(th["fg"])
        ax_p1.set_title("5a. Perturbación Externa P₁: Demanda de Tráfico / DoS (req/s)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])

        # -----------------------------------------------------------------
        # 5b. Perturbación Interna P₂: Temperatura de Silicio [°C]
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_p2)
        ax_p2.plot(ts, temps, color=th["temp"], linewidth=1.6 * lw, label="Temperatura Silicio (°C)", zorder=4)
        ax_p2.axhline(y=LIMITE_TERMICO, color=th["prochot"], linestyle="--", linewidth=1.1 * lw, label="Límite PROCHOT# (90°C)")
        if highlight and any(th_mask):
            ax_p2.fill_between(
                ts, LIMITE_TERMICO, temps, where=np.array(th_mask, dtype=bool),
                interpolate=True, color=th["th_span"], alpha=0.45, zorder=2,
            )
            ax_p2.scatter(
                [t for t, th_v in zip(ts, th_mask) if th_v],
                [tp for tp, th_v in zip(temps, th_mask) if th_v],
                color=th["cpu_crit"], s=18 * lw, zorder=5,
            )
        ax_p2.set_ylabel("Temp (°C)", fontsize=8.5 * fs, color=th["temp"])
        ax_p2.tick_params(axis="y", labelcolor=th["temp"], colors=th["tick"], labelsize=8.2 * fs)
        ax_p2.tick_params(axis="x", labelsize=8.2 * fs, colors=th["tick"])
        ax_p2.set_ylim(30, 118)
        leg_p2 = ax_p2.legend(loc="upper right", ncol=2, fontsize=7.3 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_p2.get_texts():
            t_lbl.set_color(th["fg"])
        ax_p2.set_title("5b. Perturbación Interna P₂: Temperatura de Silicio (°C)", loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"])

        # -----------------------------------------------------------------
        # 6. Salida Controlada (% Uso de CPU) y Realimentación f(t) [0–5 V]
        # -----------------------------------------------------------------
        self._style_axes_clean(ax_cpu, keep_right=True)
        self._style_twin_axes_clean(ax_cpu_v)
        self._plot_cpu_with_faults(ax_cpu, ts, cpus, params["umbral"], dos_mask, th_mask, crit_mask)
        umbral_v = (params["umbral"] / 100.0) * VOLTAJE_MAX
        ax_cpu.axhline(
            y=params["umbral"], color=th["umbral"], linestyle="-.", linewidth=1.15 * lw, alpha=0.88,
            label=f"Umbral Crítico ({params['umbral']:.0f}% = {umbral_v:.2f} V)", zorder=3,
        )
        ax_cpu.axhline(y=100.0, color=th["ceil"], linestyle="-", linewidth=0.8, alpha=0.45, label="Saturación 100% (5.00 V)")
        ax_cpu.set_ylabel("% CPU", fontsize=8.5 * fs, color=th["axis_label"])
        ax_cpu.set_ylim(0, 110)
        ax_cpu.set_yticks([0, 25, 50, 75, 85, 100])
        ax_cpu.tick_params(labelsize=8.2 * fs, colors=th["tick"])

        ax_cpu_v.yaxis.set_label_position("right")
        ax_cpu_v.yaxis.tick_right()
        ax_cpu_v.set_ylabel("f(t) [V]", fontsize=8.5 * fs, color=th["cpu_norm"])
        ax_cpu_v.set_ylim(0.0, 5.5)
        ax_cpu_v.set_yticks([0.0, 1.25, 2.5, 3.75, 4.25, 5.0])
        ax_cpu_v.tick_params(axis="y", labelcolor=th["cpu_norm"], colors=th["tick"], labelsize=8.0 * fs)

        leg_cpu = ax_cpu.legend(loc="lower right", ncol=3, fontsize=7.2 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg_cpu.get_texts():
            t_lbl.set_color(th["fg"])
        ax_cpu.set_title(
            "6. Salida Controlada (% Uso de CPU) y Realimentación f(t) = H·y(t) [0–5 V]",
            loc="left", fontweight="bold", fontsize=9.4 * fs, color=th["title"],
        )

        ax_cpu.set_xlabel("Tiempo simulado t [segundos reales — Δt = 1.0 s]", fontsize=9 * fs, color=th["axis_label"])
        self._set_clean_xlim(ax_cpu, ts)

        # Preparar caché y artistas para tooltip interactivo sincronizado en los 7 gráficos
        anchors = {
            ax_ref: sps,
            ax_ref_v: sps_v,
            ax_err: errs,
            ax_pid: us,
            ax_dvfs: frecs,
            ax_p1: reqs,
            ax_p2: temps,
            ax_cpu: cpus,
            ax_cpu_v: volts,
        }

        self._main_hover_cache = {
            "ts": ts,
            "data": data,
            "details": details,
            "umbral": params["umbral"],
            "anchors": anchors,
        }
        self._main_hover_idx = None
        self._main_vlines, self._main_tooltips = self._prepare_hover_artists(
            self.axes_main, anchors, font_size=7.8 * fs
        )

        self.fig_main.tight_layout(pad=0.85, h_pad=0.55)
        self.canvas_main.draw_idle()

    def _on_hover_main(self, event):
        def _build_text(cache, idx):
            th = self._th()
            r = cache["data"][idx]
            det = cache["details"][idx] if idx < len(cache["details"]) else {"p": 0.0, "i": 0.0, "d": 0.0}
            crit = r["throttling"] or r["cpu_usage"] >= cache["umbral"]
            if crit:
                edge, bg = th["cpu_crit"], th["tooltip_crit_bg"]
            elif r["es_dos"] or "ALERTA" in r["estado"]:
                edge, bg = th["cpu_dos"], th["tooltip_dos_bg"]
            elif r["en_banda"]:
                edge, bg = th["fmax"], th["tooltip_band_bg"]
            else:
                edge, bg = th["cpu_norm"], th["tooltip_norm_bg"]

            txt = (
                f"t = {r['tiempo']} s ({format_mmss(r['tiempo'])})  [{r['estado']}]\n"
                f"CPU: {r['cpu_usage']:.1f}% ({r['volts']:.2f}V) | SP: {r['setpoint']:.0f}% | Err: {r['error']:+.1f}%\n"
                f"PID: P={det['p']:+.3f}  I={det['i']:+.3f}  D={det['d']:+.3f}  u={r['salida_pid']:+.3f}\n"
                f"DVFS: {r['frecuencia']:.2f} GHz | Req: {int(r['peticiones'])}/s | Temp: {r['temperatura']:.1f}°C"
            )
            return txt, edge, bg

        self._update_hover_display(
            event,
            self.canvas_main,
            self._main_hover_cache,
            self._main_vlines,
            self._main_tooltips,
            "_main_hover_idx",
            _build_text,
        )

    def _save_main_snapshot(self):
        if not self.engine.history:
            messagebox.showinfo("Sin datos", "Ejecutá al menos unos segundos antes de guardar una corrida.")
            return
        p = self._get_main_params()
        default_name = (
            f"Corrida #{len(self.shared_snapshots) + 1} "
            f"(SP={p['setpoint']:.0f}%, ±{p['banda']:.1f}%, PID={p['kp']:.2f}/{p['ki']:.2f}/{p['kd']:.2f})"
        )
        name = simpledialog.askstring("Guardar Corrida para Comparar", "Nombre de esta corrida:", initialvalue=default_name, parent=self.master)
        if not name:
            return
        self.shared_snapshots.append({
            "name": name.strip(),
            "params": copy.deepcopy(p),
            "history": copy.deepcopy(self.engine.history),
            "metrics": self.engine.summary_metrics(),
            "created": datetime.datetime.now().strftime("%H:%M:%S"),
        })
        self._refresh_snapshots_list()
        messagebox.showinfo("Corrida guardada", f"Se guardó '{name}'. Podés compararla en la pestaña 'Comparativa de Corridas Guardadas'.")

    def _default_sim_dir(self) -> str:
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sim_dir = os.path.join(raiz, "simulacion")
        os.makedirs(sim_dir, exist_ok=True)
        return sim_dir

    def _export_csv(self):
        if not self.engine.history:
            messagebox.showinfo("Sin datos", "No hay datos simulados para exportar.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.master,
            title="Guardar historial en CSV",
            initialdir=self._default_sim_dir(),
            initialfile=f"simulacion_cpu_t{self.engine.t}.csv",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
        )
        if path:
            pd.DataFrame(self.engine.history).to_csv(path, index=False)
            messagebox.showinfo("Exportación exitosa", f"Archivo CSV guardado en:\n{path}")

    def _export_txt(self):
        if not self.engine.history:
            messagebox.showinfo("Sin datos", "No hay datos simulados para exportar.")
            return
        path = filedialog.asksaveasfilename(
            parent=self.master,
            title="Guardar Tablero de Control en TXT",
            initialdir=self._default_sim_dir(),
            initialfile=f"tablero_control_t{self.engine.t}.txt",
            defaultextension=".txt",
            filetypes=[("Texto", "*.txt")],
        )
        if path:
            lines = [
                f"[Seg {r['tiempo']:04d}] | CPU: {r['cpu_usage']:5.1f}% ({r['volts']:4.2f}V) | "
                f"Error: {r['error']:+5.1f}% | Req: {int(r['peticiones']):5d} req/s | "
                f"Temp: {r['temperatura']:4.1f}°C | DVFS: {r['frecuencia']:4.2f} GHz | "
                f"u(t): {r['salida_pid']:+5.3f} | [{r['estado']}]"
                for r in self.engine.history
            ]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            messagebox.showinfo("Exportación exitosa", f"Tablero TXT guardado en:\n{path}")

    # =========================================================================
    # PESTAÑA 2: COMPARATIVA EN VIVO (2 SIMULACIONES SIMULTÁNEAS A vs. B)
    # =========================================================================
    def _build_tab_compare_live(self):
        th = self._th()
        top = ttk.Frame(self.tab_compare_live, padding=(8, 6, 8, 2))
        top.pack(fill="x")

        ttk.Button(top, text="▶ Iniciar", style="Accent.TButton", command=self._start_cmp, takefocus=False).pack(side="left", padx=(0, 3))
        ttk.Button(top, text="⏸ Pausar", command=self._pause_cmp, takefocus=False).pack(side="left", padx=2)
        ttk.Button(top, text="⏭ +1 s", command=self._step_once_cmp, takefocus=False).pack(side="left", padx=2)
        ttk.Button(top, text="⏩ +60 s", command=lambda: self._advance_batch_cmp(60), takefocus=False).pack(side="left", padx=2)
        ttk.Button(top, text="⚡ 300 s", command=self._run_batch_300_cmp, takefocus=False).pack(side="left", padx=2)
        ttk.Button(top, text="↺ Reiniciar", command=self._reset_cmp, takefocus=False).pack(side="left", padx=(6, 2))
        ttk.Button(top, text="📌 Guardar A/B", command=self._save_cmp_snapshots, takefocus=False).pack(side="left", padx=4)

        spd_f = ttk.Frame(top)
        spd_f.pack(side="right")
        ttk.Label(spd_f, text="Vel.:").pack(side="left", padx=(0, 4))
        self.var_cmp_speed = tk.StringVar(value=SPEED_OPTIONS[3][0])  # 5x por defecto para ver comparativa ágil
        cb_cs = ttk.Combobox(
            spd_f,
            textvariable=self.var_cmp_speed,
            values=[o[0] for o in SPEED_OPTIONS],
            state="readonly",
            width=26,
        )
        cb_cs.pack(side="left")
        cb_cs.bind("<<ComboboxSelected>>", lambda _e: self._update_cmp_status())

        # Barra de presets + estado
        preset_bar = ttk.Frame(self.tab_compare_live, padding=(8, 2, 8, 4))
        preset_bar.pack(fill="x")
        ttk.Label(preset_bar, text="Escenario:", style="Muted.TLabel").pack(side="left")
        self.var_preset = tk.StringVar(value=list(COMPARE_PRESETS.keys())[0])
        ttk.Combobox(
            preset_bar,
            textvariable=self.var_preset,
            values=list(COMPARE_PRESETS.keys()),
            state="readonly",
            width=52,
        ).pack(side="left", padx=6)
        ttk.Button(preset_bar, text="Aplicar a A y B", command=self._apply_cmp_preset, takefocus=False).pack(side="left")

        st0 = th["badges"]["LISTO"]
        self.lbl_cmp_badge = tk.Label(
            preset_bar,
            text=st0["label"],
            font=(self._ui_font, 8, "bold"),
            bg=st0["bg"],
            fg=st0["fg"],
            padx=8,
            pady=2,
            relief="flat",
        )
        self.lbl_cmp_badge.pack(side="right", padx=(6, 0))
        self.lbl_cmp_status = ttk.Label(preset_bar, text="Listo (t = 0 s)", font=(self._ui_font, 9), foreground=th["fg_sub"])
        self.lbl_cmp_status.pack(side="right")

        # Cuerpo principal comparativa
        body = ttk.PanedWindow(self.tab_compare_live, orient="horizontal")
        body.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        left_scroll = ScrollableFrame(body, width=285, bg=th["app_bg"])
        self._scroll_canvases.append(left_scroll.canvas)
        body.add(left_scroll, weight=0)
        p = left_scroll.inner

        # Variables de perturbaciones compartidas
        self.vc_dos_vivo = tk.BooleanVar(value=False)
        self.vc_th_vivo = tk.BooleanVar(value=False)
        self.vc_dos1_on = tk.BooleanVar(value=True)
        self.vc_th_prog_on = tk.BooleanVar(value=True)
        self.vc_dos2_on = tk.BooleanVar(value=True)
        self.vc_ventana = tk.StringVar(value=WINDOW_OPTIONS[2][0])  # Últimos 300 s

        sec_p = self._make_card_section(p, "Perturbaciones Compartidas")
        ttk.Checkbutton(sec_p, text="Inyectar DoS AHORA (+4500 req/s)", variable=self.vc_dos_vivo, style="Card.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(sec_p, text="Falla Térmica AHORA (95°C)", variable=self.vc_th_vivo, style="Card.TCheckbutton").pack(anchor="w")
        div_p = tk.Frame(sec_p, bg=th["divider"], height=1)
        div_p.pack(fill="x", pady=4)
        self._card_dividers.append(div_p)
        ttk.Checkbutton(sec_p, text="DoS 1 (t = 80–90 s)", variable=self.vc_dos1_on, style="Card.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(sec_p, text="Térmica (t = 140–160 s)", variable=self.vc_th_prog_on, style="Card.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(sec_p, text="DoS 2 (t = 200–210 s)", variable=self.vc_dos2_on, style="Card.TCheckbutton").pack(anchor="w")
        row_w = ttk.Frame(sec_p, style="Card.TFrame")
        row_w.pack(fill="x", pady=(4, 0))
        ttk.Label(row_w, text="Ventana:", style="CardSub.TLabel").pack(side="left")
        cb_cw = ttk.Combobox(row_w, textvariable=self.vc_ventana, values=[w[0] for w in WINDOW_OPTIONS], state="readonly", width=16)
        cb_cw.pack(side="right")
        cb_cw.bind("<<ComboboxSelected>>", lambda _e: self._refresh_cmp_view())

        # Variables Lazo A (Azul)
        self.va_sp = tk.DoubleVar(value=75.0)
        self.va_banda = tk.DoubleVar(value=5.0)
        self.va_kp = tk.DoubleVar(value=0.45)
        self.va_ki = tk.DoubleVar(value=0.08)
        self.va_kd = tk.DoubleVar(value=0.25)

        sec_a = self._make_card_section(p, "Lazo A (Azul) — En Vivo")
        self._add_slider(sec_a, "Setpoint A (%)", self.va_sp, 40.0, 90.0, 1.0, "{:.0f}%", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_a, "Banda Muerta A (±%)", self.va_banda, 0.0, 10.0, 0.5, "±{:.1f}%", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_a, "Kp A", self.va_kp, 0.0, 2.0, 0.05, "{:.2f}", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_a, "Ki A", self.va_ki, 0.0, 0.5, 0.01, "{:.2f}", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_a, "Kd A", self.va_kd, 0.0, 1.0, 0.05, "{:.2f}", on_change=self._on_cmp_param_edited, card=True)

        # Variables Lazo B (Naranja)
        self.vb_sp = tk.DoubleVar(value=75.0)
        self.vb_banda = tk.DoubleVar(value=0.0)
        self.vb_kp = tk.DoubleVar(value=0.45)
        self.vb_ki = tk.DoubleVar(value=0.08)
        self.vb_kd = tk.DoubleVar(value=0.25)

        sec_b = self._make_card_section(p, "Lazo B (Naranja) — En Vivo", pady=(0, 8))
        self._add_slider(sec_b, "Setpoint B (%)", self.vb_sp, 40.0, 90.0, 1.0, "{:.0f}%", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_b, "Banda Muerta B (±%)", self.vb_banda, 0.0, 10.0, 0.5, "±{:.1f}%", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_b, "Kp B", self.vb_kp, 0.0, 2.0, 0.05, "{:.2f}", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_b, "Ki B", self.vb_ki, 0.0, 0.5, 0.01, "{:.2f}", on_change=self._on_cmp_param_edited, card=True)
        self._add_slider(sec_b, "Kd B", self.vb_kd, 0.0, 1.0, 0.05, "{:.2f}", on_change=self._on_cmp_param_edited, card=True)

        # Panel derecho: Tabla compacta + Gráficos protagonistas
        right = ttk.Frame(body)
        body.add(right, weight=1)

        tbl_card = tk.Frame(right, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1, padx=4, pady=3)
        tbl_card.pack(fill="x", pady=(0, 5))
        self._card_boxes.append(tbl_card)
        cols = ("lazo", "cpu_act", "cpu_med", "cpu_pico", "mae", "en_banda", "conmutaciones", "frec_med", "pot_rel")
        self.tree_cmp = ttk.Treeview(tbl_card, columns=cols, show="headings", height=2)
        self.tree_cmp.tag_configure("lazo_a", foreground=th["tree_a"][0], background=th["tree_a"][1])
        self.tree_cmp.tag_configure("lazo_b", foreground=th["tree_b"][0], background=th["tree_b"][1])
        headers = [
            ("lazo", "Simulación", 130),
            ("cpu_act", "CPU Actual", 80),
            ("cpu_med", "CPU Media", 80),
            ("cpu_pico", "Pico CPU", 75),
            ("mae", "Error |e|", 80),
            ("en_banda", "% Banda", 75),
            ("conmutaciones", "Conmut.", 80),
            ("frec_med", "Frec. Med.", 85),
            ("pot_rel", "Pot. Rel. (f³)", 90),
        ]
        for cid, text, w in headers:
            self.tree_cmp.heading(cid, text=text)
            self.tree_cmp.column(cid, width=w, anchor="center")
        self.tree_cmp.pack(fill="x")

        plot_card = tk.Frame(right, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1)
        plot_card.pack(fill="both", expand=True)
        self._card_boxes.append(plot_card)
        self.fig_cmp = Figure(figsize=(10.0, 6.4), dpi=100, facecolor=th["card_bg"])
        self.axes_cmp = self.fig_cmp.subplots(3, 1, sharex=True)
        self.ax_cmp_temp = self.axes_cmp[2].twinx()
        self.canvas_cmp = FigureCanvasTkAgg(self.fig_cmp, master=plot_card)
        self.canvas_cmp.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=(4, 0))
        self.canvas_cmp.mpl_connect("motion_notify_event", self._on_hover_cmp)
        self.canvas_cmp.mpl_connect("axes_leave_event", lambda _e: self._clear_hover_display(
            self.canvas_cmp, self._cmp_vlines, self._cmp_tooltips, "_cmp_hover_idx"
        ))

        tb_f = tk.Frame(plot_card, bg=th["tb_bg"])
        tb_f.pack(fill="x", padx=4, pady=(0, 2))
        tb_cmp = NavigationToolbar2Tk(self.canvas_cmp, tb_f)
        self._style_mpl_toolbar(tb_cmp)
        self._mpl_toolbars.append((tb_f, tb_cmp))

    def _on_cmp_param_edited(self):
        if not self.cmp_running:
            self._refresh_cmp_view()

    def _apply_cmp_preset(self):
        self.master.focus_set()
        preset_a, preset_b = COMPARE_PRESETS[self.var_preset.get()]
        self._sync_slider_widget(self.va_sp, preset_a["setpoint"])
        self._sync_slider_widget(self.va_banda, preset_a["banda"])
        self._sync_slider_widget(self.va_kp, preset_a["kp"])
        self._sync_slider_widget(self.va_ki, preset_a["ki"])
        self._sync_slider_widget(self.va_kd, preset_a["kd"])

        self._sync_slider_widget(self.vb_sp, preset_b["setpoint"])
        self._sync_slider_widget(self.vb_banda, preset_b["banda"])
        self._sync_slider_widget(self.vb_kp, preset_b["kp"])
        self._sync_slider_widget(self.vb_ki, preset_b["ki"])
        self._sync_slider_widget(self.vb_kd, preset_b["kd"])
        self._refresh_cmp_view()

    def _get_cmp_params(self):
        pa = {
            "setpoint": self.va_sp.get(),
            "banda": self.va_banda.get(),
            "kp": self.va_kp.get(),
            "ki": self.va_ki.get(),
            "kd": self.va_kd.get(),
            "frec_min": 1.20,
            "frec_max": 3.60,
        }
        pb = {
            "setpoint": self.vb_sp.get(),
            "banda": self.vb_banda.get(),
            "kp": self.vb_kp.get(),
            "ki": self.vb_ki.get(),
            "kd": self.vb_kd.get(),
            "frec_min": 1.20,
            "frec_max": 3.60,
        }
        return pa, pb

    def _get_cmp_dist_cfg(self):
        return {
            "dos_vivo": self.vc_dos_vivo.get(),
            "dos_vivo_mag": 4500.0,
            "th_vivo": self.vc_th_vivo.get(),
            "th_vivo_temp": 95.0,
            "dos1_on": self.vc_dos1_on.get(),
            "dos1_ini": 80,
            "dos1_dur": 11,
            "dos1_mag": 4500.0,
            "dos2_on": self.vc_dos2_on.get(),
            "dos2_ini": 200,
            "dos2_dur": 11,
            "dos2_mag": 4600.0,
            "th_prog_on": self.vc_th_prog_on.get(),
            "th_prog_ini": 140,
            "th_prog_dur": 21,
            "th_prog_temp": 95.0,
        }

    def _execute_one_step_cmp(self):
        pa, pb = self._get_cmp_params()
        cfg = self._get_cmp_dist_cfg()
        req, temp, es_dos = self.dist_gen_cmp.sample(self.engine_a.t, cfg)
        self.engine_a.step(pa, req, temp, es_dos=es_dos)
        self.engine_b.step(pb, req, temp, es_dos=es_dos)

    def _start_cmp(self):
        self.master.focus_set()
        if self.cmp_running:
            return
        self.cmp_running = True
        self._tick_cmp()

    def _pause_cmp(self):
        self.master.focus_set()
        self.cmp_running = False
        if self.cmp_after_id is not None:
            try:
                self.master.after_cancel(self.cmp_after_id)
            except tk.TclError:
                pass
            self.cmp_after_id = None
        self._update_cmp_status()

    def _reset_cmp(self):
        self.master.focus_set()
        self._pause_cmp()
        self.engine_a.reset(frec_base=2.40, setpoint_init=self.va_sp.get())
        self.engine_b.reset(frec_base=2.40, setpoint_init=self.vb_sp.get())
        self.dist_gen_cmp.reset(use_seed=True, seed=2026)
        self._cmp_step_counter = 0
        self._refresh_cmp_view()

    def _step_once_cmp(self):
        self.master.focus_set()
        self._pause_cmp()
        self._execute_one_step_cmp()
        self._refresh_cmp_view()

    def _advance_batch_cmp(self, n_steps: int):
        self.master.focus_set()
        was_running = self.cmp_running
        self._pause_cmp()
        for _ in range(n_steps):
            self._execute_one_step_cmp()
        self._refresh_cmp_view()
        if was_running:
            self._start_cmp()

    def _run_batch_300_cmp(self):
        self.master.focus_set()
        self._reset_cmp()
        if self._get_window_size(self.vc_ventana.get()) in (100, 200):
            self.vc_ventana.set(WINDOW_OPTIONS[2][0])
        for _ in range(300):
            self._execute_one_step_cmp()
        self._refresh_cmp_view()

    def _tick_cmp(self):
        if not self.cmp_running or self._closing:
            return
        self._execute_one_step_cmp()
        self._cmp_step_counter += 1
        _, interval_ms, redraw_every, _ = self._get_speed_tuple(self.var_cmp_speed.get())
        self._update_cmp_status()
        self._update_cmp_table()
        if self._cmp_step_counter % redraw_every == 0:
            self._redraw_plot_cmp()
        self.cmp_after_id = self.master.after(interval_ms, self._tick_cmp)

    def _update_cmp_status(self):
        th = self._th()
        t_now = self.engine_a.t
        _, _, _, mult = self._get_speed_tuple(self.var_cmp_speed.get())
        if not self.engine_a.history:
            badge_key = "LISTO"
        else:
            ra = self.engine_a.history[-1]
            rb = self.engine_b.history[-1]
            if ra["throttling"] or rb["throttling"]:
                badge_key = "CRÍTICO"
            elif ra["cpu_usage"] >= 85.0 or rb["cpu_usage"] >= 85.0:
                badge_key = "UMBRAL"
            elif ra["es_dos"] or "ALERTA" in ra["estado"] or "ALERTA" in rb["estado"]:
                badge_key = "ALERTA"
            else:
                badge_key = "NORMAL"
        st = th["badges"][badge_key]
        self.lbl_cmp_badge.configure(text=st["label"], bg=st["bg"], fg=st["fg"])

        if self.cmp_running:
            self.lbl_cmp_status.configure(
                text=f"EN VIVO ({mult:g}x) — t = {t_now} s ({format_mmss(t_now)}) | A y B sincronizados",
                foreground=th["dvfs"],
            )
        elif t_now > 0:
            self.lbl_cmp_status.configure(
                text=f"PAUSADO en t = {t_now} s ({format_mmss(t_now)})",
                foreground=th["th_cap"],
            )
        else:
            self.lbl_cmp_status.configure(text="LISTO (t = 0 s | Δt = 1.0 s real)", foreground=th["cpu_norm"])

    def _update_cmp_table(self):
        for item in self.tree_cmp.get_children():
            self.tree_cmp.delete(item)
        for label, eng, tag in [
            ("Lazo A (Azul)", self.engine_a, "lazo_a"),
            ("Lazo B (Naranja)", self.engine_b, "lazo_b"),
        ]:
            m = eng.summary_metrics()
            self.tree_cmp.insert(
                "",
                "end",
                tags=(tag,),
                values=(
                    label,
                    f"{m['cpu_actual']:.1f} %",
                    f"{m['cpu_media']:.1f} %",
                    f"{m['cpu_pico']:.1f} %",
                    f"{m['mae']:.2f} %",
                    f"{m['pct_banda']:.1f} %",
                    f"{m['conmutaciones']}",
                    f"{m['frec_media']:.2f} GHz",
                    f"{m['pot_relativa_pct']:.1f} %",
                ),
            )

    def _refresh_cmp_view(self):
        self._update_cmp_status()
        self._update_cmp_table()
        self._redraw_plot_cmp()

    def _redraw_plot_cmp(self):
        th = self._th()
        ax1, ax2, ax3 = self.axes_cmp
        ax3_t = self.ax_cmp_temp
        for ax in (ax1, ax2, ax3, ax3_t):
            ax.clear()

        fs = self._font_scale()
        lw = self._lw_scale()

        win = self._get_window_size(self.vc_ventana.get())
        da = self.engine_a.history[-win:] if (win > 0 and len(self.engine_a.history) > win) else self.engine_a.history
        db = self.engine_b.history[-win:] if (win > 0 and len(self.engine_b.history) > win) else self.engine_b.history

        if not da:
            self._cmp_hover_cache = None
            self._cmp_vlines = []
            self._cmp_tooltips = {}
            for ax_i, ax in enumerate(self.axes_cmp):
                self._style_axes_clean(ax, keep_right=(ax_i == 2))
                ax.tick_params(labelsize=8.5 * fs, colors=th["tick"])
            self._style_twin_axes_clean(ax3_t)
            ax3_t.tick_params(labelsize=8.5 * fs, colors=th["tick"])
            ax3_t.yaxis.set_label_position("right")
            ax3_t.yaxis.tick_right()
            ax1.text(0.5, 0.5, "Presioná '▶ Iniciar' o '⚡ 300 s' para comparar Lazo A vs. Lazo B",
                     ha="center", va="center", transform=ax1.transAxes, fontsize=10.5 * fs, color=th["fg_muted"])
            ax1.set_title("Comparativa % Uso de CPU (Lazo A vs. Lazo B)", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])
            ax2.set_title("Actuación DVFS (GHz) — Banda Muerta vs. Chattering", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])
            ax3.set_title("Perturbaciones Compartidas (Tráfico y Temperatura)", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])
            ax3.set_xlabel("Tiempo simulado t [segundos reales, Δt = 1.0 s]", fontsize=9 * fs, color=th["axis_label"])
            self.fig_cmp.tight_layout(pad=0.85, h_pad=0.65)
            self.canvas_cmp.draw_idle()
            return

        ts = [r["tiempo"] for r in da]
        cpus_a = [r["cpu_usage"] for r in da]
        cpus_b = [r["cpu_usage"] for r in db]
        frecs_a = [r["frecuencia"] for r in da]
        frecs_b = [r["frecuencia"] for r in db]
        reqs = [r["peticiones"] for r in da]
        temps = [r["temperatura"] for r in da]
        dos_mask = [bool(r["es_dos"]) for r in da]
        th_mask = [bool(r["throttling"]) for r in da]
        crit_mask = [ra["cpu_usage"] >= 85.0 or rb["cpu_usage"] >= 85.0 for ra, rb in zip(da, db)]

        highlight = self.v_highlight_faults.get()
        if highlight:
            self._draw_fault_overlays(
                axes=[ax1, ax2, ax3],
                ts=ts,
                dos_mask=dos_mask,
                th_mask=th_mask,
                crit_mask=crit_mask,
                show_labels=True,
                badge_ax_cpu=ax1,
                badge_ax_dist=ax3,
            )

        self._style_axes_clean(ax1)
        ax1.plot(ts, cpus_a, color=th["cmp_a"], linewidth=1.8 * lw, label=f"CPU A (SP={self.va_sp.get():.0f}%, ±{self.va_banda.get():.1f}%)")
        ax1.plot(ts, cpus_b, color=th["cmp_b"], linewidth=1.6 * lw, linestyle="-", alpha=0.92, label=f"CPU B (SP={self.vb_sp.get():.0f}%, ±{self.vb_banda.get():.1f}%)")
        if highlight and any(crit_mask):
            pts_red = [(t, max(a, b)) for t, a, b, c in zip(ts, cpus_a, cpus_b, crit_mask) if c]
            ax1.scatter([p[0] for p in pts_red], [p[1] for p in pts_red], color=th["cpu_crit"], s=18 * lw, zorder=6, label="Pico ≥ 85%")
        ax1.step(ts, [r["setpoint"] for r in da], where="post", color=th["cmp_a"], linestyle="--", linewidth=1.0, alpha=0.55)
        if abs(self.vb_sp.get() - self.va_sp.get()) > 0.1:
            ax1.step(ts, [r["setpoint"] for r in db], where="post", color=th["cmp_b"], linestyle="--", linewidth=1.0, alpha=0.55)
        ax1.axhline(y=85.0, color=th["umbral"], linestyle="-.", linewidth=1.1 * lw, alpha=0.80, label="Umbral (85%)")
        ax1.set_ylabel("% CPU", fontsize=9 * fs, color=th["axis_label"])
        ax1.set_ylim(20, 114)
        ax1.tick_params(labelsize=8.5 * fs, colors=th["tick"])
        leg1 = ax1.legend(loc="lower right", ncol=2, fontsize=7.4 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg1.get_texts():
            t_lbl.set_color(th["fg"])
        ax1.set_title(f"Comparativa % Uso de CPU — Lazo A vs. Lazo B  ·  t = {ts[0]}–{ts[-1]} s", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])

        self._style_axes_clean(ax2)
        ax2.step(ts, frecs_a, where="post", color=th["cmp_a"], linewidth=1.8 * lw, label=f"DVFS A ({self.engine_a.conmutaciones} conm.)")
        ax2.step(ts, frecs_b, where="post", color=th["cmp_b"], linewidth=1.6 * lw, linestyle="--", alpha=0.9, label=f"DVFS B ({self.engine_b.conmutaciones} conm.)")
        ax2.axhline(y=TOPE_FREC_THROTTLING, color=th["cpu_crit"], linestyle=":", linewidth=1.0, alpha=0.75, label="PROCHOT# (2.60 GHz)")
        ax2.set_ylabel("Frecuencia (GHz)", fontsize=9 * fs, color=th["axis_label"])
        ax2.set_ylim(0.9, 4.0)
        ax2.tick_params(labelsize=8.5 * fs, colors=th["tick"])
        leg2 = ax2.legend(loc="lower right", ncol=3, fontsize=7.4 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg2.get_texts():
            t_lbl.set_color(th["fg"])
        ax2.set_title("Actuación DVFS (GHz): Conmutaciones y Ahorro Energético", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])

        self._style_axes_clean(ax3, keep_right=True)
        self._style_twin_axes_clean(ax3_t)
        l1 = ax3.plot(ts, reqs, color=th["req"], linewidth=1.4 * lw, label="Peticiones (req/s)")
        if highlight and any(dos_mask):
            ax3.scatter([t for t, d in zip(ts, dos_mask) if d], [r for r, d in zip(reqs, dos_mask) if d], color=th["cpu_dos"], s=14 * lw, zorder=5)
        ax3.set_ylabel("Req / s", color=th["req"], fontsize=9 * fs)
        ax3.tick_params(axis="y", labelcolor=th["req"], colors=th["tick"], labelsize=8.5 * fs)
        ax3.tick_params(axis="x", labelsize=8.5 * fs, colors=th["tick"])
        ax3.set_ylim(max(0.0, min(reqs) * 0.85), max(reqs) * 1.28)
        l2 = ax3_t.plot(ts, temps, color=th["temp"], linewidth=1.4 * lw, label="Temp. (°C)")
        l3 = ax3_t.axhline(y=LIMITE_TERMICO, color=th["prochot"], linestyle="--", linewidth=1.0 * lw, label="PROCHOT# (90°C)")
        if highlight and any(th_mask):
            ax3_t.fill_between(ts, LIMITE_TERMICO, temps, where=np.array(th_mask, dtype=bool), interpolate=True, color=th["th_span"], alpha=0.45, zorder=2)
            ax3_t.scatter([t for t, th_v in zip(ts, th_mask) if th_v], [tp for tp, th_v in zip(temps, th_mask) if th_v], color=th["cpu_crit"], s=16 * lw, zorder=5)
        ax3_t.yaxis.set_label_position("right")
        ax3_t.yaxis.tick_right()
        ax3_t.set_ylabel("Temp (°C)", color=th["temp"], fontsize=9 * fs)
        ax3_t.tick_params(axis="y", labelcolor=th["temp"], colors=th["tick"], labelsize=8.5 * fs)
        ax3_t.set_ylim(30, 114)
        lines = l1 + l2 + [l3]
        leg3 = ax3.legend(lines, [l.get_label() for l in lines], loc="upper left", ncol=1, fontsize=7.4 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg3.get_texts():
            t_lbl.set_color(th["fg"])
        ax3.set_xlabel("Tiempo simulado t [segundos reales — Δt = 1.0 s]", fontsize=9 * fs, color=th["axis_label"])
        ax3.set_title("Perturbaciones Compartidas (Idénticas para A y B)", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])
        self._set_clean_xlim(ax3, ts)

        anchors = {ax1: cpus_a, ax2: frecs_a, ax3: reqs, ax3_t: temps}
        self._cmp_hover_cache = {"ts": ts, "da": da, "db": db, "anchors": anchors}
        self._cmp_hover_idx = None
        self._cmp_vlines, self._cmp_tooltips = self._prepare_hover_artists(
            [ax1, ax2, ax3], anchors, font_size=7.8 * fs
        )

        self.fig_cmp.tight_layout(pad=0.85, h_pad=0.65)
        self.canvas_cmp.draw_idle()

    def _on_hover_cmp(self, event):
        def _build_text(cache, idx):
            th = self._th()
            ra = cache["da"][idx]
            rb = cache["db"][idx]
            crit = ra["throttling"] or ra["cpu_usage"] >= 85.0 or rb["cpu_usage"] >= 85.0
            if crit:
                edge, bg = th["cpu_crit"], th["tooltip_crit_bg"]
            elif ra["es_dos"]:
                edge, bg = th["cpu_dos"], th["tooltip_dos_bg"]
            else:
                edge, bg = th["cmp_a"], th["tooltip_norm_bg"]
            txt = (
                f"t = {ra['tiempo']} s ({format_mmss(ra['tiempo'])})\n"
                f"Lazo A: CPU {ra['cpu_usage']:.1f}% (Err {ra['error']:+.1f}%) | {ra['frecuencia']:.2f} GHz | {ra['estado']}\n"
                f"Lazo B: CPU {rb['cpu_usage']:.1f}% (Err {rb['error']:+.1f}%) | {rb['frecuencia']:.2f} GHz | {rb['estado']}\n"
                f"Entorno: Req {int(ra['peticiones'])}/s | Temp {ra['temperatura']:.1f}°C"
            )
            return txt, edge, bg

        self._update_hover_display(
            event,
            self.canvas_cmp,
            self._cmp_hover_cache,
            self._cmp_vlines,
            self._cmp_tooltips,
            "_cmp_hover_idx",
            _build_text,
        )

    def _save_cmp_snapshots(self):
        if not self.engine_a.history:
            messagebox.showinfo("Sin datos", "Ejecutá primero la comparativa A vs. B.")
            return
        pa, pb = self._get_cmp_params()
        now = datetime.datetime.now().strftime("%H:%M:%S")
        self.shared_snapshots.append({
            "name": f"Lazo A [{now}] (SP={pa['setpoint']:.0f}%, ±{pa['banda']:.1f}%, PID={pa['kp']:.2f}/{pa['ki']:.2f}/{pa['kd']:.2f})",
            "params": copy.deepcopy(pa),
            "history": copy.deepcopy(self.engine_a.history),
            "metrics": self.engine_a.summary_metrics(),
            "created": now,
        })
        self.shared_snapshots.append({
            "name": f"Lazo B [{now}] (SP={pb['setpoint']:.0f}%, ±{pb['banda']:.1f}%, PID={pb['kp']:.2f}/{pb['ki']:.2f}/{pb['kd']:.2f})",
            "params": copy.deepcopy(pb),
            "history": copy.deepcopy(self.engine_b.history),
            "metrics": self.engine_b.summary_metrics(),
            "created": now,
        })
        self._refresh_snapshots_list()
        messagebox.showinfo("Guardado", "Se guardaron Lazo A y Lazo B en la pestaña 'Comparativa de Corridas Guardadas'.")

    # =========================================================================
    # PESTAÑA 3: COMPARATIVA DE MÚLTIPLES CORRIDAS GUARDADAS (SNAPSHOTS)
    # =========================================================================
    def _build_tab_snapshots(self):
        th = self._th()
        top = ttk.Frame(self.tab_snapshots, padding=(8, 6))
        top.pack(fill="x")
        ttk.Button(
            top,
            text="⚡ Generar 3 Escenarios (300 s)",
            style="Accent.TButton",
            command=self._generate_reference_snapshots,
            takefocus=False,
        ).pack(side="left", padx=(0, 3))
        ttk.Button(top, text="Actualizar", command=self._refresh_snapshots_list, takefocus=False).pack(side="left", padx=2)
        ttk.Button(top, text="Eliminar", command=self._delete_selected_snapshot, takefocus=False).pack(side="left", padx=2)
        ttk.Button(top, text="Limpiar", command=self._clear_snapshots, takefocus=False).pack(side="left", padx=2)
        ttk.Label(
            top,
            text="Seleccioná 2 o más corridas (Ctrl / Shift) para superponerlas",
            style="Muted.TLabel",
            font=(self._ui_font, 8, "italic"),
        ).pack(side="right")

        body = ttk.PanedWindow(self.tab_snapshots, orient="horizontal")
        body.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        left = tk.Frame(body, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1, padx=6, pady=6)
        self._card_boxes.append(left)
        body.add(left, weight=0)
        hdr_snaps = tk.Frame(left, bg=th["card_bg"])
        hdr_snaps.pack(fill="x", pady=(0, 4))
        self._card_titles.append(hdr_snaps)
        tk.Label(hdr_snaps, text="Corridas Guardadas", font=(self._ui_font, 9, "bold"), bg=th["card_bg"], fg=th["fg"], anchor="w").pack(fill="x")
        self.lb_snaps = tk.Listbox(
            left,
            selectmode="extended",
            width=34,
            font=(self._ui_font, 9),
            relief="flat",
            bg=th["log_bg"],
            fg=th["fg"],
            selectbackground=th["accent_bg"],
            selectforeground="#ffffff",
            highlightthickness=1,
            highlightbackground=th["card_border"],
        )
        self.lb_snaps.pack(fill="both", expand=True)
        self.lb_snaps.bind("<<ListboxSelect>>", lambda _e: self._redraw_snapshots())

        right = ttk.Frame(body)
        body.add(right, weight=1)

        tbl_f = tk.Frame(right, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1, padx=4, pady=3)
        tbl_f.pack(fill="x", pady=(0, 5))
        self._card_boxes.append(tbl_f)
        cols = ("nombre", "pasos", "cpu_med", "cpu_pico", "mae", "en_banda", "conmutaciones", "frec_med", "pot_rel")
        self.tree_snaps = ttk.Treeview(tbl_f, columns=cols, show="headings", height=3)
        for cid, text, w in [
            ("nombre", "Corrida", 200),
            ("pasos", "Duración", 75),
            ("cpu_med", "CPU Med.", 75),
            ("cpu_pico", "Pico CPU", 75),
            ("mae", "MAE |e|", 70),
            ("en_banda", "% Banda", 70),
            ("conmutaciones", "Conmut.", 75),
            ("frec_med", "Frec. Med.", 80),
            ("pot_rel", "Pot. Rel. (f³)", 85),
        ]:
            self.tree_snaps.heading(cid, text=text)
            self.tree_snaps.column(cid, width=w, anchor="center")
        self.tree_snaps.pack(fill="x")

        plot_f = tk.Frame(right, bg=th["card_bg"], highlightbackground=th["card_border"], highlightthickness=1)
        plot_f.pack(fill="both", expand=True)
        self._card_boxes.append(plot_f)
        self.fig_snaps = Figure(figsize=(10.0, 6.2), dpi=100, facecolor=th["card_bg"])
        self.axes_snaps = self.fig_snaps.subplots(3, 1, sharex=True)
        self.canvas_snaps = FigureCanvasTkAgg(self.fig_snaps, master=plot_f)
        self.canvas_snaps.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=(4, 0))
        self.canvas_snaps.mpl_connect("motion_notify_event", self._on_hover_snaps)
        self.canvas_snaps.mpl_connect("axes_leave_event", lambda _e: self._clear_hover_display(
            self.canvas_snaps, self._snap_vlines, self._snap_tooltips, "_snap_hover_idx"
        ))
        tb_s = tk.Frame(plot_f, bg=th["tb_bg"])
        tb_s.pack(fill="x", padx=4, pady=(0, 2))
        tb_snaps = NavigationToolbar2Tk(self.canvas_snaps, tb_s)
        self._style_mpl_toolbar(tb_snaps)
        self._mpl_toolbars.append((tb_s, tb_snaps))

    def _generate_reference_snapshots(self):
        scenarios = [
            ("Ref 1: PID Nominal + Banda ±5%", {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.08, "kd": 0.25}),
            ("Ref 2: PID Sin Banda Muerta (0%)", {"setpoint": 75.0, "banda": 0.0, "kp": 0.45, "ki": 0.08, "kd": 0.25}),
            ("Ref 3: Solo Proporcional (Kp=0.45)", {"setpoint": 75.0, "banda": 5.0, "kp": 0.45, "ki": 0.00, "kd": 0.00}),
        ]
        cfg = {
            "dos1_on": True, "dos1_ini": 80, "dos1_dur": 11, "dos1_mag": 4500.0,
            "th_prog_on": True, "th_prog_ini": 140, "th_prog_dur": 21, "th_prog_temp": 95.0,
            "dos2_on": True, "dos2_ini": 200, "dos2_dur": 11, "dos2_mag": 4600.0,
        }
        now = datetime.datetime.now().strftime("%H:%M:%S")
        for label, params in scenarios:
            eng = ControlLoopEngine(frec_base=2.40, setpoint_init=params["setpoint"])
            gen = DisturbanceGenerator(use_seed=True, seed=2026)
            for _ in range(300):
                req, temp, es_dos = gen.sample(eng.t, cfg)
                eng.step(params, req, temp, es_dos=es_dos)
            self.shared_snapshots.append({
                "name": label,
                "params": copy.deepcopy(params),
                "history": copy.deepcopy(eng.history),
                "metrics": eng.summary_metrics(),
                "created": now,
            })
        self._refresh_snapshots_list(select_all=True)

    def _refresh_snapshots_list(self, select_all: bool = False):
        prev_sel = list(self.lb_snaps.curselection())
        self.lb_snaps.delete(0, "end")
        for s in self.shared_snapshots:
            self.lb_snaps.insert("end", f"{s['name']} [{s['metrics']['pasos']} s]")
        if select_all and self.shared_snapshots:
            self.lb_snaps.selection_set(0, "end")
        elif prev_sel:
            for idx in prev_sel:
                if idx < len(self.shared_snapshots):
                    self.lb_snaps.selection_set(idx)
        elif self.shared_snapshots:
            self.lb_snaps.selection_set(0, "end")
        self._redraw_snapshots()

    def _delete_selected_snapshot(self):
        sel = sorted(self.lb_snaps.curselection(), reverse=True)
        for idx in sel:
            if 0 <= idx < len(self.shared_snapshots):
                self.shared_snapshots.pop(idx)
        self._refresh_snapshots_list(select_all=True)

    def _clear_snapshots(self):
        self.shared_snapshots.clear()
        self._refresh_snapshots_list()

    def _redraw_snapshots(self):
        th = self._th()
        for item in self.tree_snaps.get_children():
            self.tree_snaps.delete(item)
        for ax in self.axes_snaps:
            ax.clear()

        fs = self._font_scale()
        lw = self._lw_scale()

        sel_indices = list(self.lb_snaps.curselection())
        selected = [self.shared_snapshots[i] for i in sel_indices if i < len(self.shared_snapshots)]

        if not selected:
            self._snap_hover_cache = None
            self._snap_vlines = []
            self._snap_tooltips = {}
            for ax in self.axes_snaps:
                self._style_axes_clean(ax)
                ax.tick_params(labelsize=8.5 * fs, colors=th["tick"])
            self.axes_snaps[0].text(
                0.5, 0.5,
                "Guardá corridas con 'Guardar' o pulsá 'Generar 3 Escenarios (300 s)'",
                ha="center", va="center", transform=self.axes_snaps[0].transAxes, fontsize=10 * fs, color=th["fg_muted"],
            )
            self.fig_snaps.tight_layout(pad=0.85, h_pad=0.65)
            self.canvas_snaps.draw_idle()
            return

        palette = th["palette"]
        ax1, ax2, ax3 = self.axes_snaps
        for ax in (ax1, ax2, ax3):
            self._style_axes_clean(ax)

        # Sombrear las perturbaciones de la corrida más larga seleccionada si está activo el resaltado
        ref_hist = max((s["history"] for s in selected), key=len)
        ref_ts = [r["tiempo"] for r in ref_hist]
        if self.v_highlight_faults.get() and ref_ts:
            self._draw_fault_overlays(
                axes=[ax1, ax2, ax3],
                ts=ref_ts,
                dos_mask=[bool(r["es_dos"]) for r in ref_hist],
                th_mask=[bool(r["throttling"]) for r in ref_hist],
                show_labels=True,
                badge_ax_dist=ax1,
            )

        for idx, snap in enumerate(selected):
            col = palette[idx % len(palette)]
            tag_name = f"snap_{idx}"
            self.tree_snaps.tag_configure(tag_name, foreground=col)
            hist = snap["history"]
            m = snap["metrics"]
            ts = [r["tiempo"] for r in hist]

            self.tree_snaps.insert(
                "",
                "end",
                tags=(tag_name,),
                values=(
                    snap["name"],
                    f"{m['pasos']} s",
                    f"{m['cpu_media']:.1f} %",
                    f"{m['cpu_pico']:.1f} %",
                    f"{m['mae']:.2f} %",
                    f"{m['pct_banda']:.1f} %",
                    f"{m['conmutaciones']}",
                    f"{m['frec_media']:.2f} GHz",
                    f"{m['pot_relativa_pct']:.1f} %",
                ),
            )
            ax1.plot(ts, [r["cpu_usage"] for r in hist], color=col, linewidth=1.6 * lw, label=snap["name"])
            ax2.step(ts, [r["frecuencia"] for r in hist], where="post", color=col, linewidth=1.6 * lw,
                     label=f"{snap['name']} ({m['conmutaciones']} conm.)")
            ax3.plot(ts, [r["error"] for r in hist], color=col, linewidth=1.3 * lw, alpha=0.88, label=snap["name"])

        ax1.axhline(y=75.0, color=th["fmin"], linestyle="--", linewidth=1.0, alpha=0.7)
        ax1.axhline(y=85.0, color=th["cpu_crit"], linestyle="-.", linewidth=1.0, alpha=0.7, label="Umbral (85%)")
        ax1.set_ylabel("% CPU", fontsize=9 * fs, color=th["axis_label"])
        ax1.set_ylim(20, 114)
        ax1.tick_params(labelsize=8.5 * fs, colors=th["tick"])
        leg1 = ax1.legend(loc="lower right", fontsize=7.4 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg1.get_texts():
            t_lbl.set_color(th["fg"])
        ax1.set_title("Superposición de % Uso de CPU", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])

        ax2.set_ylabel("Frecuencia (GHz)", fontsize=9 * fs, color=th["axis_label"])
        ax2.set_ylim(0.9, 4.0)
        ax2.tick_params(labelsize=8.5 * fs, colors=th["tick"])
        leg2 = ax2.legend(loc="lower right", fontsize=7.4 * fs, framealpha=0.92, facecolor=th["legend_bg"], edgecolor=th["legend_edge"])
        for t_lbl in leg2.get_texts():
            t_lbl.set_color(th["fg"])
        ax2.set_title("Superposición de Actuación DVFS (GHz) y Conmutaciones", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])

        ax3.axhline(y=0.0, color=th["pid_u"], linestyle="-", linewidth=0.8, alpha=0.55)
        ax3.axhline(y=5.0, color=th["th_cap"], linestyle=":", linewidth=0.9)
        ax3.axhline(y=-5.0, color=th["th_cap"], linestyle=":", linewidth=0.9)
        ax3.set_ylabel("Error e(t) (%)", fontsize=9 * fs, color=th["axis_label"])
        ax3.set_xlabel("Tiempo simulado t [segundos reales — Δt = 1.0 s]", fontsize=9 * fs, color=th["axis_label"])
        ax3.tick_params(labelsize=8.5 * fs, colors=th["tick"])
        ax3.set_title("Evolución Comparativa del Error e(t) = CPU - Setpoint", loc="left", fontweight="bold", fontsize=9.8 * fs, color=th["title"])
        self._set_clean_xlim(ax3, ref_ts)

        anchors = {
            ax1: [r["cpu_usage"] for r in ref_hist],
            ax2: [r["frecuencia"] for r in ref_hist],
            ax3: [r["error"] for r in ref_hist],
        }
        self._snap_hover_cache = {"ts": ref_ts, "selected": selected, "anchors": anchors}
        self._snap_hover_idx = None
        self._snap_vlines, self._snap_tooltips = self._prepare_hover_artists(
            [ax1, ax2, ax3], anchors, font_size=7.6 * fs
        )

        self.fig_snaps.tight_layout(pad=0.85, h_pad=0.65)
        self.canvas_snaps.draw_idle()

    def _on_hover_snaps(self, event):
        def _build_text(cache, idx):
            th = self._th()
            t_val = cache["ts"][idx]
            lines = [f"t = {t_val} s ({format_mmss(t_val)})"]
            for snap in cache["selected"]:
                hist = snap["history"]
                if idx < len(hist):
                    r = hist[idx]
                    short_name = snap["name"][:28]
                    lines.append(f"{short_name}: CPU {r['cpu_usage']:.1f}% | {r['frecuencia']:.2f} GHz | Err {r['error']:+.1f}%")
            return "\n".join(lines), th["fg_sub"], th["tooltip_norm_bg"]

        self._update_hover_display(
            event,
            self.canvas_snaps,
            self._snap_hover_cache,
            self._snap_vlines,
            self._snap_tooltips,
            "_snap_hover_idx",
            _build_text,
        )


def main():
    root = tk.Tk()
    DVFSSimulatorWindow(root, window_index=1)
    root.mainloop()


if __name__ == "__main__":
    main()
