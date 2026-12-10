package main

import (
	"encoding/json"
	"testing"
)

func TestLegacyCreditSerialization(t *testing.T) {

	legacy := []byte(`{
        "id":"CARBON-DEMO-001",
        "status":"RETIRED",
        "ownerMSP":"Org2MSP"
    }`)

	var credit CarbonCredit

	if err := json.Unmarshal(legacy, &credit); err != nil {
		t.Fatal(err)
	}

	data, err := json.Marshal(credit)

	if err != nil {
		t.Fatal(err)
	}

	var result map[string]interface{}

	if err := json.Unmarshal(data, &result); err != nil {
		t.Fatal(err)
	}

	for _, field := range []string{
		"verificationPolicyId",
		"verificationTxId",
		"verifierMSP",
	} {
		value, exists := result[field]

		if !exists || value != "" {
			t.Fatalf("Legacy field incorrectly serialized: %s", field)
		}
	}

	if credit.Status != "RETIRED" ||
		credit.OwnerMSP != "Org2MSP" {

		t.Fatal("Historical credit state changed")
	}
}
