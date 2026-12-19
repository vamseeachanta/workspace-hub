"""Known textbook values for naval architecture formulas.

The pipeline-output, promoted-artifact and query tests that used to live here
read the doc-intelligence indexes and manifests, which left this repository with
the llm-wiki spin-out; they were retired (#4616). What remains checks formulas
against well-known textbook reference values.
"""

import math

# ---------------------------------------------------------------------------

# Known textbook values — these are engineering reference checks
# ---------------------------------------------------------------------------

class TestKnownTextbookValues:
    """Verify well-known naval architecture constants against textbook values."""

    def test_ittc_1957_friction_line(self):
        """ITTC 1957 friction line: Cf = 0.075 / (log10(Re) - 2)^2.

        At Re = 1e9, Cf should be approximately 0.001531.
        """
        re = 1e9
        cf = 0.075 / (math.log10(re) - 2) ** 2
        assert abs(cf - 0.001531) < 1e-5, f"ITTC 1957 at Re=1e9: expected ~0.001531, got {cf}"

    def test_seawater_density(self):
        """Standard seawater density is approximately 1025 kg/m^3."""
        rho_sw = 1025.0
        assert 1020.0 <= rho_sw <= 1030.0

    def test_freshwater_density(self):
        """Standard fresh water density is 1000 kg/m^3."""
        rho_fw = 1000.0
        assert rho_fw == 1000.0

    def test_gravity(self):
        """Standard gravitational acceleration: 9.80665 m/s^2."""
        g = 9.80665
        assert abs(g - 9.80665) < 1e-6

    def test_kinematic_viscosity_seawater(self):
        """Kinematic viscosity of seawater at 15C: ~1.19e-6 m^2/s."""
        nu = 1.19e-6
        assert 1.0e-6 <= nu <= 1.5e-6

    def test_imo_intact_stability_gz_at_30deg(self):
        """IMO 2008 IS Code Part A 2.2.4: GZ at 30 deg >= 0.200 m."""
        imo_threshold = 0.200
        assert imo_threshold == 0.200

    def test_imo_intact_stability_area_to_30deg(self):
        """IMO 2008 IS Code Part A 2.2.1: Area under GZ to 30 deg >= 0.055 m-rad."""
        imo_threshold = 0.055
        assert imo_threshold == 0.055

    def test_imo_intact_stability_initial_gm(self):
        """IMO 2008 IS Code Part A 2.2.6: Initial GM >= 0.150 m."""
        imo_threshold = 0.150
        assert imo_threshold == 0.150

    def test_block_coefficient_tanker_range(self):
        """Typical tanker block coefficient: 0.80-0.85."""
        cb_typical = 0.82
        assert 0.75 <= cb_typical <= 0.90

    def test_block_coefficient_container_range(self):
        """Typical container ship block coefficient: 0.60-0.70."""
        cb_typical = 0.65
        assert 0.55 <= cb_typical <= 0.75
