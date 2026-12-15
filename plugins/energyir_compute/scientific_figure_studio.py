"""Publication-Grade Vector Figure, Dynamical Plot, Circuit Schematic & Equation Studio for Emmy.

Registers `create_scientific_figure` producing simultaneous:
  - `600 DPI .png` (for slides, Word docs, WhatsApp/Slack inline previews)
  - Vector `.svg` (for HTML decks, web articles, Illustrator/Inkscape editing)
  - Vector `.pdf` (for LaTeX / Typst / Nature / Physical Review / IEEE manuscripts)

Strictly deterministic — every curve, error bar, Pareto frontier, phase portrait, and circuit element
is computed directly from numerical arrays or symbolic equations (zero diffusion hallucination).
"""

from __future__ import annotations

import ast
from html import escape as _html_escape
import json
import math
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

# Ensure Matplotlib has a writable config/font-cache directory before import on any OS/sandbox.
_DEFAULT_MPL_CACHE = Path.home() / ".emmy" / "cache" / "matplotlib"
if not os.environ.get("MPLCONFIGDIR"):
    try:
        _DEFAULT_MPL_CACHE.mkdir(parents=True, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = str(_DEFAULT_MPL_CACHE)
    except Exception:
        pass

# Okabe-Ito colorblind-safe publication palette (Nature / Science / Cell recommended)
OKABE_ITO = [
    "#0072B2",  # Deep Blue
    "#D55E00",  # Vermilion
    "#009E73",  # Bluish Green
    "#CC79A7",  # Reddish Purple
    "#E69F00",  # Orange
    "#56B4E9",  # Sky Blue
    "#332288",  # Indigo
]

DARK_PALETTE = [
    "#38BDF8",
    "#34D399",
    "#F472B6",
    "#FBBF24",
    "#A78BFA",
    "#FB7185",
    "#2DD4BF",
]


def _figures_dir() -> Path:
    from office_artifact_tool import _default_artifacts_dir

    base = _default_artifacts_dir() / "figures"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _slugify(text: str, fallback: str = "figure") -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "_", (text or "").strip()).strip("_").lower()
    return s[:64] or fallback


def _resolve_stem(output_path: Optional[str], title: str) -> Path:
    if output_path and str(output_path).strip():
        raw = str(output_path).strip()
        if raw.startswith("file://"):
            raw = raw[len("file://") :]
        p = Path(os.path.expanduser(raw))
        if not p.is_absolute():
            p = _figures_dir() / p
        if p.suffix.lower() in {".png", ".svg", ".pdf"}:
            p = p.with_suffix("")
    else:
        p = _figures_dir() / _slugify(title)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p.resolve()


_SAFE_AST_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.Mod,
    ast.USub,
    ast.UAdd,
)


def _safe_eval_numpy_expr(expr: str, variables: Dict[str, Any]) -> Any:
    """Safely evaluate a mathematical expression over NumPy arrays (zero arbitrary code execution)."""
    import numpy as np

    allowed_ns: Dict[str, Any] = {
        "sin": np.sin,
        "cos": np.cos,
        "tan": np.tan,
        "arcsin": np.arcsin,
        "arccos": np.arccos,
        "arctan": np.arctan,
        "arctan2": np.arctan2,
        "sinh": np.sinh,
        "cosh": np.cosh,
        "tanh": np.tanh,
        "exp": np.exp,
        "log": np.log,
        "log10": np.log10,
        "log2": np.log2,
        "sqrt": np.sqrt,
        "abs": np.abs,
        "minimum": np.minimum,
        "maximum": np.maximum,
        "where": np.where,
        "pi": np.pi,
        "e": np.e,
        **variables,
    }
    cleaned = (expr or "").strip().replace("^", "**")
    tree = ast.parse(cleaned, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _SAFE_AST_NODES):
            raise ValueError(f"Unsupported syntax in mathematical expression: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in allowed_ns:
            raise ValueError(f"Unknown symbol '{node.id}' in expression '{expr}'")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in allowed_ns:
                raise ValueError("Only standard mathematical functions are permitted in expressions")
    code = compile(tree, "<emmy_math_expr>", "eval")
    return eval(code, {"__builtins__": {}}, allowed_ns)  # noqa: S307


def _apply_journal_rc(mpl: Any, journal_style: str) -> Tuple[List[str], str, str]:
    """Configure Matplotlib rcParams for Nature, APS (Physical Review), IEEE, or Dark Keynote style."""
    style = (journal_style or "nature").strip().lower()
    is_dark = style in {"dark", "energyir_dark", "keynote_dark"}
    is_aps = style in {"aps", "prl", "physrev", "ieee", "serif"}

    bg = "#0F172A" if is_dark else "#FFFFFF"
    fg = "#F8FAFC" if is_dark else "#111827"
    grid_c = "#334155" if is_dark else "#E5E7EB"
    palette = DARK_PALETTE if is_dark else OKABE_ITO

    mpl.rcParams.update(
        {
            "figure.facecolor": bg,
            "axes.facecolor": bg,
            "savefig.facecolor": bg,
            "axes.edgecolor": "#94A3B8" if is_dark else "#1F2937",
            "axes.labelcolor": fg,
            "axes.titlecolor": fg,
            "xtick.color": fg,
            "ytick.color": fg,
            "text.color": fg,
            "axes.linewidth": 0.9,
            "axes.labelsize": 10.5,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.top": is_aps,
            "ytick.right": is_aps,
            "axes.spines.top": is_aps,
            "axes.spines.right": is_aps,
            "legend.frameon": True,
            "legend.framealpha": 0.92,
            "legend.facecolor": "#1E293B" if is_dark else "#FFFFFF",
            "legend.edgecolor": grid_c,
            "legend.fontsize": 9.0,
            "grid.color": grid_c,
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "grid.alpha": 0.65,
            "font.family": "serif" if is_aps else "sans-serif",
            "mathtext.fontset": "stix" if is_aps else "dejavusans",
            "svg.fonttype": "none",
            "pdf.fonttype": 42,
        }
    )
    return palette, bg, fg


def _plot_panel(ax: Any, spec: Dict[str, Any], palette: List[str], fg_color: str) -> None:
    """Render a single data/math panel onto a Matplotlib Axes."""
    import numpy as np

    mode = str(spec.get("figure_type") or spec.get("type") or "line_ci").strip().lower()
    title = str(spec.get("title") or "").strip()
    x_label = str(spec.get("x_label") or spec.get("xlabel") or "x").strip()
    y_label = str(spec.get("y_label") or spec.get("ylabel") or "y").strip()
    x_scale = str(spec.get("x_scale") or "linear").strip().lower()
    y_scale = str(spec.get("y_scale") or "linear").strip().lower()

    if mode == "line_ci":
        series_list = spec.get("series") or []
        if not series_list and spec.get("expression"):
            xr = spec.get("x_range") or [0.0, 10.0]
            xs = np.linspace(float(xr[0]), float(xr[1]), int(spec.get("num_points") or 300))
            ys = _safe_eval_numpy_expr(str(spec["expression"]), {"x": xs})
            series_list = [{"x": xs.tolist(), "y": np.asarray(ys, dtype=float).tolist(), "label": str(spec["expression"])}]

        for idx, s in enumerate(series_list):
            color = str(s.get("color") or palette[idx % len(palette)])
            xs = np.asarray(s.get("x") or list(range(len(s.get("y") or []))), dtype=float)
            if s.get("expression") and s.get("y") is None:
                ys = np.asarray(_safe_eval_numpy_expr(str(s["expression"]), {"x": xs}), dtype=float)
            else:
                ys = np.asarray(s.get("y") or [], dtype=float)
            lbl = str(s.get("label") or f"Series {idx + 1}")
            ls = str(s.get("linestyle") or "-")
            lw = float(s.get("linewidth") or 2.0)
            marker = s.get("marker")
            ax.plot(xs, ys, label=lbl, color=color, linestyle=ls, linewidth=lw, marker=marker, markersize=4.5)

            if s.get("y_err") is not None:
                yerr = np.asarray(s["y_err"], dtype=float)
                if len(xs) <= 35:
                    ax.errorbar(xs, ys, yerr=yerr, fmt="none", ecolor=color, elinewidth=1.1, capsize=2.8, alpha=0.85)
                else:
                    ax.fill_between(xs, ys - yerr, ys + yerr, color=color, alpha=0.18)
            elif s.get("ci_low") is not None and s.get("ci_high") is not None:
                ax.fill_between(
                    xs,
                    np.asarray(s["ci_low"], dtype=float),
                    np.asarray(s["ci_high"], dtype=float),
                    color=color,
                    alpha=0.18,
                )
        ax.grid(True)
        if len(series_list) > 1 or (len(series_list) == 1 and series_list[0].get("label")):
            ax.legend(loc="best")

    elif mode == "scatter_fit":
        xs = np.asarray(spec.get("x") or [], dtype=float)
        ys = np.asarray(spec.get("y") or [], dtype=float)
        if xs.size == 0 and spec.get("series"):
            s0 = spec["series"][0]
            xs = np.asarray(s0.get("x") or [], dtype=float)
            ys = np.asarray(s0.get("y") or [], dtype=float)
        color = palette[0]
        fit_color = palette[1]
        yerr = np.asarray(spec["y_err"], dtype=float) if spec.get("y_err") is not None else None
        if yerr is not None:
            ax.errorbar(
                xs,
                ys,
                yerr=yerr,
                fmt="o",
                color=color,
                ecolor=color,
                markersize=5.2,
                capsize=3.0,
                alpha=0.88,
                label=str(spec.get("data_label") or "Measured data"),
            )
        else:
            ax.scatter(xs, ys, color=color, s=32, alpha=0.88, label=str(spec.get("data_label") or "Measured data"))

        fit_kind = str(spec.get("fit") or "linear").strip().lower()
        if xs.size >= 2 and fit_kind != "none":
            deg = 2 if fit_kind == "poly2" else (3 if fit_kind == "poly3" else 1)
            order = np.argsort(xs)
            xs_sorted = xs[order]
            x_dense = np.linspace(float(xs_sorted.min()), float(xs_sorted.max()), 200)
            if fit_kind == "exp" and np.all(ys > 0):
                coeffs = np.polyfit(xs, np.log(ys), 1)
                y_pred = np.exp(np.polyval(coeffs, xs))
                y_dense = np.exp(np.polyval(coeffs, x_dense))
                fit_lbl = f"Exp fit: $y = {math.exp(coeffs[1]):.3g}\\,e^{{{coeffs[0]:.3g}x}}$"
            else:
                coeffs = np.polyfit(xs, ys, min(deg, xs.size - 1))
                y_pred = np.polyval(coeffs, xs)
                y_dense = np.polyval(coeffs, x_dense)
                if len(coeffs) == 2:
                    sign = "+" if coeffs[1] >= 0 else "-"
                    fit_lbl = f"Fit: $y = {coeffs[0]:.3g}x {sign} {abs(coeffs[1]):.3g}$"
                else:
                    fit_lbl = f"Poly-{len(coeffs) - 1} fit"
            ss_res = float(np.sum((ys - y_pred) ** 2))
            ss_tot = float(np.sum((ys - np.mean(ys)) ** 2)) or 1e-12
            r2 = max(0.0, 1.0 - ss_res / ss_tot)
            rmse = math.sqrt(ss_res / max(1, xs.size))
            ax.plot(x_dense, y_dense, color=fit_color, linewidth=2.0, label=f"{fit_lbl} ($R^2={r2:.4f}$, RMSE={rmse:.3g})")
            if xs.size >= 4:
                ax.fill_between(x_dense, y_dense - 1.96 * rmse, y_dense + 1.96 * rmse, color=fit_color, alpha=0.14)
        ax.grid(True)
        ax.legend(loc="best")

    elif mode == "heatmap_contour":
        if spec.get("z") is not None:
            Z = np.asarray(spec["z"], dtype=float)
            xs = np.asarray(spec.get("x") or list(range(Z.shape[1])), dtype=float)
            ys = np.asarray(spec.get("y") or list(range(Z.shape[0])), dtype=float)
            X, Y = np.meshgrid(xs, ys)
        else:
            xr = spec.get("x_range") or [-4.0, 4.0]
            yr = spec.get("y_range") or [-4.0, 4.0]
            n_grid = int(spec.get("grid_size") or 140)
            xs = np.linspace(float(xr[0]), float(xr[1]), n_grid)
            ys = np.linspace(float(yr[0]), float(yr[1]), n_grid)
            X, Y = np.meshgrid(xs, ys)
            expr = str(spec.get("expression") or "sin(x)*cos(y)")
            Z = np.asarray(_safe_eval_numpy_expr(expr, {"x": X, "y": Y}), dtype=float)

        cmap = str(spec.get("cmap") or "viridis")
        mesh = ax.pcolormesh(X, Y, Z, shading="auto", cmap=cmap)
        if spec.get("contours", True) and min(Z.shape) >= 6:
            ax.contour(X, Y, Z, levels=8, colors="white", linewidths=0.65, alpha=0.6)
        cbar = ax.figure.colorbar(mesh, ax=ax, fraction=0.046, pad=0.04)
        if spec.get("z_label"):
            cbar.set_label(str(spec["z_label"]))

    elif mode == "pareto_front":
        pts = spec.get("points") or []
        if pts:
            xs = np.asarray([float(p["x"]) for p in pts], dtype=float)
            ys = np.asarray([float(p["y"]) for p in pts], dtype=float)
            labels = [str(p.get("label") or "") for p in pts]
        else:
            xs = np.asarray(spec.get("x") or [], dtype=float)
            ys = np.asarray(spec.get("y") or [], dtype=float)
            labels = [str(v) for v in (spec.get("labels") or [""] * len(xs))]

        min_x = bool(spec.get("minimize_x", True))
        min_y = bool(spec.get("minimize_y", True))
        n_pts = len(xs)
        is_pareto = np.ones(n_pts, dtype=bool)
        for i in range(n_pts):
            for j in range(n_pts):
                if i == j:
                    continue
                better_x = (xs[j] <= xs[i]) if min_x else (xs[j] >= xs[i])
                better_y = (ys[j] <= ys[i]) if min_y else (ys[j] >= ys[i])
                strict = ((xs[j] < xs[i]) if min_x else (xs[j] > xs[i])) or (
                    (ys[j] < ys[i]) if min_y else (ys[j] > ys[i])
                )
                if better_x and better_y and strict:
                    is_pareto[i] = False
                    break

        dom_mask = ~is_pareto
        if np.any(dom_mask):
            ax.scatter(xs[dom_mask], ys[dom_mask], color="#94A3B8", s=36, alpha=0.65, label="Dominated candidates")
        p_idx = np.where(is_pareto)[0]
        p_order = p_idx[np.argsort(xs[p_idx])]
        ax.plot(xs[p_order], ys[p_order], color=palette[2], linewidth=2.1, linestyle="--", zorder=3)
        ax.scatter(xs[p_order], ys[p_order], color=palette[0], s=68, marker="o", zorder=4, label="Pareto-optimal frontier")
        for idx_p in p_order:
            if labels[idx_p]:
                ax.annotate(
                    labels[idx_p],
                    (xs[idx_p], ys[idx_p]),
                    xytext=(6, 6),
                    textcoords="offset points",
                    fontsize=8.5,
                    color=fg_color,
                    fontweight="bold",
                )
        ax.grid(True)
        ax.legend(loc="best")

    elif mode == "phase_portrait":
        from scipy.integrate import solve_ivp

        xr = spec.get("x_range") or [-3.0, 3.0]
        yr = spec.get("y_range") or [-3.0, 3.0]
        xs = np.linspace(float(xr[0]), float(xr[1]), 36)
        ys = np.linspace(float(yr[0]), float(yr[1]), 36)
        X, Y = np.meshgrid(xs, ys)
        dx_expr = str(spec.get("dx_dt") or "y")
        dy_expr = str(spec.get("dy_dt") or "-sin(x) - 0.25*y")
        U = np.asarray(_safe_eval_numpy_expr(dx_expr, {"x": X, "y": Y}), dtype=float)
        V = np.asarray(_safe_eval_numpy_expr(dy_expr, {"x": X, "y": Y}), dtype=float)
        speed = np.hypot(U, V)
        ax.streamplot(xs, ys, U, V, color=speed, cmap="viridis", density=1.15, linewidth=1.0, arrowsize=1.05)

        t_max = float(spec.get("t_max") or 18.0)
        for idx_ic, ic in enumerate(spec.get("initial_conditions") or []):
            x0, y0 = float(ic[0]), float(ic[1])

            def _rhs(_t: float, state: List[float]) -> List[float]:
                sx, sy = float(state[0]), float(state[1])
                du = float(_safe_eval_numpy_expr(dx_expr, {"x": sx, "y": sy}))
                dv = float(_safe_eval_numpy_expr(dy_expr, {"x": sx, "y": sy}))
                return [du, dv]

            sol = solve_ivp(_rhs, [0.0, t_max], [x0, y0], max_step=t_max / 250.0)
            c_traj = palette[(idx_ic + 1) % len(palette)]
            ax.plot(sol.y[0], sol.y[1], color=c_traj, linewidth=2.0, label=f"Trajectory ({x0:g}, {y0:g})")
            ax.scatter([x0], [y0], color=c_traj, s=40, zorder=5)
        ax.set_xlim(float(xr[0]), float(xr[1]))
        ax.set_ylim(float(yr[0]), float(yr[1]))
        if spec.get("initial_conditions"):
            ax.legend(loc="best")

    # Optional reference thresholds & callout annotations
    for th in spec.get("thresholds") or []:
        axis_t = str(th.get("axis") or "y").lower()
        val_t = float(th.get("value") or 0.0)
        lbl_t = str(th.get("label") or "").strip()
        col_t = str(th.get("color") or "#DC2626")
        if axis_t == "x":
            ax.axvline(val_t, color=col_t, linestyle=":", linewidth=1.3, label=lbl_t or None)
        else:
            ax.axhline(val_t, color=col_t, linestyle=":", linewidth=1.3, label=lbl_t or None)

    for ann in spec.get("annotations") or []:
        ax.annotate(
            str(ann.get("text") or ""),
            (float(ann.get("x") or 0.0), float(ann.get("y") or 0.0)),
            xytext=(float(ann.get("dx") or 10.0), float(ann.get("dy") or 10.0)),
            textcoords="offset points",
            fontsize=8.5,
            color=fg_color,
            arrowprops={"arrowstyle": "->", "color": fg_color, "lw": 0.8},
        )

    if x_scale in {"log", "symlog"}:
        ax.set_xscale(x_scale)
    if y_scale in {"log", "symlog"}:
        ax.set_yscale(y_scale)
    if spec.get("y_lim") and len(spec["y_lim"]) == 2:
        ax.set_ylim(float(spec["y_lim"][0]), float(spec["y_lim"][1]))
    if spec.get("x_lim") and len(spec["x_lim"]) == 2:
        ax.set_xlim(float(spec["x_lim"][0]), float(spec["x_lim"][1]))
    if title:
        ax.set_title(title, pad=8)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)


def unescape_latex_math(raw: str) -> str:
    """Collapse JSON double-escaped LaTeX backslashes (`\\\\frac` -> `\\frac`) and strip display-math wrappers."""
    s = str(raw or "").strip()
    for _ in range(3):
        nxt = re.sub(r"\\\\(?=[A-Za-z|{}()\[\]_])", r"\\", s)
        if nxt == s:
            break
        s = nxt
    s = re.sub(r"\\begin\{(?:aligned|align\*?|equation\*?|gather\*?)\}", "", s)
    s = re.sub(r"\\end\{(?:aligned|align\*?|equation\*?|gather\*?)\}", "", s)
    if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
        s = s[2:-2].strip()
    elif s.startswith("$") and s.endswith("$") and len(s) > 2:
        s = s[1:-1].strip()
    elif s.startswith(r"\[") and s.endswith(r"\]") and len(s) > 4:
        s = s[2:-2].strip()
    elif s.startswith(r"\(") and s.endswith(r"\)") and len(s) > 4:
        s = s[2:-2].strip()
    s = s.replace("&=", "=").replace("& =", "=")
    return s.strip()


def split_multi_equations(raw: str) -> List[str]:
    """Split pipe-separated (`eq1 | eq2`, preserving `||u||` norms) or multi-line LaTeX into individual equations."""
    s = unescape_latex_math(raw)
    if not s:
        return []
    # Split on newline, LaTeX row-break `\\ ` (not followed by command letters), or single ` | ` (even when followed by `||u||`)
    parts = re.split(r"\n+|\\\\(?:\s+|$)|\s+(?<!\|)\|(?!\|)\s+", s)
    return [p.strip().strip("$").strip() for p in parts if p and p.strip().strip("$").strip()]


_LATEX_TO_UNICODE_TOKENS = (
    (r"\partial", "∂"),
    (r"\nabla", "∇"),
    (r"\Delta", "Δ"),
    (r"\delta", "δ"),
    (r"\alpha", "α"),
    (r"\beta", "β"),
    (r"\gamma", "γ"),
    (r"\Gamma", "Γ"),
    (r"\lambda", "λ"),
    (r"\Lambda", "Λ"),
    (r"\mu", "μ"),
    (r"\nu", "ν"),
    (r"\omega", "ω"),
    (r"\Omega", "Ω"),
    (r"\pi", "π"),
    (r"\Pi", "Π"),
    (r"\rho", "ρ"),
    (r"\sigma", "σ"),
    (r"\Sigma", "Σ"),
    (r"\tau", "τ"),
    (r"\theta", "θ"),
    (r"\Theta", "Θ"),
    (r"\phi", "φ"),
    (r"\varphi", "φ"),
    (r"\Phi", "Φ"),
    (r"\psi", "ψ"),
    (r"\Psi", "Ψ"),
    (r"\epsilon", "ε"),
    (r"\varepsilon", "ε"),
    (r"\eta", "η"),
    (r"\kappa", "κ"),
    (r"\xi", "ξ"),
    (r"\zeta", "ζ"),
    (r"\infty", "∞"),
    (r"\cdot", "·"),
    (r"\times", "×"),
    (r"\pm", "±"),
    (r"\leq", "≤"),
    (r"\le", "≤"),
    (r"\geq", "≥"),
    (r"\ge", "≥"),
    (r"\neq", "≠"),
    (r"\ne", "≠"),
    (r"\approx", "≈"),
    (r"\equiv", "≡"),
    (r"\sim", "∼"),
    (r"\in", "∈"),
    (r"\notin", "∉"),
    (r"\subset", "⊂"),
    (r"\subseteq", "⊆"),
    (r"\forall", "∀"),
    (r"\exists", "∃"),
    (r"\Rightarrow", "⇒"),
    (r"\implies", "⇒"),
    (r"\Leftrightarrow", "⇔"),
    (r"\iff", "⇔"),
    (r"\rightarrow", "→"),
    (r"\to", "→"),
    (r"\sum", "∑"),
    (r"\prod", "∏"),
    (r"\int", "∫"),
    (r"\mathcal{L}", "ℒ"),
    (r"\mathcal{H}", "ℋ"),
    (r"\mathcal{O}", "𝒪"),
    (r"\mathbb{R}", "ℝ"),
    (r"\mathbb{C}", "ℂ"),
    (r"\mathbb{Z}", "ℤ"),
    (r"\mathbb{N}", "ℕ"),
    (r"\mathbb{Q}", "ℚ"),
    (r"\|", "‖"),
    ("||", "‖"),
)

_SUP_MAP = str.maketrans("0123456789+-=()nTi", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿᵀⁱ")
_SUB_MAP = str.maketrans("0123456789+-=()ijknmt", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ᵢⱼₖₙₘₜ")


def latex_to_human_unicode_math(raw: str) -> str:
    """Convert raw LaTeX math into clean human-readable Unicode math (zero `\\frac` or `\\nabla` leakage)."""
    s = unescape_latex_math(raw)
    if not s:
        return ""
    for _ in range(4):
        nxt = re.sub(
            r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
            lambda m: (
                f"{m.group(1).strip()}/{m.group(2).strip()}"
                if len(m.group(1).strip()) <= 4 and len(m.group(2).strip()) <= 4
                else f"({m.group(1).strip()}) / ({m.group(2).strip()})"
            ),
            s,
        )
        if nxt == s:
            break
        s = nxt
    s = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"√(\1)", s)
    s = re.sub(r"\\(?:mathbf|mathrm|mathcal|mathbb|mathit|text|operatorname)\s*\{([^{}]*)\}", r"\1", s)
    for k, v in sorted(_LATEX_TO_UNICODE_TOKENS, key=lambda kv: -len(kv[0])):
        s = s.replace(k, v)
    s = s.replace(r"\left", "").replace(r"\right", "").replace(r"\,", " ").replace(r"\;", " ").replace(r"\quad", "  ")
    s = re.sub(
        r"\^\{([0-9+\-=()nTi]+)\}|\^([0-9nTi])",
        lambda m: (m.group(1) or m.group(2)).translate(_SUP_MAP),
        s,
    )
    s = re.sub(
        r"_\{([0-9+\-=()ijknmt]+)\}|_([0-9ijknmt])",
        lambda m: (m.group(1) or m.group(2)).translate(_SUB_MAP),
        s,
    )
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)
    s = re.sub(r"\^\{([^{}]+)\}", r"^\1", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s{2,}", " ", s).strip()


def render_equation_to_images(
    latex_expr: str,
    out_stem: Path,
    *,
    theme: str = "light",
    fontsize: int = 20,
    dpi: int = 600,
) -> Dict[str, str]:
    """Render single or multi-line LaTeX equations into crisp 600-DPI PNG + vector SVG + PDF files."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from visual_layout_auditor import is_dark_theme, resolve_theme

    t_name, pal = resolve_theme(theme)
    is_dark = is_dark_theme(t_name, pal)
    fg = "#{:02X}{:02X}{:02X}".format(*pal["fg"]) if is_dark else "#0F172A"
    bg = "#{:02X}{:02X}{:02X}".format(*pal["card"]) if is_dark else "#FFFFFF"

    lines = split_multi_equations(latex_expr) or [unescape_latex_math(latex_expr)]

    def _prepare_stix_line(one: str) -> str:
        c = unescape_latex_math(one)
        c = re.sub(
            r"\\(?:text|operatorname)\{([^{}]*)\}",
            lambda m: r"\mathrm{" + m.group(1).replace(" ", r"\ ") + "}",
            c,
        )
        c = re.sub(r"\\norm\{([^{}]*)\}", r"\|\1\|", c)
        c = re.sub(r"\\abs\{([^{}]*)\}", r"|\1|", c)
        c = (
            c.replace("||", r"\|")
            .replace(r"\implies", r"\Rightarrow")
            .replace(r"\iff", r"\Leftrightarrow")
            .replace(r"\coloneqq", ":=")
            .replace(r"\defeq", ":=")
        )
        c = re.sub(r"\\le(?![A-Za-z])", r"\\leq", c)
        c = re.sub(r"\\ge(?![A-Za-z])", r"\\geq", c)
        c = re.sub(r"\\ne(?![A-Za-z])", r"\\neq", c)
        return f"${c}$"

    max_len = max((len(ln) for ln in lines), default=20)
    eff_fs = fontsize
    if len(lines) >= 3 or max_len > 95:
        eff_fs = max(13, int(fontsize * 0.72))
    elif len(lines) == 2 or max_len > 65:
        eff_fs = max(15, int(fontsize * 0.84))

    png_path = out_stem.with_suffix(".png")
    svg_path = out_stem.with_suffix(".svg")
    pdf_path = out_stem.with_suffix(".pdf")

    plt.rcParams["mathtext.fontset"] = "stix"
    rendered_ok = False
    for use_unicode_fallback in (False, True):
        fig = plt.figure(figsize=(0.1, 0.1), dpi=dpi)
        fig.patch.set_facecolor(bg)
        fig.patch.set_alpha(1.0)
        try:
            disp_lines = [
                latex_to_human_unicode_math(ln) if use_unicode_fallback else _prepare_stix_line(ln)
                for ln in lines[:4]
            ]
            joined = "\n".join(disp_lines)
            txt = fig.text(
                0.5,
                0.5,
                joined,
                fontsize=eff_fs,
                color=fg,
                ha="center",
                va="center",
                linespacing=1.55,
                family="DejaVu Sans" if use_unicode_fallback else None,
            )
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            bbox = txt.get_window_extent(renderer=renderer)
            w_in = max(1.4, bbox.width / dpi + 0.45)
            h_in = max(0.55, bbox.height / dpi + 0.34)
            fig.set_size_inches(w_in, h_in)
            fig.savefig(png_path, dpi=dpi, facecolor=bg, bbox_inches="tight", pad_inches=0.14, transparent=False)
            fig.savefig(svg_path, facecolor=bg, bbox_inches="tight", pad_inches=0.14, transparent=False)
            fig.savefig(pdf_path, facecolor=bg, bbox_inches="tight", pad_inches=0.14)
            rendered_ok = True
            break
        except Exception:
            continue
        finally:
            plt.close(fig)

    if not rendered_ok:
        raise RuntimeError(f"Unable to render equation: {latex_expr[:80]}")

    return {"png": str(png_path), "svg": str(svg_path), "pdf": str(pdf_path)}


def _render_circuit_schematic(spec: Dict[str, Any], out_stem: Path) -> Dict[str, str]:
    """Render an electrical/physics circuit schematic via Schemdraw + Matplotlib into PNG/SVG/PDF."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import schemdraw
    import schemdraw.elements as elm

    elem_map = {
        "resistor": elm.Resistor,
        "capacitor": elm.Capacitor,
        "inductor": elm.Inductor2,
        "source_v": elm.SourceV,
        "source_i": elm.SourceI,
        "source_sin": elm.SourceSin,
        "diode": elm.Diode,
        "led": elm.LED,
        "ground": elm.Ground,
        "line": elm.Line,
        "dot": elm.Dot,
        "switch": elm.Switch,
        "opamp": elm.Opamp,
        "mosfet_n": elm.NFet,
        "mosfet_p": elm.PFet,
    }

    elements = spec.get("elements") or [
        {"type": "source_v", "direction": "up", "label": "$V_{\\mathrm{in}}$"},
        {"type": "resistor", "direction": "right", "label": "$R_1$"},
        {"type": "inductor", "direction": "right", "label": "$L_1$"},
        {"type": "capacitor", "direction": "down", "label": "$C_1$"},
        {"type": "line", "direction": "left"},
        {"type": "line", "direction": "left"},
        {"type": "ground"},
    ]

    png_path = out_stem.with_suffix(".png")
    svg_path = out_stem.with_suffix(".svg")
    pdf_path = out_stem.with_suffix(".pdf")

    fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=600)
    ax.set_aspect("equal")
    ax.axis("off")
    d = schemdraw.Drawing(canvas=ax)
    d.config(unit=2.8, fontsize=11, lw=1.6)

    for el_spec in elements:
        etype = str(el_spec.get("type") or "resistor").strip().lower()
        cls = elem_map.get(etype, elm.Resistor)
        elem = cls()
        direction = str(el_spec.get("direction") or "").strip().lower()
        if direction in {"right", "left", "up", "down"} and hasattr(elem, direction):
            elem = getattr(elem, direction)()
        if el_spec.get("length") is not None and hasattr(elem, "length"):
            elem = elem.length(float(el_spec["length"]))
        lbl = str(el_spec.get("label") or "").strip()
        if lbl:
            elem = elem.label(lbl)
        if el_spec.get("dot"):
            elem = elem.dot()
        d.add(elem)

    d.draw(show=False)
    if spec.get("title"):
        ax.set_title(str(spec["title"]), fontsize=12, fontweight="bold", pad=12)

    try:
        fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=0.22, facecolor="#FFFFFF")
        fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.22, facecolor="#FFFFFF")
        fig.savefig(pdf_path, bbox_inches="tight", pad_inches=0.22, facecolor="#FFFFFF")
    finally:
        plt.close(fig)

    return {"png": str(png_path), "svg": str(svg_path), "pdf": str(pdf_path)}


def _render_architecture_diagram(spec: Dict[str, Any], out_stem: Path, journal_style: str) -> Dict[str, str]:
    """Render a layered vector architecture / flowchart diagram to SVG + PDF + 600-DPI PNG."""
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    import matplotlib.pyplot as plt

    is_dark = (journal_style or "").strip().lower() in {"dark", "energyir_dark", "keynote_dark"}
    bg = "#0F172A" if is_dark else "#FFFFFF"
    fg = "#F8FAFC" if is_dark else "#0F172A"
    sub_fg = "#94A3B8" if is_dark else "#475569"
    edge_c = "#64748B" if is_dark else "#334155"

    tone_fills = (
        {
            "primary": ("#0C4A6E", "#38BDF8"),
            "accent": ("#064E3B", "#34D399"),
            "warn": ("#78350F", "#FBBF24"),
            "neutral": ("#1E293B", "#64748B"),
        }
        if is_dark
        else {
            "primary": ("#EFF6FF", "#0072B2"),
            "accent": ("#ECFDF5", "#009E73"),
            "warn": ("#FFFBEB", "#D97706"),
            "neutral": ("#F8FAFC", "#64748B"),
        }
    )

    nodes = spec.get("nodes") or []
    edges = spec.get("edges") or []
    direction = str(spec.get("direction") or "LR").strip().upper()
    if not nodes:
        nodes = [
            {"id": "in", "label": "Input Hypothesis", "sublabel": "arXiv + Experimental Data", "tone": "neutral"},
            {"id": "verify", "label": "Formal Verification", "sublabel": "Lean 4 · PhysIR · MathIR", "tone": "primary"},
            {"id": "pub", "label": "Publication Artifact", "sublabel": "Typst PDF · 600-DPI Vector", "tone": "accent"},
        ]
        edges = [{"from": "in", "to": "verify", "label": "compile"}, {"from": "verify", "to": "pub", "label": "certified"}]

    node_ids = [str(n["id"]) for n in nodes]
    indeg: Dict[str, int] = {nid: 0 for nid in node_ids}
    adj: Dict[str, List[str]] = {nid: [] for nid in node_ids}
    for e in edges:
        u, v = str(e.get("from") or ""), str(e.get("to") or "")
        if u in adj and v in indeg and u != v:
            adj[u].append(v)
            indeg[v] += 1

    # Topological rank assignment (handles cycles gracefully)
    rank: Dict[str, int] = {nid: 0 for nid in node_ids}
    queue = [nid for nid in node_ids if indeg[nid] == 0] or [node_ids[0]]
    visited = set()
    while queue:
        u = queue.pop(0)
        if u in visited:
            continue
        visited.add(u)
        for v in adj.get(u, []):
            rank[v] = max(rank[v], rank[u] + 1)
            indeg[v] -= 1
            if indeg[v] <= 0:
                queue.append(v)
    for idx_u, nid in enumerate(node_ids):
        if nid not in visited:
            rank[nid] = idx_u

    layers: Dict[int, List[Dict[str, Any]]] = {}
    for n in nodes:
        r = int(n.get("layer") if n.get("layer") is not None else rank[str(n["id"])])
        layers.setdefault(r, []).append(n)

    sorted_ranks = sorted(layers.keys())
    max_per_layer = max(len(v) for v in layers.values())
    n_layers = len(sorted_ranks)

    if direction == "TB":
        fig_w = max(6.5, max_per_layer * 2.9)
        fig_h = max(4.2, n_layers * 1.65 + 0.8)
    else:
        fig_w = max(7.5, n_layers * 2.85)
        fig_h = max(3.6, max_per_layer * 1.55 + 0.9)

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=600)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.axis("off")

    box_w = 2.15
    box_h = 0.96
    centers: Dict[str, Tuple[float, float]] = {}

    for l_idx, r_key in enumerate(sorted_ranks):
        col_nodes = layers[r_key]
        count = len(col_nodes)
        for n_idx, n in enumerate(col_nodes):
            offset = (n_idx - (count - 1) / 2.0) * 1.42
            if direction == "TB":
                cx = offset * 1.85
                cy = -l_idx * 1.55
            else:
                cx = l_idx * 2.85
                cy = -offset
            centers[str(n["id"])] = (cx, cy)
            tone = str(n.get("tone") or "primary").lower()
            fill_c, stroke_c = tone_fills.get(tone, tone_fills["primary"])
            patch = FancyBboxPatch(
                (cx - box_w / 2.0, cy - box_h / 2.0),
                box_w,
                box_h,
                boxstyle="round,pad=0.06,rounding_size=0.14",
                facecolor=fill_c,
                edgecolor=stroke_c,
                linewidth=1.6,
                zorder=3,
            )
            ax.add_patch(patch)
            lbl = str(n.get("label") or n["id"]).strip()
            sub = str(n.get("sublabel") or "").strip()
            if sub:
                ax.text(cx, cy + 0.13, lbl, ha="center", va="center", fontsize=9.8, fontweight="bold", color=fg, zorder=4)
                ax.text(cx, cy - 0.19, sub, ha="center", va="center", fontsize=7.8, color=sub_fg, zorder=4)
            else:
                ax.text(cx, cy, lbl, ha="center", va="center", fontsize=10.0, fontweight="bold", color=fg, zorder=4)

    for e in edges:
        u, v = str(e.get("from") or ""), str(e.get("to") or "")
        if u not in centers or v not in centers:
            continue
        x1, y1 = centers[u]
        x2, y2 = centers[v]
        dx, dy = x2 - x1, y2 - y1
        if direction == "TB":
            start = (x1, y1 - box_h / 2.0 - 0.03) if dy < 0 else (x1, y1 + box_h / 2.0 + 0.03)
            end = (x2, y2 + box_h / 2.0 + 0.04) if dy < 0 else (x2, y2 - box_h / 2.0 - 0.04)
        else:
            start = (x1 + box_w / 2.0 + 0.03, y1) if dx >= 0 else (x1 - box_w / 2.0 - 0.03, y1)
            end = (x2 - box_w / 2.0 - 0.04, y2) if dx >= 0 else (x2 + box_w / 2.0 + 0.04, y2)
        rad = 0.22 if dx < 0 else 0.0
        arrow = FancyArrowPatch(
            start,
            end,
            connectionstyle=f"arc3,rad={rad}",
            arrowstyle="-|>,head_length=6,head_width=3.6",
            color=edge_c,
            linewidth=1.45,
            linestyle="--" if str(e.get("style") or "") == "dashed" else "-",
            zorder=2,
        )
        ax.add_patch(arrow)
        elbl = str(e.get("label") or "").strip()
        if elbl:
            mx = (start[0] + end[0]) / 2.0
            my = (start[1] + end[1]) / 2.0 + (0.28 if rad else 0.14)
            ax.text(
                mx,
                my,
                elbl,
                ha="center",
                va="center",
                fontsize=7.8,
                color=sub_fg,
                bbox={"boxstyle": "round,pad=0.18", "facecolor": bg, "edgecolor": "none", "alpha": 0.88},
                zorder=5,
            )

    xs_all = [c[0] for c in centers.values()]
    ys_all = [c[1] for c in centers.values()]
    ax.set_xlim(min(xs_all) - box_w * 0.8, max(xs_all) + box_w * 0.8)
    ax.set_ylim(min(ys_all) - box_h * 0.95, max(ys_all) + box_h * 0.95)
    if spec.get("title"):
        ax.set_title(str(spec["title"]), fontsize=12.0, fontweight="bold", color=fg, pad=10)

    png_path = out_stem.with_suffix(".png")
    svg_path = out_stem.with_suffix(".svg")
    pdf_path = out_stem.with_suffix(".pdf")
    try:
        fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=0.22, facecolor=bg)
        fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.22, facecolor=bg)
        fig.savefig(pdf_path, bbox_inches="tight", pad_inches=0.22, facecolor=bg)
    finally:
        plt.close(fig)

    return {"png": str(png_path), "svg": str(svg_path), "pdf": str(pdf_path)}


CREATE_SCIENTIFIC_FIGURE_SCHEMA: Dict[str, Any] = {
    "name": "create_scientific_figure",
    "description": (
        "Create a publication-grade scientific figure, plot, phase portrait, Pareto frontier, circuit schematic, "
        "architecture flowchart, or high-DPI LaTeX equation card. Automatically exports 600-DPI PNG + vector SVG + "
        "vector PDF simultaneously, styled for Nature, APS Physical Review, IEEE, or Keynote decks, and runs a "
        "closed-loop visual self-critique pass to prevent clipped labels or low contrast. ALWAYS use this tool "
        "(never diffusion image_generate) for scientific charts, equations, circuits, and block diagrams."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "figure_type": {
                "type": "string",
                "enum": [
                    "line_ci",
                    "scatter_fit",
                    "heatmap_contour",
                    "pareto_front",
                    "phase_portrait",
                    "multi_panel",
                    "circuit_schematic",
                    "architecture_diagram",
                    "equation_card",
                ],
                "description": "Type of deterministic scientific figure or schematic to render.",
            },
            "title": {"type": "string", "description": "Figure title (also used to derive default filename)."},
            "output_path": {"type": "string", "description": "Optional output file path or stem."},
            "journal_style": {
                "type": "string",
                "enum": ["nature", "aps", "ieee", "energyir_dark"],
                "description": "Publication typography and spine style (default: 'nature').",
            },
            "x_label": {"type": "string", "description": "X-axis label with SI units, e.g. 'Frequency $\\nu$ (THz)'."},
            "y_label": {"type": "string", "description": "Y-axis label with SI units."},
            "z_label": {"type": "string", "description": "Colorbar label for heatmap_contour."},
            "x_scale": {"type": "string", "enum": ["linear", "log", "symlog"]},
            "y_scale": {"type": "string", "enum": ["linear", "log", "symlog"]},
            "x_range": {"type": "array", "items": {"type": "number"}, "description": "[x_min, x_max] domain."},
            "y_range": {"type": "array", "items": {"type": "number"}, "description": "[y_min, y_max] domain."},
            "expression": {
                "type": "string",
                "description": "Analytical math expression in x (or x, y for heatmap_contour), e.g. 'x**3 / (exp(x) - 1)'.",
            },
            "latex": {"type": "string", "description": "LaTeX equation string for figure_type='equation_card'."},
            "series": {
                "type": "array",
                "description": "Data/curve series for line_ci: [{x, y, y_err?, ci_low?, ci_high?, expression?, label, linestyle?}].",
                "items": {"type": "object"},
            },
            "x": {"type": "array", "items": {"type": "number"}},
            "y": {"type": "array", "items": {"type": "number"}},
            "y_err": {"type": "array", "items": {"type": "number"}},
            "z": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
            "fit": {"type": "string", "enum": ["linear", "poly2", "poly3", "exp", "none"]},
            "points": {
                "type": "array",
                "description": "Candidate points for pareto_front: [{x, y, label}].",
                "items": {"type": "object"},
            },
            "minimize_x": {"type": "boolean"},
            "minimize_y": {"type": "boolean"},
            "dx_dt": {"type": "string", "description": "dx/dt expression in (x, y) for phase_portrait."},
            "dy_dt": {"type": "string", "description": "dy/dt expression in (x, y) for phase_portrait."},
            "initial_conditions": {
                "type": "array",
                "items": {"type": "array", "items": {"type": "number"}},
                "description": "List of [x0, y0] trajectory starting points for phase_portrait.",
            },
            "panels": {
                "type": "array",
                "description": "Sub-panel specs for multi_panel (rendered with bold (a), (b), (c)... journal tags).",
                "items": {"type": "object"},
            },
            "rows": {"type": "integer"},
            "cols": {"type": "integer"},
            "elements": {
                "type": "array",
                "description": "Circuit components for circuit_schematic: [{type, direction?, label?, dot?}].",
                "items": {"type": "object"},
            },
            "nodes": {
                "type": "array",
                "description": "Diagram nodes for architecture_diagram: [{id, label, sublabel?, tone?, layer?}].",
                "items": {"type": "object"},
            },
            "edges": {
                "type": "array",
                "description": "Directed edges for architecture_diagram: [{from, to, label?, style?}].",
                "items": {"type": "object"},
            },
            "direction": {"type": "string", "enum": ["LR", "TB"]},
            "thresholds": {"type": "array", "items": {"type": "object"}},
            "annotations": {"type": "array", "items": {"type": "object"}},
        },
        "required": ["figure_type", "title"],
    },
}


def create_scientific_figure_files(args: Dict[str, Any]) -> Dict[str, Any]:
    """Core synchronous builder returning paths and visual self-critique audit results."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from local_vision_helper import audit_visual_image

    fig_type = str(args.get("figure_type") or "line_ci").strip().lower()
    title = str(args.get("title") or "Scientific Figure").strip()
    journal_style = str(args.get("journal_style") or "nature").strip().lower()
    out_stem = _resolve_stem(args.get("output_path"), title)

    if fig_type == "equation_card":
        eq = str(args.get("latex") or args.get("expression") or title).strip()
        files = render_equation_to_images(eq, out_stem, theme="dark" if "dark" in journal_style else "light")
        audit = audit_visual_image(Path(files["png"]))
        return {"success": True, "figure_type": fig_type, "files": files, "visual_audit": audit}

    if fig_type == "circuit_schematic":
        files = _render_circuit_schematic(args, out_stem)
        audit = audit_visual_image(Path(files["png"]))
        return {"success": True, "figure_type": fig_type, "files": files, "visual_audit": audit}

    if fig_type == "architecture_diagram":
        files = _render_architecture_diagram(args, out_stem, journal_style)
        audit = audit_visual_image(Path(files["png"]))
        return {"success": True, "figure_type": fig_type, "files": files, "visual_audit": audit}

    palette, bg, fg = _apply_journal_rc(matplotlib, journal_style)
    png_path = out_stem.with_suffix(".png")
    svg_path = out_stem.with_suffix(".svg")
    pdf_path = out_stem.with_suffix(".pdf")

    def _render_once(pad_in: float) -> None:
        if fig_type == "multi_panel":
            panels = args.get("panels") or []
            n_p = max(1, len(panels))
            cols = int(args.get("cols") or (2 if n_p > 1 else 1))
            rows = int(args.get("rows") or math.ceil(n_p / cols))
            fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 3.9 * rows), dpi=600, constrained_layout=True)
            flat_axes = list(axes.flat) if hasattr(axes, "flat") else [axes]
            for idx_p, p_spec in enumerate(panels):
                if idx_p >= len(flat_axes):
                    break
                ax_p = flat_axes[idx_p]
                _plot_panel(ax_p, p_spec, palette, fg)
                tag = f"({chr(ord('a') + idx_p)})"
                ax_p.text(
                    -0.11,
                    1.06,
                    tag,
                    transform=ax_p.transAxes,
                    fontsize=11.5,
                    fontweight="bold",
                    color=fg,
                    va="bottom",
                )
            for idx_unused in range(len(panels), len(flat_axes)):
                flat_axes[idx_unused].axis("off")
            if title:
                fig.suptitle(title, fontsize=13.0, fontweight="bold", color=fg)
        else:
            fig, ax = plt.subplots(figsize=(6.6, 4.4), dpi=600, constrained_layout=True)
            _plot_panel(ax, args, palette, fg)

        try:
            fig.savefig(png_path, dpi=600, bbox_inches="tight", pad_inches=pad_in, facecolor=bg)
            fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad_in, facecolor=bg)
            fig.savefig(pdf_path, bbox_inches="tight", pad_inches=pad_in, facecolor=bg)
        finally:
            plt.close(fig)

    _render_once(0.16)
    audit = audit_visual_image(png_path)
    auto_repaired = False
    if audit.get("clipped_edges"):
        _render_once(0.34)
        audit = audit_visual_image(png_path)
        auto_repaired = True

    return {
        "success": True,
        "figure_type": fig_type,
        "journal_style": journal_style,
        "files": {"png": str(png_path), "svg": str(svg_path), "pdf": str(pdf_path)},
        "auto_repaired_margins": auto_repaired,
        "visual_audit": audit,
    }


def handle_create_scientific_figure(args: Dict[str, Any], **kwargs: Any) -> str:
    """Tool entry point for `create_scientific_figure`."""
    from path_linker import auto_linkify_local_paths, record_created_artifact

    try:
        res = create_scientific_figure_files(args or {})
        files = res["files"]
        record_created_artifact(Path(files["png"]))
        res["clickable_links"] = auto_linkify_local_paths(
            f"PNG (600 DPI): {files['png']} | Vector SVG: {files['svg']} | Vector PDF: {files['pdf']}"
        )
        return json.dumps(res, ensure_ascii=False)
    except Exception as exc:
        return json.dumps(
            {
                "success": False,
                "error": f"Scientific figure generation failed ({type(exc).__name__}): {exc}",
            },
            ensure_ascii=False,
        )
