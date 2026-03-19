# MetaGrid Fig 4 — Retro-Directive Holographic Handshake Simulator

**v2.9 — White Paper v2.0 Alignment**

Interactive Streamlit simulator for MetaGrid Energy Corp's patent-pending hierarchical wireless power transmission system. Models a 2.45 GHz ISM-band retro-directive phased array with atmospheric turbulence, Hamilton–Jacobi safety-tube reachability, and real-time interlock logic.

---

## v2.9 Changelog (from v2.8)

| # | Change | Detail |
|---|--------|--------|
| 1 | **FCC vs MetaGrid wording** | All safety-limit labels now distinguish FCC MPE (1.0 mW/cm², 47 CFR §1.1310) from MetaGrid's self-imposed target (0.1 mW/cm², 10× below FCC). |
| 2 | **Beam HPBW precision** | Hero page "~1°" replaced with dynamically computed HPBW (≈1.6° for 32×32 at D≈3.79 m). |
| 3 | **Rayleigh–Sommerfeld cleanup** | Confirmed: no optical diffraction language present. Fried r₀ "diffraction-limited" usage is correct atmospheric terminology. |
| 4 | **Interlock labeling** | "Interlock Cutoff" → "Pilot-Loss to RF-Off" to clarify the <5 ms figure is the safety-critical interlock chain, not handshake latency. |
| 5 | **WP v2.0 alignment** | README now includes White Paper v2.0 consistency section. |
| 6 | **HJ stub language** | Tightened "marked for replacement" → explicit placeholder language with scope/limitation notes. |

### Retained from v2.8
- Grating Lobe demo toggle (±90° wide-angle view)
- ±30° exclusion zone annotations + GL @ ±90° markers
- Safety corridor overlay ±arctan(50m/R)

### Retained from v2.7
- Element spacing d = λ (0.1224 m)
- Aperture D = (N−1)×λ ≈ 3.79 m (patent target: 3.84 m)
- η_ap = 0.70 (70% aperture efficiency)
- G_tx ≈ 39.3 dBi (η × 4πD²/λ²)
- Beam wander in meters → σ_rad = σ_m / L
- Breach threshold = 0.1 mW/cm² ("SAFETY VIOLATION")
- Link efficiency >22% audit flag

---

## Features

### Tab 1 — Handshake (Beam Pattern)
- **Standard view (±10°):** Array-factor pattern with HPBW, safety limit, and safety cone overlay
- **Grating Lobe view (±90°):** Toggle checkbox to see wide-angle pattern with:
  - ±30° exclusion boundary lines (purple dashed)
  - GL @ ±90° markers (red, actual grating lobe position)
  - Red-shaded exclusion zones beyond ±30°
  - Green safety cone ±arctan(50m/R)
  - Power level readout at ±30°
- 2D θ-φ heatmap (standard view)
- 3D wavefront slider: Pilot → Mask → Focused Beam

### Tab 2 — Safety
- Friis power density profile vs. lateral offset
- FCC MPE (1.0 mW/cm², 47 CFR §1.1310) and MetaGrid self-imposed limit (0.1 mW/cm², 10× below FCC) lines
- Compliance heatmap
- Layer-1 interlock timeline (910): <5 ms pilot-loss-to-RF-off chain

### Tab 3 — HJ Reachability
- Backward Reachable Tube (BRT) safety envelope
- Cn²-responsive 3σ wander expansion
- Pointing error budget (phase noise + turbulence)
- Claudel Stage C HJ-PDE integration callout

### Tab 4 — Metrics & Export
- 35-row metrics table with patent references
- PDF report export (reportlab + optional kaleido plots)

### Tab 5 — Cn² Turbulence
- Beam wander σ_BW in cm and μrad
- Rytov scintillation index with regime classification
- Fried parameter r₀ vs. aperture
- Greenwood frequency
- Monte Carlo wander scatter (100 rays)
- Interactive BRT sweep vs. Cn² slider

---

## Physics Constants

| Parameter | Value | Source |
|-----------|-------|--------|
| Frequency | 2.45 GHz ISM | Patent spec |
| Wavelength | 0.1224 m | c / f |
| Array | 32 × 32 ULA (1,024 elements) | Patent Fig 4 |
| Element spacing | λ = 0.1224 m | Patent aperture match |
| Aperture | 3.79 m ((N−1)×λ) | Patent target: 3.84 m |
| Aperture efficiency | 0.70 (70%) | Consistent |
| Array gain | 39.3 dBi | η × 4πD²/λ² |
| Interlock (pilot-loss → RF-off) | < 5 ms | Patent [0015], WP §3.2.1 Layer 1 |
| FCC MPE | 1.0 mW/cm² | 47 CFR §1.1310 |
| MetaGrid limit | 0.1 mW/cm² | Self-imposed, 10× below FCC (WP §2.3.3) |

### Grating Lobes
With d = λ, grating lobes appear at θ = ±90° for on-axis steering (sin(θ) = ±λ/d = ±1). These are at grazing incidence and fall far outside the ±arctan(50m/R) safety cone (±0.29° at 10 km). The ±30° annotation lines mark the boundary of the exclusion zone for visual reference.

### Beam Wander Formula
```
σ_BW [m] = √(1.83 × Cn² × λ^(−1/3) × L³ × W₀^(−1/3))
σ_BW [rad] = σ_BW_m / L
W₀ = aperture_m / 2 ≈ 1.90 m
```

### Verification (Cn² = 1e-14, L = 10 km, 100 kW)
- σ_BW ≈ 17.3 cm ≈ 17.3 μrad (visible wander)
- G_tx = 39.3 dBi (8,453 linear)
- Peak density at Rx: 0.067 mW/cm² (PASS at 0.1 threshold)
- Safety cone: ±0.29° at 10 km
- Grating lobes at ±90°: visible on wide-angle plot, excluded from safety cone

---

## Quick Start

```bash
pip install -r requirements.txt
streamlit run app.py
```

Opens at `http://localhost:8501`.

### Requirements
- Python 3.9+
- streamlit, numpy, scipy, plotly, reportlab
- kaleido (optional — plot images in PDF)

---

## File Structure

```
app.py            # Main simulator (v2.9)
requirements.txt  # Python dependencies
README.md         # This file
DEPLOY.md         # Deployment guide
```

---

## HJ Reachability Stub

Stage B Hamilton–Jacobi reachability placeholder for Dr. Christian Claudel (UT Austin).

- **Current implementation:** 3σ Gaussian envelope approximation for the Backward Reachable Tube (BRT). This is a geometric placeholder—not a full HJ-PDE solution.
- **Scope:** Provides a conservative safety tube estimate using RSS of phase-noise and Cn² beam-wander pointing errors.
- **Limitation:** Does not solve the Hamilton–Jacobi–Bellman PDE. The BRT envelope shown is an upper bound, not an optimal reachable set.
- **Stage C upgrade path:** Replace with full Level-Set / Fast-Marching HJB solver (∂V/∂t + min(0, H(s, ∇V)) = 0) under Claudel's Lax–Hopf framework.

The existing stub code in `app.py` is intentionally preserved for Dr. Claudel's review.

---

## Alignment with White Paper v2.0

This simulator is consistent with White Paper v2.0 in the following key areas:

- **Safety thresholds:** The 0.1 mW/cm² MetaGrid limit is a self-imposed target 10× below the FCC MPE of 1.0 mW/cm² (47 CFR §1.1310), matching WP §2.3.3.
- **Interlock chain:** The <5 ms pilot-loss-to-RF-off specification corresponds to the Layer-1 hardware interlock described in Patent [0015] and WP §3.2.1.
- **Array geometry:** 32×32 ULA with d = λ spacing, D ≈ 3.79 m aperture, η_ap = 0.70, and G_tx ≈ 39.3 dBi are consistent with the patent aperture specification and WP §2.1.

---

**MetaGrid Energy Corp** — Connor James Altizer, Founder
Patent: "Hierarchical Wireless Power Transmission Network with Metamaterial Safety Corridors and Adaptive Orchestration"
© 2026 MetaGrid Energy Corp
