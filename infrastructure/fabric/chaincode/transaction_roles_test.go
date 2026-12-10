package main

import "testing"

func TestTransactionRoleMatrix(t *testing.T) {

	roles := []string{
		"issuer",
		"verifier",
		"operator",
		"reader",
		"",
		"unknown",
	}

	required := []string{
		"issuer",
		"verifier",
		"operator",
	}

	for _, assigned := range roles {

		for _, expected := range required {

			actual := rolePermitted(
				assigned,
				expected,
			)

			if actual != (assigned == expected) {

				t.Fatalf(
					"Invalid permission: %s -> %s",
					assigned,
					expected,
				)
			}
		}
	}
}

func TestUnknownTransactionRole(t *testing.T) {

	if rolePermitted("unknown", "unknown") {
		t.Fatal("Unknown permission accepted")
	}
}
