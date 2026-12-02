from __future__ import annotations

import sys
import unittest
from pathlib import Path

# Permite rodar com `python3 -m unittest` sem precisar instalar o pacote em venv.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.modules.admin.service import validate_approval_decision
from app.modules.briefing_matching.service import (
    BriefingInput,
    VendorCandidate,
    rank_vendors,
    score_vendor,
)
from app.modules.catalog.service import validate_photo_upload
from app.modules.identity.service import is_allowed_public_role


class TestMatchingEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.briefing = BriefingInput(
            city="Indaiatuba",
            state="SP",
            guest_count=150,
            category_slug="audiovisual",
            category_budget_cents=2_500_000,  # R$ 25.000,00
            priorities=("telao-led", "som-corporativo"),
        )

    def test_perfect_match_scores_100_with_clear_reasons(self) -> None:
        vendor = VendorCandidate(
            vendor_id=1,
            company_name="AV Campinas Pro",
            approval_status="approved",
            city="Campinas",
            state="SP",
            service_cities=("Indaiatuba", "Valinhos"),
            category_slugs=("audiovisual",),
            min_guests=50,
            max_guests=300,
            price_min_cents=1_500_000,
            price_max_cents=2_400_000,
            tags=("telao-led", "som-corporativo", "streaming"),
        )
        result = score_vendor(self.briefing, vendor)
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.score, 100)
        self.assertEqual(result.mismatch_warnings, ())
        self.assertTrue(any("Indaiatuba/SP" in r for r in result.match_reasons))

    def test_pending_and_rejected_vendors_never_appear_in_ranking(self) -> None:
        pending = VendorCandidate(
            vendor_id=2,
            company_name="Novo AV",
            approval_status="pending",
            city="Indaiatuba",
            state="SP",
            service_cities=(),
            category_slugs=("audiovisual",),
            min_guests=20,
            max_guests=200,
            price_min_cents=1_000_000,
            price_max_cents=2_000_000,
        )
        rejected = VendorCandidate(
            vendor_id=3,
            company_name="Reprovado AV",
            approval_status="rejected",
            city="Indaiatuba",
            state="SP",
            service_cities=(),
            category_slugs=("audiovisual",),
            min_guests=20,
            max_guests=200,
            price_min_cents=1_000_000,
            price_max_cents=2_000_000,
        )
        self.assertEqual(rank_vendors(self.briefing, [pending, rejected]), [])

    def test_quote_only_vendor_gets_neutral_budget_score_and_warning(self) -> None:
        vendor = VendorCandidate(
            vendor_id=4,
            company_name="LED Indaiatuba",
            approval_status="approved",
            city="Indaiatuba",
            state="SP",
            service_cities=(),
            category_slugs=("audiovisual",),
            min_guests=50,
            max_guests=250,
            price_min_cents=None,
            price_max_cents=None,
            is_quote_only=True,
            tags=("telao-led", "som-corporativo"),
        )
        result = score_vendor(self.briefing, vendor)
        assert result is not None
        self.assertEqual(result.score, 90)
        self.assertTrue(any("sob consulta" in w for w in result.mismatch_warnings))

    def test_ranking_orders_best_fit_first_and_flags_mismatches(self) -> None:
        far_and_expensive = VendorCandidate(
            vendor_id=10,
            company_name="Mega Show RJ",
            approval_status="approved",
            city="Rio de Janeiro",
            state="RJ",
            service_cities=(),
            category_slugs=("audiovisual",),
            min_guests=500,
            max_guests=5000,
            price_min_cents=8_000_000,
            price_max_cents=12_000_000,
            tags=("telao-led",),
        )
        local_good = VendorCandidate(
            vendor_id=11,
            company_name="Indaiá Som & Luz",
            approval_status="approved",
            city="Indaiatuba",
            state="SP",
            service_cities=(),
            category_slugs=("audiovisual",),
            min_guests=50,
            max_guests=200,
            price_min_cents=1_800_000,
            price_max_cents=2_200_000,
            tags=("telao-led",),
        )
        ranked = rank_vendors(self.briefing, [far_and_expensive, local_good])
        self.assertEqual([r.vendor_id for r in ranked], [11, 10])
        self.assertGreater(ranked[0].score, ranked[1].score)
        self.assertTrue(any("Fora do estado" in w for w in ranked[1].mismatch_warnings))


class TestDomainGuardrails(unittest.TestCase):
    def test_public_registration_blocks_admin_self_promotion(self) -> None:
        self.assertTrue(is_allowed_public_role("client"))
        self.assertTrue(is_allowed_public_role("vendor"))
        self.assertFalse(is_allowed_public_role("admin"))

    def test_rejection_requires_reason(self) -> None:
        validate_approval_decision("approved", None)
        validate_approval_decision("rejected", "CNPJ inválido")
        with self.assertRaises(ValueError):
            validate_approval_decision("rejected", "   ")

    def test_photo_upload_enforces_mime_size_and_limit(self) -> None:
        validate_photo_upload("image/webp", 1024, 0)
        with self.assertRaises(ValueError):
            validate_photo_upload("application/pdf", 1024, 0)
        with self.assertRaises(ValueError):
            validate_photo_upload("image/jpeg", 6 * 1024 * 1024, 0)
        with self.assertRaises(ValueError):
            validate_photo_upload("image/png", 1024, 10)


if __name__ == "__main__":
    unittest.main()
