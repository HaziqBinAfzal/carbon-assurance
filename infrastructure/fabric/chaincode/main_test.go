package main

import (
	"strings"
	"testing"
)

func TestValidIssuance(t *testing.T) {

	err := validateIssue(
		"CREDIT-001",
		"SOLAR-001",
		1000,
		2026,
		strings.Repeat("a", 64),
	)

	if err != nil {
		t.Fatal(err)
	}
}

func TestInvalidQuantity(t *testing.T) {

	for _, quantity := range []int64{
		-1000,
		0,
		1000000001,
	} {

		err := validateIssue(
			"CREDIT-001",
			"SOLAR-001",
			quantity,
			2026,
			strings.Repeat("a", 64),
		)

		if err == nil {
			t.Fatal("invalid quantity accepted")
		}
	}
}

func TestInvalidEvidence(t *testing.T) {

	err := validateIssue(
		"CREDIT-001",
		"SOLAR-001",
		1000,
		2026,
		"invalid-hash",
	)

	if err == nil {
		t.Fatal("invalid evidence accepted")
	}
}

func TestValidTransfer(t *testing.T) {

	credit := &CarbonCredit{
		Status:   "ACTIVE",
		OwnerMSP: "Org1MSP",
	}

	if err := validateTransfer(
		credit,
		"Org1MSP",
		"Org2MSP",
	); err != nil {

		t.Fatal(err)
	}
}

func TestUnauthorizedTransfer(t *testing.T) {

	credit := &CarbonCredit{
		Status:   "ACTIVE",
		OwnerMSP: "Org1MSP",
	}

	if validateTransfer(
		credit,
		"Org2MSP",
		"Org1MSP",
	) == nil {

		t.Fatal("unauthorized transfer accepted")
	}
}

func TestRetiredCreditTransfer(t *testing.T) {

	credit := &CarbonCredit{
		Status:   "RETIRED",
		OwnerMSP: "Org1MSP",
	}

	if validateTransfer(
		credit,
		"Org1MSP",
		"Org2MSP",
	) == nil {

		t.Fatal("retired credit transfer accepted")
	}
}

func TestValidRetirement(t *testing.T) {

	credit := &CarbonCredit{
		Status:   "ACTIVE",
		OwnerMSP: "Org2MSP",
	}

	if err := validateRetirement(
		credit,
		"Org2MSP",
		"Demonstration retirement",
	); err != nil {

		t.Fatal(err)
	}
}

func TestRepeatedRetirement(t *testing.T) {

	credit := &CarbonCredit{
		Status:   "RETIRED",
		OwnerMSP: "Org2MSP",
	}

	if validateRetirement(
		credit,
		"Org2MSP",
		"Repeated retirement",
	) == nil {

		t.Fatal("repeated retirement accepted")
	}
}

func TestUnauthorizedRetirement(t *testing.T) {

	credit := &CarbonCredit{
		Status:   "ACTIVE",
		OwnerMSP: "Org2MSP",
	}

	if validateRetirement(
		credit,
		"Org1MSP",
		"Unauthorized retirement",
	) == nil {

		t.Fatal("unauthorized retirement accepted")
	}
}

func TestUnknownRegistry(t *testing.T) {

	if validRegistry("UnknownMSP") {

		t.Fatal("unknown registry accepted")
	}
}
