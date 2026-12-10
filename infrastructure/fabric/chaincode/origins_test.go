package main

import "testing"

func TestCanonicalOriginIdentity(t *testing.T) {

	first, err := originID("SOLAR-DEMO-002", 2026)

	if err != nil {
		t.Fatal(err)
	}

	second, err := originID("SOLAR-DEMO-002", 2026)

	if err != nil || first != second || len(first) != 64 {
		t.Fatal("origin identity is not deterministic")
	}
}

func TestDifferentVintageOrigin(t *testing.T) {

	first, _ := originID("SOLAR-DEMO-002", 2026)
	second, _ := originID("SOLAR-DEMO-002", 2027)

	if first == second {
		t.Fatal("different vintages share origin identity")
	}
}

func TestDifferentProjectOrigin(t *testing.T) {

	first, _ := originID("SOLAR-DEMO-002", 2026)
	second, _ := originID("SOLAR-DEMO-003", 2026)

	if first == second {
		t.Fatal("different projects share origin identity")
	}
}

func TestInvalidOrigin(t *testing.T) {

	if _, err := originID("invalid project", 2026); err == nil {
		t.Fatal("invalid project accepted")
	}

	if _, err := originID("SOLAR-DEMO-002", 1999); err == nil {
		t.Fatal("invalid vintage accepted")
	}
}

func TestConflictingHistoricalOrigins(t *testing.T) {

	first := &CarbonOrigin{
		OriginID:     "same-origin",
		ProjectID:    "SOLAR-DEMO-002",
		Vintage:      2026,
		IssuerMSP:    "Org1MSP",
		EvidenceHash: "evidence-a",
	}

	second := *first

	if !sameOrigin(first, &second) {
		t.Fatal("identical origins rejected")
	}

	second.IssuerMSP = "Org2MSP"

	if sameOrigin(first, &second) {
		t.Fatal("conflicting registries accepted")
	}

	second = *first
	second.EvidenceHash = "evidence-b"

	if sameOrigin(first, &second) {
		t.Fatal("conflicting evidence accepted")
	}
}
