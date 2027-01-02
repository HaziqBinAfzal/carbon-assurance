package main

import (
	"fmt"
	"strings"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

type CarbonContract struct {
	contractapi.Contract
}

func (c *CarbonContract) IssueCredit(
	ctx contractapi.TransactionContextInterface,
	creditID string,
	verificationID string,
	registry string,
	registryCreditID string,
) error {
	owner, err := requireRole(
		ctx, CorporateMSP, "operator",
	)

	if err != nil {
		return err
	}

	if _, err := registeredOperator(ctx, owner); err != nil {
		return err
	}

	creditID = normalizeIdentifier(creditID)
	verificationID = normalizeIdentifier(verificationID)
	registry = normalizeIdentifier(registry)
	registryCreditID = normalizeIdentifier(registryCreditID)

	if err := validateIdentifier("credit ID", creditID); err != nil {
		return err
	}

	creditKey, err := ledgerKey(ctx, "credit", creditID)
	if err != nil {
		return err
	}

	if err := ensureAbsent(ctx, creditKey); err != nil {
		return err
	}

	verificationKey, err := ledgerKey(
		ctx, "verification", verificationID,
	)
	if err != nil {
		return err
	}

	verification, err := readState[Verification](
		ctx, verificationKey,
	)
	if err != nil {
		return err
	}

	if verification == nil || !verification.Approved {
		return fmt.Errorf("approved verification required")
	}

	if verification.BeneficiaryID != owner {
		return fmt.Errorf("verification belongs to another beneficiary")
	}

	registryKey, err := ledgerKey(
		ctx, "registry", registry, registryCreditID,
	)
	if err != nil {
		return err
	}

	record, err := readState[RegistryRecord](ctx, registryKey)
	if err != nil {
		return err
	}

	if record == nil {
		return fmt.Errorf("registered registry mapping required")
	}

	if record.Status != "ELIGIBLE" {
		return fmt.Errorf("registry record is not eligible for issuance")
	}

	if record.Unit != verification.Unit {
		return fmt.Errorf("registry and verification unit mismatch")
	}

	digest, err := canonicalUnitKey(verification.Unit)
	if err != nil {
		return err
	}

	reservationKey, err := ledgerKey(
		ctx, "reservation", digest,
	)
	if err != nil {
		return err
	}

	// Reading the reservation before writing it enables
	// Fabric MVCC validation of concurrent issuance attempts.
	if err := ensureAbsent(ctx, reservationKey); err != nil {
		return fmt.Errorf("mitigation unit already reserved: %w", err)
	}

	timestamp, err := transactionTime(ctx)
	if err != nil {
		return err
	}

	credit := CarbonCredit{
		ID:               creditID,
		Unit:             verification.Unit,
		Registry:         registry,
		RegistryCreditID: registryCreditID,
		VerificationID:   verification.ID,
		EvidenceHash:     verification.EvidenceHash,
		Standard:         verification.Standard,
		QuantityGrams:    verification.QuantityGrams,
		OwnerID:          owner,
		OwnerMSP:         CorporateMSP,
		Status:           StatusIssued,
		IssuedAt:         timestamp,
		UpdatedAt:        timestamp,
		TransactionID:    ctx.GetStub().GetTxID(),
	}

	if err := writeState(ctx, reservationKey, creditID); err != nil {
		return err
	}

	return writeState(ctx, creditKey, credit)
}

func (c *CarbonContract) ReadCredit(
	ctx contractapi.TransactionContextInterface,
	creditID string,
) (*CarbonCredit, error) {
	if _, _, err := callerIdentity(ctx); err != nil {
		return nil, err
	}

	key, err := ledgerKey(
		ctx, "credit", normalizeIdentifier(creditID),
	)
	if err != nil {
		return nil, err
	}

	credit, err := readState[CarbonCredit](ctx, key)
	if err != nil {
		return nil, err
	}

	if credit == nil {
		return nil, fmt.Errorf("credit not found")
	}

	return credit, nil
}

func (c *CarbonContract) RetireCredit(
	ctx contractapi.TransactionContextInterface,
	creditID string,
	reason string,
) error {
	credit, err := c.ReadCredit(ctx, creditID)
	if err != nil {
		return err
	}

	if err := requireOwner(ctx, credit); err != nil {
		return err
	}

	if credit.Status != StatusIssued {
		return fmt.Errorf("only active credits can be retired")
	}

	reason = strings.TrimSpace(reason)

	if len(reason) == 0 || len(reason) > 500 {
		return fmt.Errorf("invalid retirement reason")
	}

	timestamp, err := transactionTime(ctx)
	if err != nil {
		return err
	}

	credit.Status = StatusRetired
	credit.RetiredAt = timestamp
	credit.UpdatedAt = timestamp
	credit.RetirementReason = reason
	credit.TransactionID = ctx.GetStub().GetTxID()

	key, err := ledgerKey(ctx, "credit", credit.ID)
	if err != nil {
		return err
	}

	// The reservation is intentionally retained after retirement.
	return writeState(ctx, key, credit)
}
