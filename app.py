"""
MetaGrid Energy — Fig 4 Retro-Directive Holographic Handshake Simulator
========================================================================
Patent Ref: "Hierarchical Wireless Power Transmission Network with
            Metamaterial Safety Corridors and Adaptive Orchestration"
Figures:    4 (Retro-Directive Handshake), 5 (Safety Interlocks)

Physics:    2.45 GHz ISM band, λ = 0.1224 m
            Friis transmission + full array-factor beamforming
            Conjugate-phase (time-reversal) retro-directive focusing
            Layer-1 Hardware Interlock (910): GaN bias cut in <5 ms
            Cn² atmospheric turbulence (beam wander + Rytov scintillation)

Author:     MetaGrid Energy Corp — Connor James Altizer, Founder
HJ Stub:    "HJ Reachability Stub: Stage B Safety Tube" (Claudel BRT)

v2.9 — White Paper v2.0 Alignment
  v2.8 retained: GL demo, ±30° exclusion, safety corridor overlay
  v2.7 retained: λ spacing, D=(N-1)×λ≈3.79 m, η_ap=0.70, SAFETY VIOLATION @0.1
  v2.9-1: FCC vs MetaGrid threshold wording (10× below FCC)
  v2.9-2: Dynamic HPBW on hero page (replaces static ~1°)
  v2.9-3: Interlock labeling: pilot-loss-to-RF-off chain
  v2.9-4: WP v2.0 references section in README
  v2.9-5: HJ stub language tightened (placeholder, not solution)
  v2.9-6: All version strings → v2.9

(c) 2026 MetaGrid Energy Corp. All rights reserved.
"""

import streamlit as st
import numpy as np
from scipy.stats import norm
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time as _time
import io
import datetime

# ═══════════════════════════════════════════════════════════════════
# PHYSICAL CONSTANTS (Patent Spec)
# ═══════════════════════════════════════════════════════════════════
C = 2.998e8              # speed of light  [m/s]
FREQ = 2.45e9            # operating freq  [Hz]  — 2.45 GHz ISM
LAMBDA = C / FREQ        # wavelength      [m]   ≈ 0.1224 m
K = 2 * np.pi / LAMBDA   # wavenumber      [rad/m]
FCC_MPE = 1.0            # FCC general-population MPE @ 2.45 GHz [mW/cm²]  (47 CFR §1.1310)
SAFETY_MARGIN = 0.1      # MetaGrid self-imposed target: 10× below FCC MPE [mW/cm²]  (WP §2.3.3)
ETA_AP = 0.70            # Aperture efficiency (70%)

# ═══════════════════════════════════════════════════════════════════
# ARRAY GEOMETRY — Uniform Linear/Planar Array
# ═══════════════════════════════════════════════════════════════════
def build_ula_positions(n_elements_side):
    """
    Build a square planar ULA with λ spacing (Option B — patent aperture match).
    Returns (N, 3) array of element positions in meters.
    D = (N-1)×λ ≈ 3.79 m for 32×32 (patent target: 3.84 m).
    Grating lobes at ±90° from boresight — outside ±50 m safety cone.
    """
    d = LAMBDA  # element spacing: λ (patent aperture match)
    n = n_elements_side
    pos = np.zeros((n * n, 3))
    idx = 0
    half = (n - 1) * d / 2
    for iy in range(n):
        for ix in range(n):
            pos[idx, 0] = ix * d - half   # x
            pos[idx, 1] = iy * d - half   # y
            pos[idx, 2] = 0.0             # z (aperture plane)
            idx += 1
    return pos

# ═══════════════════════════════════════════════════════════════════
# APERTURE-EFFICIENCY GAIN
# ═══════════════════════════════════════════════════════════════════
def compute_aperture_gain(D_m):
    """
    Transmit gain using aperture-efficiency formula:
      G_tx = η_ap × 4π D² / λ²
    where D = aperture diameter, η_ap = 0.70 (70% efficiency).

    D = (N-1)×λ ≈ 3.79 m for 32×32 at λ spacing.
    G ≈ 8,453 (39.3 dBi). Patent target ∼3.84 m aperture.
    """
    G_linear = ETA_AP * 4 * np.pi * (D_m ** 2) / (LAMBDA ** 2)
    return G_linear

# ═══════════════════════════════════════════════════════════════════
# PILOT SIGNAL — Phase accrual from Rx → each Tx element (350→640)
# ═══════════════════════════════════════════════════════════════════
def compute_pilot_phases(elem_pos, rx_pos, phase_noise_rms_deg, pilot_snr_db):
    """
    Rx Node (400) emits Pilot Signal 350 (omnidirectional).
    Pilot Rx 640 at Tx captures phase & amplitude across array.

    Returns:
        pilot_phase : (N,) measured phase at each element [rad]
        pilot_ampl  : (N,) measured amplitude (includes noise)
        distances   : (N,) element-to-Rx distances [m]
    """
    # Vector from each element to Rx
    delta = rx_pos[np.newaxis, :] - elem_pos  # (N, 3)
    distances = np.linalg.norm(delta, axis=1)  # (N,)

    # True phase accrual: φ_n = k * |r_n - r_rx|
    true_phase = K * distances  # (N,)

    # Free-space amplitude (1/r decay for field, Pilot @ 1W omnidirectional)
    P_pilot = 1.0  # Watt
    # Field amplitude ∝ sqrt(P) / (4π r)
    true_ampl = np.sqrt(P_pilot) / (4 * np.pi * distances)

    # Add phase noise (Gaussian, patent realistic for low-cost oscillator)
    phase_noise_rms = np.deg2rad(phase_noise_rms_deg)
    phase_noise = np.random.normal(0, phase_noise_rms, len(distances))

    # Add amplitude noise from SNR
    snr_linear = 10 ** (pilot_snr_db / 10)
    noise_power = np.mean(true_ampl ** 2) / snr_linear
    ampl_noise = np.random.normal(0, np.sqrt(noise_power), len(distances))

    pilot_phase = true_phase + phase_noise
    pilot_ampl = np.abs(true_ampl + ampl_noise)

    return pilot_phase, pilot_ampl, distances

# ═══════════════════════════════════════════════════════════════════
# INTERFERENCE PROCESSOR 635 → Conjugate Phase Mask 631
# ═══════════════════════════════════════════════════════════════════
def compute_conjugate_mask(pilot_phase, pilot_ampl):
    """
    Patent [0013]: Interference Processor (635) derives Conjugate Phase
    Mask (631) = mathematical "negative" of incoming wavefront phase profile.

    w_n = conj(pilot_phase_n) * norm(pilot_ampl_n)
        = exp(-j * pilot_phase_n) * (ampl_n / max(ampl))

    This is the time-reversal kernel: transmitting through this mask
    produces a beam that auto-focuses on the pilot source.
    """
    conj_phase = -pilot_phase  # phase conjugation
    norm_ampl = pilot_ampl / np.max(pilot_ampl)  # normalized amplitude taper

    weights = norm_ampl * np.exp(1j * conj_phase)
    return weights

# ═══════════════════════════════════════════════════════════════════
# BEAM PATTERN — Array Factor computation
# ═══════════════════════════════════════════════════════════════════
def compute_beam_pattern_2d(elem_pos, weights, theta_range, phi=0.0):
    """
    Compute array factor vs. elevation angle θ at fixed azimuth φ.
    AF(θ,φ) = Σ_n w_n * exp(j*k*(x_n*sin(θ)*cos(φ) + y_n*sin(θ)*sin(φ)))

    Returns normalized power pattern in dB.
    """
    theta_rad = np.deg2rad(theta_range)
    phi_rad = phi

    kx = K * np.sin(theta_rad) * np.cos(phi_rad)
    ky = K * np.sin(theta_rad) * np.sin(phi_rad)

    # elem_pos: (N,3), kx/ky: (M,)
    x = elem_pos[:, 0]  # (N,)
    y = elem_pos[:, 1]  # (N,)

    # Phase delay for each element at each angle
    # shape: (M, N)
    phase_matrix = np.outer(kx, x) + np.outer(ky, y)
    af = np.sum(weights[np.newaxis, :] * np.exp(1j * phase_matrix), axis=1)

    power = np.abs(af) ** 2
    power_norm = power / np.max(power)
    power_db = 10 * np.log10(np.maximum(power_norm, 1e-12))
    return power_db

def compute_beam_pattern_2d_grid(elem_pos, weights, theta_range, phi_range):
    """
    Full 2D beam pattern on θ-φ grid for heatmap.
    Returns (len(theta), len(phi)) power in dB.
    """
    n_theta = len(theta_range)
    n_phi = len(phi_range)
    pattern = np.zeros((n_theta, n_phi))

    for ip, phi in enumerate(phi_range):
        pattern[:, ip] = compute_beam_pattern_2d(elem_pos, weights, theta_range, phi=np.deg2rad(phi))

    return pattern

# ═══════════════════════════════════════════════════════════════════
# FRIIS POWER DENSITY — Verify safety corridor compliance
# ═══════════════════════════════════════════════════════════════════
def friis_power_density(P_tx_w, G_tx_linear, R_m):
    """
    Power density at distance R from isotropic source with gain G_tx.
    S = P_tx * G_tx / (4π R²)  [W/m²]
    Convert to mW/cm²: × 0.1
    """
    S_wm2 = P_tx_w * G_tx_linear / (4 * np.pi * R_m ** 2)
    S_mw_cm2 = S_wm2 * 0.1  # 1 W/m² = 0.1 mW/cm²
    return S_mw_cm2

def compute_spatial_power_density(P_tx_w, elem_pos, weights, R_m, lateral_range_m, D_m):
    """
    Compute power density vs. lateral offset at range R.
    Used for safety corridor verification (MetaGrid target < 0.1 mW/cm² outside beam, 10× below FCC MPE).

    Uses aperture-efficiency gain G_tx = η_ap * 4πD²/λ².
    D_m = aperture diameter: (N-1)×λ ≈ 3.79 m for 32×32 (λ spacing).
    """
    G_tx_linear = compute_aperture_gain(D_m)

    # Lateral offsets
    n_points = 500
    y_offsets = np.linspace(-lateral_range_m, lateral_range_m, n_points)

    # Angle from boresight
    theta = np.arctan2(y_offsets, R_m)
    theta_deg = np.rad2deg(theta)

    # Get normalized beam pattern at these angles
    pattern_db = compute_beam_pattern_2d(elem_pos, weights, theta_deg, phi=0.0)
    pattern_linear = 10 ** (pattern_db / 10)

    # Peak on-axis power density (using correct aperture gain)
    S_peak = friis_power_density(P_tx_w, G_tx_linear, R_m)

    # Power density profile
    S_profile = S_peak * pattern_linear

    return y_offsets, S_profile

# ═══════════════════════════════════════════════════════════════════
# HPBW & METRICS
# ═══════════════════════════════════════════════════════════════════
def compute_hpbw(pattern_db, theta_range):
    """Find half-power beamwidth from pattern."""
    above_3db = pattern_db >= -3.0
    if np.any(above_3db):
        indices = np.where(above_3db)[0]
        return theta_range[indices[-1]] - theta_range[indices[0]]
    return 0.0

def compute_first_null_bw(pattern_db, theta_range):
    """
    Find first-null beamwidth — true mathematical null.
    Search for local minima in linear power pattern near main lobe,
    not a -20dB threshold which could miss the actual null.
    """
    center_idx = len(theta_range) // 2
    pattern_linear = 10 ** (pattern_db / 10)

    # Search right of center for first local minimum
    right_null_idx = center_idx
    for i in range(center_idx + 2, len(theta_range) - 1):
        # Local minimum: lower than both neighbors
        if pattern_linear[i] <= pattern_linear[i - 1] and pattern_linear[i] <= pattern_linear[i + 1]:
            right_null_idx = i
            break
    else:
        # Fallback: find first point below -3 dB (edge of main lobe)
        for i in range(center_idx + 1, len(theta_range)):
            if pattern_db[i] < -3:
                right_null_idx = i
                break

    # Search left of center for first local minimum
    left_null_idx = center_idx
    for i in range(center_idx - 2, 0, -1):
        if pattern_linear[i] <= pattern_linear[i - 1] and pattern_linear[i] <= pattern_linear[i + 1]:
            left_null_idx = i
            break
    else:
        for i in range(center_idx - 1, -1, -1):
            if pattern_db[i] < -3:
                left_null_idx = i
                break

    return theta_range[right_null_idx] - theta_range[left_null_idx]

# ═══════════════════════════════════════════════════════════════════
# INTERLOCK TIMING — Layer 1 (910) Safety Model
# ═══════════════════════════════════════════════════════════════════
def simulate_interlock_timeline(pilot_loss_time_ms=0.0):
    """
    Layer-1 Hardware Interlock (910) — Pilot-Loss-to-RF-Off Chain
    Patent [0015] + White Paper §3.2.1 Layer 1:
    - Pilot loss detection: 3 ms (DSP processing latency)
    - GaN PA bias cut: 2 μs (solid-state switching)
    - Total interlock chain: < 5 ms from pilot loss to RF = 0 W

    Note: This is the safety-critical interlock response time,
    distinct from the beam-acquisition handshake latency budget.

    Returns timeline events as list of (time_ms, event_name).
    """
    events = [
        (pilot_loss_time_ms, "Pilot Signal 350 Lost"),
        (pilot_loss_time_ms + 0.5, "640: Pilot Rx SNR < Threshold"),
        (pilot_loss_time_ms + 1.0, "635: Interference Processor Alert"),
        (pilot_loss_time_ms + 3.0, "910: Hardware Interlock Triggered"),
        (pilot_loss_time_ms + 3.002, "GaN PA Bias Cut (2 μs switching)"),
        (pilot_loss_time_ms + 3.01, "RF Power = 0 W (Beam 300 OFF)"),
    ]
    return events

# ═══════════════════════════════════════════════════════════════════
# Cn² ATMOSPHERIC TURBULENCE
# ═══════════════════════════════════════════════════════════════════
def compute_beam_wander_sigma(Cn2, L_m, aperture_m):
    """
    Beam wander (pointing jitter) due to atmospheric turbulence.

    Formula output is in METERS (lateral displacement at range L):
      σ_BW_m = sqrt(1.83 * Cn2 * λ^{-1/3} * L^3 * W0^{-1/3})
      σ_BW_rad = σ_BW_m / L   (NO arcsec conversion)

    where W0 = aperture/2 (beam waist at transmitter).
    aperture = (N-1)×λ ≈ 3.79 m, so W0 ≈ 1.90 m.

    Returns:
        sigma_BW_rad : beam wander angle [rad]
        sigma_BW_m   : beam wander displacement [m]
    """
    W0 = aperture_m / 2.0
    sigma_BW_m_sq = 1.83 * Cn2 * (LAMBDA ** (-1.0/3.0)) * (L_m ** 3) * (W0 ** (-1.0/3.0))
    sigma_BW_m = np.sqrt(max(sigma_BW_m_sq, 0.0))
    # Convert meters to radians: small-angle σ_rad = σ_m / L
    sigma_BW_rad = sigma_BW_m / L_m if L_m > 0 else 0.0
    return sigma_BW_rad, sigma_BW_m

def compute_rytov_index(Cn2, L_m):
    """
    Rytov variance (scintillation index) for plane wave:
      σ_R² = 1.23 × Cn2 × k^{7/6} × L^{11/6}

    σ_R² < 0.3 → weak turbulence
    σ_R² ≈ 1   → moderate
    σ_R² > 1   → strong (saturation regime)
    """
    sigma_R_sq = 1.23 * Cn2 * (K ** (7.0/6.0)) * (L_m ** (11.0/6.0))
    return sigma_R_sq

def compute_fried_parameter(Cn2, L_m):
    """
    Fried coherence length (r0) — aperture size for diffraction-limited performance.
      r0 = (0.423 × k² × Cn2 × L)^{-3/5}

    If r0 << D (aperture), turbulence dominates beam quality.
    """
    val = 0.423 * (K ** 2) * Cn2 * L_m
    if val > 0:
        r0 = val ** (-3.0/5.0)
    else:
        r0 = 1e6  # essentially infinite — no turbulence
    return r0

def generate_wander_rays_mc(Cn2, L_m, aperture_m, n_rays=100):
    """
    Monte Carlo wander rays: simulate n_rays beam centroid positions
    at the receiver plane under Cn² turbulence.

    Each ray's angular displacement is drawn from N(0, σ_BW) in x and y.
    Returns (n_rays, 2) array of (x_offset, y_offset) in meters at receiver.
    """
    sigma_BW_rad, _ = compute_beam_wander_sigma(Cn2, L_m, aperture_m)

    # Angular wander in x and y (independent Gaussian)
    theta_x = np.random.normal(0, sigma_BW_rad, n_rays) if sigma_BW_rad > 0 else np.zeros(n_rays)
    theta_y = np.random.normal(0, sigma_BW_rad, n_rays) if sigma_BW_rad > 0 else np.zeros(n_rays)

    # Convert to lateral offset at range L
    x_offset = L_m * np.tan(theta_x)
    y_offset = L_m * np.tan(theta_y)

    return x_offset, y_offset, sigma_BW_rad


# ═══════════════════════════════════════════════════════════════════
# HJ REACHABILITY STUB — Claudel BRT Envelope
# ═══════════════════════════════════════════════════════════════════
def compute_brt_envelope(R_km, hpbw_deg, safety_margin_mw_cm2,
                         phase_noise_rms_deg, pilot_snr_db,
                         sigma_turb_rad=0.0):
    """
    HJ Reachability Stub: Stage B Safety Tube

    σ_pointing derived from slider inputs:
      σ_pointing = phase_noise_rms_rad × √(10^{-pilot_snr/10})
    Then combined with turbulence wander (RSS):
      σ_total = √(σ_pointing² + σ_turb²)

    The BRT expansion is based on 3σ_total as worst-case envelope.

    Returns:
        tube_half_width_m : half-width of BRT at receiver range
        tube_length_m     : length along beam axis
        safety_prob       : P(beam stays within tube) under noise model
    """
    R_m = R_km * 1000
    beam_half_angle_rad = np.deg2rad(hpbw_deg / 2)

    # Geometric beam footprint at range
    beam_radius_m = R_m * np.tan(beam_half_angle_rad)

    # σ_pointing from phase noise and pilot SNR
    phase_noise_rms_rad = np.deg2rad(phase_noise_rms_deg)
    snr_noise_factor = np.sqrt(10 ** (-pilot_snr_db / 10.0))
    sigma_pointing_rad = phase_noise_rms_rad * snr_noise_factor

    # Combined pointing error (RSS with turbulence wander)
    sigma_total_rad = np.sqrt(sigma_pointing_rad ** 2 + sigma_turb_rad ** 2)

    # BRT expansion: 3σ worst-case envelope
    brt_expansion_m = R_m * np.tan(3.0 * sigma_total_rad) if sigma_total_rad > 0 else 0.0
    tube_half_width_m = beam_radius_m + brt_expansion_m

    # Safety tube length (full path)
    tube_length_m = R_m

    # Safety probability: P(|error| < beam_half_angle) under Gaussian model
    if sigma_total_rad > 1e-12:
        safety_prob = norm.cdf(beam_half_angle_rad / sigma_total_rad) - \
                      norm.cdf(-beam_half_angle_rad / sigma_total_rad)
    else:
        safety_prob = 0.999999

    return tube_half_width_m, tube_length_m, min(safety_prob, 0.999999), sigma_pointing_rad, sigma_total_rad


# ═══════════════════════════════════════════════════════════════════
# PDF REPORT GENERATION
# ═══════════════════════════════════════════════════════════════════
def generate_pdf_report(metrics_dict, sim_params):
    """Generate a PDF metrics report using reportlab."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.units import inch
        from reportlab.lib import colors
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
        )
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=letter,
                                topMargin=0.75*inch, bottomMargin=0.75*inch)
        styles = getSampleStyleSheet()

        # Custom styles
        title_style = ParagraphStyle(
            'MGTitle', parent=styles['Title'],
            fontSize=20, spaceAfter=6, textColor=colors.HexColor('#1a1a2e')
        )
        subtitle_style = ParagraphStyle(
            'MGSub', parent=styles['Normal'],
            fontSize=10, textColor=colors.grey, spaceAfter=20
        )
        section_style = ParagraphStyle(
            'MGSection', parent=styles['Heading2'],
            fontSize=13, spaceAfter=8, textColor=colors.HexColor('#1a3a2a')
        )
        body_style = ParagraphStyle(
            'MGBody', parent=styles['Normal'], fontSize=9, leading=13
        )

        story = []

        # Header
        story.append(Paragraph("MetaGrid Energy Corp", title_style))
        story.append(Paragraph(
            "Fig 4: Retro-Directive Holographic Handshake — Simulation Report (v2.9)", subtitle_style
        ))
        story.append(Paragraph(
            f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M UTC')} "
            f"&nbsp;|&nbsp; Patent: Hierarchical WPT Network with Metamaterial Safety Corridors",
            body_style
        ))
        story.append(Spacer(1, 16))

        # Simulation Parameters
        story.append(Paragraph("Simulation Parameters", section_style))
        param_data = [["Parameter", "Value"]]
        for k, v in sim_params.items():
            param_data.append([k, str(v)])
        t = Table(param_data, colWidths=[3*inch, 3.5*inch])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a2a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f4f4')]),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
        story.append(Spacer(1, 16))

        # Metrics Table
        story.append(Paragraph("Computed Metrics", section_style))
        metric_data = [["Metric", "Value", "Patent Ref"]]
        params = metrics_dict["Parameter"]
        vals = metrics_dict["Value"]
        refs = metrics_dict["Patent Ref"]
        for p, v, r in zip(params, vals, refs):
            metric_data.append([str(p), str(v), str(r)])
        t2 = Table(metric_data, colWidths=[2.2*inch, 2.5*inch, 1.8*inch])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a3a2a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f4f4')]),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(t2)
        story.append(Spacer(1, 16))

        # Footer
        story.append(Paragraph(
            "This report contains computed simulation outputs only. "
            "Interactive visualizations (beam patterns, power density maps, BRT envelopes, turbulence) "
            "are available in the live Streamlit application. "
            "Install kaleido (pip install kaleido) to enable embedded plot export.",
            body_style
        ))
        story.append(Spacer(1, 8))
        story.append(Paragraph(
            "© 2026 MetaGrid Energy Corp — Connor James Altizer, Founder",
            ParagraphStyle('Footer', parent=body_style, textColor=colors.grey, fontSize=8)
        ))

        doc.build(story)
        buf.seek(0)
        return buf
    except ImportError:
        return None


# ═══════════════════════════════════════════════════════════════════
# PLOTLY THEME DEFAULTS
# ═══════════════════════════════════════════════════════════════════
PLOTLY_LAYOUT = dict(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(10,10,20,0.8)",
    font=dict(family="'Inter', 'SF Pro', system-ui, sans-serif", color="#c8d0d8"),
    margin=dict(l=60, r=20, t=40, b=60),
)

ACCENT = "#00e676"       # primary green
ACCENT2 = "#40c4ff"      # info blue
WARN = "#ffa726"         # warning orange
DANGER = "#ef5350"       # danger red
HJ_ACCENT = "#e94560"    # HJ stub accent
TURB_ACCENT = "#ba68c8"  # turbulence purple


# ═══════════════════════════════════════════════════════════════════
#  STREAMLIT APPLICATION
# ═══════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="MetaGrid — Fig 4 Retro-Directive Handshake",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Global CSS ───────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    /* ── Base theme ── */
    .main .block-container {
        padding-top: 0.5rem;
        max-width: 1440px;
    }
    html, body, [class*="st-"] {
        font-family: 'Inter', 'SF Pro', system-ui, -apple-system, sans-serif;
    }
    h1, h2, h3, h4 { font-weight: 600; }

    /* ── Sidebar ── */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #080c14 0%, #0d1117 100%);
        border-right: 1px solid rgba(0,230,118,0.08);
    }
    section[data-testid="stSidebar"] .stMarkdown h2 {
        color: #00e676;
        font-size: 1.1rem;
        letter-spacing: 0.03em;
    }
    section[data-testid="stSidebar"] .stMarkdown h3 {
        color: #90a4ae;
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-top: 1rem;
    }

    /* ── Metric cards ── */
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(10,15,25,0.95) 0%, rgba(20,28,45,0.9) 100%);
        border: 1px solid rgba(0,230,118,0.12);
        border-radius: 12px;
        padding: 16px 18px;
        backdrop-filter: blur(8px);
    }
    div[data-testid="stMetric"] label {
        color: #78909c !important;
        font-size: 0.72rem !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #e0e6ec !important;
        font-weight: 600 !important;
    }

    /* ── Tab styling ── */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0;
        background: rgba(10,15,25,0.6);
        border-radius: 10px;
        padding: 4px;
        border: 1px solid rgba(255,255,255,0.04);
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 10px 20px;
        font-weight: 500;
        font-size: 0.85rem;
        color: #78909c;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background: rgba(0,230,118,0.08);
        color: #00e676;
    }

    /* ── Status badges ── */
    .badge-pass {
        display: inline-block;
        background: rgba(0,230,118,0.12);
        color: #00e676;
        padding: 4px 14px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.9rem;
        border: 1px solid rgba(0,230,118,0.25);
    }
    .badge-fail {
        display: inline-block;
        background: rgba(239,83,80,0.12);
        color: #ef5350;
        padding: 4px 14px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.9rem;
        border: 1px solid rgba(239,83,80,0.25);
    }
    .badge-breach {
        display: inline-block;
        background: rgba(239,83,80,0.25);
        color: #ff1744;
        padding: 8px 20px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 1.1rem;
        border: 2px solid rgba(255,23,68,0.5);
        animation: pulse-breach 1.5s ease-in-out infinite;
    }
    @keyframes pulse-breach {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.6; }
    }

    /* ── Hero section ── */
    .hero-container {
        text-align: center;
        padding: 4rem 2rem 3rem 2rem;
    }
    .hero-title {
        font-size: 2.8rem;
        font-weight: 700;
        color: #e0e6ec;
        line-height: 1.15;
        margin-bottom: 0.5rem;
    }
    .hero-title span { color: #00e676; }
    .hero-tagline {
        font-size: 1.15rem;
        color: #78909c;
        max-width: 600px;
        margin: 0 auto 0.3rem auto;
        font-weight: 400;
    }
    .hero-patent {
        font-size: 0.78rem;
        color: #546e7a;
        margin-bottom: 2.5rem;
        letter-spacing: 0.02em;
    }
    .hero-specs {
        display: flex;
        justify-content: center;
        gap: 2.5rem;
        flex-wrap: wrap;
        margin-bottom: 2rem;
    }
    .hero-spec {
        text-align: center;
    }
    .hero-spec-val {
        font-size: 1.5rem;
        font-weight: 700;
        color: #00e676;
    }
    .hero-spec-label {
        font-size: 0.72rem;
        color: #78909c;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }

    /* ── HJ stub callout ── */
    .hj-callout {
        background: linear-gradient(135deg, rgba(26,26,46,0.9) 0%, rgba(15,10,30,0.9) 100%);
        border: 1px solid rgba(233,69,96,0.3);
        border-left: 4px solid #e94560;
        border-radius: 10px;
        padding: 20px 24px;
        margin: 12px 0;
    }
    .hj-callout h4 { color: #e94560; margin-top: 0; }

    /* ── Turbulence callout ── */
    .turb-callout {
        background: linear-gradient(135deg, rgba(26,16,46,0.9) 0%, rgba(20,10,35,0.9) 100%);
        border: 1px solid rgba(186,104,200,0.3);
        border-left: 4px solid #ba68c8;
        border-radius: 10px;
        padding: 20px 24px;
        margin: 12px 0;
    }
    .turb-callout h4 { color: #ba68c8; margin-top: 0; }

    /* ── Section header ── */
    .section-header {
        color: #78909c;
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        margin-bottom: 0.5rem;
        font-weight: 600;
    }

    /* ── Footer ── */
    .mg-footer {
        text-align: center;
        color: #455a64;
        font-size: 0.78rem;
        padding: 2rem 0 1rem 0;
        border-top: 1px solid rgba(255,255,255,0.04);
        margin-top: 2rem;
    }

    /* ── Responsive ── */
    @media (max-width: 768px) {
        .hero-title { font-size: 1.8rem; }
        .hero-specs { gap: 1.2rem; }
        .hero-spec-val { font-size: 1.1rem; }
    }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════
# SESSION STATE — Hero / Sim toggle
# ═══════════════════════════════════════════════════════════════════
if "launched" not in st.session_state:
    st.session_state.launched = False

def launch_sim():
    st.session_state.launched = True


# ═══════════════════════════════════════════════════════════════════
# HERO LANDING PAGE
# ═══════════════════════════════════════════════════════════════════
if not st.session_state.launched:
    # Compute theoretical HPBW for hero display (0.886 λ/D, D=(N-1)λ for 32×32)
    _hero_aperture = (32 - 1) * LAMBDA
    _hero_hpbw = np.rad2deg(0.886 * LAMBDA / _hero_aperture)
    st.markdown(f"""
    <div class="hero-container">
        <div class="hero-title">
            <span>MetaGrid</span> Safety Demo
        </div>
        <div class="hero-tagline">
            Physics-First Wireless Power Transmission
        </div>
        <div class="hero-patent">
            Patent: "Hierarchical WPT Network with Metamaterial Safety Corridors and Adaptive Orchestration"
            <br>Fig 4 — Retro-Directive Holographic Handshake Logic &nbsp;|&nbsp; 2.45 GHz ISM
        </div>
        <div class="hero-specs">
            <div class="hero-spec">
                <div class="hero-spec-val">1,024</div>
                <div class="hero-spec-label">Array Elements</div>
            </div>
            <div class="hero-spec">
                <div class="hero-spec-val">&lt;5 ms</div>
                <div class="hero-spec-label">Pilot-Loss to RF-Off</div>
            </div>
            <div class="hero-spec">
                <div class="hero-spec-val">0.1 mW/cm²</div>
                <div class="hero-spec-label">MetaGrid Target (10× below FCC)</div>
            </div>
            <div class="hero-spec">
                <div class="hero-spec-val">{_hero_hpbw:.1f}°</div>
                <div class="hero-spec-label">Beam HPBW (32×32, D≈3.79 m)</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_l, col_c, col_r = st.columns([1, 1, 1])
    with col_c:
        st.button(
            "⚡  Launch Simulator",
            on_click=launch_sim,
            type="primary",
            use_container_width=True,
        )

    st.markdown("""
    <div style="text-align:center; margin-top: 2rem;">
        <p style="color:#546e7a; font-size:0.82rem; max-width:700px; margin:0 auto;">
            Beams self-aim via conjugate-phase time-reversal.
            No manual pointing. Hardware interlock chain cuts RF in &lt;5 ms from pilot loss (GaN PA bias cut).
            <br><br>
            This simulator computes real Friis propagation, full array-factor beamforming,
            Layer-1 safety interlocks, and Cn² atmospheric turbulence at 2.45 GHz ISM band.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="mg-footer">
        <strong>MetaGrid Energy Corp</strong> — Connor James Altizer, Founder<br>
        © 2026 MetaGrid Energy Corp. All rights reserved.
    </div>
    """, unsafe_allow_html=True)

    st.stop()


# ═══════════════════════════════════════════════════════════════════
# SIDEBAR — Parameter Controls
# ═══════════════════════════════════════════════════════════════════
st.sidebar.markdown("## ⚡ MetaGrid")
st.sidebar.markdown('<p class="section-header">System Parameters</p>', unsafe_allow_html=True)

st.sidebar.markdown("### Array")
array_preset = st.sidebar.selectbox(
    "Array Size (N × N)",
    options=["16×16 (256)", "32×32 (1,024)", "64×64 (4,096)"],
    index=1,
    help="Patent baseline: 32×32 = 1,024 elements, D≈3.79m (λ spacing)"
)
n_side_map = {"16×16 (256)": 16, "32×32 (1,024)": 32, "64×64 (4,096)": 64}
N_SIDE = n_side_map[array_preset]
N_ELEMENTS = N_SIDE ** 2
aperture_m = (N_SIDE - 1) * LAMBDA  # λ spacing → D ≈ 3.79 m for 32×32 (patent 3.84 m target)

st.sidebar.caption(f"{N_ELEMENTS:,} elements  ·  D={aperture_m:.2f} m (λ spacing)")
st.sidebar.caption("⚠️ Grating lobes at ±90° (outside safety cone) — λ-spaced array")

st.sidebar.markdown("### Path & Power")
R_km = st.sidebar.slider(
    "Path Length (km)", 5.0, 15.0, 10.0, 0.5,
    help="Patent spec: 8-12 km primary operating range"
)
P_tx_kw = st.sidebar.slider(
    "Tx Power (kW)", 10.0, 500.0, 100.0, 10.0,
    help="RF power into Phased Array 630"
)

st.sidebar.markdown("### Noise & Channel")
phase_noise_rms = st.sidebar.slider(
    "Phase Noise (° RMS)", 0.0, 20.0, 5.0, 0.5,
    help="Oscillator/channel phase noise at Pilot Rx 640"
)
pilot_snr = st.sidebar.slider(
    "Pilot SNR (dB)", -10.0, 20.0, 10.0, 1.0,
    help="Signal-to-noise ratio of Pilot Signal 350 at Tx"
)

# ── Cn² Turbulence Sliders ──
st.sidebar.markdown("### Atmospheric Turbulence")
Cn2_exp = st.sidebar.slider(
    "Cn² Exponent (10^x m⁻²ᐟ³)", -16.0, -12.0, -14.0, 0.5,
    help="Cn² structure parameter: -16 = weak, -14 = moderate, -12 = extreme"
)
Cn2 = 10.0 ** Cn2_exp

# Show regime label
if Cn2_exp <= -15.5:
    turb_regime = "Weak"
elif Cn2_exp <= -14.0:
    turb_regime = "Moderate"
elif Cn2_exp <= -13.0:
    turb_regime = "Strong"
else:
    turb_regime = "Extreme"
st.sidebar.caption(f"Cn² = {Cn2:.2e} m⁻²ᐟ³  ·  {turb_regime}")

wind_speed = st.sidebar.slider(
    "Wind Speed (m/s)", 0.0, 20.0, 5.0, 0.5,
    help="Cross-wind speed — affects temporal coherence of beam wander"
)

st.sidebar.markdown("---")
seed_val = st.sidebar.number_input("Random Seed", 0, 9999, 42, help="For reproducibility")
run_sim = st.sidebar.button("▶  Run Handshake", type="primary", use_container_width=True)

# ─── Back to hero ───
def back_to_hero():
    st.session_state.launched = False
st.sidebar.markdown("---")
st.sidebar.button("← Back to Landing", on_click=back_to_hero, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════
# MAIN SIMULATION — with error handling
# ═══════════════════════════════════════════════════════════════════
try:
    np.random.seed(seed_val)

    # Input validation
    R_m = R_km * 1000
    if R_m <= 0:
        st.error("Path length must be positive.")
        st.stop()
    if P_tx_kw <= 0:
        st.error("Tx power must be positive.")
        st.stop()

    # Build array
    elem_pos = build_ula_positions(N_SIDE)

    # Rx position (boresight, at range R)
    rx_pos = np.array([0.0, 0.0, R_m])

    # Step 1: Pilot Signal Capture
    pilot_phase, pilot_ampl, distances = compute_pilot_phases(
        elem_pos, rx_pos, phase_noise_rms, pilot_snr
    )

    # Step 2: Conjugate Phase Mask
    weights = compute_conjugate_mask(pilot_phase, pilot_ampl)

    # Step 3: Beam Pattern
    theta_fine = np.linspace(-10, 10, 2001)  # ±10° around boresight
    pattern_db = compute_beam_pattern_2d(elem_pos, weights, theta_fine)

    # Wide-angle pattern for grating lobe demo (±90°)
    # TODO: lazy compute — gate behind show_gl checkbox before 64×64 demo (59M ops)
    theta_wide = np.linspace(-90, 90, 3601)
    pattern_wide_db = compute_beam_pattern_2d(elem_pos, weights, theta_wide)

    # Safety corridor half-angle: arctan(50m / path_length)
    safety_cone_deg = np.rad2deg(np.arctan2(50.0, R_m))

    # HPBW
    hpbw = compute_hpbw(pattern_db, theta_fine)
    theoretical_hpbw = np.rad2deg(0.886 * LAMBDA / aperture_m) if aperture_m > 0 else 999

    # First-null beamwidth
    fnbw = compute_first_null_bw(pattern_db, theta_fine)

    # Step 4: Power Density Profile
    lateral_range = 500  # meters
    y_offsets, S_profile = compute_spatial_power_density(
        P_tx_kw * 1000, elem_pos, weights, R_m, lateral_range, aperture_m
    )

    # Safety check
    outside_corridor = np.abs(y_offsets) > 50
    if np.any(outside_corridor):
        max_sidelobe_density = np.max(S_profile[outside_corridor])
    else:
        max_sidelobe_density = 0.0
    safety_ok = max_sidelobe_density < SAFETY_MARGIN

    # Step 5: Interlock Timeline
    interlock_events = simulate_interlock_timeline(pilot_loss_time_ms=50.0)

    # Step 6: Cn² Turbulence
    sigma_BW_rad, sigma_BW_m = compute_beam_wander_sigma(Cn2, R_m, aperture_m)
    rytov_index = compute_rytov_index(Cn2, R_m)
    fried_r0 = compute_fried_parameter(Cn2, R_m)
    wander_x, wander_y, _ = generate_wander_rays_mc(Cn2, R_m, aperture_m, n_rays=100)

    # Step 7: BRT Stub (slider-responsive + Cn² wander)
    brt_half_w, brt_length, brt_safety_prob, sigma_pointing_rad, sigma_total_rad = \
        compute_brt_envelope(R_km, hpbw, SAFETY_MARGIN,
                             phase_noise_rms, pilot_snr,
                             sigma_turb_rad=sigma_BW_rad)

    # Correct gain: use aperture_m directly
    G_tx_linear = compute_aperture_gain(aperture_m)
    G_tx_dbi = 10 * np.log10(G_tx_linear) if G_tx_linear > 0 else 0

    # Peak density with correct gain
    peak_density_mw_cm2 = friis_power_density(P_tx_kw * 1000, G_tx_linear, R_m)

    # Efficiency estimate
    G_rx_dbi = 25.0
    G_rx_linear = 10 ** (G_rx_dbi / 10)

    fspl_linear = (LAMBDA / (4 * np.pi * R_m)) ** 2
    link_efficiency = G_tx_linear * G_rx_linear * fspl_linear

    eta_dc_rf = 0.90
    eta_tx_ant = 0.95
    eta_rx_ant = 0.95
    eta_rf_dc = 0.70
    e2e_efficiency = eta_dc_rf * eta_tx_ant * link_efficiency * eta_rx_ant * eta_rf_dc

    # Handshake latency budget
    latency_pilot_ms = 2 * R_m / C * 1000
    latency_dsp_ms = 5.0
    latency_settling_ms = 2.0
    total_handshake_ms = latency_pilot_ms + latency_dsp_ms + latency_settling_ms

    # ── SAFETY VIOLATION CHECK: MetaGrid self-imposed limit = 0.1 mW/cm² (10× below FCC MPE) ──
    density_violation = peak_density_mw_cm2 > SAFETY_MARGIN
    sidelobe_violation = max_sidelobe_density > SAFETY_MARGIN
    # Cn² wander breach: 3σ displacement exceeds corridor
    wander_violation = False
    wander_3sigma_m = 0.0
    if sigma_BW_rad > 0:
        wander_3sigma_m = 3 * sigma_BW_m  # direct from meters, no tan() needed
        wander_violation = wander_3sigma_m > 50
    safety_violation = density_violation or sidelobe_violation or wander_violation

    # ── LINK EFFICIENCY AUDIT: flag if >22% ──
    # G_tx from aperture-eff and array-factor pattern are independent.
    # If Friis link_eff > 22%, likely a double-count of array gain.
    link_eff_flag = link_efficiency * 100 > 22.0

except Exception as e:
    st.error(f"Simulation error: {e}")
    st.info("Try adjusting parameters — extreme values may cause numerical issues.")
    import traceback
    st.expander("Debug Traceback").code(traceback.format_exc())
    st.stop()


# ═══════════════════════════════════════════════════════════════════
# HEADER BAR
# ═══════════════════════════════════════════════════════════════════
st.markdown(f"""
<div style="margin-bottom:0.3rem;">
    <span style="font-size:1.5rem; font-weight:700; color:#e0e6ec;">⚡ MetaGrid</span>
    <span style="font-size:1.5rem; font-weight:300; color:#78909c;"> &nbsp;Retro-Directive Handshake</span>
    <span style="font-size:0.75rem; color:#546e7a; margin-left:12px;">v2.9</span>
</div>
<div style="color:#546e7a; font-size:0.78rem; margin-bottom:1rem;">
    Fig 4 &nbsp;·&nbsp; {N_ELEMENTS:,} elements &nbsp;·&nbsp; D={aperture_m:.2f}m
    &nbsp;·&nbsp; {R_km:.1f} km &nbsp;·&nbsp; {P_tx_kw:.0f} kW
    &nbsp;·&nbsp; λ = {LAMBDA*100:.2f} cm (2.45 GHz ISM)
    &nbsp;·&nbsp; Cn² = {Cn2:.1e}
</div>
""", unsafe_allow_html=True)

# ── SAFETY VIOLATION ALERT (MetaGrid limit = 0.1 mW/cm², 10× below FCC) ──
if safety_violation:
    viol_msg = []
    if density_violation:
        viol_msg.append(f"Peak density {peak_density_mw_cm2:.3f} mW/cm² > {SAFETY_MARGIN} mW/cm²")
    if sidelobe_violation:
        viol_msg.append(f"Sidelobe {max_sidelobe_density:.4f} mW/cm² > {SAFETY_MARGIN} mW/cm²")
    if wander_violation:
        viol_msg.append(f"Cn² wander 3σ = {wander_3sigma_m:.2f}m > 50m corridor")
    st.markdown(
        f'<div style="text-align:center; margin-bottom:1rem;">'
        f'<span class="badge-breach">⚠ SAFETY VIOLATION ⚠</span>'
        f'<br><span style="color:#ff8888; font-size:0.85rem;">{" | ".join(viol_msg)}</span>'
        f'</div>',
        unsafe_allow_html=True
    )


# ═══════════════════════════════════════════════════════════════════
# KEY METRICS ROW
# ═══════════════════════════════════════════════════════════════════
c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    st.metric("HPBW", f"{hpbw:.2f}°", f"Theory: {theoretical_hpbw:.2f}°")
with c2:
    st.metric("Array Gain", f"{G_tx_dbi:.1f} dBi", f"η_ap={ETA_AP*100:.0f}%")
with c3:
    safety_label = "PASS ✓" if safety_ok else "FAIL ✗"
    st.metric("Safety Corridor", safety_label,
              f"Max SL: {max_sidelobe_density:.4f}")
with c4:
    link_label = f"{link_efficiency*100:.2f}%"
    link_delta = f"E2E: {e2e_efficiency*100:.4f}%"
    if link_eff_flag:
        link_delta += " ⚠ >22%"
    st.metric("Link Efficiency", link_label, link_delta)
with c5:
    st.metric("BRT Safety", f"{brt_safety_prob*100:.4f}%",
              f"Tube ±{brt_half_w:.0f} m")
with c6:
    st.metric("Rytov σ²", f"{rytov_index:.3f}",
              f"{'Weak' if rytov_index < 0.3 else 'Moderate' if rytov_index < 1.0 else 'Strong'}")

st.markdown("")  # spacing


# ═══════════════════════════════════════════════════════════════════
# MAIN TABS
# ═══════════════════════════════════════════════════════════════════
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📡  Handshake",
    "🛡️  Safety",
    "🔬  HJ Reachability",
    "📊  Metrics & Export",
    "🌀  Turbulence",
])


# ═══════════════════ TAB 1: HANDSHAKE ═════════════════════════════
with tab1:
    st.markdown('<p class="section-header">Beam Pattern · Wavefront · Conjugate Phase</p>',
                unsafe_allow_html=True)

    # ── Beam Pattern ──
    st.markdown(f"**Phased Array 630 — Array Factor** &nbsp; "
                f"({N_ELEMENTS:,} elements, Conjugate Phase Mask 631)")

    show_gl = st.checkbox("Show Grating Lobes (±90° wide-angle view)", value=False,
                          help="Toggle wide-angle beam pattern to visualize grating lobes from λ spacing")

    if not show_gl:
        # ── Standard ±10° view ──
        col_bp1, col_bp2 = st.columns([5, 3])

        with col_bp1:
            fig_bp = go.Figure()
            fig_bp.add_trace(go.Scatter(
                x=theta_fine, y=pattern_db,
                mode='lines', name='|AF|²',
                line=dict(color=ACCENT, width=2),
            ))
            fig_bp.add_hline(y=-3, line_dash="dash", line_color=WARN,
                             annotation_text="−3 dB (HPBW)", annotation_position="top right")

            if peak_density_mw_cm2 > 0:
                mpe_relative_db = 10 * np.log10(max(SAFETY_MARGIN / peak_density_mw_cm2, 1e-12))
                if mpe_relative_db > -60:
                    fig_bp.add_hline(y=mpe_relative_db, line_dash="dot", line_color=DANGER,
                                     annotation_text="MetaGrid 0.1 mW/cm² (10× below FCC)",
                                     annotation_position="bottom right")

            # Safety corridor overlay
            fig_bp.add_vrect(x0=-safety_cone_deg, x1=safety_cone_deg,
                             fillcolor="rgba(0,230,118,0.06)", line_width=0,
                             annotation_text=f"Safety Cone ±{safety_cone_deg:.3f}°",
                             annotation_position="top left",
                             annotation_font_color="#78909c",
                             annotation_font_size=9)

            fig_bp.update_layout(
                **PLOTLY_LAYOUT,
                xaxis_title="Angle from Boresight (°)",
                yaxis_title="Normalized Power (dB)",
                yaxis_range=[-60, 3],
                xaxis_range=[-10, 10],
                height=480,
                legend=dict(x=0.02, y=0.98),
            )
            st.plotly_chart(fig_bp, use_container_width=True)

        with col_bp2:
            st.markdown("**2D Pattern (θ-φ)**")
            phi_range = np.linspace(-10, 10, 201)
            pattern_2d = compute_beam_pattern_2d_grid(elem_pos, weights, theta_fine[::10], phi_range)

            fig_2d = go.Figure(data=go.Heatmap(
                z=pattern_2d.T,
                x=theta_fine[::10],
                y=phi_range,
                colorscale=[[0, '#000011'], [0.3, '#1a1a6e'], [0.6, '#e94560'],
                            [0.8, '#ffa726'], [1.0, '#00e676']],
                zmin=-40, zmax=0,
                colorbar=dict(title=dict(text="dB"), thickness=12),
            ))
            fig_2d.update_layout(
                **PLOTLY_LAYOUT,
                xaxis_title="θ (°)", yaxis_title="φ (°)",
                height=480,
            )
            st.plotly_chart(fig_2d, use_container_width=True)

    else:
        # ── Wide-angle ±90° Grating Lobe Demo ──
        fig_gl = go.Figure()

        # Full beam pattern ±90°
        fig_gl.add_trace(go.Scatter(
            x=theta_wide, y=pattern_wide_db,
            mode='lines', name='|AF|² (wide)',
            line=dict(color=ACCENT, width=2),
        ))

        # ±30° Exclusion boundary lines
        fig_gl.add_vline(x=-30, line_dash="dash", line_color=TURB_ACCENT, line_width=1.5,
                         annotation_text="Exclusion −30°",
                         annotation_position="top",
                         annotation_font_color=TURB_ACCENT,
                         annotation_font_size=10)
        fig_gl.add_vline(x=30, line_dash="dash", line_color=TURB_ACCENT, line_width=1.5,
                         annotation_text="Exclusion +30°",
                         annotation_position="top",
                         annotation_font_color=TURB_ACCENT,
                         annotation_font_size=10)

        # Actual grating lobe markers at ±90° (where GL energy peaks for d = λ)
        fig_gl.add_vline(x=-89.5, line_dash="solid", line_color=DANGER, line_width=2,
                         annotation_text="GL @ −90°",
                         annotation_position="bottom left",
                         annotation_font_color=DANGER,
                         annotation_font_size=10)
        fig_gl.add_vline(x=89.5, line_dash="solid", line_color=DANGER, line_width=2,
                         annotation_text="GL @ +90°",
                         annotation_position="bottom right",
                         annotation_font_color=DANGER,
                         annotation_font_size=10)

        # Shaded exclusion zones: beyond ±30°
        fig_gl.add_vrect(x0=-90, x1=-30,
                         fillcolor="rgba(239,83,80,0.10)", line_width=0,
                         annotation_text="Exclusion Zone",
                         annotation_position="top left",
                         annotation_font_color="#ef5350",
                         annotation_font_size=10)
        fig_gl.add_vrect(x0=30, x1=90,
                         fillcolor="rgba(239,83,80,0.10)", line_width=0,
                         annotation_text="Exclusion Zone",
                         annotation_position="top right",
                         annotation_font_color="#ef5350",
                         annotation_font_size=10)

        # Safety corridor: ±arctan(50/R)
        fig_gl.add_vrect(x0=-safety_cone_deg, x1=safety_cone_deg,
                         fillcolor="rgba(0,230,118,0.12)", line_width=0)
        fig_gl.add_vline(x=-safety_cone_deg, line_dash="dashdot", line_color=ACCENT, line_width=1)
        fig_gl.add_vline(x=safety_cone_deg, line_dash="dashdot", line_color=ACCENT, line_width=1,
                         annotation_text=f"Safety Cone ±{safety_cone_deg:.3f}°",
                         annotation_position="bottom right",
                         annotation_font_color=ACCENT,
                         annotation_font_size=10)

        # -3 dB line
        fig_gl.add_hline(y=-3, line_dash="dash", line_color=WARN, line_width=1,
                         annotation_text="−3 dB", annotation_position="top right",
                         annotation_font_size=9)

        fig_gl.update_layout(
            **PLOTLY_LAYOUT,
            title=dict(text=f"Grating Lobe Map — d = λ ({LAMBDA*100:.2f} cm), D = {aperture_m:.2f} m",
                       font=dict(size=13)),
            xaxis_title="Angle from Boresight (°)",
            yaxis_title="Normalized Power (dB)",
            yaxis_range=[-60, 3],
            xaxis_range=[-92, 92],
            height=520,
            legend=dict(x=0.4, y=0.98),
        )
        st.plotly_chart(fig_gl, use_container_width=True)

        # GL summary metrics
        gl1, gl2, gl3 = st.columns(3)
        with gl1:
            st.metric("Safety Cone", f"±{safety_cone_deg:.3f}°",
                      f"arctan(50m / {R_m/1000:.0f}km)")
        with gl2:
            st.metric("GL Position", "±90° (d = λ)",
                      "Outside safety cone")
        with gl3:
            # Power at 30°
            idx_30 = np.argmin(np.abs(theta_wide - 30.0))
            power_at_30 = pattern_wide_db[idx_30]
            st.metric("Power @ ±30°", f"{power_at_30:.1f} dB",
                      "Sidelobe level")

        st.info("⚠️ **Grating Lobes (λ spacing):** With d = λ, grating lobes appear at ±90° (grazing incidence). "
                "The exclusion zones (>±30°) are the operational safety boundary. "
                "The actual grating lobe peak is at ±90°, far outside the green safety cone (±arctan(50m/R)), "
                "posing no hazard at the receiver plane.")

    # ── 3D Wavefront ──
    st.markdown("---")
    st.markdown("**3D Wavefront — Pilot → Mask → Focused Beam**")
    st.caption("Time-reversal: conjugate phase mask makes the beam retrace the pilot path.")

    stage = st.select_slider(
        "Handshake Stage",
        options=["1: Pilot Signal 350 (Rx→Tx)",
                 "2: Conjugate Phase Mask 631",
                 "3: Power Beam 300 (Tx→Rx Focus)"],
        value="1: Pilot Signal 350 (Rx→Tx)"
    )

    # Subsample elements for visualization
    vis_n = min(N_SIDE, 32)
    vis_step = max(1, N_SIDE // vis_n)
    vis_mask = np.zeros(N_ELEMENTS, dtype=bool)
    for iy in range(0, N_SIDE, vis_step):
        for ix in range(0, N_SIDE, vis_step):
            vis_mask[iy * N_SIDE + ix] = True
    vis_pos = elem_pos[vis_mask]
    vis_pilot_phase = pilot_phase[vis_mask]
    vis_weights = weights[vis_mask]

    if stage.startswith("1"):
        phase_display = np.mod(vis_pilot_phase, 2 * np.pi)
        title_3d = "Pilot Signal 350 — Phase at Tx Array Elements (640)"
        color_label = "Pilot Phase (rad)"

        fig_3d = go.Figure(data=go.Scatter3d(
            x=vis_pos[:, 0], y=vis_pos[:, 1],
            z=phase_display,
            mode='markers',
            marker=dict(
                size=4,
                color=phase_display,
                colorscale='HSV',
                colorbar=dict(title=color_label),
                opacity=0.9,
            ),
            hovertemplate="x: %{x:.3f}m<br>y: %{y:.3f}m<br>Phase: %{z:.2f} rad<extra></extra>"
        ))

    elif stage.startswith("2"):
        mask_phase = np.angle(vis_weights)
        mask_phase_display = np.mod(mask_phase, 2 * np.pi)
        mask_ampl = np.abs(vis_weights)
        title_3d = "Conjugate Phase Mask 631 — Applied to Array 630"
        color_label = "Mask Phase (rad)"

        fig_3d = go.Figure(data=go.Scatter3d(
            x=vis_pos[:, 0], y=vis_pos[:, 1],
            z=mask_phase_display,
            mode='markers',
            marker=dict(
                size=4 + 4 * mask_ampl,
                color=mask_phase_display,
                colorscale='HSV',
                colorbar=dict(title=color_label),
                opacity=0.9,
            ),
            hovertemplate="x: %{x:.3f}m<br>y: %{y:.3f}m<br>Mask Phase: %{z:.2f} rad<extra></extra>"
        ))

    else:
        n_grid = 80
        x_range = np.linspace(-200, 200, n_grid)
        y_range = np.linspace(-200, 200, n_grid)
        X, Y = np.meshgrid(x_range, y_range)

        theta_x = np.arctan2(X, R_m)
        theta_y = np.arctan2(Y, R_m)
        theta_total = np.sqrt(theta_x**2 + theta_y**2)
        theta_deg_grid = np.rad2deg(theta_total)

        power_grid = np.zeros_like(X)
        for i in range(n_grid):
            pdb = compute_beam_pattern_2d(elem_pos, weights, theta_deg_grid[i, :])
            power_grid[i, :] = 10 ** (pdb / 10)

        title_3d = "Power Beam 300 — Focused at Receiver Node 400"
        color_label = "Relative Power"

        fig_3d = go.Figure(data=go.Surface(
            x=X, y=Y, z=power_grid,
            colorscale=[[0, '#000011'], [0.01, '#1a1a6e'], [0.1, '#e94560'],
                        [0.5, '#ffa726'], [1.0, '#00e676']],
            colorbar=dict(title=color_label),
            hovertemplate="x: %{x:.0f}m<br>y: %{y:.0f}m<br>Power: %{z:.4f}<extra></extra>"
        ))

    fig_3d.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(text=title_3d, font=dict(size=13)),
        height=560,
        margin=dict(l=10, r=10, t=50, b=10),
        scene=dict(
            xaxis_title="x (m)" if not stage.startswith("3") else "x offset (m)",
            yaxis_title="y (m)" if not stage.startswith("3") else "y offset (m)",
            zaxis_title=color_label if not stage.startswith("3") else "Relative Power",
            bgcolor="rgba(5,5,15,0.9)",
        ),
    )
    st.plotly_chart(fig_3d, use_container_width=True)


# ═══════════════════ TAB 2: SAFETY ════════════════════════════════
with tab2:
    st.markdown('<p class="section-header">Power Density · FCC/MetaGrid Compliance · Interlock</p>',
                unsafe_allow_html=True)

    # ── Power Density Map ──
    st.markdown(f"**Safety Corridor 500 — Power Density at Receiver Plane** &nbsp; "
                f"(Range: {R_km:.1f} km, Tx: {P_tx_kw:.0f} kW)")

    fig_pd = make_subplots(
        rows=2, cols=1, row_heights=[0.7, 0.3],
        subplot_titles=["Power Density vs. Lateral Offset", "Compliance Status"],
        vertical_spacing=0.12
    )

    fig_pd.add_trace(go.Scatter(
        x=y_offsets, y=S_profile,
        mode='lines', name='S(y)',
        line=dict(color=ACCENT, width=2),
    ), row=1, col=1)

    fig_pd.add_hline(y=FCC_MPE, line_dash="dash", line_color=DANGER,
                     annotation_text=f"FCC MPE {FCC_MPE} mW/cm² (47 CFR §1.1310)", row=1, col=1)
    fig_pd.add_hline(y=SAFETY_MARGIN, line_dash="dot", line_color=WARN,
                     annotation_text=f"MetaGrid Target {SAFETY_MARGIN} mW/cm² (10× below FCC)", row=1, col=1)

    compliance = np.where(S_profile < SAFETY_MARGIN, 0,
                 np.where(S_profile < FCC_MPE, 1, 2))
    fig_pd.add_trace(go.Heatmap(
        z=[compliance], x=y_offsets, y=["Status"],
        colorscale=[[0, ACCENT], [0.5, WARN], [1.0, DANGER]],
        showscale=False, zmin=0, zmax=2,
    ), row=2, col=1)

    fig_pd.update_layout(
        **PLOTLY_LAYOUT,
        height=550,
        showlegend=False,
    )
    fig_pd.update_yaxes(type="log", row=1, col=1, title_text="Power Density (mW/cm²)")
    fig_pd.update_xaxes(title_text="Lateral Offset (m)", row=1, col=1)
    fig_pd.update_xaxes(title_text="Lateral Offset (m)", row=2, col=1)

    st.plotly_chart(fig_pd, use_container_width=True)

    if safety_ok:
        st.markdown(
            f'<span class="badge-pass">✓ COMPLIANT</span> &nbsp; '
            f'Max sidelobe: {max_sidelobe_density:.6f} mW/cm² '
            f'(MetaGrid limit: {SAFETY_MARGIN} mW/cm², 10× below FCC)',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            f'<span class="badge-fail">✗ VIOLATION</span> &nbsp; '
            f'Max sidelobe: {max_sidelobe_density:.6f} mW/cm² '
            f'exceeds MetaGrid limit {SAFETY_MARGIN} mW/cm² (10× below FCC)',
            unsafe_allow_html=True
        )

    # ── Interlock Timeline ──
    st.markdown("---")
    st.markdown("**Layer 1 Interlock (910) — Pilot-Loss-to-RF-Off Chain**")
    st.caption("Handshake: Pilot 350 → Mask 631 → Beam 300 &nbsp;·&nbsp; Interlock: <5 ms from pilot loss to GaN PA bias cut (RF = 0 W)")

    handshake_events = [
        (0.0, latency_pilot_ms / 2, "Rx 400: Emit Pilot 350", ACCENT),
        (latency_pilot_ms / 2, latency_pilot_ms / 2 + 0.5, "640: Pilot Rx Capture", ACCENT2),
        (latency_pilot_ms / 2 + 0.5, latency_pilot_ms / 2 + 3.0, "635: Compute Mask 631", WARN),
        (latency_pilot_ms / 2 + 3.0, latency_pilot_ms / 2 + 5.0, "630: Array Settling", HJ_ACCENT),
        (latency_pilot_ms / 2 + 5.0, total_handshake_ms, "300: Power Beam Active", ACCENT),
    ]

    fig_tl = go.Figure()

    for i, (t_start, t_end, label, color) in enumerate(handshake_events):
        fig_tl.add_trace(go.Bar(
            x=[t_end - t_start], y=[label],
            orientation='h', base=t_start,
            marker_color=color,
            text=f"{t_end - t_start:.2f} ms",
            textposition='inside',
            textfont=dict(color='white', size=11),
            showlegend=False,
            hovertemplate=f"{label}<br>Start: {t_start:.2f} ms<br>End: {t_end:.2f} ms<extra></extra>"
        ))

    fig_tl.add_vline(x=50.0, line_dash="dash", line_color=DANGER,
                     annotation_text="PILOT LOSS", annotation_position="top")

    for t, evt in interlock_events:
        fig_tl.add_trace(go.Scatter(
            x=[t], y=["910: INTERLOCK"],
            mode='markers+text',
            marker=dict(size=12, color=DANGER, symbol='diamond'),
            text=[evt],
            textposition='top center',
            textfont=dict(size=9, color='#ff8888'),
            showlegend=False,
            hovertemplate=f"t={t:.3f} ms: {evt}<extra></extra>"
        ))

    fig_tl.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Time (ms)",
        height=380,
        margin=dict(l=200, r=20, t=30, b=60),
        barmode='overlay',
        yaxis=dict(autorange="reversed"),
    )
    st.plotly_chart(fig_tl, use_container_width=True)

    # Interlock detail
    st.markdown("**Interlock Chain (Pilot Loss → RF Off)**")
    col_il1, col_il2 = st.columns(2)
    with col_il1:
        for t, evt in interlock_events[:3]:
            st.markdown(f"**t = {t:.3f} ms** — {evt}")
    with col_il2:
        for t, evt in interlock_events[3:]:
            st.markdown(f"**t = {t:.3f} ms** — {evt}")

    total_interlock = interlock_events[-1][0] - interlock_events[0][0]
    if total_interlock < 5.0:
        st.markdown(f'<span class="badge-pass">✓ {total_interlock:.3f} ms</span> &nbsp; (spec: <5 ms)',
                    unsafe_allow_html=True)
    else:
        st.markdown(f'<span class="badge-fail">✗ {total_interlock:.3f} ms</span> &nbsp; (spec: <5 ms)',
                    unsafe_allow_html=True)


# ═══════════════════ TAB 3: HJ REACHABILITY ═══════════════════════
with tab3:
    st.markdown('<p class="section-header">Backward Reachable Tube · Safety Verification</p>',
                unsafe_allow_html=True)

    st.markdown("""
    <div class="hj-callout">
        <h4>HJ Reachability Stub — Stage B Safety Tube (Cn²-Responsive)</h4>
        <p style="color:#b0bec5; margin-bottom:8px;">
            <em>Integration point: Dr. Christian Claudel, UT Austin</em>
        </p>
        <p style="color:#90a4ae; font-size:0.88rem;">
            The Backward Reachable Tube (BRT) models the spatial envelope within which beam power density
            <em>could</em> exceed FCC MPE limits under worst-case disturbances.<br>
            <strong>v2.9:</strong> σ_pointing derived from phase-noise & pilot-SNR sliders.
            Cn² beam wander (meters, σ_rad = σ_m/L) feeds into BRT via RSS.
            D = (N-1)×λ ≈ 3.79 m (λ-spaced array, patent aperture match).
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── BRT Visualization ──
    fig_brt = go.Figure()

    beam_half_angle = np.deg2rad(hpbw / 2)
    z_axis = np.linspace(0, R_m, 200)
    beam_width = z_axis * np.tan(beam_half_angle)

    # Beam corridor
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=beam_width,
        mode='lines', name=f'Beam Edge (HPBW={hpbw:.2f}°)',
        line=dict(color=ACCENT, width=2),
    ))
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=-beam_width,
        mode='lines', showlegend=False,
        line=dict(color=ACCENT, width=2),
    ))

    # BRT envelope (now Cn²-responsive)
    brt_width = beam_width + z_axis * np.tan(3.0 * sigma_total_rad)
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=brt_width,
        mode='lines', name=f'BRT Envelope (3σ={np.rad2deg(3*sigma_total_rad):.3f}°)',
        line=dict(color=HJ_ACCENT, width=2, dash='dash'),
    ))
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=-brt_width,
        mode='lines', showlegend=False,
        line=dict(color=HJ_ACCENT, width=2, dash='dash'),
    ))

    # Cn² wander contribution (if significant)
    if sigma_BW_m > 1e-6:
        turb_width = z_axis * np.tan(3.0 * sigma_BW_rad)
        fig_brt.add_trace(go.Scatter(
            x=z_axis / 1000, y=turb_width,
            mode='lines', name=f'Cn² Wander (3σ={3*sigma_BW_m*100:.1f} cm)',
            line=dict(color=TURB_ACCENT, width=1.5, dash='dot'),
        ))
        fig_brt.add_trace(go.Scatter(
            x=z_axis / 1000, y=-turb_width,
            mode='lines', showlegend=False,
            line=dict(color=TURB_ACCENT, width=1.5, dash='dot'),
        ))

    # MPE boundary (using correct aperture gain)
    S_limit_wm2 = SAFETY_MARGIN / 0.1
    r_mpe = np.sqrt(P_tx_kw * 1000 * G_tx_linear / (4 * np.pi * S_limit_wm2))
    mpe_width = np.full_like(z_axis, r_mpe)
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=mpe_width,
        mode='lines', name=f'MetaGrid Limit ({SAFETY_MARGIN} mW/cm²)',
        line=dict(color=WARN, width=1, dash='dot'),
    ))
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=-mpe_width,
        mode='lines', showlegend=False,
        line=dict(color=WARN, width=1, dash='dot'),
    ))

    # Safety Corridor 500
    corridor_half = 50
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=np.full_like(z_axis, corridor_half),
        mode='lines', name='Safety Corridor 500 (±50m)',
        line=dict(color='#ffffff', width=1, dash='dashdot'),
    ))
    fig_brt.add_trace(go.Scatter(
        x=z_axis / 1000, y=np.full_like(z_axis, -corridor_half),
        mode='lines', showlegend=False,
        line=dict(color='#ffffff', width=1, dash='dashdot'),
    ))

    # Markers
    fig_brt.add_trace(go.Scatter(
        x=[R_km], y=[0],
        mode='markers+text',
        marker=dict(size=14, color=ACCENT2, symbol='square'),
        text=["Rx 400"], textposition="top center",
        textfont=dict(color=ACCENT2, size=11),
        showlegend=False,
    ))
    fig_brt.add_trace(go.Scatter(
        x=[0], y=[0],
        mode='markers+text',
        marker=dict(size=14, color=ACCENT, symbol='triangle-up'),
        text=["Tx 630"], textposition="top center",
        textfont=dict(color=ACCENT, size=11),
        showlegend=False,
    ))

    fig_brt.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Range (km)",
        yaxis_title="Lateral Offset (m)",
        height=500,
        legend=dict(x=0.02, y=0.98),
        yaxis_range=[-max(r_mpe * 1.2, 200), max(r_mpe * 1.2, 200)],
    )
    st.plotly_chart(fig_brt, use_container_width=True)

    # BRT Metrics
    bc1, bc2, bc3, bc4 = st.columns(4)
    with bc1:
        st.metric("BRT Half-Width @ Rx", f"{brt_half_w:.1f} m")
    with bc2:
        st.metric("Safety Probability", f"{brt_safety_prob*100:.4f}%")
    with bc3:
        st.metric("σ_pointing", f"{np.rad2deg(sigma_pointing_rad)*60:.2f} arcmin")
    with bc4:
        st.metric("σ_total (point+turb)", f"{np.rad2deg(sigma_total_rad)*60:.2f} arcmin")

    # Pointing error breakdown
    st.markdown("---")
    st.markdown("**Pointing Error Budget**")
    pe1, pe2, pe3 = st.columns(3)
    with pe1:
        st.markdown(f"Phase noise contribution: **{np.rad2deg(sigma_pointing_rad)*3600:.2f} arcsec**")
        st.caption(f"σ_pn = {phase_noise_rms:.1f}° × √(10^(-{pilot_snr:.0f}/10))")
    with pe2:
        st.markdown(f"Cn² beam wander: **{sigma_BW_m*100:.2f} cm** ({sigma_BW_rad*1e6:.2f} μrad)")
        st.caption(f"Cn² = {Cn2:.2e}, L = {R_km:.1f} km, σ_m/L = σ_rad")
    with pe3:
        st.markdown(f"Combined (RSS): **{np.rad2deg(sigma_total_rad)*3600:.2f} arcsec**")
        st.caption(f"σ_total = √(σ_pn² + σ_BW²)")

    # Stage C callout
    st.markdown("""
    <div class="hj-callout" style="margin-top:1rem;">
        <h4>Stage C — Claudel HJ-PDE Integration</h4>
        <p style="color:#90a4ae; font-size:0.88rem;">
            Replace geometric tube with full HJ-PDE solution:<br>
            <code style="color:#e94560;">∂V/∂t + min(0, H(s, ∇V)) = 0</code><br>
            <code style="color:#e94560;">H(s, p) = min_u max_d &nbsp; p · f(s, u, d)</code>
        </p>
        <p style="color:#78909c; font-size:0.82rem;">
            Where <code>f(s, u, d)</code> captures beam-pointing dynamics under atmospheric C<sub>n</sub>² turbulence,
            <code>u</code> = phased-array correction control,
            <code>d</code> = adversarial wind/scintillation disturbance.
            <br><br>
            <strong>Claudel's Lax-Hopf framework</strong> applies directly: the power routing problem
            is a conservation-law network problem analogous to his traffic flow optimization work.
        </p>
    </div>
    """, unsafe_allow_html=True)


# ═══════════════════ TAB 4: METRICS & EXPORT ══════════════════════
with tab4:
    st.markdown('<p class="section-header">Full Metrics · PDF Export</p>',
                unsafe_allow_html=True)

    metrics_data = {
        "Parameter": [
            "Operating Frequency",
            "Wavelength (λ)",
            "Wavenumber (k)",
            "Array Elements",
            "Aperture Size",
            "Element Spacing (λ)",
            "HPBW (Measured)",
            "HPBW (Theoretical)",
            "First Null BW",
            "Path Length",
            "Tx Power (RF)",
            "Array Gain (aperture-eff)",
            "Friis Link Efficiency",
            "E2E DC-to-DC Efficiency",
            "Handshake Latency",
            "  — Propagation (2-way)",
            "  — DSP Processing",
            "  — Array Settling",
            "Interlock (Pilot-Loss → RF-Off)",
            "Peak Power Density @ Rx",
            "Max Sidelobe Density",
            "FCC MPE (47 CFR §1.1310)",
            "MetaGrid Limit (10× below FCC)",
            "Safety Corridor Status",
            "BRT Half-Width @ Rx",
            "BRT Safety Probability",
            "σ_pointing (phase noise)",
            "σ_BW (Cn² wander)",
            "σ_total (combined)",
            "Cn² Structure Param",
            "Rytov Index (σ²_R)",
            "Fried Parameter (r₀)",
            "Wind Speed",
            "Phase Noise (RMS)",
            "Pilot SNR",
            "HJ Stub Status",
        ],
        "Value": [
            f"{FREQ/1e9:.2f} GHz",
            f"{LAMBDA*100:.2f} cm ({LAMBDA:.4f} m)",
            f"{K:.2f} rad/m",
            f"{N_ELEMENTS:,} ({N_SIDE}×{N_SIDE})",
            f"{aperture_m:.2f} m ((N-1)×λ)",
            f"{LAMBDA*100:.2f} cm",
            f"{hpbw:.3f}°",
            f"{theoretical_hpbw:.3f}°",
            f"{fnbw:.3f}°",
            f"{R_km:.1f} km ({R_m:,.0f} m)",
            f"{P_tx_kw:.0f} kW",
            f"{G_tx_dbi:.1f} dBi ({G_tx_linear:,.0f}× | η_ap={ETA_AP*100:.0f}%){'  ⚠ >22% audit' if link_eff_flag else ''}",
            f"{link_efficiency*100:.4f}%",
            f"{e2e_efficiency*100:.6f}%",
            f"{total_handshake_ms:.2f} ms",
            f"{latency_pilot_ms:.3f} ms",
            f"{latency_dsp_ms:.1f} ms",
            f"{latency_settling_ms:.1f} ms",
            f"<5 ms (spec: {interlock_events[-1][0]-interlock_events[0][0]:.3f} ms)",
            f"{peak_density_mw_cm2:.4f} mW/cm²",
            f"{max_sidelobe_density:.6f} mW/cm²",
            f"{FCC_MPE} mW/cm² (47 CFR §1.1310)",
            f"<{SAFETY_MARGIN} mW/cm² (self-imposed, 10× below FCC)",
            "PASS ✓" if safety_ok else "FAIL ✗",
            f"±{brt_half_w:.1f} m",
            f"{brt_safety_prob*100:.4f}%",
            f"{np.rad2deg(sigma_pointing_rad)*3600:.2f} arcsec",
            f"{sigma_BW_m*100:.2f} cm ({sigma_BW_rad*1e6:.2f} μrad)",
            f"{np.rad2deg(sigma_total_rad)*3600:.2f} arcsec",
            f"{Cn2:.2e} m⁻²ᐟ³",
            f"{rytov_index:.4f} ({'Weak' if rytov_index < 0.3 else 'Moderate' if rytov_index < 1.0 else 'Strong'})",
            f"{fried_r0:.3f} m {'(< D: turb-limited)' if fried_r0 < aperture_m else '(> D: diffraction-limited)'}",
            f"{wind_speed:.1f} m/s",
            f"{phase_noise_rms:.1f}° RMS",
            f"{pilot_snr:.1f} dB",
            "Stage B — v2.9 Cn²-Responsive BRT (Claudel HJ-PDE: Stage C)",
        ],
        "Patent Ref": [
            "Spec [0009]",
            "f = 2.45 GHz → λ = c/f",
            "k = 2π/λ",
            "Fig 4: Array 630",
            "32×32 × λ (λ spacing)",
            "λ spacing (grating lobes at ±90°)",
            "Measured from AF",
            "0.886 λ/D",
            "First null from AF pattern",
            "Spec: 8-12 km primary",
            "Fig 3: RF Gen 610",
            "G = η_ap × 4πD²/λ²",
            "Friis equation",
            "WP §2.1.2: 18-22%",
            "—",
            "2R/c",
            "Fig 4: Processor 635",
            "Fig 4: Array 630",
            "Fig 5: Layer 1 (910)",
            "S = PG/(4πR²)",
            "Outside ±50m corridor",
            "47 CFR §1.1310, Table 1(B)",
            "WP §2.3.3 (self-imposed)",
            "Fig 2: Corridor 500",
            "HJ BRT stub",
            "Gaussian model",
            "σ_pn × √(10^{-SNR/10})",
            "σ_BW_m = sqrt(...), σ_rad = σ_m/L",
            "RSS(σ_pn, σ_BW)",
            "Sidebar input",
            "1.23 Cn² k^{7/6} L^{11/6}",
            "r₀ = (0.423 k² Cn² L)^{-3/5}",
            "Sidebar input",
            "Sidebar input",
            "Sidebar input",
            "Claudel Stage B/C",
        ]
    }

    st.dataframe(metrics_data, use_container_width=True, height=700)

    # ── PDF Export ──
    st.markdown("---")
    st.markdown("**Export Report**")

    sim_params = {
        "Array": f"{N_SIDE}×{N_SIDE} ({N_ELEMENTS:,} elements)",
        "Aperture": f"{aperture_m:.2f} m",
        "Path Length": f"{R_km:.1f} km",
        "Tx Power": f"{P_tx_kw:.0f} kW",
        "Phase Noise": f"{phase_noise_rms:.1f}° RMS",
        "Pilot SNR": f"{pilot_snr:.1f} dB",
        "Cn²": f"{Cn2:.2e} m⁻²ᐟ³",
        "Wind Speed": f"{wind_speed:.1f} m/s",
        "Random Seed": str(seed_val),
    }

    try:
        pdf_buf = generate_pdf_report(metrics_data, sim_params)
        if pdf_buf:
            st.download_button(
                label="📄  Download PDF Report",
                data=pdf_buf,
                file_name=f"metagrid_fig4_report_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
            st.caption("PDF includes simulation parameters and all computed metrics. "
                       "Install kaleido (`pip install kaleido`) to add embedded plot images.")
        else:
            st.warning("reportlab not available — install with `pip install reportlab`")
    except Exception as e:
        st.warning(f"PDF generation failed: {e}")


# ═══════════════════ TAB 5: TURBULENCE ════════════════════════════
with tab5:
    st.markdown('<p class="section-header">Cn² Atmospheric Turbulence · Beam Wander · Scintillation</p>',
                unsafe_allow_html=True)

    st.markdown("""
    <div class="turb-callout">
        <h4>Atmospheric Turbulence Model — v2.9</h4>
        <p style="color:#b0bec5; margin-bottom:8px;">
            Cn² structure parameter drives beam wander (pointing jitter) and Rytov scintillation.
        </p>
        <p style="color:#90a4ae; font-size:0.88rem;">
            <strong>Beam Wander:</strong> σ_BW [m] = √(1.83 × Cn² × λ<sup>-1/3</sup> × L³ × W₀<sup>-1/3</sup>)&emsp;→&emsp;σ_rad = σ_m / L<br>
            <strong>Rytov Index:</strong> σ²_R = 1.23 × Cn² × k<sup>7/6</sup> × L<sup>11/6</sup><br>
            <strong>Fried Parameter:</strong> r₀ = (0.423 × k² × Cn² × L)<sup>-3/5</sup><br>
            σ_rad feeds into BRT as pointing_error_sigma (RSS with phase-noise σ_pointing).
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Turbulence metrics ──
    tc1, tc2, tc3, tc4 = st.columns(4)
    with tc1:
        st.metric("Beam Wander σ_BW", f"{sigma_BW_m*100:.2f} cm",
                  f"{sigma_BW_rad*1e6:.2f} μrad")
    with tc2:
        rytov_label = "Weak" if rytov_index < 0.3 else "Moderate" if rytov_index < 1.0 else "Strong"
        st.metric("Rytov σ²_R", f"{rytov_index:.4f}", rytov_label)
    with tc3:
        r0_label = "Turb-limited" if fried_r0 < aperture_m else "Diffraction-limited"
        st.metric("Fried r₀", f"{fried_r0:.2f} m", r0_label)
    with tc4:
        # Greenwood frequency — temporal coherence
        f_G = 0.102 * (wind_speed / fried_r0) if fried_r0 > 0 else 0
        st.metric("Greenwood f_G", f"{f_G:.1f} Hz",
                  f"v_wind = {wind_speed:.1f} m/s")

    st.markdown("---")

    # ── Monte Carlo Wander Rays ──
    st.markdown("**Monte Carlo Beam Wander — 100 Rays at Receiver Plane**")
    st.caption(f"Each dot = one realization of beam centroid position under Cn² = {Cn2:.2e}")

    fig_mc = go.Figure()

    # Wander scatter
    fig_mc.add_trace(go.Scatter(
        x=wander_x, y=wander_y,
        mode='markers',
        marker=dict(size=5, color=TURB_ACCENT, opacity=0.6),
        name='Beam centroid (MC)',
        hovertemplate="Δx: %{x:.2f}m<br>Δy: %{y:.2f}m<extra></extra>"
    ))

    # Beam footprint (HPBW radius)
    beam_radius_at_rx = R_m * np.tan(np.deg2rad(hpbw / 2))
    theta_circle = np.linspace(0, 2 * np.pi, 100)
    fig_mc.add_trace(go.Scatter(
        x=beam_radius_at_rx * np.cos(theta_circle),
        y=beam_radius_at_rx * np.sin(theta_circle),
        mode='lines', name=f'Beam HPBW (r={beam_radius_at_rx:.1f}m)',
        line=dict(color=ACCENT, width=2),
    ))

    # 3σ wander circle
    wander_3sigma_r = R_m * np.tan(3 * sigma_BW_rad) if sigma_BW_rad > 0 else 0
    if wander_3sigma_r > 0.1:
        fig_mc.add_trace(go.Scatter(
            x=wander_3sigma_r * np.cos(theta_circle),
            y=wander_3sigma_r * np.sin(theta_circle),
            mode='lines', name=f'3σ Wander (r={wander_3sigma_r:.1f}m)',
            line=dict(color=HJ_ACCENT, width=2, dash='dash'),
        ))

    # Safety corridor
    fig_mc.add_trace(go.Scatter(
        x=50 * np.cos(theta_circle),
        y=50 * np.sin(theta_circle),
        mode='lines', name='Safety Corridor (50m)',
        line=dict(color='#ffffff', width=1, dash='dashdot'),
    ))

    # Rx target
    fig_mc.add_trace(go.Scatter(
        x=[0], y=[0],
        mode='markers',
        marker=dict(size=12, color=ACCENT2, symbol='cross'),
        name='Rx 400 (target)',
    ))

    max_range = max(wander_3sigma_r * 1.5, beam_radius_at_rx * 3, 60)
    fig_mc.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Lateral X offset (m)",
        yaxis_title="Lateral Y offset (m)",
        height=550,
        xaxis=dict(scaleanchor="y", scaleratio=1, range=[-max_range, max_range]),
        yaxis=dict(range=[-max_range, max_range]),
        legend=dict(x=0.02, y=0.98),
    )
    st.plotly_chart(fig_mc, use_container_width=True)

    # ── BRT Envelope Animation (slider-based) ──
    st.markdown("---")
    st.markdown("**BRT Envelope vs. Cn² — Interactive Sweep**")
    st.caption("Drag the slider to see how increasing turbulence expands the safety tube.")

    cn2_sweep_exp = st.slider(
        "Sweep Cn² (10^x)", -16.0, -12.0, Cn2_exp, 0.5,
        key="cn2_sweep"
    )
    cn2_sweep = 10.0 ** cn2_sweep_exp

    # Recompute for sweep value
    sigma_sweep_rad, sigma_sweep_m = compute_beam_wander_sigma(cn2_sweep, R_m, aperture_m)
    sigma_sweep_total = np.sqrt(sigma_pointing_rad ** 2 + sigma_sweep_rad ** 2)
    rytov_sweep = compute_rytov_index(cn2_sweep, R_m)

    fig_brt_sweep = go.Figure()

    # Beam edge
    fig_brt_sweep.add_trace(go.Scatter(
        x=z_axis / 1000, y=beam_width,
        mode='lines', name='Beam Edge',
        line=dict(color=ACCENT, width=2),
    ))
    fig_brt_sweep.add_trace(go.Scatter(
        x=z_axis / 1000, y=-beam_width,
        mode='lines', showlegend=False,
        line=dict(color=ACCENT, width=2),
    ))

    # BRT at sweep Cn²
    brt_sweep_width = beam_width + z_axis * np.tan(3.0 * sigma_sweep_total)
    fig_brt_sweep.add_trace(go.Scatter(
        x=z_axis / 1000, y=brt_sweep_width,
        mode='lines', name=f'BRT (Cn²=1e{cn2_sweep_exp:.0f}, σ²_R={rytov_sweep:.3f})',
        line=dict(color=HJ_ACCENT, width=2, dash='dash'),
        fill='tonexty',
        fillcolor='rgba(233,69,96,0.08)',
    ))
    fig_brt_sweep.add_trace(go.Scatter(
        x=z_axis / 1000, y=-brt_sweep_width,
        mode='lines', showlegend=False,
        line=dict(color=HJ_ACCENT, width=2, dash='dash'),
    ))

    # Safety corridor
    fig_brt_sweep.add_trace(go.Scatter(
        x=z_axis / 1000, y=np.full_like(z_axis, 50),
        mode='lines', name='Corridor ±50m',
        line=dict(color='#ffffff', width=1, dash='dashdot'),
    ))
    fig_brt_sweep.add_trace(go.Scatter(
        x=z_axis / 1000, y=np.full_like(z_axis, -50),
        mode='lines', showlegend=False,
        line=dict(color='#ffffff', width=1, dash='dashdot'),
    ))

    max_brt_y = max(float(np.max(brt_sweep_width)) * 1.2, 80)
    fig_brt_sweep.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Range (km)",
        yaxis_title="Lateral (m)",
        height=420,
        yaxis_range=[-max_brt_y, max_brt_y],
        legend=dict(x=0.02, y=0.98),
    )
    st.plotly_chart(fig_brt_sweep, use_container_width=True)

    # Sweep metrics
    sw1, sw2, sw3 = st.columns(3)
    with sw1:
        st.metric("σ_BW (sweep)", f"{sigma_sweep_m*100:.2f} cm")
    with sw2:
        st.metric("BRT width @ Rx", f"±{float(brt_sweep_width[-1]):.1f} m")
    with sw3:
        sweep_safety = norm.cdf(beam_half_angle / sigma_sweep_total) - \
                       norm.cdf(-beam_half_angle / sigma_sweep_total) if sigma_sweep_total > 1e-12 else 0.999999
        st.metric("Safety Prob", f"{min(sweep_safety, 0.999999)*100:.4f}%")


# ═══════════════════════════════════════════════════════════════════
# FOOTER
# ═══════════════════════════════════════════════════════════════════
st.markdown("""
<div class="mg-footer">
    <strong>MetaGrid Energy Corp</strong> — Hierarchical Wireless Power Transmission<br>
    Patent: "…with Metamaterial Safety Corridors and Adaptive Orchestration"<br>
    Fig 4: Retro-Directive Holographic Handshake &nbsp;·&nbsp; 2.45 GHz ISM &nbsp;·&nbsp; v2.9 (WP v2.0 Aligned)<br>
    <em>HJ Reachability Stub: Stage B — Cn²-Responsive BRT — Integration point for Dr. C. Claudel (UT Austin)</em><br><br>
    Connor James Altizer, Founder &nbsp;·&nbsp; © 2026 MetaGrid Energy Corp
</div>
""", unsafe_allow_html=True)
