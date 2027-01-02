package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"regexp"
	"strings"
)

var identifierPattern = regexp.MustCompile(
	`^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$`,
)

func normalizeIdentifier(value string) string {
	return strings.ToUpper(strings.TrimSpace(value))
}

func validateIdentifier(name, value string) error {
	if !identifierPattern.MatchString(value) {
		return fmt.Errorf("invalid %s", name)
	}
	return nil
}

func validateEvidenceHash(value string) error {
	decoded, err := hex.DecodeString(value)

	if err != nil || len(decoded) != sha256.Size {
		return fmt.Errorf("invalid SHA-256 evidence hash")
	}

	return nil
}

func validateQuantity(quantity int64) error {
	if quantity <= 0 {
		return fmt.Errorf("credit quantity must be positive")
	}

	return nil
}

func normalizeUnit(unit MitigationUnit) MitigationUnit {
	unit.ProjectID = normalizeIdentifier(unit.ProjectID)
	unit.UnitSerial = normalizeIdentifier(unit.UnitSerial)
	return unit
}

func validateUnit(unit MitigationUnit) error {
	if err := validateIdentifier("project ID", unit.ProjectID); err != nil {
		return err
	}

	if err := validateIdentifier("unit serial", unit.UnitSerial); err != nil {
		return err
	}

	if unit.Vintage < 1900 || unit.Vintage > 9999 {
		return fmt.Errorf("invalid vintage year")
	}

	return nil
}

// canonicalUnitKey identifies the same registered mitigation unit
// independently of the registry-specific credit identifier.
func canonicalUnitKey(unit MitigationUnit) (string, error) {
	unit = normalizeUnit(unit)

	if err := validateUnit(unit); err != nil {
		return "", err
	}

	encoded, err := json.Marshal(unit)
	if err != nil {
		return "", err
	}

	digest := sha256.Sum256(encoded)

	return hex.EncodeToString(digest[:]), nil
}
