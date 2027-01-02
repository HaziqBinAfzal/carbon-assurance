package main

import (
	"fmt"
	"strings"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

type StandardPolicy struct {
	ID            string `json:"id"`
	MaxQuantity   int64  `json:"max_quantity_grams"`
	PolicyHash    string `json:"policy_hash"`
	TransactionID string `json:"transaction_id"`
}

func (c *CarbonContract) RegisterStandard(
	ctx contractapi.TransactionContextInterface,
	standard string,
	maxQuantity int64,
	policyHash string,
) error {
	if _, err := requireRole(
		ctx, VerificationMSP, "verifier",
	); err != nil {
		return err
	}

	standard = normalizeIdentifier(standard)

	if err := validateIdentifier("standard", standard); err != nil {
		return err
	}

	if err := validateQuantity(maxQuantity); err != nil {
		return err
	}

	if err := validateEvidenceHash(policyHash); err != nil {
		return err
	}

	key, err := ledgerKey(ctx, "standard", standard)
	if err != nil {
		return err
	}

	if err := ensureAbsent(ctx, key); err != nil {
		return err
	}

	return writeState(ctx, key, StandardPolicy{
		ID:            standard,
		MaxQuantity:   maxQuantity,
		PolicyHash:    strings.ToLower(policyHash),
		TransactionID: ctx.GetStub().GetTxID(),
	})
}

func (c *CarbonContract) RegisterVerification(
	ctx contractapi.TransactionContextInterface,
	verificationID string,
	beneficiaryID string,
	projectID string,
	vintage int,
	unitSerial string,
	standard string,
	evidenceHash string,
	quantity int64,
	approved bool,
) error {
	verifier, err := requireRole(
		ctx, VerificationMSP, "verifier",
	)

	if err != nil {
		return err
	}

	if _, err := registeredOperator(ctx, beneficiaryID); err != nil {
		return err
	}

	verificationID = normalizeIdentifier(verificationID)
	standard = normalizeIdentifier(standard)

	if err := validateIdentifier(
		"verification ID", verificationID,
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

	if err := validateQuantity(quantity); err != nil {
		return err
	}

	policyKey, err := ledgerKey(ctx, "standard", standard)
	if err != nil {
		return err
	}

	policy, err := readState[StandardPolicy](ctx, policyKey)
	if err != nil {
		return err
	}

	if policy == nil {
		return fmt.Errorf("verification standard not configured")
	}

	if quantity > policy.MaxQuantity {
		return fmt.Errorf("quantity exceeds configured standard policy")
	}

	key, err := ledgerKey(ctx, "verification", verificationID)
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

	verification := Verification{
		BeneficiaryID: beneficiaryID,
		ID:            verificationID,
		Unit:          unit,
		Standard:      standard,
		EvidenceHash:  strings.ToLower(evidenceHash),
		QuantityGrams: quantity,
		Approved:      approved,
		VerifierID:    verifier,
		VerifierMSP:   VerificationMSP,
		VerifiedAt:    timestamp,
		TransactionID: ctx.GetStub().GetTxID(),
	}

	return writeState(ctx, key, verification)
}
