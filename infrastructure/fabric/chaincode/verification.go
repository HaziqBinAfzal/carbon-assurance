package main

import (
	"encoding/json"
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

const VerificationPolicyID = "CARBON-DEMO-POLICY-V1"

type VerificationPolicy struct {
	ID                          string `json:"id"`
	MinimumVintage              int    `json:"minimumVintage"`
	MaximumVintage              int    `json:"maximumVintage"`
	MaximumQuantityKg           int64  `json:"maximumQuantityKg"`
	IndependentRegistryRequired bool   `json:"independentRegistryRequired"`
	EvidenceHashRequired        bool   `json:"evidenceHashRequired"`
	Simulated                   bool   `json:"simulated"`
	ExternallyCertified         bool   `json:"externallyCertified"`
}

type VerificationRecord struct {
	PolicyID           string `json:"policyId"`
	ProjectID          string `json:"projectId"`
	IssuerMSP          string `json:"issuerMSP"`
	VerifierMSP        string `json:"verifierMSP"`
	EvidenceHash       string `json:"evidenceHash"`
	Vintage            int    `json:"vintage"`
	ApprovedQuantityKg int64  `json:"approvedQuantityKg"`
	IssuedQuantityKg   int64  `json:"issuedQuantityKg"`
	ApprovedAt         string `json:"approvedAt"`
	TransactionID      string `json:"transactionId"`
	Status             string `json:"status"`
	Simulated          bool   `json:"simulated"`
}

func currentPolicy() VerificationPolicy {

	return VerificationPolicy{
		ID:                          VerificationPolicyID,
		MinimumVintage:              2000,
		MaximumVintage:              2100,
		MaximumQuantityKg:           1000000000,
		IndependentRegistryRequired: true,
		EvidenceHashRequired:        true,
		Simulated:                   true,
		ExternallyCertified:         false,
	}
}

func (c *CarbonContract) GetVerificationPolicy(
	ctx contractapi.TransactionContextInterface,
) (*VerificationPolicy, error) {

	if _, err := callerMSP(ctx); err != nil {
		return nil, err
	}

	policy := currentPolicy()

	return &policy, nil
}

func verificationKey(
	issuer string,
	evidence string,
) (string, error) {

	if !validRegistry(issuer) {
		return "", fmt.Errorf("invalid issuer registry")
	}

	if !hashPattern.MatchString(evidence) {
		return "", fmt.Errorf("invalid evidence hash")
	}

	return "VERIFICATION:" + issuer + ":" + evidence, nil
}

func validateVerification(
	verifier string,
	issuer string,
	project string,
	quantity int64,
	vintage int,
	evidence string,
	policyID string,
) error {

	if !validRegistry(verifier) || !validRegistry(issuer) {

		return fmt.Errorf("invalid registry")
	}

	if verifier == issuer {

		return fmt.Errorf("self verification prohibited")
	}

	if policyID != VerificationPolicyID {

		return fmt.Errorf("unsupported verification policy")
	}

	return validateIssue(
		"VERIFY-RECORD",
		project,
		quantity,
		vintage,
		evidence,
	)
}

func (c *CarbonContract) ApproveVerification(
	ctx contractapi.TransactionContextInterface,
	issuerMSP string,
	projectID string,
	quantityKg int64,
	vintage int,
	evidenceHash string,
	policyID string,
) (*VerificationRecord, error) {

	verifier, err := callerMSP(ctx)

	if err != nil {
		return nil, err
	}

	if err := requireTransactionRole(ctx, "verifier"); err != nil {
		return nil, err
	}

	if err := validateVerification(
		verifier,
		issuerMSP,
		projectID,
		quantityKg,
		vintage,
		evidenceHash,
		policyID,
	); err != nil {

		return nil, err
	}

	key, err := verificationKey(
		issuerMSP, evidenceHash,
	)

	if err != nil {
		return nil, err
	}

	previous, err := ctx.GetStub().GetState(key)

	if err != nil {
		return nil, err
	}

	if previous != nil {

		return nil, fmt.Errorf(
			"verification record already exists",
		)
	}

	if err := reserveOrigin(
		ctx,
		issuerMSP,
		projectID,
		vintage,
		evidenceHash,
	); err != nil {
		return nil, err
	}

	timestamp, err := txTime(ctx)

	if err != nil {
		return nil, err
	}

	record := &VerificationRecord{
		PolicyID:           policyID,
		ProjectID:          projectID,
		IssuerMSP:          issuerMSP,
		VerifierMSP:        verifier,
		EvidenceHash:       evidenceHash,
		Vintage:            vintage,
		ApprovedQuantityKg: quantityKg,
		IssuedQuantityKg:   0,
		ApprovedAt:         timestamp,
		TransactionID:      ctx.GetStub().GetTxID(),
		Status:             "APPROVED",
		Simulated:          true,
	}

	data, err := json.Marshal(record)

	if err != nil {
		return nil, err
	}

	if err := ctx.GetStub().PutState(
		key, data,
	); err != nil {

		return nil, err
	}

	if err := ctx.GetStub().SetEvent(
		"VerificationApproved", data,
	); err != nil {

		return nil, err
	}

	return record, nil
}

func (c *CarbonContract) ReadVerification(
	ctx contractapi.TransactionContextInterface,
	issuerMSP string,
	evidenceHash string,
) (*VerificationRecord, error) {

	if _, err := callerMSP(ctx); err != nil {

		return nil, err
	}

	key, err := verificationKey(
		issuerMSP, evidenceHash,
	)

	if err != nil {
		return nil, err
	}

	data, err := ctx.GetStub().GetState(key)

	if err != nil {
		return nil, err
	}

	if data == nil {

		return nil, fmt.Errorf(
			"approved verification required",
		)
	}

	var record VerificationRecord

	if err := json.Unmarshal(data, &record); err != nil {

		return nil, err
	}

	return &record, nil
}

func validateAllocation(
	record *VerificationRecord,
	issuer string,
	project string,
	quantity int64,
	vintage int,
	evidence string,
) error {

	if record == nil {

		return fmt.Errorf("approved verification required")
	}

	if record.PolicyID != VerificationPolicyID ||
		record.Status != "APPROVED" {

		return fmt.Errorf("verification is not eligible")
	}

	if record.IssuerMSP != issuer ||
		record.ProjectID != project ||
		record.Vintage != vintage ||
		record.EvidenceHash != evidence {

		return fmt.Errorf("verification evidence mismatch")
	}

	if !validRegistry(record.VerifierMSP) ||
		record.VerifierMSP == issuer {

		return fmt.Errorf("independent verification required")
	}

	if quantity <= 0 ||
		record.ApprovedQuantityKg <= 0 ||
		record.IssuedQuantityKg < 0 ||
		record.IssuedQuantityKg > record.ApprovedQuantityKg ||
		quantity > record.ApprovedQuantityKg-record.IssuedQuantityKg {

		return fmt.Errorf("verified allocation exceeded")
	}

	return nil
}

func (c *CarbonContract) consumeVerification(
	ctx contractapi.TransactionContextInterface,
	issuer string,
	project string,
	quantity int64,
	vintage int,
	evidence string,
) (*VerificationRecord, error) {

	record, err := c.ReadVerification(
		ctx, issuer, evidence,
	)

	if err != nil {
		return nil, err
	}

	if err := validateAllocation(
		record,
		issuer,
		project,
		quantity,
		vintage,
		evidence,
	); err != nil {

		return nil, err
	}

	origin, err := c.GetCarbonOrigin(
		ctx, project, vintage,
	)

	if err != nil {
		return nil, err
	}

	if origin.IssuerMSP != issuer ||
		origin.EvidenceHash != evidence {

		return nil, fmt.Errorf("global origin mismatch")
	}

	record.IssuedQuantityKg += quantity

	key, err := verificationKey(issuer, evidence)

	if err != nil {
		return nil, err
	}

	data, err := json.Marshal(record)

	if err != nil {
		return nil, err
	}

	if err := ctx.GetStub().PutState(
		key, data,
	); err != nil {

		return nil, err
	}

	return record, nil
}
