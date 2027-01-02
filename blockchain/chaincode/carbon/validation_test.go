package main

import (
	"strings"
	"testing"
)

func TestValidEvidenceHash(t *testing.T) {
	if err := validateEvidenceHash(strings.Repeat("a", 64)); err != nil {
		t.Fatal(err)
	}
}

func TestInvalidEvidenceHash(t *testing.T) {
	for _, value := range []string{
		"",
		"invalid",
		strings.Repeat("z", 64),
		strings.Repeat("a", 63),
	} {
		if validateEvidenceHash(value) == nil {
			t.Fatalf("accepted invalid hash: %q", value)
		}
	}
}

func TestPositiveQuantity(t *testing.T) {
	if err := validateQuantity(1000000); err != nil {
		t.Fatal(err)
	}
}

func TestInvalidQuantity(t *testing.T) {
	for _, quantity := range []int64{0, -1, -1000000} {
		if validateQuantity(quantity) == nil {
			t.Fatalf("accepted invalid quantity: %d", quantity)
		}
	}
}

func TestCanonicalIdentityNormalization(t *testing.T) {
	first := MitigationUnit{
		ProjectID:  "PROJECT-001",
		Vintage:    2026,
		UnitSerial: "UNIT-001",
	}

	second := MitigationUnit{
		ProjectID:  " project-001 ",
		Vintage:    2026,
		UnitSerial: "unit-001",
	}

	a, err := canonicalUnitKey(first)
	if err != nil {
		t.Fatal(err)
	}

	b, err := canonicalUnitKey(second)
	if err != nil {
		t.Fatal(err)
	}

	if a != b {
		t.Fatal("equivalent units produced different identities")
	}
}

func TestDifferentUnits(t *testing.T) {
	first := MitigationUnit{"PROJECT-001", 2026, "UNIT-001"}
	second := MitigationUnit{"PROJECT-001", 2026, "UNIT-002"}

	a, err := canonicalUnitKey(first)
	if err != nil {
		t.Fatal(err)
	}

	b, err := canonicalUnitKey(second)
	if err != nil {
		t.Fatal(err)
	}

	if a == b {
		t.Fatal("different units produced identical identities")
	}
}

func TestInvalidMitigationUnit(t *testing.T) {
	invalid := []MitigationUnit{
		{"", 2026, "UNIT-001"},
		{"PROJECT-001", 0, "UNIT-001"},
		{"PROJECT-001", 2026, ""},
	}

	for _, unit := range invalid {
		if _, err := canonicalUnitKey(unit); err == nil {
			t.Fatalf("accepted invalid unit: %+v", unit)
		}
	}
}
