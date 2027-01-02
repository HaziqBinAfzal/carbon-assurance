package main

import (
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

type RegistryConflict struct {
	UnitDigest       string `json:"unit_digest"`
	Registry         string `json:"registry"`
	RegistryCreditID string `json:"registry_credit_id"`
	ExistingClaim    string `json:"existing_claim"`
	ReportedStatus   string `json:"reported_status"`
	EvidenceHash     string `json:"evidence_hash"`
	DetectedAt       string `json:"detected_at"`
	TransactionID    string `json:"transaction_id"`
	Status           string `json:"status"`
}

func recordRegistryConflict(
	ctx contractapi.TransactionContextInterface,
	digest string,
	registry string,
	registryCreditID string,
	existingClaim string,
	reportedStatus string,
	evidenceHash string,
) error {
	key, err := ledgerKey(
		ctx,
		"registryConflict",
		digest,
		registry,
		registryCreditID,
	)

	if err != nil {
		return err
	}

	if err := ensureAbsent(ctx, key); err != nil {
		return err
	}

	timestamp, err := transactionTime(ctx)

	if err != nil {
		return err
	}

	return writeState(ctx, key, RegistryConflict{
		UnitDigest:       digest,
		Registry:         registry,
		RegistryCreditID: registryCreditID,
		ExistingClaim:    existingClaim,
		ReportedStatus:   reportedStatus,
		EvidenceHash:     evidenceHash,
		DetectedAt:       timestamp,
		TransactionID:    ctx.GetStub().GetTxID(),
		Status:           "REVIEW_REQUIRED",
	})
}

func (c *CarbonContract) GetRegistryConflicts(
	ctx contractapi.TransactionContextInterface,
	projectID string,
	vintage int,
	unitSerial string,
) ([]RegistryConflict, error) {
	if _, _, err := callerIdentity(ctx); err != nil {
		return nil, err
	}

	unit := normalizeUnit(MitigationUnit{
		ProjectID:  projectID,
		Vintage:    vintage,
		UnitSerial: unitSerial,
	})

	if err := validateUnit(unit); err != nil {
		return nil, err
	}

	digest, err := canonicalUnitKey(unit)

	if err != nil {
		return nil, err
	}

	iterator, err := ctx.GetStub().
		GetStateByPartialCompositeKey(
			"registryConflict",
			[]string{digest},
		)

	if err != nil {
		return nil, err
	}

	defer iterator.Close()

	conflicts := make([]RegistryConflict, 0)

	for iterator.HasNext() {
		item, err := iterator.Next()

		if err != nil {
			return nil, err
		}

		conflict, err := readState[RegistryConflict](
			ctx, item.Key,
		)

		if err != nil {
			return nil, err
		}

		if conflict == nil {
			return nil, fmt.Errorf("missing conflict record")
		}

		conflicts = append(conflicts, *conflict)
	}

	return conflicts, nil
}
