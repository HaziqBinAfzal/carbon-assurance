package main

import (
	"strings"
	"testing"
)

func TestVerificationRules(t *testing.T) {

	hash := strings.Repeat("a", 64)

	cases := []struct {
		name     string
		verifier string
		issuer   string
		policy   string
		quantity int64
		valid    bool
	}{
		{"valid", "Org2MSP", "Org1MSP",
			VerificationPolicyID, 1000, true},

		{"self", "Org1MSP", "Org1MSP",
			VerificationPolicyID, 1000, false},

		{"unknown policy", "Org2MSP", "Org1MSP",
			"UNKNOWN", 1000, false},

		{"negative quantity", "Org2MSP", "Org1MSP",
			VerificationPolicyID, -1000, false},

		{"unknown registry", "UnknownMSP", "Org1MSP",
			VerificationPolicyID, 1000, false},
	}

	for _, tc := range cases {

		t.Run(tc.name, func(t *testing.T) {

			err := validateVerification(
				tc.verifier,
				tc.issuer,
				"SOLAR-DEMO-002",
				tc.quantity,
				2026,
				hash,
				tc.policy,
			)

			if (err == nil) != tc.valid {

				t.Fatalf("unexpected validation: %v", err)
			}
		})
	}
}

func TestAllocationRules(t *testing.T) {

	hash := strings.Repeat("b", 64)

	record := &VerificationRecord{
		PolicyID:           VerificationPolicyID,
		ProjectID:          "SOLAR-DEMO-002",
		IssuerMSP:          "Org1MSP",
		VerifierMSP:        "Org2MSP",
		Vintage:            2026,
		EvidenceHash:       hash,
		ApprovedQuantityKg: 2000,
		IssuedQuantityKg:   1000,
		Status:             "APPROVED",
	}

	cases := []struct {
		name     string
		issuer   string
		project  string
		quantity int64
		vintage  int
		valid    bool
	}{
		{"valid", "Org1MSP", "SOLAR-DEMO-002",
			1000, 2026, true},

		{"exceeds allocation", "Org1MSP", "SOLAR-DEMO-002",
			1001, 2026, false},

		{"wrong project", "Org1MSP", "WRONG-PROJECT",
			1000, 2026, false},

		{"wrong issuer", "Org2MSP", "SOLAR-DEMO-002",
			1000, 2026, false},

		{"wrong vintage", "Org1MSP", "SOLAR-DEMO-002",
			1000, 2025, false},

		{"zero quantity", "Org1MSP", "SOLAR-DEMO-002",
			0, 2026, false},
	}

	for _, tc := range cases {

		t.Run(tc.name, func(t *testing.T) {

			err := validateAllocation(
				record,
				tc.issuer,
				tc.project,
				tc.quantity,
				tc.vintage,
				hash,
			)

			if (err == nil) != tc.valid {

				t.Fatalf("unexpected allocation result: %v", err)
			}
		})
	}
}

func TestMissingVerification(t *testing.T) {

	err := validateAllocation(
		nil,
		"Org1MSP",
		"SOLAR-DEMO-002",
		1000,
		2026,
		strings.Repeat("a", 64),
	)

	if err == nil {
		t.Fatal("missing verification accepted")
	}
}

func TestPolicyIsSimulated(t *testing.T) {

	policy := currentPolicy()

	if !policy.Simulated || policy.ExternallyCertified {
		t.Fatal("incorrect policy assurance classification")
	}
}
