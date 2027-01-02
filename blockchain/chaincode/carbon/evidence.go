package main

import (
	"fmt"
	"strings"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

type EvidenceAnchor struct {
	EvidenceID    string `json:"evidence_id"`
	SHA256        string `json:"sha256"`
	AnchoredBy    string `json:"anchored_by"`
	AnchoredAt    string `json:"anchored_at"`
	TransactionID string `json:"transaction_id"`
}

func (c *CarbonContract) AnchorEvidence(
	ctx contractapi.TransactionContextInterface,
	evidenceID string,
	digest string,
) error {
	caller, err := requireRole(
		ctx,
		VerificationMSP,
		"evidence-anchor",
	)

	if err != nil {
		return err
	}

	evidenceID = normalizeIdentifier(evidenceID)

	if err := validateIdentifier(
		"evidence ID", evidenceID,
	); err != nil {
		return err
	}

	if err := validateEvidenceHash(digest); err != nil {
		return err
	}

	key, err := ledgerKey(
		ctx, "evidenceAnchor", evidenceID,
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

	return writeState(ctx, key, EvidenceAnchor{
		EvidenceID:    evidenceID,
		SHA256:        strings.ToLower(digest),
		AnchoredBy:    caller,
		AnchoredAt:    timestamp,
		TransactionID: ctx.GetStub().GetTxID(),
	})
}

func (c *CarbonContract) ReadEvidenceAnchor(
	ctx contractapi.TransactionContextInterface,
	evidenceID string,
) (*EvidenceAnchor, error) {
	if _, _, err := callerIdentity(ctx); err != nil {
		return nil, err
	}

	evidenceID = normalizeIdentifier(evidenceID)

	if err := validateIdentifier(
		"evidence ID", evidenceID,
	); err != nil {
		return nil, err
	}

	key, err := ledgerKey(
		ctx, "evidenceAnchor", evidenceID,
	)

	if err != nil {
		return nil, err
	}

	anchor, err := readState[EvidenceAnchor](ctx, key)

	if err != nil {
		return nil, err
	}

	if anchor == nil {
		return nil, fmt.Errorf("evidence anchor not found")
	}

	return anchor, nil
}
