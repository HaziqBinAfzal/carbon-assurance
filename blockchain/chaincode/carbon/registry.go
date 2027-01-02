package main

import (
	"fmt"
	"strings"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

func (c *CarbonContract) RegisterRegistryRecord(
	ctx contractapi.TransactionContextInterface,
	registry string,
	registryCreditID string,
	projectID string,
	vintage int,
	unitSerial string,
	evidenceHash string,
	status string,
) error {
	caller, err := requireRole(
		ctx, VerificationMSP, "registry",
	)

	if err != nil {
		return err
	}

	status = normalizeIdentifier(status)

	switch status {
	case "ELIGIBLE", "ISSUED", "RETIRED":
	default:
		return fmt.Errorf("unsupported registry status")
	}

	registry = normalizeIdentifier(registry)
	registryCreditID = normalizeIdentifier(registryCreditID)

	if err := validateIdentifier("registry", registry); err != nil {
		return err
	}

	if err := validateIdentifier(
		"registry credit ID", registryCreditID,
	); err != nil {
		return err
	}

	unit := normalizeUnit(MitigationUnit{
		ProjectID:  projectID,
		Vintage:    vintage,
		UnitSerial: unitSerial,
	})

	if err := validateUnit(unit); err != nil {
		return err
	}

	if err := validateEvidenceHash(evidenceHash); err != nil {
		return err
	}

	key, err := ledgerKey(
		ctx, "registry", registry, registryCreditID,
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

	digest, err := canonicalUnitKey(unit)
	if err != nil {
		return err
	}

	reservationKey, err := ledgerKey(
		ctx, "reservation", digest,
	)
	if err != nil {
		return err
	}

	reservation, err := ctx.GetStub().GetState(reservationKey)
	if err != nil {
		return err
	}

	if status == "ELIGIBLE" && reservation != nil {
		return fmt.Errorf("mitigation unit already reserved")
	}

	if status != "ELIGIBLE" && reservation != nil {
		existing, err := readState[string](ctx, reservationKey)

		if err != nil {
			return err
		}

		if existing == nil {
			return fmt.Errorf("reservation disappeared")
		}

		if err := recordRegistryConflict(
			ctx,
			digest,
			registry,
			registryCreditID,
			*existing,
			status,
			strings.ToLower(evidenceHash),
		); err != nil {
			return err
		}
	}

	if status != "ELIGIBLE" && reservation == nil {
		if err := writeState(
			ctx,
			reservationKey,
			"EXTERNAL:"+registry+":"+registryCreditID,
		); err != nil {
			return err
		}
	}

	return writeState(ctx, key, RegistryRecord{
		Status:           status,
		Registry:         registry,
		RegistryCreditID: registryCreditID,
		Unit:             unit,
		EvidenceHash:     strings.ToLower(evidenceHash),
		RegisteredBy:     caller,
		RegisteredAt:     timestamp,
		TransactionID:    ctx.GetStub().GetTxID(),
	})
}

func (c *CarbonContract) CheckDuplicate(
	ctx contractapi.TransactionContextInterface,
	projectID string,
	vintage int,
	unitSerial string,
) (bool, error) {
	if _, _, err := callerIdentity(ctx); err != nil {
		return false, err
	}

	digest, err := canonicalUnitKey(MitigationUnit{
		ProjectID:  projectID,
		Vintage:    vintage,
		UnitSerial: unitSerial,
	})

	if err != nil {
		return false, err
	}

	key, err := ledgerKey(ctx, "reservation", digest)
	if err != nil {
		return false, err
	}

	record, err := ctx.GetStub().GetState(key)

	if err != nil {
		return false, fmt.Errorf("duplicate check failed: %w", err)
	}

	return record != nil, nil
}
