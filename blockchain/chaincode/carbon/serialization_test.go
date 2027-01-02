package main

import (
	"encoding/json"
	"testing"
)

func TestIssuedCreditSerialization(t *testing.T) {
	credit := CarbonCredit{
		ID:     "TEST-CREDIT",
		Status: StatusIssued,
	}

	data, err := json.Marshal(credit)
	if err != nil {
		t.Fatal(err)
	}

	var fields map[string]any

	if err := json.Unmarshal(data, &fields); err != nil {
		t.Fatal(err)
	}

	for _, field := range []string{
		"retired_at",
		"retirement_reason",
	} {
		value, exists := fields[field]

		if !exists {
			t.Fatalf("required response field missing: %s", field)
		}

		if value != "" {
			t.Fatalf("unexpected retirement value: %v", value)
		}
	}
}
